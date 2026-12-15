#!/usr/bin/env python3
"""本命盘 — the deterministic birth chart.

Every number the reading quotes about the sky comes from here. The interpreting
model must never compute a sign, a house or an aspect by hand.

    python3 natal_chart.py 1988-06-15 --time 07:30 --place 北京
    python3 natal_chart.py 1988-06-15 --time 07:30 --lat 39.9 --lon 116.4 --tz Asia/Shanghai
    python3 natal_chart.py 1988-06-15                       # 无时刻：仍给太阳星座，宫位/四轴留空

Graceful degradation, always announced in `warnings`:
  * no birth time  -> no houses, no angles; Moon accurate only to ~±6°
  * no place       -> no houses, no angles
  * |lat| >= 66°   -> Placidus falls back to Whole Sign
  * year outside 1900-2100 -> accuracy warning
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from _aspects import ORB_PRESETS, find_aspects, find_patterns
from _astro_core import (
    NODES, PLANETS, SIGNS, AstroError, all_positions, delta_t_days,
    format_position, jd_from_datetime, sign_of,
)
from _common import (
    EXIT_OUT_OF_RANGE, EXIT_RUNTIME, emit, fail, parse_date_arg, parse_time_arg,
)
from _houses import HOUSE_SYSTEMS, compute_houses, house_of

ELEMENTS = ("火", "土", "风", "水")
MODALITIES = ("基本", "固定", "变动")

#: sign index -> (element, modality). Aries is fire/cardinal, then it cycles.
_ELEMENT_OF_SIGN = tuple(ELEMENTS[i % 4] for i in range(12))
_MODALITY_OF_SIGN = tuple(MODALITIES[i % 3] for i in range(12))

#: Inside this window every body agrees with Swiss Ephemeris to a few arcseconds
#: (worst: Moon 10.6″). The suite enforces it at these tolerances.
TIGHT_YEAR_RANGE = (1900, 2030)

#: The skill still computes here, but ΔT is *extrapolated* rather than observed,
#: and ΔT — not the ephemeris — becomes the dominant error (Moon ~69″ by 2098).
#: Below 1885 / above 2098 Pluto's series is undefined and raises.
SUPPORTED_YEAR_RANGE = (1885, 2098)
_NO_TIME_DEFAULT = time(12, 0)


def _resolve_place(args) -> tuple[float | None, float | None, str | None, list[str]]:
    """Coordinates + timezone from --place (network) or --lat/--lon/--tz (offline)."""
    warnings: list[str] = []
    if args.lat is not None and args.lon is not None and args.tz:
        if args.place:
            warnings.append("同时给了 --place 与 --lat/--lon/--tz：以显式坐标为准，未联网解析地名。")
        return args.lat, args.lon, args.tz, warnings

    # A lone --tz used to be discarded silently, and the chart was then computed
    # in UTC while warning "no timezone given" -- a false statement about input
    # the user did supply, shifting every position by up to 14 hours.
    if args.lat is not None or args.lon is not None or args.tz:
        fail("--lat/--lon/--tz 必须三者同时给出（或改用 --place）")

    if not args.place:
        warnings.append("未提供出生地点：无法计算上升星座、天顶与十二宫位，仅给出行星星座与相位。")
        return None, None, None, warnings

    from geocode import geocode  # imported late: keeps offline runs network-free
    try:
        found = geocode(args.place)
    except RuntimeError as exc:
        fail(f"{exc}", EXIT_RUNTIME,
             offline_advice="离线可用：改传 --lat <纬度> --lon <经度> --tz <IANA时区>")
    warnings.append(f"地点解析为「{found['display_name']}」（{found['geocoder']}）。")
    # The geocoder's own warnings say things the reading must not hide -- e.g.
    # that "扬州" was actually matched as "扬州市", or that the hit is only
    # street-level. Dropping them would let a silently rewritten place name
    # become an authoritative-looking chart.
    warnings.extend(found.get("warnings", []))
    return found["lat"], found["lon"], found["timezone"], warnings


def _to_utc(birth_date, birth_time, tz_name: str | None) -> tuple[datetime, list[str]]:
    """Local civil time -> aware UTC datetime, honouring historical DST rules."""
    warnings: list[str] = []
    if tz_name is None:
        warnings.append("无时区：按 UTC 解释所给时刻，宫位与四轴不可信。")
        return datetime.combine(birth_date, birth_time, tzinfo=ZoneInfo("UTC")), warnings
    try:
        zone = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        fail(f"未知时区 {tz_name!r}（需 IANA 名称，如 Asia/Shanghai）")
    local = datetime.combine(birth_date, birth_time, tzinfo=zone)
    offset = local.utcoffset()
    warnings.append(f"出生时刻 {local:%Y-%m-%d %H:%M} {tz_name}（UTC{offset_str(offset)}）。")
    return local, warnings


def offset_str(offset) -> str:
    total = int(offset.total_seconds()) if offset else 0
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    return f"{sign}{total // 3600:02d}:{(total % 3600) // 60:02d}"


def _sun_sign_confidence(sun_lon: float, has_time: bool) -> str | None:
    """Warn when the Sun is close enough to a cusp that the hour matters."""
    if has_time:
        return None
    _, deg_in_sign = sign_of(sun_lon)
    if deg_in_sign < 1.0 or deg_in_sign > 29.0:
        return ("太阳位于星座交界 1° 以内，且未提供出生时刻——"
                "太阳星座可能落在相邻星座，请补出生时刻以确定。")
    return None


def _tally(positions: dict, bodies: tuple[str, ...]) -> tuple[dict, dict]:
    elements = {name: 0 for name in ELEMENTS}
    modalities = {name: 0 for name in MODALITIES}
    for name in bodies:
        idx = positions[name]["sign_index"]
        elements[_ELEMENT_OF_SIGN[idx]] += 1
        modalities[_MODALITY_OF_SIGN[idx]] += 1
    return elements, modalities


def _enrich(positions: dict, cusps: list[float] | None) -> dict:
    """Attach element/modality/house to each body, returning a new dict."""
    out = {}
    for name, body in positions.items():
        idx = body["sign_index"]
        out[name] = {
            **body,
            "element": _ELEMENT_OF_SIGN[idx],
            "modality": _MODALITY_OF_SIGN[idx],
            "house": house_of(body["lon"], cusps) if cusps else None,
        }
    return out


def _houses_or_none(jd_ut: float, lat, lon, has_time: bool, house_system: str,
                    warnings: list[str]) -> dict | None:
    """Houses need both a place and a minute-accurate time. Say so when absent."""
    if lat is None or lon is None:
        return None
    if not has_time:
        warnings.append("提供了地点但无出生时刻：上升/天顶/宫位取决于分钟级时刻，故留空。")
        return None

    houses = compute_houses(jd_ut, lat, lon, house_system)
    if houses["fallback_reason"]:
        warnings.append(
            f"{house_system} 宫位制不适用（{houses['fallback_reason']}），已降级为 whole_sign。")
    return houses


def _aspect_points(enriched: dict, houses: dict | None) -> dict:
    """Planets, plus ASC/MC when they exist. DSC/IC are excluded on purpose:
    they are exact opposites, so including them reports every angular aspect twice."""
    points = {n: {"lon": b["lon"], "speed": b["speed"]}
              for n, b in enriched.items() if n in PLANETS}
    if houses:
        for angle in ("ASC", "MC"):
            points[angle] = {"lon": houses["angles"][angle], "speed": None}
    return points


def _format_angles(houses: dict | None) -> dict | None:
    if not houses:
        return None
    return {
        key: {"lon": houses["angles"][key],
              "sign": SIGNS[sign_of(houses["angles"][key])[0]],
              "formatted": format_position(houses["angles"][key])}
        for key in ("ASC", "MC", "DSC", "IC")
    }


def build_chart(birth_date, birth_time, has_time: bool, lat, lon, tz_name,
                house_system: str, orb_preset: str, include_minor: bool,
                warnings: list[str]) -> dict:
    """Assemble the whole chart. Pure apart from the ephemeris lookups."""
    local, tz_warnings = _to_utc(birth_date, birth_time, tz_name)
    warnings = [*warnings, *tz_warnings]

    jd_ut = jd_from_datetime(local)
    if not TIGHT_YEAR_RANGE[0] <= birth_date.year <= TIGHT_YEAR_RANGE[1]:
        warnings.append(
            f"出生年份在严格验证区间 {TIGHT_YEAR_RANGE[0]}–{TIGHT_YEAR_RANGE[1]} 之外"
            f"（本技能支持 {SUPPORTED_YEAR_RANGE[0]}–{SUPPORTED_YEAR_RANGE[1]}）："
            "此处 ΔT 只能外推，月亮位置误差可达约 1 角分。"
            "这仍远小于占星所用的 1° 容许度，不影响星座、宫位与相位判定。")

    positions = all_positions(jd_ut, PLANETS + NODES)
    houses = _houses_or_none(jd_ut, lat, lon, has_time, house_system, warnings)
    enriched = _enrich(positions, houses["cusps"] if houses else None)

    aspect_points = _aspect_points(enriched, houses)
    aspects = find_aspects(aspect_points, preset=orb_preset, include_minor=include_minor)
    patterns = find_patterns(
        {n: p for n, p in aspect_points.items() if n in PLANETS}, aspects)

    elements, modalities = _tally(enriched, PLANETS)

    cusp_warning = _sun_sign_confidence(enriched["Sun"]["lon"], has_time)
    if cusp_warning:
        warnings.append(cusp_warning)
    if not has_time:
        warnings.append("未提供出生时刻：按当地正午 12:00 计算，月亮位置误差最大约 ±6°。")

    return _payload(birth_date, birth_time, has_time, lat, lon, tz_name,
                    house_system, orb_preset, local, jd_ut, enriched, houses,
                    aspects, patterns, elements, modalities, warnings)


def _payload(birth_date, birth_time, has_time, lat, lon, tz_name, house_system,
             orb_preset, local, jd_ut, enriched, houses, aspects, patterns,
             elements, modalities, warnings) -> dict:
    """The JSON contract every downstream script reads. One place, one shape."""
    angles = _format_angles(houses)
    return {
        "input": {
            "date": birth_date.isoformat(),
            "time": birth_time.strftime("%H:%M") if has_time else None,
            "has_time": has_time,
            "lat": lat, "lon": lon, "timezone": tz_name,
            "house_system": house_system, "orb_preset": orb_preset,
        },
        "utc": local.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "jd_ut": jd_ut,
        "delta_t_seconds": round(delta_t_days(jd_ut) * 86400.0, 2),
        "sun_sign": enriched["Sun"]["sign"],
        "sun_sign_en": enriched["Sun"]["sign_en"],
        "moon_sign": enriched["Moon"]["sign"],
        "rising_sign": angles["ASC"]["sign"] if angles else None,
        "planets": enriched,
        "angles": angles,
        "houses": {
            "system": houses["system"],
            "requested_system": houses["requested_system"],
            "cusps": houses["cusps"],
            "cusps_formatted": [format_position(c) for c in houses["cusps"]],
        } if houses else None,
        "aspects": aspects,
        "patterns": patterns,
        "element_tally": elements,
        "modality_tally": modalities,
        "tally_basis": "十大行星（不含交点与四轴）",
        "warnings": warnings,
    }


def _human(chart: dict) -> str:
    lines = [f"太阳星座：{chart['sun_sign']}    月亮星座：{chart['moon_sign']}"
             f"    上升星座：{chart['rising_sign'] or '（需出生时刻与地点）'}", "", "行星位置："]
    for name in PLANETS:
        body = chart["planets"][name]
        house = f"  第 {body['house']} 宫" if body["house"] else ""
        motion = ""
        if body["stationary"]:
            motion = "  ◉留（停滞，顺逆无意义）"
        elif body["retrograde"]:
            motion = "  ℞逆行"
        lines.append(f"  {name:9s} {body['formatted']}{house}{motion}")
    if chart["angles"]:
        lines.append("")
        lines.append("四轴：" + "  ".join(
            f"{k} {v['formatted']}" for k, v in chart["angles"].items()))
    lines.append("")
    lines.append(f"元素分布：{chart['element_tally']}    模式分布：{chart['modality_tally']}")
    lines.append(f"相位 {len(chart['aspects'])} 个，格局 {len(chart['patterns'])} 个")
    for warning in chart["warnings"]:
        lines.append(f"  ⚠ {warning}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="本命盘（确定性计算）")
    parser.add_argument("date", help="公历出生日期 YYYY-MM-DD")
    parser.add_argument("--time", dest="birth_time", help="出生时刻 HH:MM（24 小时制，当地时间）")
    parser.add_argument("--place", help="出生地点（联网解析经纬度与时区）")
    parser.add_argument("--lat", type=float, help="纬度，北正南负（离线用）")
    parser.add_argument("--lon", type=float, help="经度，东正西负（离线用）")
    parser.add_argument("--tz", help="IANA 时区，如 Asia/Shanghai（离线用）")
    parser.add_argument("--houses", default="placidus", choices=HOUSE_SYSTEMS)
    parser.add_argument("--orbs", default="modern", choices=ORB_PRESETS)
    parser.add_argument("--no-minor", action="store_true", help="只算主相位")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    birth_date = parse_date_arg(args.date)
    has_time = args.birth_time is not None
    birth_time = parse_time_arg(args.birth_time) if has_time else _NO_TIME_DEFAULT

    lat, lon, tz_name, warnings = _resolve_place(args)

    try:
        chart = build_chart(birth_date, birth_time, has_time, lat, lon, tz_name,
                            args.houses, args.orbs, not args.no_minor, warnings)
    except AstroError as exc:
        fail(str(exc), EXIT_OUT_OF_RANGE)

    emit(chart, _human(chart), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
