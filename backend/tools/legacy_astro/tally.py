#!/usr/bin/env python3
"""元素与数字象征的统计 — the counting a reader should never do in their head.

    python3 tally.py --spread spread.json [--chart natal.json]

Counts are facts; their meaning is not. A 3-of-3 major-arcana draw is a *number*;
whether that means "fate is loud right now" is the reading's business, and
`references/tarot/combinations.md` is where that argument lives.

Majors carry an element through their Golden Dawn correspondence (sign or pure
element). The seven planetary majors have no single element and are counted
separately rather than force-fitted.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter

from _chart_io import validate_chart
from _common import emit, fail, load_json_file
from _correspondences import correspondence
from _tarot_common import DECK_BY_ID, suit_element

_ELEMENT_OF_SIGN = tuple(("火", "土", "风", "水")[i % 4] for i in range(12))
ELEMENTS = ("火", "土", "风", "水")


def _card_element(card_id: str) -> str | None:
    """A card's element.

    Every minor -- pip, Ace or court -- carries its suit's element. Majors carry
    one only through their Golden Dawn correspondence: the twelve zodiac majors
    via their sign, the three element majors directly. The seven **planetary**
    majors have no element, and are excluded from the tally rather than assigned
    an invented one.
    """
    card = DECK_BY_ID[card_id]
    if card["arcana"] == "minor":
        return suit_element(card)

    corr = correspondence(card_id)
    if corr["kind"] == "element":
        return corr["value"]
    if corr["kind"] == "sign":
        return _ELEMENT_OF_SIGN[corr["sign_index"]]
    return None      # planetary majors


def _count(cards: list[dict]) -> tuple[Counter, list[str], Counter, Counter]:
    """Tally elements, suits and numbers in one pass. Validates every card id."""
    elements, numbers, suits = Counter(), Counter(), Counter()
    elementless: list[str] = []

    for card in cards:
        card_id = card["card_id"]
        if card_id not in DECK_BY_ID:
            fail(f"牌阵中出现未知牌 id：{card_id!r}")

        element = _card_element(card_id)
        if element:
            elements[element] += 1
        else:
            elementless.append(card["name_zh"])

        if card["suit"]:
            suits[card["suit"]] += 1
        if card["number"] is not None:
            numbers[card["number"]] += 1

    return elements, elementless, numbers, suits


def build_tally(spread: dict, chart: dict | None) -> dict:
    if "cards" not in spread:
        fail("牌阵 JSON 缺少 cards 字段（是不是传错了文件？）")
    cards = spread["cards"]
    if not cards:
        fail("牌阵里一张牌也没有：无法统计。")

    total = len(cards)
    elements, elementless, numbers, suits = _count(cards)
    majors = sum(1 for card in cards if card["arcana"] == "major")
    courts = sum(1 for card in cards if card["is_court"])
    reversed_count = sum(1 for card in cards if card["reversed"])

    repeats = {str(number): count for number, count in numbers.items() if count > 1}
    dominant = suits.most_common(1)[0] if suits else None

    result = {
        "total_cards": total,
        "element_tally": {element: elements.get(element, 0) for element in ELEMENTS},
        "elementless_cards": elementless,
        "elementless_note": "行星大牌（魔术师/女祭司/皇后/命运之轮/高塔/太阳/世界）在黄金黎明体系中"
                            "对应行星而非元素，故单列，不摊入元素统计。",
        "suit_tally": dict(suits),
        "dominant_suit": dominant[0] if dominant else None,
        "number_tally": {str(number): count for number, count in sorted(numbers.items())},
        "repeated_numbers": repeats,
        "arcana_balance": {"major": majors, "minor": total - majors},
        "major_ratio": round(majors / total, 3) if total else 0.0,
        "court_count": courts,
        "reversed_count": reversed_count,
        "reversed_ratio": round(reversed_count / total, 3) if total else 0.0,
    }

    if chart:
        chart_elements = chart.get("element_tally", {})
        result["chart_compare"] = {
            "tarot_elements": result["element_tally"],
            "natal_elements": chart_elements,
            "shared_emphasis": sorted(
                element for element in ELEMENTS
                if result["element_tally"].get(element, 0) > 0
                and chart_elements.get(element, 0) >= 3),
            "note": ("牌阵元素与本命元素的重合处，是两套系统同时强调的地方；"
                     "缺失处同样有意义，但不可当作缺陷断言。"),
        }

    return result


def _human(result: dict) -> str:
    lines = [
        f"共 {result['total_cards']} 张    "
        f"大牌 {result['arcana_balance']['major']} / 小牌 {result['arcana_balance']['minor']}"
        f"    宫廷 {result['court_count']}    逆位 {result['reversed_count']}",
        f"元素：{result['element_tally']}",
    ]
    if result["elementless_cards"]:
        lines.append(f"  （不计元素：{'、'.join(result['elementless_cards'])}）")
    if result["dominant_suit"]:
        lines.append(f"主导花色：{result['dominant_suit']}  {result['suit_tally']}")
    if result["repeated_numbers"]:
        lines.append(f"重复数字：{result['repeated_numbers']}")
    if "chart_compare" in result:
        lines.append(f"与本命盘共同强调的元素：{result['chart_compare']['shared_emphasis'] or '无'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="牌阵的元素/数字/花色统计")
    parser.add_argument("--spread", required=True, help="draw_cards.py --json 的输出文件")
    parser.add_argument("--chart", help="natal_chart.py --json 的输出文件（可选，做元素对读）")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    spread = load_json_file(args.spread, "牌阵")
    chart = None
    if args.chart:
        chart = load_json_file(args.chart, "本命盘")
        validate_chart(chart)      # else a wrong file yields an all-zero comparison

    result = build_tally(spread, chart)
    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
