"""塔罗 ↔ 占星 的对应桥（黄金黎明体系）。

This is what lets a card draw talk to a birth chart: every card maps to a place
in the zodiac, so a script can check -- deterministically -- whether a drawn card
lands on a natal planet.

Structure over transcription: the 36 decans and the 12 court spans are *derived*
from the Golden Dawn's own rules (Chaldean planetary order; each suit's
triplicity), not typed out row by row. `test_scripts.py` asserts the derivation
reproduces `references/correspondences/golden-dawn.md` exactly.

Where schools genuinely disagree, this module returns **all** readings and flags
the dispute. It never picks a winner silently:
  * RWS 国王/骑士 ↔ Thoth Knight/Prince  -- two incompatible schools (§court)
  * Emperor/Star Hebrew letter + path    -- Crowley's "Tzaddi is not the Star"
"""

from __future__ import annotations

from _tarot_common import DECK_BY_ID, SUITS

#: Chaldean order, the spine of the decan table. Starts at Aries 0°-10° = Mars.
CHALDEAN = ("火星", "太阳", "金星", "水星", "月亮", "土星", "木星")

SIGNS = ("白羊", "金牛", "双子", "巨蟹", "狮子", "处女",
         "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼")

#: suit -> (cardinal, fixed, mutable) sign indices of that suit's element.
_TRIPLICITY = {
    "wands": (0, 4, 8),        # 火: 白羊 狮子 射手
    "cups": (3, 7, 11),        # 水: 巨蟹 天蝎 双鱼
    "swords": (6, 10, 2),      # 风: 天秤 水瓶 双子
    "pentacles": (9, 1, 5),    # 土: 摩羯 金牛 处女
}

#: Card number -> (which sign of the triplicity, which decan of that sign).
_PIP_SLOT = {n: ((n - 2) // 3, (n - 2) % 3) for n in range(2, 11)}

#: Book T title / Thoth one-word title, in deck order (wands 2-10, cups 2-10, ...).
_PIP_TITLES = {
    "wands": (("Lord of Dominion", "Dominion 支配"),
              ("Lord of Established Strength", "Virtue 美德"),
              ("Lord of Perfected Work", "Completion 完成"),
              ("Lord of Strife", "Strife 争斗"),
              ("Lord of Victory", "Victory 胜利"),
              ("Lord of Valour", "Valour 英勇"),
              ("Lord of Swiftness", "Swiftness 迅捷"),
              ("Lord of Great Strength", "Strength 力量"),
              ("Lord of Oppression", "Oppression 压迫")),
    "cups": (("Lord of Love", "Love 爱"),
             ("Lord of Abundance", "Abundance 丰盛"),
             ("Lord of Blended Pleasure", "Luxury 逸乐"),
             ("Lord of Loss in Pleasure", "Disappointment 失望"),
             ("Lord of Pleasure", "Pleasure 欢愉"),
             ("Lord of Illusionary Success", "Debauch 沉溺"),
             ("Lord of Abandoned Success", "Indolence 怠惰"),
             ("Lord of Material Happiness", "Happiness 幸福"),
             ("Lord of Perfected Success", "Satiety 满足")),
    "swords": (("Lord of Peace Restored", "Peace 和平"),
               ("Lord of Sorrow", "Sorrow 悲伤"),
               ("Lord of Rest from Strife", "Truce 休战"),
               ("Lord of Defeat", "Defeat 挫败"),
               ("Lord of Earned Success", "Science 理智"),
               ("Lord of Unstable Effort", "Futility 徒劳"),
               ("Lord of Shortened Force", "Interference 干扰"),
               ("Lord of Despair and Cruelty", "Cruelty 残酷"),
               ("Lord of Ruin", "Ruin 毁灭")),
    "pentacles": (("Lord of Harmonious Change", "Change 变化"),
                  ("Lord of Material Works", "Works 工作"),
                  ("Lord of Earthly Power", "Power 权力"),
                  ("Lord of Material Trouble", "Worry 忧虑"),
                  ("Lord of Material Success", "Success 成功"),
                  ("Lord of Success Unfulfilled", "Failure 失败"),
                  ("Lord of Prudence", "Prudence 审慎"),
                  ("Lord of Material Gain", "Gain 收获"),
                  ("Lord of Wealth", "Wealth 财富")),
}

#: 22 majors. `kind` is element | planet | sign. Hebrew letter and Tree-of-Life
#: path follow the Golden Dawn / RWS assignment; `thoth_override` records where
#: Crowley moved them. The *sign/planet* itself is stable across all schools.
MAJORS = (
    ("major-00", "element", "风", "א Aleph", "母", 11, "Kether–Chokmah"),
    ("major-01", "planet", "水星", "ב Beth", "复", 12, "Kether–Binah"),
    ("major-02", "planet", "月亮", "ג Gimel", "复", 13, "Kether–Tiphereth"),
    ("major-03", "planet", "金星", "ד Daleth", "复", 14, "Chokmah–Binah"),
    ("major-04", "sign", "白羊", "ה Heh", "单", 15, "Chokmah–Tiphereth"),
    ("major-05", "sign", "金牛", "ו Vav", "单", 16, "Chokmah–Chesed"),
    ("major-06", "sign", "双子", "ז Zayin", "单", 17, "Binah–Tiphereth"),
    ("major-07", "sign", "巨蟹", "ח Cheth", "单", 18, "Binah–Geburah"),
    ("major-08", "sign", "狮子", "ט Teth", "单", 19, "Chesed–Geburah"),
    ("major-09", "sign", "处女", "י Yod", "单", 20, "Chesed–Tiphereth"),
    ("major-10", "planet", "木星", "כ Kaph", "复", 21, "Chesed–Netzach"),
    ("major-11", "sign", "天秤", "ל Lamed", "单", 22, "Geburah–Tiphereth"),
    ("major-12", "element", "水", "מ Mem", "母", 23, "Geburah–Hod"),
    ("major-13", "sign", "天蝎", "נ Nun", "单", 24, "Tiphereth–Netzach"),
    ("major-14", "sign", "射手", "ס Samekh", "单", 25, "Tiphereth–Yesod"),
    ("major-15", "sign", "摩羯", "ע Ayin", "单", 26, "Tiphereth–Hod"),
    ("major-16", "planet", "火星", "פ Peh", "复", 27, "Netzach–Hod"),
    ("major-17", "sign", "水瓶", "צ Tzaddi", "单", 28, "Netzach–Yesod"),
    ("major-18", "sign", "双鱼", "ק Qoph", "单", 29, "Netzach–Malkuth"),
    ("major-19", "planet", "太阳", "ר Resh", "复", 30, "Hod–Yesod"),
    ("major-20", "element", "火", "ש Shin", "母", 31, "Hod–Malkuth"),
    ("major-21", "planet", "土星", "ת Tau", "复", 32, "Yesod–Malkuth"),
)

#: Crowley swapped the *letters and paths* of Emperor and Star, not their signs.
_THOTH_LETTER_SWAP = {
    "major-04": {"hebrew": "צ Tzaddi", "path": 28,
                 "note": "Thoth 体系：皇帝改配 Tzaddi/路径28（「Tzaddi 不是星星」）；白羊座不变。"},
    "major-17": {"hebrew": "ה Heh", "path": 15,
                 "note": "Thoth 体系：星星改配 Heh/路径15；水瓶座不变。"},
}

#: The 8↔11 renumbering. Sign is the stable anchor; only number and name move.
_NUMBER_DISPUTE = {
    "major-08": "编号分歧：马赛=XI 力量、RWS/黄金黎明=VIII 力量、Thoth=XI Lust。狮子座与 Teth 在三系恒定。",
    "major-11": "编号分歧：马赛=VIII 正义、RWS/黄金黎明=XI 正义、Thoth=VIII Adjustment。天秤座与 Lamed 在三系恒定。",
}

#: Ace = root of its element, ruling a quadrant centred on the suit's fixed sign.
_ACE_WORLDS = {"wands": "Atziluth 神性界", "cups": "Briah 创造界",
               "swords": "Yetzirah 形塑界", "pentacles": "Assiah 物质界"}
_ACE_SEASONS = {"wands": "夏", "cups": "秋", "swords": "冬", "pentacles": "春"}
_ELEMENT_EN = {"火": "Fire", "水": "Water", "风": "Air", "土": "Earth"}

#: GD rank -> which sign of the suit's triplicity its 30° span *ends* at (at 20°).
_COURT_ANCHOR = {"knight": 2, "queen": 0, "prince": 1}   # mutable / cardinal / fixed

#: RWS rank -> GD rank, under each of the two incompatible schools.
COURT_SCHOOLS = {
    "A": {"name": "学派 A · 按辈分/元素（DuQuette、Greer，最常见）",
          "map": {"king": "knight", "queen": "queen", "knight": "prince", "page": "princess"}},
    "B": {"name": "学派 B · 按姿态/图像（Sternbach、Hermit's Mirror）",
          "map": {"king": "prince", "queen": "queen", "knight": "knight", "page": "princess"}},
}

_COURT_ELEMENT = {"knight": "火", "queen": "水", "prince": "风", "princess": "土"}

#: Elemental dignity between two adjacent cards (Golden Dawn).
_FRIENDLY = {("火", "风"), ("风", "火"), ("水", "土"), ("土", "水")}
_HOSTILE = {("火", "水"), ("水", "火"), ("风", "土"), ("土", "风")}


def _quadrant(suit: str) -> list[str]:
    """The three signs centred on the suit's fixed sign (the Cherubic quadrant)."""
    fixed = _TRIPLICITY[suit][1]
    return [SIGNS[(fixed + offset) % 12] for offset in (-1, 0, 1)]


def _quadrant_arc(suit: str) -> tuple[float, float]:
    """The same quadrant as a 90° ecliptic arc, so callers can test longitudes
    numerically instead of comparing sign names."""
    fixed = _TRIPLICITY[suit][1]
    start = ((fixed - 1) % 12) * 30.0
    return start, (start + 90.0) % 360.0


def _decan(suit: str, number: int) -> dict:
    """Derive one pip card's decan from the Golden Dawn's own rules."""
    slot, decan_index = _PIP_SLOT[number]
    sign_index = _TRIPLICITY[suit][slot]
    absolute = sign_index * 3 + decan_index
    book_t, thoth = _PIP_TITLES[suit][number - 2]
    return {
        "kind": "decan",
        "sign": SIGNS[sign_index],
        "sign_index": sign_index,
        "decan": decan_index + 1,
        "start_deg": decan_index * 10.0,
        "end_deg": decan_index * 10.0 + 10.0,
        "lon_start": sign_index * 30.0 + decan_index * 10.0,
        "lon_end": sign_index * 30.0 + decan_index * 10.0 + 10.0,
        "ruler": CHALDEAN[absolute % 7],
        "book_t_name": book_t,
        "thoth_name": thoth,
        "element": SUITS[suit][2],
    }


def _court_span(suit: str, gd_rank: str) -> dict:
    """Knight/Queen/Prince each span 20° of one sign to 20° of the next."""
    end_sign = _TRIPLICITY[suit][_COURT_ANCHOR[gd_rank]]
    start_sign = (end_sign - 1) % 12
    return {
        "gd_rank": gd_rank,
        "span": f"{SIGNS[start_sign]}20°–{SIGNS[end_sign]}20°",
        "lon_start": start_sign * 30.0 + 20.0,
        "lon_end": end_sign * 30.0 + 20.0,
        "element_of_element": f"{_COURT_ELEMENT[gd_rank]}中之{SUITS[suit][2]}",
    }


def _court(card: dict) -> dict:
    """RWS court card. King and Knight are disputed -- return both schools."""
    suit, rank = card["suit"], card["rank"]

    if rank == "page":
        quadrant_start, quadrant_end = _quadrant_arc(suit)
        return {"kind": "court", "gd_rank": "princess", "disputed": False,
                "element_of_element": f"土中之{SUITS[suit][2]}",
                "quadrant": _quadrant(suit),
                "quadrant_lon_start": quadrant_start, "quadrant_lon_end": quadrant_end,
                "lon_start": None, "lon_end": None,
                "note": "公主不辖旬度，统辖以本元素固定星座为中心的天区象限（与同花色 Ace 同辖）。"}

    if rank == "queen":
        return {"kind": "court", "disputed": False, **_court_span(suit, "queen")}

    readings = {
        key: {**_court_span(suit, school["map"][rank]), "school": school["name"]}
        for key, school in COURT_SCHOOLS.items()
    }
    return {
        "kind": "court",
        "disputed": True,
        "dispute": ("RWS 的国王/骑士与黄金黎明的 Knight/Prince 存在两种互不相容的对位学派，"
                    "Waite 本人从未表态。以下并列给出，不可静默择一。"),
        "schools": readings,
        "lon_start": None, "lon_end": None,
    }


def _ace(card: dict) -> dict:
    suit = card["suit"]
    element = SUITS[suit][2]
    quadrant_start, quadrant_end = _quadrant_arc(suit)
    return {
        "kind": "ace", "element": element,
        "title": f"Root of the Powers of {_ELEMENT_EN[element]}",
        "world": _ACE_WORLDS[suit], "season": _ACE_SEASONS[suit],
        "quadrant": _quadrant(suit),
        "quadrant_lon_start": quadrant_start, "quadrant_lon_end": quadrant_end,
        "lon_start": None, "lon_end": None,
        "note": "Ace 是元素之根，不落具体旬度，统辖整个元素。",
    }


def _major(card: dict) -> dict:
    _, kind, value, hebrew, letter_type, path, sephiroth = MAJORS[card["number"]]
    result = {
        "kind": kind, "value": value, "hebrew": hebrew,
        "letter_type": letter_type, "path": path, "sephiroth": sephiroth,
    }
    if kind == "sign":
        index = SIGNS.index(value)
        result |= {"sign": value, "sign_index": index,
                   "lon_start": index * 30.0, "lon_end": index * 30.0 + 30.0}
    else:
        result |= {"lon_start": None, "lon_end": None}
    if card["id"] in _THOTH_LETTER_SWAP:
        result["thoth_override"] = _THOTH_LETTER_SWAP[card["id"]]
    if card["id"] in _NUMBER_DISPUTE:
        result["number_dispute"] = _NUMBER_DISPUTE[card["id"]]
    return result


def correspondence(card_id: str) -> dict:
    """Full astrological correspondence of one card. Raises on unknown id."""
    card = DECK_BY_ID.get(card_id)
    if card is None:
        raise KeyError(f"unknown card id: {card_id!r}")

    if card["arcana"] == "major":
        body = _major(card)
    elif card["is_court"]:
        body = _court(card)
    elif card["rank"] == "ace":
        body = _ace(card)
    else:
        body = _decan(card["suit"], card["number"])

    return {"card_id": card_id, "name_zh": card["name_zh"],
            "name_en": card["name_en"], **body}


def all_decans() -> list[dict]:
    """The 36 pip decans in deck order. Used by the reference-consistency test."""
    return [correspondence(f"{suit}-{n:02d}")
            for suit in SUITS for n in range(2, 11)]


def elemental_dignity(a: str | None, b: str | None) -> str:
    """How two adjacent cards' elements modify each other."""
    if a is None or b is None:
        return "不适用"
    if a == b:
        return "同元素·极大强化（吉凶俱放大）"
    if (a, b) in _FRIENDLY:
        return "友好·互相强化"
    if (a, b) in _HOSTILE:
        return "敌对·互相削弱"
    return "中性偏弱·微友好（火土 / 风水）"
