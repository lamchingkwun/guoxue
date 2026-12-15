"""Read-Only Ziwei Doushu (紫微斗数十二宫) Deterministic Chart & Birth-Hour Calibration Engine.

Implements standard Zhongzhou / Sanhe school rules deterministically from `lunar-python`:
- Ming Palace (命宫): start at Yin(寅), forward to lunar month, backward to birth shichen
- Shen Palace (身宫): start at Yin(寅), forward to lunar month, forward to birth shichen
- 12 Palaces counter-clockwise from Ming Palace
- Five-Element Bureau (五行局: 水二/木三/金四/土五/火六) via Ming Palace stem+branch NaYin
- Exact placement of all 14 Major Stars (紫微系 6 星 + 天府系 8 星)
- Natal Year SiHua (生年四化: 化禄/化权/化科/化忌)
- Tri-Fang-Si-Zheng (三方四正) palace relation index for interactive highlighting
- Plain-language interpretation of every palace & star + Birth-Hour Calibration helper
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Any

_VENDOR_DIR = str(Path(__file__).resolve().parent / "vendor")
if _VENDOR_DIR not in sys.path:
    sys.path.insert(0, _VENDOR_DIR)

from lunar_python import Lunar, LunarYear, Solar  # type: ignore[import-not-found]

ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]

PALACE_NAMES = [
    "命宫", "兄弟宫", "夫妻宫", "子女宫", "财帛宫", "疾厄宫",
    "迁移宫", "交友宫", "官禄宫", "田宅宫", "福德宫", "父母宫",
]

PALACE_PLAIN_DESC = {
    "命宫": "核心性格底色、处事气场与人生主轴",
    "兄弟宫": "同辈协作关系、平级伙伴与手足情谊",
    "夫妻宫": "亲密关系期待、伴侣互动模式与婚姻相处节奏",
    "子女宫": "创造力输出、晚辈缘分与合作延续",
    "财帛宫": "赚钱方式、理财观念与现金流节奏",
    "疾厄宫": "身心承压模式、作息薄弱点与精力管理",
    "迁移宫": "外出发展机遇、第一印象与社交适应力",
    "交友宫": "朋友圈层、人脉助力与团队协作氛围",
    "官禄宫": "事业赛道、职场晋升模式与做事风格",
    "田宅宫": "居住环境归属感、家庭资产沉淀与安稳根基",
    "福德宫": "精神滋养来源、情绪舒缓方式与内在幸福感",
    "父母宫": "与长辈/上级的相处风格、文书规则与早期家庭影响",
}

# Five-Tiger Escape (五虎遁): Year Stem -> Stem of Yin(寅) palace
WUHUDUN_YIN_GAN = {
    "甲": 2, "己": 2,  # 丙寅
    "乙": 4, "庚": 4,  # 戊寅
    "丙": 6, "辛": 6,  # 庚寅
    "丁": 8, "壬": 8,  # 壬寅
    "戊": 0, "癸": 0,  # 甲寅
}

# Standard NaYin element -> Ziwei Bureau number
NAYIN_WUXING_MAP = {
    "甲子": "金", "乙丑": "金", "丙寅": "火", "丁卯": "火", "戊辰": "木", "己巳": "木",
    "庚午": "土", "辛未": "土", "壬申": "金", "癸酉": "金", "甲戌": "火", "乙亥": "火",
    "丙子": "水", "丁丑": "水", "戊寅": "土", "己卯": "土", "庚辰": "金", "辛巳": "金",
    "壬午": "木", "癸未": "木", "甲申": "水", "乙酉": "水", "丙戌": "土", "丁亥": "土",
    "戊子": "火", "己丑": "火", "庚寅": "木", "辛卯": "木", "壬辰": "水", "癸巳": "水",
    "甲午": "金", "乙未": "金", "丙申": "火", "丁酉": "火", "戊戌": "木", "己亥": "木",
    "庚子": "土", "辛丑": "土", "壬寅": "金", "癸卯": "金", "甲辰": "火", "乙巳": "火",
    "丙午": "水", "丁未": "水", "戊申": "土", "己酉": "土", "庚戌": "金", "辛亥": "金",
    "壬子": "木", "癸丑": "木", "甲寅": "水", "乙卯": "水", "丙辰": "土", "丁巳": "土",
    "戊午": "火", "己未": "火", "庚申": "木", "辛酉": "木", "壬戌": "水", "癸亥": "水",
}

BUREAU_BY_WUXING = {
    "水": (2, "水二局"),
    "木": (3, "木三局"),
    "金": (4, "金四局"),
    "土": (5, "土五局"),
    "火": (6, "火六局"),
}

# Standard Zhongzhou Year Stem SiHua (禄, 权, 科, 忌)
SIHUA_BY_YEAR_GAN: dict[str, tuple[str, str, str, str]] = {
    "甲": ("廉贞", "破军", "武曲", "太阳"),
    "乙": ("天机", "天梁", "紫微", "太阴"),
    "丙": ("天同", "天机", "文昌", "廉贞"),
    "丁": ("太阴", "天同", "天机", "巨门"),
    "戊": ("贪狼", "太阴", "右弼", "天机"),
    "己": ("武曲", "贪狼", "天梁", "文曲"),
    "庚": ("太阳", "武曲", "太阴", "天同"),
    "辛": ("巨门", "太阳", "文曲", "文昌"),
    "壬": ("天梁", "紫微", "左辅", "武曲"),
    "癸": ("破军", "巨门", "太阴", "贪狼"),
}

STAR_PLAIN_TRAITS: dict[str, dict[str, str]] = {
    "紫微": {"archetype": "统筹掌舵者", "plain": "自带大局观与自尊心，擅长统筹协调与拿主意，需要被尊重与信任。"},
    "天机": {"archetype": "灵动谋略家", "plain": "思维敏捷、点子多、学习吸收极快，留意想太多导致决策犹豫。"},
    "太阳": {"archetype": "热忱发光体", "plain": "光明坦荡、乐于助人、表达有感染力，习惯照顾他人，记得别过度消耗自己。"},
    "武曲": {"archetype": "务实执行者", "plain": "果断干练、讲求结果与效率、对财务与规则敏感，略偏刚直务实。"},
    "天同": {"archetype": "温和享乐派", "plain": "亲和力强、重情绪体验与生活品质，擅长缓和矛盾，适合在松弛氛围下发挥。"},
    "廉贞": {"archetype": "深情变革者", "plain": "爱憎分明、极具审美与公关张力，工作专注度高，情绪上需要清晰出口。"},
    "天府": {"archetype": "稳健守成者", "plain": "沉稳宽厚、擅长资源盘点与风险控制，给人安全感，偏重稳扎稳打。"},
    "太阴": {"archetype": "细腻共情者", "plain": "内心敏感温柔、重美学与细节、规划细腻，适合深度打磨与静心积累。"},
    "贪狼": {"archetype": "多才社交家", "plain": "好奇心强、多才多艺、极擅跨界社交与捕捉机会，留意分散精力。"},
    "巨门": {"archetype": "深度思辨者", "plain": "洞察力犀利、善表达与追问本质，适合专业顾问、研究或口才领域，留意语气柔和。"},
    "天相": {"archetype": "优雅协调者", "plain": "重公平体面、讲原则又顾全大局，是极佳的团队润滑剂与副手搭档。"},
    "天梁": {"archetype": "庇荫导师型", "plain": "有责任感与长者风范，乐于照顾和指导他人，遇事沉着有底线。"},
    "七杀": {"archetype": "先锋破局者", "plain": "魄力十足、独立敢闯、抗压度高，适合开疆拓土与攻坚克难。"},
    "破军": {"archetype": "革新开创者", "plain": "不甘平庸、打破重建能力极强，行动力猛，重在把变革能量聚焦到长期目标。"},
}

SHICHEN_SLOTS = [
    {"zhi": "子", "label": "子时", "range": "23:00–00:59", "sample_time": "00:30", "idx": 0},
    {"zhi": "丑", "label": "丑时", "range": "01:00–02:59", "sample_time": "02:00", "idx": 1},
    {"zhi": "寅", "label": "寅时", "range": "03:00–04:59", "sample_time": "04:00", "idx": 2},
    {"zhi": "卯", "label": "卯时", "range": "05:00–06:59", "sample_time": "06:00", "idx": 3},
    {"zhi": "辰", "label": "辰时", "range": "07:00–08:59", "sample_time": "08:00", "idx": 4},
    {"zhi": "巳", "label": "巳时", "range": "09:00–10:59", "sample_time": "10:00", "idx": 5},
    {"zhi": "午", "label": "午时", "range": "11:00–12:59", "sample_time": "12:00", "idx": 6},
    {"zhi": "未", "label": "未时", "range": "13:00–14:59", "sample_time": "14:00", "idx": 7},
    {"zhi": "申", "label": "申时", "range": "15:00–16:59", "sample_time": "16:00", "idx": 8},
    {"zhi": "酉", "label": "酉时", "range": "17:00–18:59", "sample_time": "18:00", "idx": 9},
    {"zhi": "戌", "label": "戌时", "range": "19:00–20:59", "sample_time": "20:00", "idx": 10},
    {"zhi": "亥", "label": "亥时", "range": "21:00–22:59", "sample_time": "22:00", "idx": 11},
]


def _hour_to_shichen_idx(hour: int) -> int:
    if hour == 23 or hour == 0:
        return 0
    return (hour + 1) // 2


def _ziwei_branch_index(bureau: int, lunar_day: int) -> int:
    """Standard An-Ziwei formula returning branch index (0=子 .. 11=亥)."""
    rem = lunar_day % bureau
    if rem == 0:
        quot = lunar_day // bureau
        return (2 + quot - 1) % 12
    x = bureau - rem
    quot = (lunar_day + x) // bureau
    if x % 2 == 1:
        pos = (quot - x) % 12
    else:
        pos = (quot + x) % 12
    return (2 + pos - 1) % 12


def _palace_stem(year_gan: str, branch_idx: int) -> str:
    """Compute the heavenly stem of any palace branch using Five-Tiger Escape."""
    yin_stem_idx = WUHUDUN_YIN_GAN[year_gan]
    steps_from_yin = (branch_idx - 2) % 12
    return GAN[(yin_stem_idx + steps_from_yin) % 10]


def calc_ziwei(
    *,
    birth_date: str,
    calendar: str = "solar",
    is_leap_month: bool = False,
    birth_time: str | None = None,
    gender: str | None = None,
) -> dict[str, Any]:
    """Compute a complete deterministic 12-Palace Ziwei Doushu natal chart."""
    parts = birth_date.strip().split("-")
    if len(parts) != 3:
        raise ValueError(f"日期格式错误「{birth_date}」，需为 YYYY-MM-DD。")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])

    has_time = bool(birth_time)
    hour = 12
    minute = 0
    if birth_time:
        tp = birth_time.strip().split(":")
        hour, minute = int(tp[0]), int(tp[1])

    if calendar == "lunar":
        ly = LunarYear.fromYear(y)
        if is_leap_month and ly.getLeapMonth() != m:
            raise ValueError(f"农历 {y} 年没有闰{m}月。")
        lunar_in = Lunar.fromYmdHms(y, -m if is_leap_month else m, d, hour, minute, 0)
        solar = lunar_in.getSolar()
        lunar = solar.getLunar()
    else:
        date(y, m, d)
        solar = Solar.fromYmdHms(y, m, d, hour, minute, 0)
        lunar = solar.getLunar()

    # Lunar month (1..12; leap month uses abs(month)), lunar day (1..30)
    lunar_month = abs(lunar.getMonth())
    lunar_day = lunar.getDay()
    year_gan = lunar.getYearGan()
    year_zhi = lunar.getYearZhi()
    shichen_idx = _hour_to_shichen_idx(hour)

    # Ming Palace: Yin(2) + (month - 1) - shichen_idx
    ming_branch_idx = (2 + (lunar_month - 1) - shichen_idx) % 12
    # Shen Palace: Yin(2) + (month - 1) + shichen_idx
    shen_branch_idx = (2 + (lunar_month - 1) + shichen_idx) % 12

    # Five-Element Bureau from Ming Palace stem+branch NaYin
    ming_stem = _palace_stem(year_gan, ming_branch_idx)
    ming_gz = ming_stem + ZHI[ming_branch_idx]
    bureau_wx = NAYIN_WUXING_MAP.get(ming_gz, "土")
    bureau_num, bureau_name = BUREAU_BY_WUXING[bureau_wx]

    # Place 14 Major Stars
    ziwei_idx = _ziwei_branch_index(bureau_num, lunar_day)
    tianfu_idx = (4 - ziwei_idx) % 12

    star_positions: dict[int, list[str]] = {i: [] for i in range(12)}
    # Ziwei series (counter-clockwise)
    for star, offset in (
        ("紫微", 0), ("天机", -1), ("太阳", -3), ("武曲", -4), ("天同", -5), ("廉贞", -8),
    ):
        star_positions[(ziwei_idx + offset) % 12].append(star)

    # Tianfu series (clockwise)
    for star, offset in (
        ("天府", 0), ("太阴", 1), ("贪狼", 2), ("巨门", 3), ("天相", 4), ("天梁", 5), ("七杀", 6), ("破军", 10),
    ):
        star_positions[(tianfu_idx + offset) % 12].append(star)

    # Natal SiHua tags
    sihua_stars = SIHUA_BY_YEAR_GAN.get(year_gan, ("", "", "", ""))
    sihua_labels = ("化禄", "化权", "化科", "化忌")
    star_to_sihua = {st: lbl for st, lbl in zip(sihua_stars, sihua_labels) if st}

    # Build 12 palaces indexed by Earthly Branch (0=子 .. 11=亥)
    palaces_by_branch: list[dict[str, Any]] = []
    ming_stars: list[str] = []
    guanlu_stars: list[str] = []
    caibo_stars: list[str] = []
    fuqi_stars: list[str] = []

    for b_idx in range(12):
        # Palaces run counter-clockwise from Ming Palace
        p_offset = (ming_branch_idx - b_idx) % 12
        p_name = PALACE_NAMES[p_offset]
        p_stem = _palace_stem(year_gan, b_idx)
        stars_detail = []
        for s_name in star_positions[b_idx]:
            trait = STAR_PLAIN_TRAITS.get(s_name, {"archetype": s_name, "plain": ""})
            stars_detail.append({
                "name": s_name,
                "sihua": star_to_sihua.get(s_name, ""),
                "archetype": trait["archetype"],
                "plain": trait["plain"],
            })

        if p_name == "命宫":
            ming_stars = [s["name"] for s in stars_detail]
        elif p_name == "官禄宫":
            guanlu_stars = [s["name"] for s in stars_detail]
        elif p_name == "财帛宫":
            caibo_stars = [s["name"] for s in stars_detail]
        elif p_name == "夫妻宫":
            fuqi_stars = [s["name"] for s in stars_detail]

        # Tri-Fang-Si-Zheng branch indices (self, opposite, +4, +8)
        sanfang = [b_idx, (b_idx + 6) % 12, (b_idx + 4) % 12, (b_idx + 8) % 12]
        palaces_by_branch.append({
            "branch_idx": b_idx,
            "branch": ZHI[b_idx],
            "stem": p_stem,
            "ganzhi": p_stem + ZHI[b_idx],
            "palace_name": p_name,
            "is_ming": b_idx == ming_branch_idx,
            "is_shen": b_idx == shen_branch_idx,
            "stars": stars_detail,
            "sanfang_branches": sanfang,
            "plain_desc": PALACE_PLAIN_DESC[p_name],
        })

    # Borrow opposite palace stars note if Ming Palace has no major star (命无正曜)
    ming_opp = palaces_by_branch[(ming_branch_idx + 6) % 12]
    ming_summary = (
        "、".join(ming_stars)
        if ming_stars
        else f"命无正曜（借对宫迁移宫：{'、'.join(s['name'] for s in ming_opp['stars']) or '平稳'}）"
    )

    warnings = []
    if not has_time:
        warnings.append("未提供精确出生时辰，暂按午时（12:00）示意排盘；紫微十二宫高度依赖时辰，建议使用「时辰校准」辅助排查。")

    return {
        "system": "ziwei",
        "solar": f"{solar.getYear():04d}-{solar.getMonth():02d}-{solar.getDay():02d}",
        "lunar_label": lunar.toString(),
        "year_ganzhi": year_gan + year_zhi,
        "shichen": f"{ZHI[shichen_idx]}时",
        "has_time": has_time,
        "bureau": bureau_name,
        "bureau_num": bureau_num,
        "ming_branch": ZHI[ming_branch_idx],
        "shen_branch": ZHI[shen_branch_idx],
        "shen_palace_name": palaces_by_branch[shen_branch_idx]["palace_name"],
        "ming_stars": ming_stars,
        "ming_summary": ming_summary,
        "guanlu_stars": guanlu_stars,
        "caibo_stars": caibo_stars,
        "fuqi_stars": fuqi_stars,
        "sihua": [
            {"type": lbl, "star": st}
            for lbl, st in zip(sihua_labels, sihua_stars)
        ],
        "palaces": palaces_by_branch,
        "warnings": warnings,
    }


def calibrate_birth_hour(
    *,
    birth_date: str,
    calendar: str = "solar",
    is_leap_month: bool = False,
    gender: str | None = None,
    period: str = "morning",
) -> dict[str, Any]:
    """Generate 3–4 candidate Shichen charts for an approximate time window with plain-language traits."""
    period_map = {
        "dawn": [0, 1, 2],       # 凌晨 23:00-04:59
        "morning": [3, 4, 5],    # 上午 05:00-10:59
        "afternoon": [6, 7, 8],  # 下午 11:00-16:59
        "evening": [9, 10, 11],  # 晚间 17:00-22:59
    }
    idxs = period_map.get(period, [3, 4, 5])
    candidates = []
    for idx in idxs:
        slot = SHICHEN_SLOTS[idx]
        zw = calc_ziwei(
            birth_date=birth_date,
            calendar=calendar,
            is_leap_month=is_leap_month,
            birth_time=slot["sample_time"],
            gender=gender,
        )
        ming_palace = next(p for p in zw["palaces"] if p["is_ming"])
        opp_palace = zw["palaces"][(ming_palace["branch_idx"] + 6) % 12]
        eff_stars = ming_palace["stars"] or opp_palace["stars"]
        traits = [f"{s['name']}（{s['archetype']}）：{s['plain']}" for s in eff_stars[:2]]
        candidates.append({
            "shichen": slot["label"],
            "range": slot["range"],
            "sample_time": slot["sample_time"],
            "bureau": zw["bureau"],
            "ming_branch": zw["ming_branch"],
            "ming_summary": zw["ming_summary"],
            "shen_palace": zw["shen_palace_name"],
            "traits": traits or ["内在气质温和包容，处事偏向随环境灵活调整。"],
        })
    return {
        "period": period,
        "candidates": candidates,
        "disclaimer": "时辰辅助校准依据紫微命宫主星性格侧写做启发式对照，仅供民俗文化参考，核实出生证明仍是最准确的方式。",
    }


EVENT_CATEGORY_META: dict[str, dict[str, Any]] = {
    "career": {
        "label": "事业 / 升学突破",
        "palace": "官禄宫",
        "tengods": {"正官", "七杀", "正印", "食神"},
        "stars": {"紫微", "太阳", "武曲", "天府", "天相", "廉贞"},
    },
    "wealth": {
        "label": "财运 / 重要资源",
        "palace": "财帛宫",
        "tengods": {"正财", "偏财", "食神", "伤官"},
        "stars": {"武曲", "天府", "太阴", "禄存", "贪狼"},
    },
    "relationship": {
        "label": "情感 / 婚姻里程碑",
        "palace": "夫妻宫",
        "tengods": {"正财", "正官", "偏财", "食神"},
        "stars": {"贪狼", "天同", "太阴", "太阳", "廉贞", "天相"},
    },
    "relocation": {
        "label": "迁徙 / 跨城变动",
        "palace": "迁移宫",
        "tengods": {"偏印", "伤官", "七杀", "偏财"},
        "stars": {"天机", "太阳", "七杀", "破军", "巨门"},
    },
    "challenge": {
        "label": "压力 / 转型考验",
        "palace": "疾厄宫",
        "tengods": {"七杀", "伤官", "劫财", "偏印"},
        "stars": {"七杀", "破军", "巨门", "廉贞", "天梁"},
    },
}

_ZHI_CHONG_MAP = {
    "子": "午", "午": "子", "丑": "未", "未": "丑",
    "寅": "申", "申": "寅", "卯": "酉", "酉": "卯",
    "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳",
}
_ZHI_LIUHE_MAP = {
    "子": "丑", "丑": "子", "寅": "亥", "亥": "寅",
    "卯": "戌", "戌": "卯", "辰": "酉", "酉": "辰",
    "巳": "申", "申": "巳", "午": "未", "未": "午",
}
_BRANCHES_ORDER = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]


def calibrate_birth_hour_by_events(
    *,
    birth_date: str,
    calendar: str = "solar",
    is_leap_month: bool = False,
    gender: str | None = None,
    birth_place: str | None = None,
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """Rank all 12 Shichen by aligning Time Pillar + Ziwei Domain Palaces against user-supplied life milestones."""
    from lunar_python import Solar  # type: ignore[import-not-found]
    from backend.tools.bazi_tool import calc_bazi, compute_ten_god

    clean_events = [
        ev for ev in (events or [])
        if isinstance(ev, dict) and 1920 <= int(ev.get("year") or 0) <= 2100
    ][:5]
    if not clean_events:
        raise ValueError("请至少提供 1 件过去的人生关键事件年份（如升学、转折、感情或迁徙）。")

    # Pre-compute annual GanZhi for each milestone year
    parsed_events: list[dict[str, Any]] = []
    for ev in clean_events:
        yr = int(ev["year"])
        cat = str(ev.get("category") or "career")
        if cat not in EVENT_CATEGORY_META:
            cat = "career"
        gz = Solar.fromYmd(yr, 6, 15).getLunar().getYearInGanZhi()
        parsed_events.append({
            "year": yr,
            "category": cat,
            "cat_label": EVENT_CATEGORY_META[cat]["label"],
            "note": str(ev.get("note") or "").strip(),
            "year_ganzhi": gz,
            "year_gan": gz[0],
            "year_zhi": gz[1],
            "year_branch_idx": _BRANCHES_ORDER.index(gz[1]) if gz[1] in _BRANCHES_ORDER else 0,
        })

    ranked: list[dict[str, Any]] = []
    for slot_idx, slot in enumerate(SHICHEN_SLOTS):
        zw = calc_ziwei(
            birth_date=birth_date,
            calendar=calendar,
            is_leap_month=is_leap_month,
            birth_time=slot["sample_time"],
            gender=gender,
        )
        bz = calc_bazi(
            birth_date=birth_date,
            calendar=calendar,
            is_leap_month=is_leap_month,
            birth_time=slot["sample_time"],
            gender=gender,
            birth_place=birth_place,
        )
        time_pillar = str((bz.get("bazi") or {}).get("time") or "")
        day_pillar = str((bz.get("bazi") or {}).get("day") or "")
        time_gan = time_pillar[0] if len(time_pillar) >= 2 else ""
        time_zhi = time_pillar[1] if len(time_pillar) >= 2 else ""
        day_gan = day_pillar[0] if len(day_pillar) >= 1 else ""

        palaces_by_name = {p["palace_name"]: p for p in zw.get("palaces") or []}
        palaces_by_branch = {p["branch"]: p for p in zw.get("palaces") or []}

        total_score = 54.0
        reasons: list[str] = []

        for ev in parsed_events:
            meta = EVENT_CATEGORY_META[ev["category"]]
            ev_pts = 0.0
            ev_hits: list[str] = []

            # 1. Time Branch interaction with milestone annual branch (六合 / 相冲 / 伏吟)
            if time_zhi and ev["year_zhi"] == time_zhi:
                ev_pts += 9.5
                ev_hits.append(f"流年{ev['year_ganzhi']}与时支「{time_zhi}」同气共振")
            elif time_zhi and _ZHI_LIUHE_MAP.get(time_zhi) == ev["year_zhi"]:
                ev_pts += 10.5
                ev_hits.append(f"流年地支「{ev['year_zhi']}」与时支「{time_zhi}」六合引动")
            elif time_zhi and _ZHI_CHONG_MAP.get(time_zhi) == ev["year_zhi"]:
                bump = 11.5 if ev["category"] in ("relocation", "challenge", "career") else 7.5
                ev_pts += bump
                ev_hits.append(f"流年地支「{ev['year_zhi']}」与时支「{time_zhi}」相冲触发变动")

            # 2. Time Gan Ten-God alignment with life-domain archetype
            if day_gan and time_gan:
                tg_time = compute_ten_god(day_gan, time_gan)
                if tg_time in meta["tengods"]:
                    ev_pts += 6.5
                    ev_hits.append(f"时干透「{tg_time}」契合{meta['label']}象意")

            # 3. Ziwei Annual Palace activation + Domain Palace star resonance
            ann_palace = palaces_by_branch.get(ev["year_zhi"])
            dom_palace = palaces_by_name.get(meta["palace"])
            if ann_palace:
                ann_name = ann_palace.get("palace_name", "")
                if ann_name == meta["palace"]:
                    ev_pts += 12.0
                    ev_hits.append(f"{ev['year']}流年太岁直入紫微「{ann_name}」")
                elif dom_palace and abs(ann_palace["branch_idx"] - dom_palace["branch_idx"]) in (4, 6, 8):
                    ev_pts += 7.5
                    ev_hits.append(f"{ev['year']}流年三方四正会照「{meta['palace']}」")

            if dom_palace:
                star_names = {s["name"] for s in (dom_palace.get("stars") or [])}
                overlap = star_names & meta["stars"]
                if overlap:
                    ev_pts += min(7.0, 3.5 * len(overlap))
                    ev_hits.append(f"紫微{meta['palace']}坐「{'/'.join(sorted(overlap)[:2])}」")

            total_score += ev_pts / max(1, len(parsed_events)) * 1.35
            summary_hit = "；".join(ev_hits[:2]) if ev_hits else f"流年{ev['year_ganzhi']}走平顺过渡宫位"
            reasons.append(f"{ev['year']}（{ev['cat_label']}）：{summary_hit}")

        final_score = int(round(max(46, min(97, total_score))))
        ranked.append({
            "shichen_index": slot_idx,
            "shichen": slot["label"],
            "range": slot["range"],
            "sample_time": slot["sample_time"],
            "time_pillar": time_pillar,
            "bureau": zw["bureau"],
            "ming_branch": zw["ming_branch"],
            "ming_summary": zw["ming_summary"],
            "shen_palace": zw["shen_palace_name"],
            "confidence_score": final_score,
            "match_reasons": reasons,
        })

    ranked.sort(key=lambda x: x["confidence_score"], reverse=True)
    return {
        "event_count": len(parsed_events),
        "events": parsed_events,
        "top_candidates": ranked[:3],
        "all_candidates": ranked,
        "disclaimer": "大事反推时辰基于时柱地支引动与紫微十二宫三方四正会照做启发式评分，适合协助缩小候选范围，最终仍建议结合出生证明核实。",
    }
