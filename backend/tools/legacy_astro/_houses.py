"""House-division systems.

Astrologers disagree about how to slice the sky into twelve houses, and the
disagreement is not cosmetic: the same birth moment can put a planet in the 9th
house under Placidus and the 10th under Whole Sign. This module implements four
systems and refuses to pretend one of them is The Truth -- `natal_chart.py`
reports which one it used, and the references file explains the schools.

All cusps are tropical ecliptic longitudes in degrees, 0-360, index 0 == house 1.
"""

from __future__ import annotations

import math

from _astro_core import AstroError, compute_angles, norm360, obliquity, sign_of

#: Placidus (and Koch) are undefined where a degree of the ecliptic never rises
#: or never sets. That happens inside the polar circles.
POLAR_LIMIT_DEG = 66.0

HOUSE_SYSTEMS = ("placidus", "whole_sign", "equal", "porphyry")

_MAX_ITER = 60
_TOLERANCE_DEG = 1e-9


def _ecliptic_lon_at_ra(ra: float, eps: float) -> float:
    """Ecliptic longitude of the point *on the ecliptic* with this right ascension.

    Inverse of ``tan(RA) = cos(eps) * tan(lon)``, branch-correct via atan2.
    """
    r, e = math.radians(ra), math.radians(eps)
    return norm360(math.degrees(math.atan2(math.sin(r), math.cos(r) * math.cos(e))))


def _ascensional_difference(lon: float, eps: float, geo_lat: float) -> float:
    """AD = asin(tan(lat) * tan(dec)), the rise/set offset from the 6-hour circle.

    Raises when the point is circumpolar, i.e. when Placidus has no answer.
    """
    dec = math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lon)))
    x = math.tan(math.radians(geo_lat)) * math.tan(dec)
    if abs(x) >= 1.0:
        raise AstroError("circumpolar: Placidus house cusps are undefined here")
    return math.degrees(math.asin(x))


def _placidus_cusp(armc: float, eps: float, geo_lat: float,
                   offset: float, fraction: float, nocturnal: bool) -> float:
    """One intermediate Placidus cusp, by fixed-point iteration.

    A Placidus cusp is the ecliptic degree that has completed `fraction` of its
    diurnal (or nocturnal) semi-arc. The semi-arc depends on the cusp's own
    declination, which depends on the cusp -- hence the iteration. It converges
    in a handful of passes outside the polar circles.
    """
    ra = norm360(armc + offset)
    for _ in range(_MAX_ITER):
        lon = _ecliptic_lon_at_ra(ra, eps)
        ad = _ascensional_difference(lon, eps, geo_lat)
        semi_arc = (90.0 - ad) if nocturnal else (90.0 + ad)
        target = norm360(armc + 180.0 - fraction * semi_arc) if nocturnal \
            else norm360(armc + fraction * semi_arc)
        if abs((target - ra + 180.0) % 360.0 - 180.0) < _TOLERANCE_DEG:
            return _ecliptic_lon_at_ra(target, eps)
        ra = target
    raise AstroError("Placidus iteration failed to converge")


def _placidus(armc: float, eps: float, geo_lat: float,
              asc: float, mc: float) -> list[float]:
    if abs(geo_lat) >= POLAR_LIMIT_DEG:
        raise AstroError(
            f"|latitude| >= {POLAR_LIMIT_DEG}: Placidus breaks down inside the polar circles")

    c11 = _placidus_cusp(armc, eps, geo_lat, 30.0, 1.0 / 3.0, nocturnal=False)
    c12 = _placidus_cusp(armc, eps, geo_lat, 60.0, 2.0 / 3.0, nocturnal=False)
    c2 = _placidus_cusp(armc, eps, geo_lat, 120.0, 2.0 / 3.0, nocturnal=True)
    c3 = _placidus_cusp(armc, eps, geo_lat, 150.0, 1.0 / 3.0, nocturnal=True)

    cusps = [asc, c2, c3, norm360(mc + 180.0), norm360(c11 + 180.0), norm360(c12 + 180.0)]
    return cusps + [norm360(c + 180.0) for c in cusps]


def _porphyry(asc: float, mc: float) -> list[float]:
    """Trisect the ecliptic arcs MC->ASC and ASC->IC. Purely ecliptic, never fails."""
    quadrant = norm360(asc - mc)
    lower = norm360(norm360(mc + 180.0) - asc)
    cusps = [
        asc,
        norm360(asc + lower / 3.0),
        norm360(asc + 2.0 * lower / 3.0),
        norm360(mc + 180.0),
        norm360(mc + quadrant / 3.0 + 180.0),
        norm360(mc + 2.0 * quadrant / 3.0 + 180.0),
    ]
    return cusps + [norm360(c + 180.0) for c in cusps]


def _equal(asc: float) -> list[float]:
    return [norm360(asc + 30.0 * i) for i in range(12)]


def _whole_sign(asc: float) -> list[float]:
    start = sign_of(asc)[0] * 30.0
    return [norm360(start + 30.0 * i) for i in range(12)]


def compute_houses(jd_ut: float, geo_lat: float, geo_lon: float,
                   system: str = "placidus") -> dict:
    """Twelve house cusps plus the angles.

    Placidus degrades to Whole Sign rather than raising when the birth place is
    polar; the fallback is reported in `system` and `fallback_reason` so the
    reading can say so out loud instead of quietly changing method.
    """
    if system not in HOUSE_SYSTEMS:
        raise AstroError(f"unknown house system {system!r}; expected one of {HOUSE_SYSTEMS}")

    angles = compute_angles(jd_ut, geo_lat, geo_lon)
    asc, mc, armc = angles["ASC"], angles["MC"], angles["ARMC"]
    eps = obliquity(jd_ut)

    used, reason = system, None
    if system == "placidus":
        try:
            cusps = _placidus(armc, eps, geo_lat, asc, mc)
        except AstroError as exc:
            used, reason = "whole_sign", str(exc)
            cusps = _whole_sign(asc)
    elif system == "porphyry":
        cusps = _porphyry(asc, mc)
    elif system == "equal":
        cusps = _equal(asc)
    else:
        cusps = _whole_sign(asc)

    return {
        "system": used,
        "requested_system": system,
        "fallback_reason": reason,
        "cusps": cusps,
        "angles": angles,
    }


def house_of(lon: float, cusps: list[float]) -> int:
    """Which house (1-12) a longitude falls in, for any unequal system.

    Walks the cusps forward so it stays correct across the 0 deg wrap and across
    intercepted (wider than 30 deg) houses.
    """
    target = norm360(lon)
    for i in range(12):
        start = cusps[i]
        span = norm360(cusps[(i + 1) % 12] - start)
        if norm360(target - start) < span:
            return i + 1
    raise AstroError(f"longitude {lon} fell outside every house; cusps={cusps}")
