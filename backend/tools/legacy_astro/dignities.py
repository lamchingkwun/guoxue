#!/usr/bin/env python3
"""必然尊贵 — score each classical planet's essential dignity in a chart.

    python3 dignities.py --natal natal.json

Sect (day chart vs night chart) decides the triplicity ruler, and sect needs the
Sun's house, which needs a birth time. Without one the triplicity dignity is
reported as undetermined -- never silently assumed.
"""

from __future__ import annotations

import argparse
import sys

from _chart_io import validate_chart
from _common import emit, load_json_file
from _dignities import CLASSICAL, TRIPLICITY_NOTE, dignity_of, sect_of

_DIGNITY_ZH = {"domicile": "入庙", "exaltation": "擢升", "triplicity": "三分性",
               "term": "界", "face": "外貌", "detriment": "失势", "fall": "落陷",
               "peregrine": "无依"}


def build_dignities(chart: dict) -> dict:
    planets = validate_chart(chart, required=CLASSICAL)

    is_day = sect_of(chart)
    rows = {}
    for name in CLASSICAL:
        body = planets[name]
        rows[name] = {
            **dignity_of(name, body["sign_index"], body["deg_in_sign"], is_day),
            "sign": body["sign"],
            "position": body["formatted"],
        }

    warnings = []
    if is_day is None:
        warnings.append("无法判定昼夜盘（缺出生时刻/地点，太阳不知在地平上下）："
                        "三分性主星的归属留作未定，未擅自按昼盘计算。")

    return {
        "sect": None if is_day is None else ("昼盘" if is_day else "夜盘"),
        "triplicity_system": "Dorothean",
        "triplicity_note": TRIPLICITY_NOTE,
        "planets": rows,
        "outer_planets_note": "天王星/海王星/冥王星不参与必然尊贵（传统七政之外）。",
        "warnings": warnings,
    }


def _human(result: dict) -> str:
    lines = [f"昼夜盘：{result['sect'] or '未定'}", ""]
    for name in CLASSICAL:
        row = result["planets"][name]
        held = "、".join(_DIGNITY_ZH[d] for d in row["dignities"]) or "—"
        weak = "、".join(_DIGNITY_ZH[d] for d in row["debilities"]) or "—"
        undetermined = "（三分性未定）" if row["triplicity_undetermined"] else ""
        lines.append(f"  {name:8s} {row['position']:>16s}  尊贵 {held:<12s} 减损 {weak:<8s}"
                     f" 计分 {row['score']:+d}{undetermined}")
    for warning in result["warnings"]:
        lines.append(f"  ⚠ {warning}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="必然尊贵（essential dignities）")
    parser.add_argument("--natal", required=True, help="natal_chart.py --json 的输出文件")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    chart = load_json_file(args.natal, "本命盘")
    result = build_dignities(chart)
    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
