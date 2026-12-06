#!/usr/bin/env python3
"""行运盘 — where the real sky stands against the birth chart, today.

    python3 transit.py --natal natal.json --date 2026-07-10
    python3 transit.py --natal natal.json --date 2026-07-10 --time 09:00 --tz Asia/Shanghai

Slow planets matter, fast ones pass. The output sorts by orb and tags every hit
with the transiting planet's speed, so the reading can weight Saturn over Moon
rather than treating a 3-hour Moon square as news.
"""

from __future__ import annotations

import argparse
import sys
from datetime import timezone

from _aspects import ORB_PRESETS, find_aspects
from _astro_core import PLANETS
from _chart_io import describe, points_from_chart, sky_at, target_moment
from _common import emit, load_json_file
from _houses import house_of

#: Transits are read on tighter orbs than natal aspects: the sky is moving.
_TRANSIT_ORB_NOTE = "行运容许度通常比本命更紧（1° 内视为事件级，3–5° 视为活跃期）。"

#: Slow movers carry the weight; the Moon's transits last hours.
_SLOW = ("Saturn", "Uranus", "Neptune", "Pluto", "Jupiter")


def build_transit(natal: dict, moment, orb_preset: str, include_minor: bool) -> dict:
    jd_ut, transiting = sky_at(moment)
    natal_points = points_from_chart(natal, include_angles=True)

    transit_points = {name: {"lon": body["lon"], "speed": body["speed"]}
                      for name, body in transiting.items()}

    aspects = find_aspects(transit_points, natal_points, preset=orb_preset,
                           include_minor=include_minor)
    for hit in aspects:
        hit["weight"] = "重" if hit["a"] in _SLOW else "轻"

    cusps = natal.get("houses", {}).get("cusps") if natal.get("houses") else None
    placements = {
        name: {
            **describe(body["lon"]),
            "retrograde": body["retrograde"],
            "speed": body["speed"],
            "natal_house": house_of(body["lon"], cusps) if cusps else None,
        }
        for name, body in transiting.items()
    }

    return {
        "target_utc": moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "jd_ut": jd_ut,
        "orb_preset": orb_preset,
        "orb_note": _TRANSIT_ORB_NOTE,
        "transiting_planets": placements,
        "aspects_to_natal": aspects,
        "warnings": ([] if cusps else
                     ["本命盘无宫位（缺出生时刻或地点），故不报告行运星落入的宫位。"]),
    }


def _human(result: dict) -> str:
    lines = [f"行运时刻 {result['target_utc']}", "", "行运星位置："]
    for name in PLANETS:
        body = result["transiting_planets"][name]
        house = f"  本命第 {body['natal_house']} 宫" if body["natal_house"] else ""
        retro = "  ℞" if body["retrograde"] else ""
        lines.append(f"  {name:9s} {body['formatted']}{house}{retro}")
    lines.append("")
    lines.append(f"行运→本命 相位（共 {len(result['aspects_to_natal'])} 个，按容许度排序）：")
    for hit in result["aspects_to_natal"][:15]:
        phase = f" {hit['phase']}" if hit["phase"] else ""
        lines.append(f"  [{hit['weight']}] 行运{hit['a']} {hit['aspect']} 本命{hit['b']}"
                     f"  orb {hit['orb']:.2f}°{phase}")
    for warning in result["warnings"]:
        lines.append(f"  ⚠ {warning}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="行运盘（transits）")
    parser.add_argument("--natal", required=True, help="natal_chart.py --json 的输出文件")
    parser.add_argument("--date", required=True, help="行运日期 YYYY-MM-DD")
    parser.add_argument("--time", dest="clock", help="行运时刻 HH:MM，默认当地 12:00")
    parser.add_argument("--tz", help="IANA 时区；不给则按 UTC")
    parser.add_argument("--orbs", default="tight", choices=ORB_PRESETS)
    parser.add_argument("--no-minor", action="store_true")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    natal = load_json_file(args.natal, "本命盘")
    moment = target_moment(args.date, args.clock, args.tz)
    result = build_transit(natal, moment, args.orbs, not args.no_minor)
    if not args.clock:
        result["warnings"].append("未给行运时刻，按 12:00 计算；月亮行运的精度受此限制。")

    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
