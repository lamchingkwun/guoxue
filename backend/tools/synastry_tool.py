"""Read-Only Dual-Chart Synastry Tool (八字合参 + 西洋占星比较盘).

Computes deterministic compatibility & interaction mechanics between two birth profiles:
1. Bazi cross-chart: Stem Five Combinations (天干五合), mutual Ten Gods, Day Branch &
   Year Branch 6-He / 3-He / 6-Chong / Hai, and Five-Element Complementarity.
2. Western Astrology Synastry: Exact cross-chart planetary aspects (Sun, Moon, Mercury,
   Venus, Mars, Jupiter, Saturn, Ascendant) via PyMeeus longitudes and standard orbs.
"""

from __future__ import annotations

from typing import Any

from backend.ontology.rules import ZHI_CHONG
from backend.tools.astro_tool import calc_astrology
from backend.tools.bazi_tool import GAN_WUXING, ZHI_WUXING, calc_bazi
from backend.tools.daily_tool import ZHI_LIUHE, ZHI_SANHE_GROUPS, compute_ten_god

GAN_WUHE = {
    frozenset({"甲", "己"}): "甲己中正之合（化土）",
    frozenset({"乙", "庚"}): "乙庚仁义之合（化金）",
    frozenset({"丙", "辛"}): "丙辛威制之合（化水）",
    frozenset({"丁", "壬"}): "丁壬淫匿/情意之合（化木）",
    frozenset({"戊", "癸"}): "戊癸无情/调候之合（化火）",
}

ZHI_HAI = {
    "子": "未", "未": "子", "丑": "午", "午": "丑",
    "寅": "巳", "巳": "寅", "卯": "辰", "辰": "卯",
    "申": "亥", "亥": "申", "酉": "戌", "戌": "酉",
}

PLANET_CN = {
    "Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星",
    "Mars": "火星", "Jupiter": "木星", "Saturn": "土星",
}

ASPECT_DEFS = [
    ("合相 (0°)", 0.0, 7.0, "neutral"),
    ("六合 (60°)", 60.0, 5.0, "harmony"),
    ("刑相 (90°)", 90.0, 6.0, "tension"),
    ("三合/拱 (120°)", 120.0, 6.5, "harmony"),
    ("对冲 (180°)", 180.0, 7.0, "tension"),
]

RELATION_LABELS = {
    "love": "恋爱情感",
    "marriage": "伴侣婚姻",
    "friendship": "知己友情",
    "business": "事业合作",
}


def _angular_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180.0 else d


def _same_sanhe(z1: str, z2: str) -> bool:
    return bool(z1 and z2 and z1 != z2 and any(z1 in grp and z2 in grp for grp in ZHI_SANHE_GROUPS))


def calc_synastry(
    *,
    person_a: dict[str, Any],
    person_b: dict[str, Any],
    relation_type: str = "love",
    enable_network_geocode: bool = False,
) -> dict[str, Any]:
    """Compute dual-chart Bazi & Western Astrology synastry deterministically."""
    rel_key = relation_type if relation_type in RELATION_LABELS else "love"
    rel_label = RELATION_LABELS[rel_key]

    bazi_a = calc_bazi(
        birth_date=person_a["birth_date"],
        calendar=person_a.get("calendar") or "solar",
        is_leap_month=bool(person_a.get("is_leap_month", False)),
        birth_time=person_a.get("birth_time"),
        gender=person_a.get("gender"),
        birth_place=person_a.get("birth_place"),
    )
    bazi_b = calc_bazi(
        birth_date=person_b["birth_date"],
        calendar=person_b.get("calendar") or "solar",
        is_leap_month=bool(person_b.get("is_leap_month", False)),
        birth_time=person_b.get("birth_time"),
        gender=person_b.get("gender"),
        birth_place=person_b.get("birth_place"),
    )

    astro_a = calc_astrology(
        birth_date=bazi_a["solar"],
        birth_time=person_a.get("birth_time"),
        birth_place=person_a.get("birth_place"),
        enable_network_geocode=enable_network_geocode,
    )
    astro_b = calc_astrology(
        birth_date=bazi_b["solar"],
        birth_time=person_b.get("birth_time"),
        birth_place=person_b.get("birth_place"),
        enable_network_geocode=enable_network_geocode,
    )

    # --- 1. Bazi Cross-Chart Analysis ---
    dm_a, dz_a = bazi_a["bazi"]["day"][0], bazi_a["bazi"]["day"][1]
    dm_b, dz_b = bazi_b["bazi"]["day"][0], bazi_b["bazi"]["day"][1]
    yz_a, yz_b = bazi_a["bazi"]["year"][1], bazi_b["bazi"]["year"][1]

    bazi_highlights: list[dict[str, str]] = []
    bazi_harmony = 70
    bazi_complement = 68

    stem_he = GAN_WUHE.get(frozenset({dm_a, dm_b}))
    if stem_he:
        bazi_harmony += 14
        bazi_highlights.append({
            "kind": "harmony",
            "title": f"日主天干五合 · {dm_a}{dm_b}合",
            "detail": f"双方日主构成「{stem_he}」，天然易产生强烈吸引与默契牵引。",
        })
    elif dm_a == dm_b:
        bazi_harmony += 6
        bazi_highlights.append({
            "kind": "neutral",
            "title": f"日主同气 · 双{dm_a}比肩",
            "detail": "价值观与思维底座高度相近，容易一拍即合，相处时注意保留彼此自主空间。",
        })

    a_to_b = compute_ten_god(dm_a, dm_b)
    b_to_a = compute_ten_god(dm_b, dm_a)
    bazi_highlights.append({
        "kind": "neutral",
        "title": f"互为十神 · {a_to_b} / {b_to_a}",
        "detail": f"对方日主于你为「{a_to_b}」，你于对方为「{b_to_a}」，构成双方日常互动的核心角色基调。",
    })

    # Day Branch (Spouse / Intimacy palace) interaction
    if ZHI_LIUHE.get(dz_a) == dz_b:
        bazi_harmony += 12
        bazi_highlights.append({
            "kind": "harmony",
            "title": f"日支六合 · {dz_a}{dz_b}合",
            "detail": "日支（内在生活宫位）六合，生活步调与私下相处极具黏合度与温情。",
        })
    elif _same_sanhe(dz_a, dz_b):
        bazi_harmony += 9
        bazi_highlights.append({
            "kind": "harmony",
            "title": f"日支三合 · {dz_a}{dz_b}半合",
            "detail": "日支同气相求，目标方向与日常节奏契合顺畅。",
        })
    elif ZHI_CHONG.get(dz_a) == dz_b:
        bazi_harmony -= 10
        bazi_highlights.append({
            "kind": "tension",
            "title": f"日支六冲 · {dz_a}{dz_b}冲",
            "detail": "生活习惯或遇事反应容易出现正面碰撞，关键在于提前约定沟通边界，化碰撞为互相校准。",
        })
    elif ZHI_HAI.get(dz_a) == dz_b:
        bazi_harmony -= 6
        bazi_highlights.append({
            "kind": "tension",
            "title": f"日支相害 · {dz_a}{dz_b}穿",
            "detail": "容易在细微期待上产生隐性委屈，建议多把需求明说、少猜心思。",
        })

    # Year Branch (Zodiac / social background) interaction
    if ZHI_LIUHE.get(yz_a) == yz_b or _same_sanhe(yz_a, yz_b):
        bazi_harmony += 6
        bazi_highlights.append({
            "kind": "harmony",
            "title": f"年支相合 · {yz_a}{yz_b}相和",
            "detail": "双方成长背景与对外社交圈层兼容性高，容易获得彼此亲友或外部环境支持。",
        })
    elif ZHI_CHONG.get(yz_a) == yz_b:
        bazi_highlights.append({
            "kind": "tension",
            "title": f"年支相冲 · {yz_a}{yz_b}冲",
            "detail": "原生家庭习惯或外在观念存在反差，重在彼此尊重差异、独立经营二人世界或合作契约。",
        })

    # Five-Element Complementarity
    wx_a = bazi_a["wangshuai_inputs"]["wuxing_strength"]
    wx_b = bazi_b["wangshuai_inputs"]["wuxing_strength"]
    weak_a = min(wx_a, key=lambda k: wx_a[k])
    strong_a = max(wx_a, key=lambda k: wx_a[k])
    weak_b = min(wx_b, key=lambda k: wx_b[k])
    strong_b = max(wx_b, key=lambda k: wx_b[k])

    comp_notes: list[str] = []
    if wx_b[weak_a] >= 1.5:
        bazi_complement += 12
        comp_notes.append(f"乙方「{weak_a}」气充沛，恰好补足甲方偏弱的「{weak_a}」能量")
    if wx_a[weak_b] >= 1.5:
        bazi_complement += 12
        comp_notes.append(f"甲方「{weak_b}」气丰厚，可有效滋养乙方偏弱的「{weak_b}」")
    if not comp_notes:
        comp_notes.append(f"甲方以「{strong_a}」为长、乙方以「{strong_b}」为长，各展所长重在后天分工配合")

    # --- 2. Western Astrology Synastry Aspects ---
    pa = astro_a.get("planets") or {}
    pb = astro_b.get("planets") or {}
    syn_aspects: list[dict[str, Any]] = []
    emotion_score = 70
    tension_count = 0
    harmony_count = 0

    for ka, label_a in PLANET_CN.items():
        lon_a = (pa.get(ka) or {}).get("lon")
        if lon_a is None:
            continue
        for kb, label_b in PLANET_CN.items():
            lon_b = (pb.get(kb) or {}).get("lon")
            if lon_b is None:
                continue
            diff = _angular_diff(float(lon_a), float(lon_b))
            for asp_name, angle, max_orb, polarity in ASPECT_DEFS:
                orb = abs(diff - angle)
                if orb <= max_orb:
                    is_personal = ka in {"Sun", "Moon", "Venus", "Mars"} and kb in {"Sun", "Moon", "Venus", "Mars"}
                    eff_pol = polarity
                    if polarity == "neutral":
                        eff_pol = "tension" if "Saturn" in {ka, kb} else "harmony"
                    if eff_pol == "harmony":
                        harmony_count += 1
                        if is_personal:
                            emotion_score += 5
                    else:
                        tension_count += 1
                        if is_personal:
                            emotion_score -= 3
                    syn_aspects.append({
                        "planet_a": label_a,
                        "planet_b": label_b,
                        "aspect": asp_name,
                        "orb": round(orb, 2),
                        "polarity": eff_pol,
                        "is_personal": is_personal,
                    })
                    break

    syn_aspects.sort(key=lambda x: (not x["is_personal"], x["orb"]))
    harmony_aspects = [a for a in syn_aspects if a["polarity"] == "harmony"][:8]
    tension_aspects = [a for a in syn_aspects if a["polarity"] == "tension"][:6]

    bazi_harmony = max(42, min(96, bazi_harmony))
    bazi_complement = max(45, min(96, bazi_complement))
    emotion_score = max(45, min(96, emotion_score))
    growth_tension = max(35, min(92, 50 + tension_count * 5 - harmony_count * 2))
    overall = round(bazi_harmony * 0.38 + emotion_score * 0.32 + bazi_complement * 0.30)

    return {
        "relation_type": rel_key,
        "relation_label": rel_label,
        "overall_score": overall,
        "dimensions": [
            {"label": "默契共鸣", "score": bazi_harmony, "desc": "干支契合度与思维同频度"},
            {"label": "情感互动", "score": emotion_score, "desc": "西洋占星日月金火比较相位"},
            {"label": "现实互补", "score": bazi_complement, "desc": "双方五行强弱与资源互补"},
            {"label": "成长张力", "score": growth_tension, "desc": "差异磨合与互相激发的张力指数"},
        ],
        "person_a": {
            "name": person_a.get("name") or "甲方",
            "solar": bazi_a["solar"],
            "bazi": bazi_a["bazi"],
            "wuxing": wx_a,
            "astro_summary": astro_a.get("summary") or {},
        },
        "person_b": {
            "name": person_b.get("name") or "乙方",
            "solar": bazi_b["solar"],
            "bazi": bazi_b["bazi"],
            "wuxing": wx_b,
            "astro_summary": astro_b.get("summary") or {},
        },
        "bazi_highlights": bazi_highlights,
        "complement_notes": comp_notes,
        "astro_harmony_aspects": harmony_aspects,
        "astro_tension_aspects": tension_aspects,
    }
