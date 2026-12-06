"""Read-Only Tool 2: Deterministic Western Astrology Natal Chart Calculator.

Wraps Know-your-fate's vendored PyMeeus engine (natal_chart, dignities) as
in-memory Python calls, adds instant offline city lookup (cities.json) before
optional network geocode fallback, and gracefully degrades on missing time/place
or polar latitudes.
"""

from __future__ import annotations

import sys
from datetime import date, time
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_astro")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dignities as _legacy_dignities  # type: ignore[import-not-found]
import natal_chart as _legacy_natal  # type: ignore[import-not-found]
from _astro_core import AstroError  # type: ignore[import-not-found]

from backend.tools.bazi_tool import lookup_city_offline

SIGN_CN_MAP = {
    "Aries": "白羊座", "Taurus": "金牛座", "Gemini": "双子座", "Cancer": "巨蟹座",
    "Leo": "狮子座", "Virgo": "处女座", "Libra": "天秤座", "Scorpio": "天蝎座",
    "Sagittarius": "射手座", "Capricorn": "摩羯座", "Aquarius": "水瓶座", "Pisces": "双鱼座",
}
PLANET_CN_MAP = {
    "Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星", "Mars": "火星",
    "Jupiter": "木星", "Saturn": "土星", "Uranus": "天王星", "Neptune": "海王星",
    "Pluto": "冥王星", "North Node": "北交点", "South Node": "南交点",
}


def _resolve_location(
    *,
    birth_place: str | None,
    lat: float | None,
    lon: float | None,
    tz: str | None,
    enable_network_geocode: bool,
    inject_geocode_failure: bool,
) -> tuple[float | None, float | None, str | None, list[str]]:
    warnings: list[str] = []
    if lat is not None and lon is not None and tz:
        return lat, lon, tz, warnings

    if not birth_place:
        warnings.append("未提供出生地点：无法计算上升星座、天顶与十二宫位，仅给出行星落座与相位。")
        return None, None, None, warnings

    if inject_geocode_failure:
        warnings.append(f"地名解析服务异常（故障注入）：无法解析「{birth_place}」，已降级为仅计算行星落座与相位（宫位缺失）。")
        return None, None, None, warnings

    # 1. Instant offline lookup first (< 1ms)
    city = lookup_city_offline(birth_place)
    if city is not None:
        warnings.append(f"地点通过离线城市库定位为「{city['display_name']}」（{city['tz']}）。")
        return float(city["lat"]), float(city["lon"]), str(city["tz"]), warnings

    # 2. Optional network geocode fallback
    if enable_network_geocode:
        try:
            import geocode as _legacy_geocode  # type: ignore[import-not-found]

            found = _legacy_geocode.geocode(birth_place)
            warnings.append(f"地点联网解析为「{found['display_name']}」（{found['geocoder']}）。")
            warnings.extend(found.get("warnings", []))
            return float(found["lat"]), float(found["lon"]), str(found["timezone"]), warnings
        except Exception as exc:
            warnings.append(f"地点「{birth_place}」联网解析失败（{exc}）：已降级为仅计算行星落座与相位（宫位缺失）。")
            return None, None, None, warnings

    warnings.append(f"离线模式未收录地点「{birth_place}」：已降级为仅计算行星落座与相位（宫位缺失）。")
    return None, None, None, warnings


def calc_astrology(
    *,
    birth_date: str,
    birth_time: str | None = None,
    birth_place: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    tz: str | None = None,
    house_system: str = "placidus",
    orb_preset: str = "modern",
    enable_network_geocode: bool = False,
    inject_geocode_failure: bool = False,
) -> dict[str, Any]:
    """Compute Western Astrology natal chart + essential dignities in memory."""
    parts = birth_date.strip().split("-")
    if len(parts) != 3:
        raise ValueError(f"日期格式错误「{birth_date}」，需为 YYYY-MM-DD。")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    if not (1885 <= y <= 2098):
        raise ValueError(f"占星星历仅支持 1885–2098 年，输入年份 {y} 超出支持区间，无法出盘。")
    bdate = date(y, m, d)

    has_time = birth_time is not None and str(birth_time).strip() != ""
    if has_time:
        tp = str(birth_time).strip().split(":")
        btime = time(int(tp[0]), int(tp[1]))
    else:
        btime = time(12, 0)

    r_lat, r_lon, r_tz, loc_warnings = _resolve_location(
        birth_place=birth_place,
        lat=lat,
        lon=lon,
        tz=tz,
        enable_network_geocode=enable_network_geocode,
        inject_geocode_failure=inject_geocode_failure,
    )

    try:
        chart = _legacy_natal.build_chart(
            birth_date=bdate,
            birth_time=btime,
            has_time=has_time,
            lat=r_lat,
            lon=r_lon,
            tz_name=r_tz,
            house_system=house_system,
            orb_preset=orb_preset,
            include_minor=False,
            warnings=list(loc_warnings),
        )
        dig = _legacy_dignities.build_dignities(chart)
    except (AstroError, SystemExit) as exc:
        raise ValueError(f"占星排盘失败：{exc}") from exc

    # Build crisp Chinese summary fields for downstream verification & UI
    planets = chart.get("planets") or {}
    angles = chart.get("angles") or {}
    sun = planets.get("Sun") or {}
    moon = planets.get("Moon") or {}
    asc = angles.get("ASC") or {}

    summary = {
        "sun_sign": sun.get("sign_cn") or SIGN_CN_MAP.get(sun.get("sign", ""), sun.get("sign", "")),
        "moon_sign": moon.get("sign_cn") or SIGN_CN_MAP.get(moon.get("sign", ""), moon.get("sign", "")),
        "asc_sign": (asc.get("sign_cn") or SIGN_CN_MAP.get(asc.get("sign", ""), asc.get("sign", "")))
        if asc
        else None,
        "has_houses": bool(chart.get("houses")),
        "house_system": (chart.get("houses") or {}).get("system"),
        "top_aspects": [
            {
                "a": a["a"],
                "a_cn": PLANET_CN_MAP.get(a["a"], a["a"]),
                "b": a["b"],
                "b_cn": PLANET_CN_MAP.get(a["b"], a["b"]),
                "aspect": a["aspect"],
                "orb": round(float(a["orb"]), 2),
            }
            for a in (chart.get("aspects") or [])[:10]
        ],
    }

    return {
        **chart,
        "dignities": dig,
        "summary": summary,
    }
