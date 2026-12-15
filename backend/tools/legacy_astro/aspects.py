#!/usr/bin/env python3
"""相位 — the aspect engine as a standalone tool.

`natal_chart.py`, `transit.py`, `synastry.py` and `solar_arc.py` all call the
same engine internally. This CLI exists so the orb rules can be inspected and
compared between schools without running a whole chart.

    python3 aspects.py --a natal.json
    python3 aspects.py --a alice.json --b bob.json --orbs traditional
    python3 aspects.py --set-a '{"Sun":{"lon":10},"Mars":{"lon":100}}'
"""

from __future__ import annotations

import argparse
import sys

from _aspects import ASPECTS, ORB_PRESETS, find_aspects, find_patterns
from _chart_io import points_from_chart
from _common import emit, fail, load_json_file, read_json_stdin_or_file

_TRADITIONAL_NOTE = ("traditional 预设只承认五个托勒密主相位：30°/150° 在古典中是"
                     "「不合意 aversion」——两星座彼此看不见——而非小相位。")


def _load_points(chart_path: str | None, inline: str | None, label: str) -> dict | None:
    if chart_path:
        return points_from_chart(load_json_file(chart_path, label), include_angles=True)
    if inline:
        raw = read_json_stdin_or_file(inline, label)
        for name, point in raw.items():
            if "lon" not in point:
                fail(f"{label} 中的 {name} 缺少 lon 字段。")
        return raw
    return None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="相位引擎（可独立调用）")
    parser.add_argument("--a", help="第一组点：natal_chart.py 的 JSON 文件")
    parser.add_argument("--b", help="第二组点：另一张盘（给出则做交叉相位）")
    parser.add_argument("--set-a", help='内联点集，如 \'{"Sun":{"lon":10}}\'')
    parser.add_argument("--set-b", help="内联点集（第二组）")
    parser.add_argument("--orbs", default="modern", choices=ORB_PRESETS)
    parser.add_argument("--no-minor", action="store_true")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    points_a = _load_points(args.a, args.set_a, "点集 A")
    points_b = _load_points(args.b, args.set_b, "点集 B")
    if points_a is None:
        fail("请给出 --a 或 --set-a。")

    found = find_aspects(points_a, points_b, preset=args.orbs,
                         include_minor=not args.no_minor)
    result = {
        "orb_preset": args.orbs,
        "cross": points_b is not None,
        "aspect_set": {name: angle for name, (angle, _) in ASPECTS.items()},
        "aspects": found,
        "patterns": find_patterns(points_a, found) if points_b is None else [],
    }
    if args.orbs == "traditional":
        result["traditional_note"] = _TRADITIONAL_NOTE

    human = "\n".join(
        f"  {hit['a']} {hit['aspect']} {hit['b']}   orb {hit['orb']:.2f}°"
        f"  ({hit['nature']}){'  ' + hit['phase'] if hit['phase'] else ''}"
        for hit in found) or "  （无相位）"
    emit(result, human, args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
