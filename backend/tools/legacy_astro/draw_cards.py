#!/usr/bin/env python3
"""抽牌 — shuffle the deck and lay a spread.

Honesty about randomness, because the whole reading rests on it:
  * With no `--seed`, the shuffle is seeded from the OS entropy pool (`secrets`).
  * With `--seed`, it is a deterministic function of that seed, so a reading can
    be reproduced and audited. The seed is **always echoed** in the output.
  * There is no hidden state, no "meaningful" bias. The cards are a mirror to
    think against, not a channel. `references/ethics-and-positioning.md` says so
    to the querent too.

    python3 draw_cards.py                                  # 三张牌，情境-行动-结果
    python3 draw_cards.py --spread past-present-future
    python3 draw_cards.py --seed "我该不该换工作" --json    # 可复现
    python3 draw_cards.py --spread celtic-cross
"""

from __future__ import annotations

import argparse
import hashlib
import random
import secrets
import sys

from _common import emit, fail
from _tarot_common import (
    DECK,
    DECK_BY_ID,
    DEFAULT_SPREAD,
    SPREADS,
    deck_fingerprint,
    suit_element,
)

_REVERSAL_PROBABILITY = 0.5


def _seed_to_int(raw: str) -> int:
    """Any string becomes a reproducible 256-bit seed."""
    return int.from_bytes(hashlib.sha256(raw.encode("utf-8")).digest(), "big")


def _card_row(index: int, position: tuple[str, str], card: dict, is_reversed: bool) -> dict:
    position_name, question = position
    return {
        "position_index": index + 1,
        "position": position_name,
        "position_question": question,
        "card_id": card["id"],
        "name_zh": card["name_zh"],
        "name_en": card["name_en"],
        "arcana": card["arcana"],
        "suit": card["suit"],
        "number": card["number"],
        "is_court": card["is_court"],
        "suit_element": suit_element(card),
        "orientation": "逆位" if is_reversed else "正位",
        "reversed": is_reversed,
    }


def lay_fixed(spread: str, card_ids: list[str], orientations: list[str]) -> dict:
    """Lay a spread from cards the querent already drew (e.g. in a UI).

    No shuffling happens here. This exists so a client that let a human physically
    pick the cards can have the reading be about *those* cards; inventing a fresh
    shuffle would make the reading describe cards the querent never chose.
    """
    if spread not in SPREADS:
        raise ValueError(f"unknown spread {spread!r}; expected one of {tuple(SPREADS)}")

    positions = SPREADS[spread]["positions"]
    if len(card_ids) != len(positions):
        raise ValueError(f"spread {spread!r} needs {len(positions)} cards, got {len(card_ids)}")
    if len(orientations) != len(card_ids):
        raise ValueError("--orientations must have one entry per card")
    if len(set(card_ids)) != len(card_ids):
        raise ValueError("duplicate card ids: a card cannot be drawn twice")

    valid = {"upright", "reversed"}
    if not set(orientations) <= valid:
        raise ValueError(f"orientations must each be one of {sorted(valid)}")

    drawn = []
    for index, (card_id, orientation) in enumerate(zip(card_ids, orientations)):
        card = DECK_BY_ID.get(card_id)
        if card is None:
            raise ValueError(f"unknown card id {card_id!r}")
        drawn.append(_card_row(index, positions[index], card, orientation == "reversed"))

    return {
        "spread": spread,
        "spread_name_zh": SPREADS[spread]["name_zh"],
        "spread_note": SPREADS[spread]["note"],
        "seed": None,
        "seed_source": "client-draw",
        "allow_reversed": True,
        "deck_fingerprint": deck_fingerprint(),
        "cards": drawn,
        "disclosure": ("这三张牌由问者本人在抽牌台亲手抽出，系统严格沿用牌面未再洗牌。"
                       "牌是供你思考的镜子，不是命运的信道。"),
    }


def draw(spread: str, seed: str | None, allow_reversed: bool = True) -> dict:
    """Lay a spread. Pure given (spread, seed, allow_reversed)."""
    if spread not in SPREADS:
        raise ValueError(f"unknown spread {spread!r}; expected one of {tuple(SPREADS)}")

    if seed is None:
        seed_value, source = str(secrets.randbits(128)), "entropy"
    else:
        seed_value, source = seed, "user"

    rng = random.Random(_seed_to_int(seed_value))
    shuffled = list(DECK)          # copy: DECK is never mutated
    rng.shuffle(shuffled)

    positions = SPREADS[spread]["positions"]
    drawn = []
    for index, (position_name, question) in enumerate(positions):
        card = shuffled[index]
        is_reversed = allow_reversed and rng.random() < _REVERSAL_PROBABILITY
        drawn.append({
            "position_index": index + 1,
            "position": position_name,
            "position_question": question,
            "card_id": card["id"],
            "name_zh": card["name_zh"],
            "name_en": card["name_en"],
            "arcana": card["arcana"],
            "suit": card["suit"],
            "number": card["number"],
            "is_court": card["is_court"],
            "suit_element": suit_element(card),
            "orientation": "逆位" if is_reversed else "正位",
            "reversed": is_reversed,
        })

    return {
        "spread": spread,
        "spread_name_zh": SPREADS[spread]["name_zh"],
        "spread_note": SPREADS[spread]["note"],
        "seed": seed_value,
        "seed_source": source,
        "allow_reversed": allow_reversed,
        "deck_fingerprint": deck_fingerprint(),
        "cards": drawn,
        "disclosure": ("洗牌由伪随机数生成器完成（seed 已附上，可复现）。"
                       "牌是供你思考的镜子，不是命运的信道。"),
    }


_SEED_SOURCE_ZH = {"user": "你提供", "entropy": "系统熵", "client-draw": "问者亲手抽出"}


def _human(result: dict) -> str:
    source = _SEED_SOURCE_ZH.get(result["seed_source"], result["seed_source"])
    header = (f"牌阵：{result['spread_name_zh']}    抽牌方式：{source}"
              if result["seed"] is None
              else f"牌阵：{result['spread_name_zh']}    seed：{result['seed']}（{source}）")
    lines = [header, ""]
    for card in result["cards"]:
        lines.append(f"  {card['position_index']}. 【{card['position']}】"
                     f"{card['name_zh']} {card['orientation']}"
                     f"  ({card['name_en']})")
        lines.append(f"     ↳ {card['position_question']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="塔罗抽牌（可复现）")
    parser.add_argument("--spread", default=DEFAULT_SPREAD, choices=sorted(SPREADS),
                        help="牌阵，默认 situation-action-outcome（三张）")
    parser.add_argument("--seed", help="任意字符串或数字；不给则用系统熵，并回报所用 seed")
    parser.add_argument("--upright-only", action="store_true", help="不使用逆位")
    parser.add_argument("--cards",
                        help="问者已抽好的牌，逗号分隔的 card_id（如 major-13,wands-03,cups-ace）。"
                             "给了就不再洗牌。")
    parser.add_argument("--orientations",
                        help="与 --cards 一一对应，逗号分隔的 upright/reversed")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    try:
        if args.cards:
            if not args.orientations:
                raise ValueError("--cards requires --orientations")
            result = lay_fixed(
                args.spread,
                [c.strip() for c in args.cards.split(",") if c.strip()],
                [o.strip() for o in args.orientations.split(",") if o.strip()],
            )
        else:
            result = draw(args.spread, args.seed, allow_reversed=not args.upright_only)
    except ValueError as exc:
        fail(str(exc))

    emit(result, _human(result), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
