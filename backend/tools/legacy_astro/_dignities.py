"""必然尊贵 — essential dignity, the traditional strength of a planet by place.

Only the seven classical planets have essential dignity: the doctrine predates
Uranus, Neptune and Pluto by two millennia. Asking whether Neptune is "in fall"
is a category error, and this module says so instead of inventing an answer.

Derived, not transcribed, wherever the tradition is itself a rule:
  * detriment(sign) = domicile(opposite sign)
  * fall(sign)      = exaltation(opposite sign)
  * face(sign, decan) = Chaldean order, the same cycle the tarot decans use

Only exaltation degrees and the Egyptian bounds are irreducible data.
"""

from __future__ import annotations

from _correspondences import CHALDEAN

CLASSICAL = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")

_ZH = {"Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星",
       "Mars": "火星", "Jupiter": "木星", "Saturn": "土星"}
_FROM_ZH = {v: k for k, v in _ZH.items()}

#: sign index (0 = Aries) -> traditional domicile ruler.
DOMICILE = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
            "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")

#: Modern co-rulers. Traditional astrology does not recognise these.
MODERN_CORULER = {7: "Pluto", 10: "Uranus", 11: "Neptune"}

#: sign index -> (planet, exact degree). Signs absent have no exaltation.
EXALTATION = {0: ("Sun", 19.0), 1: ("Moon", 3.0), 3: ("Jupiter", 15.0),
              5: ("Mercury", 15.0), 6: ("Saturn", 21.0), 9: ("Mars", 28.0),
              11: ("Venus", 27.0)}

#: element index (sign % 4) -> Dorothean (day, night, participating) rulers.
_TRIPLICITY_DOROTHEAN = {
    0: ("Sun", "Jupiter", "Saturn"),      # 火
    1: ("Venus", "Moon", "Mars"),         # 土
    2: ("Saturn", "Mercury", "Jupiter"),  # 风
    3: ("Venus", "Mars", "Moon"),         # 水
}

TRIPLICITY_NOTE = ("三分性主星取 Dorothean（多罗修斯）体系。Ptolemy 体系的水象昼/夜主星"
                   "在史料中本身相互矛盾（Lilly 作火星独主，另有作金星/月亮者），故不采用。")

#: Egyptian bounds (terms): sign index -> ((ruler, start, end), ...). Intervals
#: are [start, end). Ptolemaic bounds differ and the manuscripts contradict each
#: other, so only the well-attested Egyptian set is encoded.
TERMS_EGYPTIAN = {
    0: (("Jupiter", 0, 6), ("Venus", 6, 12), ("Mercury", 12, 20), ("Mars", 20, 25), ("Saturn", 25, 30)),
    1: (("Venus", 0, 8), ("Mercury", 8, 14), ("Jupiter", 14, 22), ("Saturn", 22, 27), ("Mars", 27, 30)),
    2: (("Mercury", 0, 6), ("Jupiter", 6, 12), ("Venus", 12, 17), ("Mars", 17, 24), ("Saturn", 24, 30)),
    3: (("Mars", 0, 7), ("Venus", 7, 13), ("Mercury", 13, 19), ("Jupiter", 19, 26), ("Saturn", 26, 30)),
    4: (("Jupiter", 0, 6), ("Venus", 6, 11), ("Saturn", 11, 18), ("Mercury", 18, 24), ("Mars", 24, 30)),
    5: (("Mercury", 0, 7), ("Venus", 7, 17), ("Jupiter", 17, 21), ("Mars", 21, 28), ("Saturn", 28, 30)),
    6: (("Saturn", 0, 6), ("Mercury", 6, 14), ("Jupiter", 14, 21), ("Venus", 21, 28), ("Mars", 28, 30)),
    7: (("Mars", 0, 7), ("Venus", 7, 11), ("Mercury", 11, 19), ("Jupiter", 19, 24), ("Saturn", 24, 30)),
    8: (("Jupiter", 0, 12), ("Venus", 12, 17), ("Mercury", 17, 21), ("Saturn", 21, 26), ("Mars", 26, 30)),
    9: (("Mercury", 0, 7), ("Jupiter", 7, 14), ("Venus", 14, 22), ("Saturn", 22, 26), ("Mars", 26, 30)),
    10: (("Mercury", 0, 7), ("Venus", 7, 13), ("Jupiter", 13, 20), ("Mars", 20, 25), ("Saturn", 25, 30)),
    11: (("Venus", 0, 12), ("Jupiter", 12, 16), ("Mercury", 16, 19), ("Mars", 19, 28), ("Saturn", 28, 30)),
}

#: Lilly's point scale.
SCORES = {"domicile": 5, "exaltation": 4, "triplicity": 3, "term": 2,
          "face": 1, "detriment": -5, "fall": -4, "peregrine": -5}


def _opposite(sign_index: int) -> int:
    return (sign_index + 6) % 12


def detriment_ruler(sign_index: int) -> str:
    """A planet is in detriment opposite its own home."""
    return DOMICILE[_opposite(sign_index)]


def fall_planet(sign_index: int) -> tuple[str, float] | None:
    """A planet falls opposite where it is exalted."""
    return EXALTATION.get(_opposite(sign_index))


def face_ruler(sign_index: int, degree: float) -> str:
    """The 10° face, in Chaldean order -- the same cycle as the tarot decans."""
    decan = min(int(degree // 10), 2)
    return _FROM_ZH[CHALDEAN[(sign_index * 3 + decan) % 7]]


def term_ruler(sign_index: int, degree: float) -> str:
    """The Egyptian bound containing this degree."""
    for ruler, start, end in TERMS_EGYPTIAN[sign_index]:
        if start <= degree < end:
            return ruler
    return TERMS_EGYPTIAN[sign_index][-1][0]   # degree == 30.0 edge


def triplicity_rulers(sign_index: int) -> tuple[str, str, str]:
    return _TRIPLICITY_DOROTHEAN[sign_index % 4]


def _held_dignities(planet: str, sign_index: int, degree: float,
                    is_day: bool | None) -> tuple[list[str], bool]:
    """The dignities a planet holds, and whether triplicity is undetermined."""
    held: list[str] = []
    if DOMICILE[sign_index] == planet:
        held.append("domicile")

    exalt = EXALTATION.get(sign_index)
    if exalt and exalt[0] == planet:
        held.append("exaltation")

    day_ruler, night_ruler, _ = triplicity_rulers(sign_index)
    undetermined = False
    if is_day is None:
        undetermined = planet in (day_ruler, night_ruler)
    elif planet == (day_ruler if is_day else night_ruler):
        held.append("triplicity")

    if term_ruler(sign_index, degree) == planet:
        held.append("term")
    if face_ruler(sign_index, degree) == planet:
        held.append("face")
    return held, undetermined


def _debilities(planet: str, sign_index: int) -> list[str]:
    weak: list[str] = []
    if detriment_ruler(sign_index) == planet:
        weak.append("detriment")
    fall = fall_planet(sign_index)
    if fall and fall[0] == planet:
        weak.append("fall")
    return weak


def dignity_of(planet: str, sign_index: int, degree: float,
               is_day: bool | None) -> dict:
    """Every essential dignity a planet holds at one zodiacal degree.

    `is_day` selects the triplicity ruler. When sect is unknown (no birth time,
    so we cannot tell whether the Sun was above the horizon) the triplicity
    dignity is reported as undetermined rather than assumed.
    """
    if planet not in CLASSICAL:
        return {
            "planet": planet, "applicable": False,
            "note": "外行星（天王/海王/冥王）不在传统七政之内，无必然尊贵可言。",
            "dignities": [], "score": None,
        }

    held, triplicity_undetermined = _held_dignities(planet, sign_index, degree, is_day)
    debilities = _debilities(planet, sign_index)

    peregrine = not held and not debilities and not triplicity_undetermined
    if peregrine:
        debilities.append("peregrine")

    score = sum(SCORES[name] for name in held + debilities)
    day_ruler, night_ruler, participating = triplicity_rulers(sign_index)

    return {
        "planet": planet, "applicable": True,
        "dignities": held, "debilities": debilities,
        "peregrine": peregrine,
        "triplicity_undetermined": triplicity_undetermined,
        "triplicity_rulers": {"day": day_ruler, "night": night_ruler,
                              "participating": participating},
        "term_ruler": term_ruler(sign_index, degree),
        "face_ruler": face_ruler(sign_index, degree),
        "score": score,
        "score_note": "Lilly 计分：庙+5 旺+4 三分+3 界+2 面+1 陷−5 落−4 无依−5",
    }


def sect_of(chart: dict) -> bool | None:
    """Day chart iff the Sun is above the horizon (houses 7-12).

    Needs houses, which need a birth time and place. Returns None otherwise --
    the caller must not guess.
    """
    sun_house = chart.get("planets", {}).get("Sun", {}).get("house")
    if not sun_house:
        return None
    return sun_house >= 7
