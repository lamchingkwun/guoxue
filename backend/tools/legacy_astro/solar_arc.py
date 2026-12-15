#!/usr/bin/env python3
"""太阳弧推运 + 次限推运 — the chart advanced by "a day for a year".

Both techniques share one epoch, so they share one script.

  * 次限推运 secondary progressions: the sky on birth-day + N days *is* the chart
    of year N.   progressed_jd = natal_jd + elapsed_days / 365.2422
  * 太阳弧正向推运 solar arc directions: take how far the progressed Sun moved,
    and rotate the *entire* natal chart forward by that one arc.
        arc = progressed_Sun - natal_Sun      (forward, never a shortest-arc)
        directed(x) = natal(x) + arc

The arc is deliberately a forward difference, not `signed_delta`: the Sun only
ever advances, and at age > 180 a shortest-arc would silently run backwards.

    python3 solar_arc.py --natal natal.json --date 2026-07-10
"""

from __future__ import annotations

import argparse
import sys

from _aspects import find_aspects
from _astro_core import PLANETS, all_positions, norm360
from _chart_io import describe, points_from_chart
from _common import EXIT_OUT_OF_RANGE, emit, fail, load_json_file, parse_date_arg

#: Tropical year. The day-for-a-year key; sources agree on this constant.
TROPICAL_YEAR_DAYS = 365.2422

#: Solar arc hits are read on a tight orb -- 1° is the common convention.
SOLAR_ARC_ORB = 1.0

_ANGLES = ("ASC", "MC", "DSC", "IC")


def _progressed_jd(natal_jd: float, elapsed_days: float) -> float:
    return natal_jd + elapsed_days / TROPICAL_YEAR_DAYS


def build_directions(natal: dict, target_date, orb: float,
                     include_minor: bool = False) -> dict:
    natal_jd = natal["jd_ut"]
    target_jd = _jd_of_date(target_date)
    elapsed_days = target_jd - natal_jd
    if elapsed_days < 0:
        fail("推运目标日期早于出生日期。", EXIT_OUT_OF_RANGE)

    age_years = elapsed_days / TROPICAL_YEAR_DAYS
    prog_jd = _progressed_jd(natal_jd, elapsed_days)
    progressed = all_positions(prog_jd, PLANETS)

    # Validate before touching the chart: raw indexing here used to raise a bare
    # KeyError traceback, breaking this project's "errors are always parseable
    # JSON" contract for anyone who passed the wrong file.
    natal_points = points_from_chart(natal, include_angles=True)
    natal_sun = natal_points["Sun"]["lon"]
    arc = norm360(progressed["Sun"]["lon"] - natal_sun)
    directed = {name: {"lon": norm360(point["lon"] + arc), "speed": None}
                for name, point in natal_points.items()}

    # A point directed onto *itself* is separated by exactly the arc, the same
    # for every point. At arc ~= 60 deg every planet would "sextile itself" at
    # once -- an artefact of the rigid rotation, not a reading. Drop self-pairs.
    hits = [hit for hit in find_aspects(directed, natal_points, preset="modern",
                                        include_minor=include_minor)
            if hit["orb"] <= orb and hit["a"] != hit["b"]]

    return _payload(age_years, elapsed_days, prog_jd, arc, orb, include_minor,
                    progressed, natal_points, directed, hits, _warnings(natal, arc))


def _payload(age_years, elapsed_days, prog_jd, arc, orb, include_minor,
             progressed, natal_points, directed, hits, warnings) -> dict:
    return {
        "age_years": round(age_years, 4),
        "elapsed_days": round(elapsed_days, 4),
        "progressed_jd": prog_jd,
        "solar_arc_deg": round(arc, 4),
        "arc_note": ("太阳弧 = 次限太阳 − 本命太阳（向前取值）。近似每年约 1°，"
                     "但真实弧长随本命太阳的周年速度变化。"),
        "orb_used": orb,
        "minor_aspects_included": include_minor,
        "aspect_convention": ("太阳弧惯例只读主相位（尤重合相/四分/对分），容许度 1° 以内；"
                              "小相位默认不计，可用 --include-minor 打开。"),
        "progressed_planets": {name: {**describe(body["lon"]),
                                      "retrograde": body["retrograde"],
                                      "stationary": body["stationary"],
                                      "motion": body["motion"]}
                               for name, body in progressed.items()},
        "directed_points": {
            name: {"natal": describe(natal_points[name]["lon"]),
                   "directed": describe(point["lon"]),
                   "is_angle": name in _ANGLES}
            for name, point in directed.items()
        },
        "directed_to_natal_aspects": hits,
        "warnings": warnings,
    }


#: Below this arc the directed chart is indistinguishable from the natal chart,
#: so "directed hits" are really just the natal aspects wearing a costume.
_DEGENERATE_ARC_DEG = 0.1


def _warnings(natal: dict, arc: float) -> list[str]:
    warnings = []
    if not natal.get("angles"):
        warnings.append("本命盘无四轴（缺出生时刻或地点）：太阳弧击中 ASC/MC 的推运无法计算，"
                        "仅推行星对行星。")
    if arc < _DEGENERATE_ARC_DEG:
        warnings.append(
            f"太阳弧仅 {arc:.4f}°（推运日期几乎等于出生日期）：推运盘与本命盘重合，"
            "下列「命中」实际上就是本命盘自身的相位，不构成推运信息。")
    return warnings


def _jd_of_date(target_date) -> float:
    from datetime import datetime, time, timezone

    from _astro_core import jd_from_datetime
    return jd_from_datetime(datetime.combine(target_date, time(12, 0), tzinfo=timezone.utc))


def _human(result: dict) -> str:
    lines = [f"年龄 {result['age_years']:.2f} 岁    太阳弧 {result['solar_arc_deg']:.3f}°", ""]
    lines.append(f"太阳弧命中本命（orb ≤ {result['orb_used']}°，共 {len(result['directed_to_natal_aspects'])} 个）：")
    for hit in result["directed_to_natal_aspects"]:
        lines.append(f"  推运{hit['a']} {hit['aspect']} 本命{hit['b']}   orb {hit['orb']:.2f}°")
    if not result["directed_to_natal_aspects"]:
        lines.append("  （无 1° 内的命中；这是常态，说明此刻并非太阳弧的关键节点）")
    lines.append("")
    lines.append("次限推运行星位置：")
    for name in PLANETS:
        body = result["progressed_planets"][name]
        lines.append(f"  {name:9s} {body['formatted']}{'  ℞' if body['retrograde'] else ''}")
    for warning in result["warnings"]:
        lines.append(f"  ⚠ {warning}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="太阳弧推运 + 次限推运")
    parser.add_argument("--natal", required=True, help="natal_chart.py --json 的输出文件")
    parser.add_argument("--date", required=True, help="推运目标日期 YYYY-MM-DD")
    parser.add_argument("--orb", type=float, default=SOLAR_ARC_ORB, help="命中容许度（度）")
    parser.add_argument("--include-minor", action="store_true",
                        help="把小相位也算作命中（非惯例）")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    natal = load_json_file(args.natal, "本命盘")
    if "jd_ut" not in natal:
        fail("本命盘 JSON 缺少 jd_ut 字段。")

    result = build_directions(natal, parse_date_arg(args.date), args.orb,
                              include_minor=args.include_minor)
    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
