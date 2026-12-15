"""Aspect engine: angular relationships between chart points.

Shared by the natal chart, transits, synastry and solar-arc directions, so the
orb rules can never drift between them.

Orbs are a *convention*, not a derivation -- schools disagree, sometimes by a
factor of two. Three named presets are offered and the chosen one is always
reported in the output. See `references/astrology/aspects.md`.
"""

from __future__ import annotations

from _astro_core import angular_sep, signed_delta

#: name -> (exact angle, kind). Ptolemaic five first, then the minors.
ASPECTS = {
    "合相": (0.0, "major"),
    "六分相": (60.0, "major"),
    "四分相": (90.0, "major"),
    "三分相": (120.0, "major"),
    "对分相": (180.0, "major"),
    "十二分相": (30.0, "minor"),
    "八分相": (45.0, "minor"),
    "五分相": (72.0, "minor"),
    "补八分相": (135.0, "minor"),
    "倍五分相": (144.0, "minor"),
    "梅花相": (150.0, "minor"),
}

ASPECTS_EN = {
    "合相": "conjunction", "六分相": "sextile", "四分相": "square",
    "三分相": "trine", "对分相": "opposition", "十二分相": "semisextile",
    "八分相": "semisquare", "五分相": "quintile", "补八分相": "sesquiquadrate",
    "倍五分相": "biquintile", "梅花相": "quincunx",
}

#: Harmonious / tense / neutral. Used for tone, never for a verdict.
ASPECT_NATURE = {
    "合相": "中性·强化", "六分相": "和谐·机会", "四分相": "紧张·推力",
    "三分相": "和谐·流畅", "对分相": "紧张·对立", "十二分相": "轻微·摩擦",
    "八分相": "紧张·刺激", "五分相": "创造·才能", "补八分相": "紧张·调整",
    "倍五分相": "创造·才能", "梅花相": "失调·调整",
}

#: Modern fixed-orb school: orb attaches to the *aspect*, luminaries get a bonus.
_MODERN_ORBS = {
    "合相": 8.0, "对分相": 8.0, "三分相": 8.0, "四分相": 7.0, "六分相": 4.0,
    "十二分相": 2.0, "八分相": 2.0, "五分相": 2.0, "补八分相": 2.0,
    "倍五分相": 2.0, "梅花相": 3.0,
}
_LUMINARY_BONUS = 2.0
_LUMINARIES = ("Sun", "Moon")

#: Traditional school: orb attaches to the *planet*. Each planet has a "moiety"
#: (half its orb of light); the allowed orb is the sum of the two moieties.
_MOIETIES = {
    "Sun": 7.5, "Moon": 6.0, "Mercury": 3.5, "Venus": 3.5, "Mars": 4.0,
    "Jupiter": 4.5, "Saturn": 4.5, "Uranus": 2.5, "Neptune": 2.5, "Pluto": 2.5,
    "TrueNode": 2.0, "MeanNode": 2.0,
    "ASC": 5.0, "MC": 5.0, "DSC": 5.0, "IC": 5.0,
}
_DEFAULT_MOIETY = 2.5

_TIGHT_FACTOR = 0.5

ORB_PRESETS = ("modern", "traditional", "tight")


def _orb_limit(preset: str, aspect: str, a_name: str, b_name: str) -> float:
    """Maximum allowed deviation from exactness, per the chosen school."""
    if preset == "traditional":
        return (_MOIETIES.get(a_name, _DEFAULT_MOIETY)
                + _MOIETIES.get(b_name, _DEFAULT_MOIETY))

    base = _MODERN_ORBS[aspect]
    if a_name in _LUMINARIES or b_name in _LUMINARIES:
        base += _LUMINARY_BONUS
    return base * _TIGHT_FACTOR if preset == "tight" else base


def _phase(lon_a: float, lon_b: float, speed_a: float | None,
           speed_b: float | None, exact: float) -> str | None:
    """Applying (closing on exactness) or separating (moving away).

    d(separation)/dt has the sign of the relative motion, flipped when b leads a.
    The aspect is applying when the current orb and that derivative pull in
    opposite directions. Without speeds we say nothing rather than guess.
    """
    if speed_a is None or speed_b is None:
        return None
    delta = signed_delta(lon_a, lon_b)
    d_sep = (1.0 if delta >= 0 else -1.0) * (speed_a - speed_b)
    signed_orb = angular_sep(lon_a, lon_b) - exact
    if abs(signed_orb) < 1e-9 or abs(d_sep) < 1e-12:
        return "精确"
    return "入相位" if signed_orb * d_sep < 0 else "出相位"


def _match(name_a: str, pa: dict, name_b: str, pb: dict,
           preset: str, include_minor: bool) -> dict | None:
    """The single aspect (if any) that one pair of points forms."""
    sep = angular_sep(pa["lon"], pb["lon"])
    for aspect, (exact, kind) in ASPECTS.items():
        if kind == "minor" and not include_minor:
            continue
        orb = abs(sep - exact)
        limit = _orb_limit(preset, aspect, name_a, name_b)
        if orb > limit:
            continue
        return {
            "a": name_a, "b": name_b, "aspect": aspect,
            "aspect_en": ASPECTS_EN[aspect], "kind": kind,
            "nature": ASPECT_NATURE[aspect], "exact_angle": exact,
            "separation": round(sep, 4), "orb": round(orb, 4), "orb_limit": limit,
            "phase": _phase(pa["lon"], pb["lon"], pa.get("speed"), pb.get("speed"), exact),
        }
    return None      # a pair satisfies at most one aspect


def find_aspects(points_a: dict, points_b: dict | None = None,
                 preset: str = "modern", include_minor: bool = True) -> list[dict]:
    """All aspects within one point set, or between two sets.

    `points_x` maps name -> {"lon": deg, "speed": deg/day (optional)}.
    When `points_b` is None the set is compared with itself and each unordered
    pair is reported once. Returns a new list sorted by tightness.

    Under the `traditional` preset the minor aspects are dropped entirely, not
    merely narrowed. Classical astrology recognises only the five Ptolemaic
    aspects; 30° and 150° are **aversions** -- the two signs cannot see each
    other -- which is the exact opposite of the modern "minor aspect" reading.
    Reporting a traditional quincunx would invert the doctrine it claims to use.
    """
    if preset not in ORB_PRESETS:
        raise ValueError(f"unknown orb preset {preset!r}; expected one of {ORB_PRESETS}")

    if preset == "traditional":
        include_minor = False

    cross = points_b is not None
    right = points_b if cross else points_a

    found = []
    seen: set[tuple[str, str]] = set()
    for name_a, pa in points_a.items():
        for name_b, pb in right.items():
            if not cross:
                if name_a == name_b:
                    continue
                key = tuple(sorted((name_a, name_b)))
                if key in seen:
                    continue
                seen.add(key)

            hit = _match(name_a, pa, name_b, pb, preset, include_minor)
            if hit:
                found.append(hit)

    return sorted(found, key=lambda item: item["orb"])


# --------------------------------------------------------------------------
# Aspect patterns (configurations of three or more points)
# --------------------------------------------------------------------------

def _index(aspects: list[dict]) -> dict[tuple[str, str], str]:
    """Lookup of unordered pair -> aspect name, for pattern hunting."""
    return {tuple(sorted((a["a"], a["b"]))): a["aspect"] for a in aspects}


def _has(idx, x, y, name) -> bool:
    return idx.get(tuple(sorted((x, y)))) == name


def find_patterns(points: dict, aspects: list[dict]) -> list[dict]:
    """Named multi-point configurations. Only major aspects participate."""
    idx = _index([a for a in aspects if a["kind"] == "major"])
    names = sorted(points)
    patterns: list[dict] = []

    for i, p in enumerate(names):
        for j in range(i + 1, len(names)):
            q = names[j]
            for k in range(j + 1, len(names)):
                r = names[k]
                trio = (p, q, r)
                if all(_has(idx, x, y, "三分相") for x, y in ((p, q), (q, r), (p, r))):
                    patterns.append({"pattern": "大三角", "pattern_en": "Grand Trine",
                                     "points": list(trio)})
                for apex, w1, w2 in ((p, q, r), (q, p, r), (r, p, q)):
                    if _has(idx, w1, w2, "对分相") and \
                       _has(idx, apex, w1, "四分相") and _has(idx, apex, w2, "四分相"):
                        patterns.append({"pattern": "T 三角", "pattern_en": "T-Square",
                                         "points": [w1, w2], "apex": apex})
                    if _has(idx, w1, w2, "六分相") and \
                       _has(idx, apex, w1, "梅花相") and _has(idx, apex, w2, "梅花相"):
                        patterns.append({"pattern": "上帝之指", "pattern_en": "Yod",
                                         "points": [w1, w2], "apex": apex})

    patterns.extend(_find_stelliums(points))
    return patterns


def _find_stelliums(points: dict, min_size: int = 3, span: float = 10.0) -> list[dict]:
    """Three or more bodies packed inside `span` degrees of each other."""
    names = sorted(points, key=lambda n: points[n]["lon"])
    found = []
    for i, anchor in enumerate(names):
        cluster = [n for n in names
                   if angular_sep(points[n]["lon"], points[anchor]["lon"]) <= span]
        if len(cluster) >= min_size and cluster[0] == anchor:
            found.append({"pattern": "星群", "pattern_en": "Stellium",
                          "points": sorted(cluster)})
    return found
