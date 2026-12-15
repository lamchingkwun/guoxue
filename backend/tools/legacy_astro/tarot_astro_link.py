#!/usr/bin/env python3
"""牌 ↔ 盘 — where the drawn cards land in the querent's actual sky.

This is the whole point of "塔罗牌占星". Without it, tarot and astrology are two
readings stapled together. With it, a card names a degree, and the chart says who
is standing there.

    python3 tarot_astro_link.py --spread spread.json --chart natal.json
    python3 tarot_astro_link.py major-16 cups-05 wands-queen

Resonance is *computed*, never asserted. Three deterministic kinds:
  * 直接命中 — a natal planet sits inside the card's own decan (10° arc)
  * 星座共鸣 — a natal planet sits in the card's sign
  * 主管星共鸣 — the card's ruling planet, wherever it actually is in the chart

An empty resonance list is a real, honest result: most draws do not hit.
"""

from __future__ import annotations

import argparse
import sys

from _astro_core import PLANETS, norm360
from _chart_io import validate_chart
from _common import emit, fail, load_json_file
from _correspondences import correspondence, elemental_dignity
from _tarot_common import DECK_BY_ID, SUITS, resolve_card

#: Chinese planet name (used by the correspondence tables) -> ephemeris key.
_PLANET_KEY = {"太阳": "Sun", "月亮": "Moon", "水星": "Mercury", "金星": "Venus",
               "火星": "Mars", "木星": "Jupiter", "土星": "Saturn"}

_ELEMENT_OF_SIGN = tuple(("火", "土", "风", "水")[i % 4] for i in range(12))


def _in_arc(lon: float, start: float, end: float) -> bool:
    """Is `lon` inside the arc [start, end), walking forward across 0°?"""
    return norm360(lon - start) < norm360(end - start)


def _planet_snapshot(chart: dict, key: str) -> dict | None:
    body = chart.get("planets", {}).get(key)
    if body is None:
        return None
    return {"planet": key, "position": body["formatted"],
            "sign": body["sign"], "house": body.get("house"),
            "retrograde": body["retrograde"]}


#: How to describe a card's own zodiacal arc, per correspondence kind.
_ARC_LABEL = {"decan": "直接命中·旬", "sign": "落入本牌星座", "court": "落入本牌辖域"}


def _arc_description(corr: dict) -> str:
    """Human name for the card's zodiacal arc. Courts span two signs; decans one."""
    if corr["kind"] == "decan":
        return f"{corr['sign']}{corr['start_deg']:.0f}°–{corr['end_deg']:.0f}°"
    if corr["kind"] == "sign":
        return f"{corr['sign']}整宫（0°–30°）"
    return corr.get("span", "该牌辖域")


def _span_hits(chart: dict, start: float, end: float, label: str,
               arc: str, school: str | None = None) -> list[dict]:
    """Natal planets falling inside one zodiacal arc."""
    planets = chart.get("planets", {})
    hits = []
    for name in PLANETS:
        body = planets.get(name)
        if body and _in_arc(body["lon"], start, end):
            prefix = f"（{school}）" if school else ""
            hits.append({
                "type": label,
                "school": school,
                "detail": f"{prefix}本命{name} {body['formatted']} 落在本牌的 {arc} 内",
                **_planet_snapshot(chart, name),
            })
    return hits


def _quadrant_hits(chart: dict, corr: dict) -> list[dict]:
    """Aces and Pages rule a three-sign quadrant, not a decan.

    Without this they could never resonate with anything -- 8 of the 78 cards
    would silently report "no contact" even with a stellium sitting in the
    quadrant they govern.

    The quadrant is tested as a 90° arc rather than by comparing sign names, so
    the check cannot be broken by a naming or slicing change.
    """
    planets = chart.get("planets", {})
    start, end = corr["quadrant_lon_start"], corr["quadrant_lon_end"]
    quadrant = "·".join(corr["quadrant"])

    hits = []
    for name in PLANETS:
        body = planets.get(name)
        if body and _in_arc(body["lon"], start, end):
            hits.append({
                "type": "象限共鸣",
                "school": None,
                "detail": f"本命{name} {body['formatted']} 落在本牌统辖的象限（{quadrant}）内",
                **_planet_snapshot(chart, name),
            })
    return hits


def _resonances(card: dict, corr: dict, chart: dict) -> list[dict]:
    """Deterministic contact points between one card and one chart."""
    hits: list[dict] = []

    start, end = corr.get("lon_start"), corr.get("lon_end")
    if start is not None and end is not None:
        hits += _span_hits(chart, start, end,
                           _ARC_LABEL.get(corr["kind"], "落入本牌辖域"),
                           _arc_description(corr))

    # Disputed courts (RWS King/Knight) have no single span -- report both
    # schools' spans rather than picking one or reporting nothing at all.
    for key, reading in (corr.get("schools") or {}).items():
        hits += _span_hits(chart, reading["lon_start"], reading["lon_end"],
                           "落入本牌辖域·学派分歧", reading["span"],
                           school=f"学派{key}")

    # Aces and Pages rule a quadrant of three signs.
    if corr.get("quadrant_lon_start") is not None:
        hits += _quadrant_hits(chart, corr)

    ruler_zh = corr.get("ruler") or (corr.get("value") if corr["kind"] == "planet" else None)
    ruler_key = _PLANET_KEY.get(ruler_zh) if ruler_zh else None
    if ruler_key:
        snapshot = _planet_snapshot(chart, ruler_key)
        if snapshot:
            hits.append({
                "type": "主管星共鸣",
                "detail": f"本牌主管星是{ruler_zh}，你的本命{ruler_key}在 {snapshot['position']}"
                          + (f"，第 {snapshot['house']} 宫" if snapshot["house"] else ""),
                **snapshot,
            })

    element = corr["value"] if corr["kind"] == "element" else corr.get("element")
    if element and corr["kind"] in ("element", "ace"):
        tally = chart.get("element_tally", {})
        kind_zh = "纯元素牌" if corr["kind"] == "element" else "元素之根（Ace）"
        hits.append({
            "type": "元素共鸣",
            "school": None,
            "detail": f"本牌是{kind_zh}，属{element}；你的本命盘中{element}象行星有 "
                      f"{tally.get(element, 0)} 颗（十大行星计）",
            "planet": None, "position": None, "sign": None, "house": None,
            "retrograde": None,
        })

    return hits


def _card_entry(token: str, orientation: str | None, chart: dict | None) -> dict:
    card = resolve_card(token)
    if card is None:
        fail(f"无法识别的牌：{token!r}（可用 id 如 major-16 / wands-queen，或中英文牌名）")

    corr = correspondence(card["id"])
    entry = {
        "card_id": card["id"], "name_zh": card["name_zh"], "name_en": card["name_en"],
        "orientation": orientation,
        "correspondence": corr,
        "resonances": _resonances(card, corr, chart) if chart else [],
    }
    if corr.get("disputed"):
        entry["dispute_warning"] = corr["dispute"]
    return entry


def _element_of(corr: dict) -> str | None:
    """The element a card carries, for adjacent-card elemental dignity.

    Court cards take their **suit's** element (the rank adds a second, inner
    element -- "水中之火" -- which modifies the person, not the dignity).
    The seven planetary majors have no element in the Golden Dawn scheme, and
    inventing one would corrupt the dignity calculation, so they return None.
    """
    if corr["kind"] in ("decan", "ace"):
        return corr["element"]
    if corr["kind"] == "element":
        return corr["value"]
    if corr["kind"] == "sign":
        return _ELEMENT_OF_SIGN[corr["sign_index"]]
    if corr["kind"] == "court":
        card = DECK_BY_ID[corr["card_id"]]
        return SUITS[card["suit"]][2]
    return None      # planetary majors: no element in the GD scheme


def _adjacent_dignities(entries: list[dict]) -> list[dict]:
    return [
        {
            "between": [entries[i]["name_zh"], entries[i + 1]["name_zh"]],
            "elements": [_element_of(entries[i]["correspondence"]),
                         _element_of(entries[i + 1]["correspondence"])],
            "dignity": elemental_dignity(_element_of(entries[i]["correspondence"]),
                                         _element_of(entries[i + 1]["correspondence"])),
        }
        for i in range(len(entries) - 1)
    ]


def build_link(tokens: list[str], orientations: list[str | None],
               chart: dict | None) -> dict:
    entries = [_card_entry(token, orientation, chart)
               for token, orientation in zip(tokens, orientations)]
    total_hits = sum(len(entry["resonances"]) for entry in entries)

    return {
        "has_chart": chart is not None,
        "cards": entries,
        "adjacent_elemental_dignities": _adjacent_dignities(entries),
        "resonance_count": total_hits,
        "resonance_note": (
            "共鸣是查表算出来的，不是解读者的联想。零共鸣是完全正常的结果，"
            "不应为了『有话可说』而附会。" if chart else
            "未提供本命盘：只给出牌的占星对应，不做盘上共鸣。"),
    }


def _human(result: dict) -> str:
    lines = []
    for entry in result["cards"]:
        corr = entry["correspondence"]
        head = f"【{entry['name_zh']}{' ' + entry['orientation'] if entry['orientation'] else ''}】"
        if corr["kind"] == "decan":
            lines.append(f"{head} {corr['sign']}{corr['start_deg']:.0f}°–{corr['end_deg']:.0f}°"
                         f"  旬星 {corr['ruler']}  「{corr['thoth_name']}」")
        elif corr["kind"] in ("planet", "sign", "element"):
            lines.append(f"{head} {corr['kind']} → {corr['value']}   {corr['hebrew']} 路径{corr['path']}")
        elif corr["kind"] == "ace":
            lines.append(f"{head} {corr['title']}  象限 {'·'.join(corr['quadrant'])}")
        elif corr["disputed"]:
            lines.append(f"{head} 宫廷牌  ⚠ 归属有两派：" + "；".join(
                f"{key} {reading['span']}" for key, reading in corr["schools"].items()))
        elif corr.get("quadrant"):
            lines.append(f"{head} 宫廷牌·公主位  象限 {'·'.join(corr['quadrant'])}"
                         f"  {corr['element_of_element']}")
        else:
            lines.append(f"{head} 宫廷牌  {corr['span']}  {corr['element_of_element']}")
        for hit in entry["resonances"]:
            lines.append(f"    ✦ {hit['type']}：{hit['detail']}")
        if entry.get("dispute_warning"):
            lines.append(f"    ⚠ {entry['dispute_warning']}")

    if result["adjacent_elemental_dignities"]:
        lines.append("")
        lines.append("相邻牌元素尊贵：")
        for pair in result["adjacent_elemental_dignities"]:
            lines.append(f"  {pair['between'][0]} + {pair['between'][1]} → {pair['dignity']}")
    lines.append("")
    lines.append(f"共鸣数：{result['resonance_count']}    {result['resonance_note']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="塔罗牌 ↔ 本命盘 对应与共鸣")
    parser.add_argument("cards", nargs="*", help="牌 id 或牌名；也可改用 --spread")
    parser.add_argument("--spread", help="draw_cards.py --json 的输出文件")
    parser.add_argument("--chart", help="natal_chart.py --json 的输出文件")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    if args.spread:
        spread = load_json_file(args.spread, "牌阵")
        if "cards" not in spread:
            fail("牌阵 JSON 缺少 cards 字段（是不是传错了文件？）")
        drawn = spread["cards"]
        if not drawn:
            fail("牌阵里一张牌也没有：无牌可解。")
        tokens = [card["card_id"] for card in drawn]
        orientations = [card["orientation"] for card in drawn]
    elif args.cards:
        tokens, orientations = args.cards, [None] * len(args.cards)
    else:
        fail("请给出牌（位置参数）或 --spread 文件。")

    chart = None
    if args.chart:
        chart = load_json_file(args.chart, "本命盘")
        validate_chart(chart)      # a wrong file must not masquerade as "no resonance"

    result = build_link(tokens, orientations, chart)
    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
