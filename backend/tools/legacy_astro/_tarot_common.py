"""The 78-card deck and the spreads it is laid into.

Card *structure* lives here (stable, uncontroversial). Card *meanings* live in
`references/tarot/*.md`, where the reading model can weigh nuance, and card
*astrological correspondences* live in `_correspondences.py`, because those are
a lookup a script must do deterministically.

Deck order is canonical and hashed: `deck_fingerprint()` is echoed in every draw
so a reading can be reproduced and a silent edit to the deck cannot go unnoticed.
"""

from __future__ import annotations

import hashlib

MAJOR_NAMES = (
    ("愚者", "The Fool"), ("魔术师", "The Magician"), ("女祭司", "The High Priestess"),
    ("皇后", "The Empress"), ("皇帝", "The Emperor"), ("教皇", "The Hierophant"),
    ("恋人", "The Lovers"), ("战车", "The Chariot"), ("力量", "Strength"),
    ("隐者", "The Hermit"), ("命运之轮", "Wheel of Fortune"), ("正义", "Justice"),
    ("倒吊人", "The Hanged Man"), ("死神", "Death"), ("节制", "Temperance"),
    ("恶魔", "The Devil"), ("高塔", "The Tower"), ("星星", "The Star"),
    ("月亮", "The Moon"), ("太阳", "The Sun"), ("审判", "Judgement"),
    ("世界", "The World"),
)

#: suit key -> (Chinese, English, element). The Swords=Air / Wands=Fire assignment
#: is the Golden Dawn + RWS convention; some continental decks swap them.
#: `references/tarot/elements-and-numbers.md` records the dispute.
SUITS = {
    "wands": ("权杖", "Wands", "火"),
    "cups": ("圣杯", "Cups", "水"),
    "swords": ("宝剑", "Swords", "风"),
    "pentacles": ("星币", "Pentacles", "土"),
}

#: rank key -> (Chinese, English, numeric value or None for courts)
RANKS = (
    ("ace", "王牌", "Ace", 1), ("02", "二", "Two", 2), ("03", "三", "Three", 3),
    ("04", "四", "Four", 4), ("05", "五", "Five", 5), ("06", "六", "Six", 6),
    ("07", "七", "Seven", 7), ("08", "八", "Eight", 8), ("09", "九", "Nine", 9),
    ("10", "十", "Ten", 10),
    ("page", "侍从", "Page", None), ("knight", "骑士", "Knight", None),
    ("queen", "皇后", "Queen", None), ("king", "国王", "King", None),
)

COURT_RANKS = ("page", "knight", "queen", "king")


def _build_deck() -> tuple[dict, ...]:
    """22 majors then 56 minors, suit by suit, Ace to King. Never reordered."""
    cards = [
        {
            "id": f"major-{n:02d}",
            "name_zh": zh, "name_en": en,
            "arcana": "major", "suit": None, "rank": None,
            "number": n, "is_court": False,
        }
        for n, (zh, en) in enumerate(MAJOR_NAMES)
    ]

    for suit, (suit_zh, suit_en, _element) in SUITS.items():
        for rank_key, rank_zh, rank_en, value in RANKS:
            cards.append({
                "id": f"{suit}-{rank_key}",
                "name_zh": f"{suit_zh}{rank_zh}",
                "name_en": f"{rank_en} of {suit_en}",
                "arcana": "minor", "suit": suit, "rank": rank_key,
                "number": value, "is_court": rank_key in COURT_RANKS,
            })
    return tuple(cards)


DECK = _build_deck()
DECK_BY_ID = {card["id"]: card for card in DECK}
DECK_BY_NAME = {card["name_zh"]: card for card in DECK} | \
               {card["name_en"].lower(): card for card in DECK}


def deck_fingerprint() -> str:
    """Short hash of the canonical deck order; guards against silent deck edits."""
    joined = "|".join(card["id"] for card in DECK)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


def suit_element(card: dict) -> str | None:
    """Element carried by a minor card's suit. Majors carry theirs via correspondence."""
    return SUITS[card["suit"]][2] if card["suit"] else None


def resolve_card(token: str) -> dict | None:
    """Look a card up by id, Chinese name, or English name (case-insensitive)."""
    key = token.strip()
    return DECK_BY_ID.get(key) or DECK_BY_NAME.get(key) or DECK_BY_NAME.get(key.lower())


# --------------------------------------------------------------------------
# Spreads. A position is a *question*, not a label: it is what reshapes the card.
# --------------------------------------------------------------------------

SPREADS = {
    "situation-action-outcome": {
        "name_zh": "情境-行动-结果",
        "note": "最适合『我该怎么做』这类可行动的提问。",
        "positions": (
            ("情境", "此刻真实的处境是什么？我可能忽略了什么？"),
            ("行动", "什么样的行动或态度会推动它？"),
            ("结果", "沿这条路走下去，倾向会是什么？"),
        ),
    },
    "past-present-future": {
        "name_zh": "过去-现在-未来",
        "note": "适合『这件事怎么走到今天、会往哪去』的叙事性提问。",
        "positions": (
            ("过去", "什么带来了此刻？哪些根源仍在起作用？"),
            ("现在", "当下的核心张力是什么？"),
            ("未来", "若不改变，事情倾向如何展开？"),
        ),
    },
    "you-other-relationship": {
        "name_zh": "你-对方-关系",
        "note": "关系提问。注意：只解读『你所感知的对方』，不窥探他人隐私。",
        "positions": (
            ("你", "你在这段关系里的位置与需要是什么？"),
            ("对方", "在你的经验里，对方呈现出什么？（非对其内心的断言）"),
            ("关系", "这段关系本身此刻是什么状态？"),
        ),
    },
    "mind-body-spirit": {
        "name_zh": "身-心-灵",
        "note": "自我状态盘点，不作医疗判断。",
        "positions": (
            ("身", "身体与现实层面在告诉你什么？"),
            ("心", "情绪与心理层面在告诉你什么？"),
            ("灵", "更深的意义与价值层面在告诉你什么？"),
        ),
    },
    "cause-problem-advice": {
        "name_zh": "原因-问题-建议",
        "note": "适合困局诊断。",
        "positions": (
            ("原因", "困局的根源在哪里？"),
            ("问题", "眼下真正卡住的是什么？"),
            ("建议", "可以从哪里松动？"),
        ),
    },
    "celtic-cross": {
        "name_zh": "凯尔特十字",
        "note": ("十张牌的深入盘。位置 3/5（下=根基/潜意识，上=显意识目标）与 4/6（过去/近未来）"
                 "的命名各家不一，此处采用 Waite 原始次序，解读时应说明所用版本。"),
        "positions": (
            ("现况", "此事此刻的核心是什么？"),
            ("阻碍", "横亘其上的助力或阻力是什么？"),
            ("根基", "潜意识里、事情底部的根源是什么？"),
            ("过去", "刚刚过去、仍在退场的是什么？"),
            ("显意识", "你自觉追求的目标是什么？"),
            ("近未来", "即将到来的是什么？"),
            ("自我", "你带着怎样的姿态进入此事？"),
            ("环境", "周围的人与情势如何作用？"),
            ("希望与恐惧", "你最盼望、也最害怕的是什么？"),
            ("结果", "沿当前轨迹，倾向落在哪里？"),
        ),
    },
    "zodiac-12": {
        "name_zh": "占星十二宫牌阵",
        "note": "十二张牌逐一落在十二宫，可与本命盘同宫对读——这是塔罗与占星最直接的接口。",
        "positions": tuple(
            (f"第{i}宫", question) for i, question in enumerate((
                "自我与身体：你如何呈现自己？",
                "金钱与价值：你依靠什么、看重什么？",
                "沟通与手足：日常的心智与交流如何？",
                "家庭与根源：你的根基与归属在哪里？",
                "创造与恋爱：你的自我表达与愉悦从何而来？",
                "工作与健康：日常秩序与身体状况如何？",
                "伴侣与合作：你与他人如何结盟？",
                "共有与转化：什么在深处死去与重生？",
                "信念与远行：你追寻怎样的意义？",
                "事业与声望：你在世上的位置是什么？",
                "社群与愿景：你的同道与理想是什么？",
                "潜意识与消解：什么在暗处等待整合？",
            ), start=1)
        ),
    },
}

DEFAULT_SPREAD = "situation-action-outcome"


def spread_size(spread: str) -> int:
    return len(SPREADS[spread]["positions"])
