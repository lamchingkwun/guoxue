"""Deterministic astronomical core for the tarot-astrology skill.

Everything astrological that involves arithmetic lives here or in a module that
imports it. Interpretation never computes positions by hand.

Backend: vendored PyMeeus (pure Python, offline). See `../vendor/NOTICE-pymeeus.md` for the
accuracy table measured against Swiss Ephemeris.

Coordinate conventions used throughout:
  * Ecliptic longitude, degrees, 0-360, **tropical zodiac**, equinox *of date*.
  * Latitude north positive; terrestrial longitude **east positive**.
  * Speed in degrees/day; negative means retrograde.
"""

from __future__ import annotations

import math
import os
import sys
from datetime import datetime, timezone

_VENDOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor")
if _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)

from pymeeus.Angle import Angle  # noqa: E402
from pymeeus.Coordinates import (  # noqa: E402
    nutation_longitude,
    precession_ecliptical,
    true_obliquity,
)
from pymeeus.Epoch import JDE2000, Epoch  # noqa: E402
from pymeeus.Jupiter import Jupiter  # noqa: E402
from pymeeus.Mars import Mars  # noqa: E402
from pymeeus.Mercury import Mercury  # noqa: E402
from pymeeus.Moon import Moon  # noqa: E402
from pymeeus.Neptune import Neptune  # noqa: E402
from pymeeus.Pluto import Pluto  # noqa: E402
from pymeeus.Saturn import Saturn  # noqa: E402
from pymeeus.Sun import Sun  # noqa: E402
from pymeeus.Uranus import Uranus  # noqa: E402
from pymeeus.Venus import Venus  # noqa: E402

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

#: Mean obliquity at J2000.0 (Meeus 22.2). Pluto's series is referred to this frame.
EPS_J2000 = 23.4392911

#: The ten astrological "planets", in traditional speed order.
PLANETS = (
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
)

#: Lunar nodes, offered alongside the planets but not part of "the ten".
NODES = ("TrueNode", "MeanNode")

SIGNS = (
    "白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座",
    "天秤座", "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座",
)

SIGNS_EN = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)

#: Central-difference half-step for numerical speed, in days. The Moon needs a
#: short baseline (its speed swings 11.8-15.4 deg/day over an anomalistic month).
_SPEED_H_FAST = 0.05
_SPEED_H_SLOW = 0.5

#: Mean daily motion in ecliptic longitude, degrees/day. Used only to decide when
#: a body is *stationary*, which has to be judged relative to how fast it normally
#: moves: 0.001 deg/day is a dead stop for Mercury and a brisk walk for Pluto.
_MEAN_DAILY_MOTION = {
    "Sun": 0.9856, "Moon": 13.1764, "Mercury": 4.0923, "Venus": 1.6021,
    "Mars": 0.5240, "Jupiter": 0.0831, "Saturn": 0.0335, "Uranus": 0.0117,
    "Neptune": 0.0060, "Pluto": 0.0040, "TrueNode": 0.0529, "MeanNode": 0.0529,
}

#: Within this fraction of its mean motion, a planet is at a station ("留").
#: There, the sign of the speed is physically meaningless -- our central
#: difference and an instantaneous derivative can disagree on the exact day --
#: and astrologers read the station itself, not its direction.
_STATION_FRACTION = 0.02

_PLANET_CLASSES = {
    "Mercury": Mercury, "Venus": Venus, "Mars": Mars, "Jupiter": Jupiter,
    "Saturn": Saturn, "Uranus": Uranus, "Neptune": Neptune,
}


class AstroError(ValueError):
    """Raised when a chart cannot be computed for the given input."""


# --------------------------------------------------------------------------
# Angle helpers (pure, no state)
# --------------------------------------------------------------------------

def norm360(deg: float) -> float:
    """Wrap an angle into [0, 360)."""
    return deg % 360.0


def signed_delta(a: float, b: float) -> float:
    """Shortest signed separation a-b, in (-180, +180]."""
    return (a - b + 180.0) % 360.0 - 180.0


def angular_sep(a: float, b: float) -> float:
    """Unsigned angular separation, 0-180."""
    return abs(signed_delta(a, b))


def circular_midpoint(a: float, b: float) -> float:
    """Midpoint along the *shorter* arc.

    The naive ``(a + b) / 2`` is wrong across 0 deg: 350 and 10 must give 0,
    not 180. Returns the near midpoint; the far midpoint is this + 180.
    """
    return norm360(a + signed_delta(b, a) / 2.0)


def sign_of(lon: float) -> tuple[int, float]:
    """Map ecliptic longitude to (sign index 0-11, degrees within sign)."""
    lon = norm360(lon)
    return int(lon // 30.0), lon % 30.0


def format_position(lon: float) -> str:
    """Render a longitude as astrologers write it: '15°23' 金牛座'."""
    idx, deg = sign_of(lon)
    whole = int(deg)
    minutes = int(round((deg - whole) * 60.0))
    if minutes == 60:  # carry, so 29°60' never prints
        whole, minutes = whole + 1, 0
    return f"{whole}°{minutes:02d}' {SIGNS[idx]}"


# --------------------------------------------------------------------------
# Time
# --------------------------------------------------------------------------

def jd_from_datetime(moment: datetime) -> float:
    """Julian Day (UT) from a timezone-aware datetime.

    Naive datetimes are rejected: a birth chart computed in the wrong timezone is
    silently, catastrophically wrong, so we refuse to guess.
    """
    if moment.tzinfo is None:
        raise AstroError("datetime must be timezone-aware (birth charts need a real UTC offset)")
    utc = moment.astimezone(timezone.utc)
    day = utc.day + (utc.hour + utc.minute / 60.0 + (utc.second + utc.microsecond / 1e6) / 3600.0) / 24.0
    return float(Epoch(utc.year, utc.month, day).jde())


def delta_t_days(jd_ut: float) -> float:
    """TT - UT, in days, from the Espenak & Meeus polynomials."""
    year, month, _ = Epoch(jd_ut).get_date()
    return float(Epoch.tt2ut(year, month)) / 86400.0


def epoch_tt(jd_ut: float) -> Epoch:
    """PyMeeus Epoch in TT, which is what every Meeus series actually wants."""
    return Epoch(jd_ut + delta_t_days(jd_ut))


# --------------------------------------------------------------------------
# Frame conversion
# --------------------------------------------------------------------------

def ecliptic_from_equatorial(ra: float, dec: float, eps: float) -> tuple[float, float]:
    """Equatorial (RA, Dec) -> ecliptic (lon, lat). All arguments in degrees."""
    a, d, e = math.radians(ra), math.radians(dec), math.radians(eps)
    lon = math.degrees(math.atan2(
        math.sin(a) * math.cos(e) + math.tan(d) * math.sin(e), math.cos(a)))
    lat = math.degrees(math.asin(
        math.sin(d) * math.cos(e) - math.cos(d) * math.sin(e) * math.sin(a)))
    return norm360(lon), lat


def obliquity(jd_ut: float) -> float:
    """True obliquity of the ecliptic (mean + nutation), degrees."""
    return float(true_obliquity(epoch_tt(jd_ut)))


# --------------------------------------------------------------------------
# Body positions
# --------------------------------------------------------------------------

#: Constant of aberration, degrees (Meeus 23.2: kappa = 20.49552").
_KAPPA = 20.49552 / 3600.0

#: Meeus ch.37's Pluto series is fitted only across this window; PyMeeus raises
#: outside it. Verified empirically: 1884 and 2099 both fail, 1885 and 2098 pass.
PLUTO_YEAR_RANGE = (1885, 2098)


def _annual_aberration(e_tt: Epoch, lon: float, lat: float) -> tuple[float, float]:
    """Shift from Earth's orbital motion (Meeus 23.2), degrees.

    Only Pluto needs this explicitly: PyMeeus already returns apparent positions
    for every other body.
    """
    t = (float(e_tt) - 2451545.0) / 36525.0
    eccentricity = 0.016708634 - 0.000042037 * t - 0.0000001267 * t * t
    perihelion = 102.93735 + 1.71946 * t + 0.00046 * t * t
    sun_lon = float(Sun.apparent_geocentric_position(e_tt)[0])

    beta = math.radians(lat)
    from_sun = math.radians(sun_lon - lon)
    from_peri = math.radians(perihelion - lon)

    d_lon = (-_KAPPA * math.cos(from_sun)
             + eccentricity * _KAPPA * math.cos(from_peri)) / max(math.cos(beta), 1e-9)
    d_lat = -_KAPPA * math.sin(beta) * (math.sin(from_sun)
                                        - eccentricity * math.sin(from_peri))
    return d_lon, d_lat


def _pluto_position(e_tt: Epoch) -> tuple[float, float]:
    """Pluto, hauled into the same frame as every other body.

    PyMeeus hands back Pluto as **astrometric coordinates referred to the J2000
    equinox** (Meeus ch.37), while every other planet arrives apparent and
    of-date. Three corrections are needed, and skipping any one is a silent error:

    1. **Precession J2000 -> date.** Omitting it drifts ~50"/yr: 76' by 2090.
    2. **Nutation in longitude.** Precession alone lands on the *mean* equinox of
       date; apparent positions are referred to the *true* equinox.
    3. **Annual aberration.** Every sibling includes it; Pluto did not.

    Measured against Swiss Ephemeris over 1900-2098: 38.7" with only (1),
    2.5" with all three.
    """
    try:
        ra, dec = Pluto.geocentric_position(e_tt)
    except ValueError as exc:
        raise AstroError(
            f"{PLUTO_YEAR_RANGE[0]}–{PLUTO_YEAR_RANGE[1]} 年之外无法计算冥王星："
            "Meeus ch.37 的冥王星级数在此区间外无定义。"
            "（其余九颗行星与四轴仍可计算——如确需该日期，请去掉冥王星。）") from exc

    lon_j2000, lat_j2000 = ecliptic_from_equatorial(float(ra), float(dec), EPS_J2000)
    lon, lat = precession_ecliptical(JDE2000, e_tt, Angle(lon_j2000), Angle(lat_j2000))
    lon, lat = float(lon), float(lat)

    d_lon, d_lat = _annual_aberration(e_tt, lon, lat)
    return norm360(lon + d_lon + float(nutation_longitude(e_tt))), lat + d_lat


def body_position(name: str, jd_ut: float) -> tuple[float, float]:
    """Apparent geocentric ecliptic (longitude, latitude) of one body, degrees."""
    e_tt = epoch_tt(jd_ut)

    if name == "Sun":
        lon, lat, _ = Sun.apparent_geocentric_position(e_tt)
        return norm360(float(lon)), float(lat)
    if name == "Moon":
        lon, lat, _, _ = Moon.apparent_ecliptical_pos(e_tt)
        return norm360(float(lon)), float(lat)
    if name == "Pluto":
        return _pluto_position(e_tt)
    if name == "TrueNode":
        return norm360(float(Moon.longitude_true_ascending_node(e_tt))), 0.0
    if name == "MeanNode":
        return norm360(float(Moon.longitude_mean_ascending_node(e_tt))), 0.0

    planet = _PLANET_CLASSES.get(name)
    if planet is None:
        raise AstroError(f"unknown body: {name!r}")
    ra, dec, _ = planet.geocentric_position(e_tt)
    return ecliptic_from_equatorial(float(ra), float(dec), obliquity(jd_ut))


def body_speed(name: str, jd_ut: float) -> float:
    """Apparent longitude speed in deg/day via central difference.

    Negative = retrograde. The half-step is short for the Moon and nodes (fast,
    strongly perturbed) and long for everything else (better rounding behaviour).
    """
    h = _SPEED_H_FAST if name in ("Moon", "TrueNode", "MeanNode") else _SPEED_H_SLOW
    before, _ = body_position(name, jd_ut - h)
    after, _ = body_position(name, jd_ut + h)
    return signed_delta(after, before) / (2.0 * h)


def is_stationary(name: str, speed: float) -> bool:
    """Is the body at a station, i.e. is its direction currently meaningless?"""
    mean = _MEAN_DAILY_MOTION.get(name)
    if mean is None:
        return False
    return abs(speed) < _STATION_FRACTION * mean


def all_positions(jd_ut: float, bodies: tuple[str, ...] = PLANETS) -> dict[str, dict]:
    """Positions + speed + sign placement for a set of bodies.

    Returns a fresh dict; callers must not rely on mutation.
    """
    result = {}
    for name in bodies:
        lon, lat = body_position(name, jd_ut)
        speed = body_speed(name, jd_ut)
        idx, deg = sign_of(lon)
        stationary = is_stationary(name, speed)
        result[name] = {
            "lon": lon,
            "lat": lat,
            "speed": speed,
            "retrograde": speed < 0.0,
            "stationary": stationary,
            "motion": "留" if stationary else ("逆行" if speed < 0.0 else "顺行"),
            "sign": SIGNS[idx],
            "sign_en": SIGNS_EN[idx],
            "sign_index": idx,
            "deg_in_sign": deg,
            "formatted": format_position(lon),
        }
    return result


# --------------------------------------------------------------------------
# Sidereal time and the four angles
# --------------------------------------------------------------------------

def apparent_sidereal_time(jd_ut: float) -> float:
    """Greenwich apparent sidereal time, in degrees (Meeus 12.4 + nutation)."""
    t = (jd_ut - 2451545.0) / 36525.0
    gmst = (280.46061837
            + 360.98564736629 * (jd_ut - 2451545.0)
            + 0.000387933 * t * t
            - t * t * t / 38710000.0)
    e_tt = epoch_tt(jd_ut)
    dpsi = float(nutation_longitude(e_tt))
    eps = float(true_obliquity(e_tt))
    return norm360(gmst + dpsi * math.cos(math.radians(eps)))


def compute_armc(jd_ut: float, geo_lon: float) -> float:
    """Right ascension of the midheaven = local apparent sidereal time, degrees."""
    return norm360(apparent_sidereal_time(jd_ut) + geo_lon)


def compute_angles(jd_ut: float, geo_lat: float, geo_lon: float) -> dict[str, float]:
    """The four angles: ASC, MC, DSC, IC (plus ARMC, needed by house systems)."""
    if not -90.0 < geo_lat < 90.0:
        raise AstroError(f"latitude out of range: {geo_lat}")
    armc = compute_armc(jd_ut, geo_lon)
    eps = obliquity(jd_ut)

    ramc, e, phi = map(math.radians, (armc, eps, geo_lat))
    mc = norm360(math.degrees(math.atan2(math.sin(ramc), math.cos(ramc) * math.cos(e))))
    asc = norm360(math.degrees(math.atan2(
        math.cos(ramc),
        -(math.sin(ramc) * math.cos(e) + math.tan(phi) * math.sin(e)))))

    # The arctangent leaves ASC ambiguous by 180 deg. The ascendant is the
    # *eastern* horizon, which always lies ahead of the MC in zodiacal order.
    if norm360(asc - mc) >= 180.0:
        asc = norm360(asc + 180.0)

    return {
        "ARMC": armc, "ASC": asc, "MC": mc,
        "DSC": norm360(asc + 180.0), "IC": norm360(mc + 180.0),
        "obliquity": eps,
    }
