#!/usr/bin/env python3
"""比较盘 + 组合盘 — two charts, read against each other.

  * 比较盘 synastry: every planet of A aspected to every planet of B, plus each
    person's planets placed in the other's houses. Asymmetric on purpose.
  * 组合盘 composite: a new chart from the **circular midpoints** of the two.

The midpoint is the trap. `(350° + 10°) / 2 = 180°` is the wrong answer — the
two points are 20° apart, so their midpoint is 0°. `circular_midpoint` takes the
shorter arc. When the two points are exactly opposite, the shorter arc is
undefined and both midpoints are equally valid; we report the ambiguity.

    python3 synastry.py --a alice.json --b bob.json
"""

from __future__ import annotations

import argparse
import sys

from _aspects import ORB_PRESETS, find_aspects
from _astro_core import PLANETS, angular_sep, circular_midpoint, norm360
from _chart_io import describe, points_from_chart
from _common import emit, load_json_file
from _houses import house_of

_OPPOSITION_EPSILON = 1e-6

#: Synastry is read tighter than a natal chart; contacts multiply fast.
_DEFAULT_PRESET = "tight"


def _overlay(points: dict, chart: dict) -> dict | None:
    """Which of `chart`'s houses each of `points` falls into."""
    houses = chart.get("houses")
    if not houses or not houses.get("cusps"):
        return None
    return {name: house_of(point["lon"], houses["cusps"]) for name, point in points.items()}


def _composite(points_a: dict, points_b: dict) -> tuple[dict, list[str]]:
    """Midpoint chart. Flags every pair that is exactly opposed.

    When two points are exactly 180° apart the "shorter arc" does not exist:
    both midpoints (A-90° and A+90°) are equally valid. `circular_midpoint`
    resolves the tie to **A-90°** (its `signed_delta` returns -180 there). We
    report which branch was taken rather than let it look canonical.
    """
    warnings: list[str] = []
    composite = {}
    for name in points_a:
        lon_a, lon_b = points_a[name]["lon"], points_b[name]["lon"]
        if abs(angular_sep(lon_a, lon_b) - 180.0) < _OPPOSITION_EPSILON:
            warnings.append(
                f"{name}: 两盘恰好对分，短弧中点不存在——A−90° 与 A+90° 两解等价。"
                f"本脚本取 A−90°（= {norm360(lon_a - 90.0):.2f}°），组合盘此点存疑，"
                "解读时应说明这是一个约定而非计算结果。")
        composite[name] = {"lon": circular_midpoint(lon_a, lon_b), "speed": None}
    return composite, warnings


def build_synastry(chart_a: dict, chart_b: dict, preset: str,
                   include_minor: bool, want_composite: bool) -> dict:
    planets_a = {n: p for n, p in points_from_chart(chart_a).items() if n in PLANETS}
    planets_b = {n: p for n, p in points_from_chart(chart_b).items() if n in PLANETS}

    aspect_a = points_from_chart(chart_a, include_angles=True)
    aspect_b = points_from_chart(chart_b, include_angles=True)

    cross = find_aspects(aspect_a, aspect_b, preset=preset, include_minor=include_minor)

    a_in_b = _overlay(planets_a, chart_b)
    b_in_a = _overlay(planets_b, chart_a)

    warnings = []
    if a_in_b is None:
        warnings.append("B 盘无宫位（缺出生时刻或地点）：不报告 A 的行星落入 B 的宫位。")
    if b_in_a is None:
        warnings.append("A 盘无宫位（缺出生时刻或地点）：不报告 B 的行星落入 A 的宫位。")

    result = {
        "orb_preset": preset,
        "cross_aspects": cross,
        "a_planets_in_b_houses": a_in_b,
        "b_planets_in_a_houses": b_in_a,
        "warnings": warnings,
    }

    if want_composite:
        composite, composite_warnings = _composite(planets_a, planets_b)
        comp_aspects = find_aspects(composite, preset=preset, include_minor=include_minor)
        result["composite"] = {
            "method": "中点组合盘（shorter-arc midpoint of each planet pair）",
            "planets": {name: describe(point["lon"]) for name, point in composite.items()},
            "aspects": comp_aspects,
            "note": ("组合盘的 ASC/MC 有多种流派算法（中点 MC 反推 vs 中点 ASC vs Davison 实盘），"
                     "本脚本只给行星中点，不擅自推四轴。"),
        }
        result["warnings"].extend(composite_warnings)

    return result


def _human(result: dict) -> str:
    lines = [f"比较盘相位（{len(result['cross_aspects'])} 个，按容许度排序）："]
    for hit in result["cross_aspects"][:18]:
        lines.append(f"  A的{hit['a']} {hit['aspect']} B的{hit['b']}   orb {hit['orb']:.2f}°  {hit['nature']}")
    if result["a_planets_in_b_houses"]:
        lines.append("")
        lines.append("A 的行星落入 B 的宫位：" + "  ".join(
            f"{n}→{h}宫" for n, h in result["a_planets_in_b_houses"].items()))
    if result["b_planets_in_a_houses"]:
        lines.append("B 的行星落入 A 的宫位：" + "  ".join(
            f"{n}→{h}宫" for n, h in result["b_planets_in_a_houses"].items()))
    if "composite" in result:
        lines.append("")
        lines.append("组合盘（中点）行星：")
        for name in PLANETS:
            lines.append(f"  {name:9s} {result['composite']['planets'][name]['formatted']}")
    for warning in result["warnings"]:
        lines.append(f"  ⚠ {warning}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="比较盘 / 组合盘（synastry / composite）")
    parser.add_argument("--a", required=True, help="第一人的 natal_chart.py --json 输出")
    parser.add_argument("--b", required=True, help="第二人的 natal_chart.py --json 输出")
    parser.add_argument("--orbs", default=_DEFAULT_PRESET, choices=ORB_PRESETS)
    parser.add_argument("--no-minor", action="store_true")
    parser.add_argument("--no-composite", action="store_true", help="只出比较盘，不出组合盘")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    chart_a = load_json_file(args.a, "A 的本命盘")
    chart_b = load_json_file(args.b, "B 的本命盘")

    result = build_synastry(chart_a, chart_b, args.orbs,
                            not args.no_minor, not args.no_composite)
    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
