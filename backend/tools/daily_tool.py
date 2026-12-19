"""Read-Only Daily & Weekly Personal Fortune Engine (每日日签与周运推演).

Computes deterministic, transparent daily & 7-day trend guidance by combining:
1. Real Chinese calendar Gan-Zhi, Huangli Yi/Ji, Jianchu, Tianshen, Positions & Shichen (`lunar-python`).
2. Exact Ten-God (`流日十神`) relationship between the day's stem and the user's natal Day Master.
3. Mechanical natal branch interactions (六合 / 三合 / 六冲) and Five-Element balance.
4. Real Western Astrology daily transits & Moon Phase elongation (`PyMeeus`).
"""

from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_zhanshi")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import almanac as _legacy_almanac  # type: ignore[import-not-found]

from backend.ontology.rules import ZHI_CHONG, evaluate_almanac_bazi_conflicts
from backend.tools.astro_tool import calc_astrology
from backend.tools.bazi_tool import (
    GAN_WUXING,
    GAN_YINYANG,
    WUXING_KE,
    WUXING_SHENG,
    ZHI_WUXING,
    compute_ten_god,
)
from backend.tools.fortune_tool import calc_astro_fortune

ZHI_LIUHE = {
    "子": "丑", "丑": "子", "寅": "亥", "亥": "寅",
    "卯": "戌", "戌": "卯", "辰": "酉", "酉": "辰",
    "巳": "申", "申": "巳", "午": "未", "未": "午",
}
ZHI_SANHE_GROUPS = ({"申", "子", "辰"}, {"寅", "午", "戌"}, {"巳", "酉", "丑"}, {"亥", "卯", "未"})

TEN_GOD_ARCHETYPES: dict[str, dict[str, Any]] = {
    "正印": {
        "day_title": "学习日",
        "tagline": "沉心汲取 · 贵人护持",
        "summary": "今日印星生扶，思维沉淀且富有同理心，适合复盘规划、深度阅读、向资深前辈请教或打磨长期方案。",
        "suggest": [
            "安排 1–2 小时不受打扰的深度阅读、学习或梳理知识笔记",
            "主动向有经验的师长、同事请教卡点，容易获得建设性点拨",
            "整理工作台或个人计划表，用清晰秩序稳住节奏",
        ],
        "avoid": [
            "避免思虑过重导致行动拖延，想法成熟即可先迈出第一步",
            "避免在情绪低落时过度消耗精力迎合他人期待",
            "不宜临时仓促做高杠杆或缺乏调研的重大拍板",
        ],
    },
    "偏印": {
        "day_title": "洞察日",
        "tagline": "独立深思 · 灵感破壁",
        "summary": "今日偏印透显，直觉敏锐、善于捕捉表象背后的关键规律，适合独立钻研难题、跨界思考与静心独处。",
        "suggest": [
            "把反复琢磨的复杂问题画成结构图，容易找到非传统切入点",
            "留出独处放空时间，散步或听轻音乐有助于灵感自然浮现",
            "适合研究专业小众领域、调试细节或做深度内容创作",
        ],
        "avoid": [
            "避免过度揣测他人言外之意，重要信息以直接沟通为准",
            "避免长时间闷在密闭压抑空间，记得起身活动透气",
            "不宜因追求极致完美而卡死项目交付节点",
        ],
    },
    "比肩": {
        "day_title": "协作日",
        "tagline": "平等并进 · 笃定立场",
        "summary": "今日比肩助力，自主意识清晰、行动力稳健，适合推进自己主导的任务、与志同道合的伙伴平等分工合作。",
        "suggest": [
            "明确今日最核心的 1–2 件主线任务，亲手推进拿结果",
            "与同辈伙伴坦诚对齐目标与边界，借力协作效率更高",
            "适当进行户外快走或力量锻炼，释放充沛的自主能量",
        ],
        "avoid": [
            "讨论分歧时避免固执己见，先倾听对方核心诉求再表态",
            "涉及共同支出或权责划分时，避免含糊其辞",
            "避免盲目与他人攀比进度，守住自己的节奏即可",
        ],
    },
    "劫财": {
        "day_title": "破局日",
        "tagline": "积极社交 · 警惕冲动",
        "summary": "今日劫财活跃，气场外放且富行动力，适合拓展人脉、活跃团队气氛、推进需要魄力的破冰事务，同时留意节流与情绪边界。",
        "suggest": [
            "主动约见合作伙伴或参与交流分享，容易碰撞出新资源",
            "把充沛干劲投入到拖延已久的实操难题，一鼓作气突破",
            "购物或签单前设置 10 分钟冷静确认，保持财务清晰",
        ],
        "avoid": [
            "避免情绪上头冲动消费、盲目跟风或轻率承诺兜底",
            "团队协作中注意分寸，避免无意抢话或越界介入他人职责",
            "避免熬夜透支体力，晚间宜早些收心静养",
        ],
    },
    "食神": {
        "day_title": "灵感日",
        "tagline": "从容表达 · 审美松弛",
        "summary": "今日食神吐秀，表达自然流畅、情绪舒展平和，非常适合内容创作、方案路演、审美探索与享受品质生活。",
        "suggest": [
            "把积累的想法输出为文章、演示稿或作品原型，表达颇具感染力",
            "与好友小聚或品尝一份清爽美食，在松弛感中恢复创造力",
            "用温和有趣的方式推进沟通谈判，更容易赢得对方好感",
        ],
        "avoid": [
            "避免过于安逸松懈而错过关键时间节点",
            "饮食宜清淡适度，避免因放松而过量摄入甜腻或熬夜",
            "面对严肃规则类事务，避免因随性而遗漏核对细节",
        ],
    },
    "伤官": {
        "day_title": "创造日",
        "tagline": "锋芒输出 · 留意分寸",
        "summary": "今日伤官灵动，创意与洞察力极强，善于打破陈规、提出亮眼解法；表达时多一分建设性语气，效果事半功倍。",
        "suggest": [
            "将精力集中在头脑风暴、产品设计、重构优化等创新型任务",
            "提反对意见时附带替代方案，把锐气转化为专业影响力",
            "穿戴简洁利落的服饰，有助于收敛发散思绪、提升专注",
        ],
        "avoid": [
            "沟通时避免言辞过于犀利或当众否定权威与同事",
            "避免同时开启太多新坑导致精力分散、虎头蛇尾",
            "情绪焦躁时先停顿三秒再回复消息，避免口舌误会",
        ],
    },
    "正财": {
        "day_title": "务实日",
        "tagline": "稳健推进 · 财禄积累",
        "summary": "今日正财当值，务实感与条理性在线，适合处理账务预算、推进交付落地、梳理长期资产与稳步推进常规工作。",
        "suggest": [
            "梳理待办清单并逐项收尾，把精力放在有明确产出的事项",
            "核对账单、合同条款或阶段性预算，查漏补缺很顺手",
            "保持规律作息与踏实步调，用稳定复利积累信任口碑",
        ],
        "avoid": [
            "避免因过度计较眼前微小得失而忽略长期合作价值",
            "避免参与不熟悉的高波动投机或未经核实的捷径承诺",
            "勿因事务繁杂而忽视身体发出的疲劳信号",
        ],
    },
    "偏财": {
        "day_title": "机遇日",
        "tagline": "视野开阔 · 灵活拓展",
        "summary": "今日偏财流转，商业敏锐度与信息捕捉力提升，适合跨界交流、发掘潜在合作机会、灵活调度资源。",
        "suggest": [
            "多关注行业动态与外部反馈，可能发现意料之外的切入点",
            "适合商务洽谈、资源撮合或向外界大方展示你的核心能力",
            "对重要合作保留书面备忘，兼顾灵活度与执行确定性",
        ],
        "avoid": [
            "避免贪多求快、在未经核验前轻信口头画饼",
            "避免精力过度外散，下班前记得回顾今日核心收获",
            "娱乐或社交开销提前定好上限，守住财务舒适区",
        ],
    },
    "正官": {
        "day_title": "秩序日",
        "tagline": "履约担当 · 规范晋升",
        "summary": "今日正官端方，责任感与专业度凸显，适合正式汇报、重要签约、制度推进、考评面试与建立长期信用。",
        "suggest": [
            "穿着剪裁得体、大方整洁的服饰，增强专业气场与信任感",
            "按优先级推进关键汇报、审批或对外承诺事项，准时交付",
            "在团队中主动承担协调与收口职责，易获上级与伙伴认可",
        ],
        "avoid": [
            "避免过度追求体面而把所有压力独自硬扛，学会合理求助",
            "处理复杂人际时避免过于僵硬死板，保留适度弹性",
            "切忌违反流程规范或临时爽约，守信是今日最大加分项",
        ],
    },
    "七杀": {
        "day_title": "攻坚日",
        "tagline": "果敢抗压 · 转化突破",
        "summary": "今日七杀临日，节奏偏紧凑、挑战感增强，正是化压力为执行力、快刀斩乱麻解决硬骨头问题的好窗口。",
        "suggest": [
            "挑出最棘手的一项核心难点集中攻克，完成后成就感极强",
            "遇突发变动先冷静拆解优先级，用策略与工具化解焦虑",
            "晚间适合拉伸、泡脚或冥想，帮助紧绷的神经彻底放松",
        ],
        "avoid": [
            "避免硬碰硬式争执或情绪化下最后通牒，以柔克刚更占优",
            "避免把日程排得密不透风，务必预留 20% 应急缓冲时间",
            "注意劳逸结合，避免高强度连轴转导致头痛或睡眠变浅",
        ],
    },
}

WUXING_LUCKY_COLOR: dict[str, dict[str, str]] = {
    "木": {"name": "松翠 · 竹青", "hex": "#2a7f62", "tip": "舒展生机、柔和心绪"},
    "火": {"name": "朱砂 · 暖杏", "hex": "#c8553d", "tip": "提振活力、增强表达"},
    "土": {"name": "暖赭 · 米驼", "hex": "#b07d2b", "tip": "沉稳笃定、守住根基"},
    "金": {"name": "月白 · 钛金", "hex": "#8c8273", "tip": "条理清晰、果断利落"},
    "水": {"name": "靛青 · 黛蓝", "hex": "#2b678f", "tip": "冷静洞察、润泽平衡"},
}

LUNAR_PHASES = [
    (0, 45, "新月", "播种意图、开启新周期的起点能量"),
    (45, 90, "眉月", "突破惯性、将想法付诸初步行动"),
    (90, 135, "上弦月", "面对节点抉择、果断调整执行方案"),
    (135, 180, "盈凸月", "打磨细节、优化流程与积蓄势能"),
    (180, 225, "满月", "成果显化与关系照见，宜复盘平衡"),
    (225, 270, "亏凸月", "分享经验、整理收获与传播理念"),
    (270, 315, "下弦月", "断舍离冗余事务，梳理内在秩序"),
    (315, 360, "残月", "静心休整、收尾沉淀与酝酿下一章"),
]


def _same_sanhe(z1: str, z2: str) -> bool:
    if not z1 or not z2 or z1 == z2:
        return False
    return any(z1 in grp and z2 in grp for grp in ZHI_SANHE_GROUPS)


def _lunar_phase_from_astro(astro_sky: dict[str, Any]) -> dict[str, str]:
    planets = astro_sky.get("planets") or {}
    sun_lon = (planets.get("Sun") or {}).get("lon")
    moon_lon = (planets.get("Moon") or {}).get("lon")
    moon_sign = (
        (astro_sky.get("summary") or {}).get("moon_sign")
        or (planets.get("Moon") or {}).get("sign_cn")
        or ""
    )
    if sun_lon is None or moon_lon is None:
        return {"name": "平稳月相", "moon_sign": moon_sign, "note": "顺应日常节律、张弛有度"}
    elong = (float(moon_lon) - float(sun_lon)) % 360.0
    for lo, hi, name, note in LUNAR_PHASES:
        if lo <= elong < hi:
            return {"name": name, "moon_sign": moon_sign, "elongation": f"{elong:.1f}°", "note": note}
    return {"name": "新月", "moon_sign": moon_sign, "elongation": f"{elong:.1f}°", "note": LUNAR_PHASES[0][3]}


def _weekday_zh(d: date) -> str:
    return ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][d.weekday()]


@lru_cache(maxsize=128)
def _cached_almanac_for_date(iso: str) -> dict[str, Any]:
    y, m, d = (int(x) for x in iso.split("-"))
    return _legacy_almanac.compute(date(y, m, d), None, None, want_cast=False)


@lru_cache(maxsize=128)
def _cached_sky_for_date(iso: str) -> dict[str, Any]:
    return calc_astrology(birth_date=iso, birth_time="12:00", birth_place=None, enable_network_geocode=False)


def calc_daily_fortune(
    *,
    target_date: str | None = None,
    bazi_chart: dict[str, Any] | None = None,
    astro_chart: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a complete, transparent, deterministic daily fortune snapshot."""
    if target_date:
        parts = target_date.strip().split("-")
        g = date(int(parts[0]), int(parts[1]), int(parts[2]))
    else:
        g = date.today()
    iso = g.isoformat()

    alm = _cached_almanac_for_date(iso)
    day_gz = alm["bazi_of_day"]["day"]
    day_gan, day_zhi = day_gz[0], day_gz[1]
    day_gan_wx = GAN_WUXING[day_gan]
    day_zhi_wx = ZHI_WUXING[day_zhi]

    # Determine Ten God & balancing element
    natal_bazi = (bazi_chart or {}).get("bazi") or {}
    natal_day_gz = natal_bazi.get("day") or ""
    natal_dm = natal_day_gz[0] if natal_day_gz else ""
    natal_day_zhi = natal_day_gz[1] if len(natal_day_gz) >= 2 else ""

    if natal_dm:
        ten_god = compute_ten_god(natal_dm, day_gan)
    else:
        # Without natal chart, map day stem's natural polarity/element to a steady public archetype
        fallback_tg = {"木": "正印", "火": "食神", "土": "正财", "金": "正官", "水": "偏印"}
        ten_god = fallback_tg.get(day_gan_wx, "正印")

    archetype = TEN_GOD_ARCHETYPES[ten_god]

    # Deterministic score calculation (transparent breakdown)
    base, lower, upper = 68, 38, 96
    items: list[dict[str, Any]] = []
    score_factors: list[str] = []

    def adjust(delta: int, label: str, reason: str, legacy: str) -> None:
        items.append({"label": label, "reason": reason, "delta": delta})
        score_factors.append(legacy.format(points=f"{delta:+d}"))

    deity = alm["tianshen"]["name"]
    if alm["tianshen"]["luck"] == "吉":
        adjust(9, f"值神 · {deity}", f"{deity}属于黄道值神", f"值神{deity}（黄道吉日 {{points}}）")
    else:
        adjust(-5, f"值神 · {deity}", f"{deity}属于黑道值神", f"值神{deity}（黑道宜稳 {{points}}）")

    zx = alm["zhixing"]
    if zx in {"成", "开", "定", "除", "执"}:
        adjust(7, f"建除 · {zx}日", "成、开、定、除、执日计入加分", f"建除{zx}日顺遂 ({{points}})")
    elif zx in {"破", "闭"}:
        adjust(-10, f"建除 · {zx}日", "破日、闭日计入减分", f"建除{zx}日宜慎 ({{points}})")

    assessment = evaluate_almanac_bazi_conflicts(almanac=alm, bazi=bazi_chart, activity=None, weather=None)
    conflicts = assessment.get("conflicts") or []
    vetoes = assessment.get("vetoes") or []
    if conflicts:
        clash_names = {"zodiac_day_clash": "生肖", "zodiac_hour_clash": "生肖",
                       "day_pillar_clash": "日支", "month_pillar_clash": "月支"}
        clashes = "、".join(dict.fromkeys(clash_names.get(c["type"], "地支") for c in conflicts))
        adjust(-12, "地支 · 相冲", f"与本命{clashes}相冲，冲克只扣一次", "流日与本命地支有冲克 ({points})")
    elif natal_day_zhi and ZHI_LIUHE.get(day_zhi) == natal_day_zhi:
        adjust(10, "地支 · 六合", f"流日「{day_zhi}」与本命日支「{natal_day_zhi}」为六合",
               f"流日「{day_zhi}」与日支「{natal_day_zhi}」六合 ({{points}})")
    elif natal_day_zhi and _same_sanhe(day_zhi, natal_day_zhi):
        adjust(7, "地支 · 半合", f"流日「{day_zhi}」与本命日支「{natal_day_zhi}」同属一组三合",
               f"流日「{day_zhi}」与日支「{natal_day_zhi}」半合 ({{points}})")

    # Five-element balancing check
    wx_strength = ((bazi_chart or {}).get("wangshuai_inputs") or {}).get("wuxing_strength") or {}
    if wx_strength:
        weakest_wx = min(wx_strength, key=lambda k: wx_strength[k])
        if day_gan_wx == weakest_wx or day_zhi_wx == weakest_wx:
            adjust(8, "五行 · 补益", f"流日「{day_gz}」含命盘中偏弱的「{weakest_wx}」",
                   f"流日干支补益命局偏弱五行「{weakest_wx}」 ({{points}})")
        lucky_wx = weakest_wx
    else:
        # Public mode: recommend the element that harmonizes / flows from today's stem
        lucky_wx = WUXING_SHENG.get(day_gan_wx, "木")

    score = max(lower, min(upper, base + sum(item["delta"] for item in items)))

    # Build actionable suggestions & cautions
    suggest = list(archetype["suggest"])
    avoid = list(archetype["avoid"])
    yi_top = (alm.get("yi") or [])[:4]
    ji_top = (alm.get("ji") or [])[:4]
    if conflicts:
        avoid[0] = f"{conflicts[0]['detail']}；重要谈判、搬迁或远行宜提前留足缓冲。"
    if yi_top:
        suggest[2] = f"传统黄历今日所宜参考：{'、'.join(yi_top)}，顺势推进相应安排。"

    # Lucky widgets (all grounded in Wu Xing & real Huangli positions/hours)
    color_info = WUXING_LUCKY_COLOR[lucky_wx]
    pos = alm.get("positions") or {}
    ausp_hours = alm.get("auspicious_hours") or []
    daytime_good = [h for h in ausp_hours if 4 <= h["index"] <= 10] or ausp_hours
    good_hours_text = " · ".join(f"{h['shichen']}({h['hour_range']})" for h in daytime_good[:2]) or "参考十三时辰"

    # Astrology daily sky & transit energy bars (LRU-cached per date)
    astro_sky = _cached_sky_for_date(iso)
    lunar_phase = _lunar_phase_from_astro(astro_sky)
    astro_daily: dict[str, Any] = {
        "sun_sign": (astro_sky.get("summary") or {}).get("sun_sign", ""),
        "moon_sign": lunar_phase["moon_sign"],
        "lunar_phase": lunar_phase,
        "top_aspects": [],
        "energy_bars": [
            {"label": "思辨沟通", "score": 72},
            {"label": "情感人际", "score": 70},
            {"label": "行动推进", "score": 68},
            {"label": "务实收获", "score": 74},
        ],
    }

    if astro_chart and astro_chart.get("planets"):
        try:
            af = calc_astro_fortune(
                astro_chart=astro_chart,
                target_date=iso,
                target_time="12:00",
                tz_name="Asia/Shanghai",
                include_solar_arc=False,
            )
            hits = (af.get("top_aspects") or [])[:6]
            astro_daily["top_aspects"] = hits
            # Adjust 4 dimension bars deterministically from real active transit aspects
            dim_scores = {"思辨沟通": 70, "情感人际": 70, "行动推进": 70, "务实收获": 70}
            for h in hits:
                asp = str(h.get("aspect") or "")
                delta = 10 if any(k in asp for k in ("拱", "六合", "Trine", "Sextile")) else (-8 if any(k in asp for k in ("刑", "冲", "Square", "Opposition")) else 5)
                p = h.get("a") or ""
                if p in {"Mercury", "Uranus"}:
                    dim_scores["思辨沟通"] += delta
                elif p in {"Venus", "Moon", "Neptune"}:
                    dim_scores["情感人际"] += delta
                elif p in {"Mars", "Sun", "Pluto"}:
                    dim_scores["行动推进"] += delta
                elif p in {"Jupiter", "Saturn"}:
                    dim_scores["务实收获"] += delta
            astro_daily["energy_bars"] = [
                {"label": k, "score": max(38, min(95, v))} for k, v in dim_scores.items()
            ]
        except Exception:
            pass

    # 7-day ribbon metadata centered around yesterday .. +5 days
    today_d = date.today()
    ribbon = []
    for offset in range(-1, 6):
        rd = today_d + timedelta(days=offset)
        ribbon.append({
            "date": rd.isoformat(),
            "weekday": "今天" if offset == 0 else ("昨天" if offset == -1 else _weekday_zh(rd)),
            "short_md": f"{rd.month:02d}/{rd.day:02d}",
            "is_today": offset == 0,
            "is_selected": rd == g,
        })

    return {
        "date": iso,
        "weekday": _weekday_zh(g),
        "lunar_label": alm["lunar"]["label"],
        "day_ganzhi": day_gz,
        "month_ganzhi": alm["bazi_of_day"]["month"],
        "year_ganzhi": alm["bazi_of_day"]["year"],
        "day_wuxing": f"{day_gan_wx}{day_zhi_wx}",
        "has_natal": bool(natal_dm),
        "ten_god": ten_god,
        "day_title": archetype["day_title"],
        "tagline": archetype["tagline"],
        "score": score,
        "score_breakdown": {"base": base, "min": lower, "max": upper, "items": items},
        "score_factors": score_factors,
        "summary": archetype["summary"],
        "suggest": suggest,
        "avoid": avoid,
        "lucky": {
            "wuxing": lucky_wx,
            "color_name": color_info["name"],
            "color_hex": color_info["hex"],
            "color_tip": color_info["tip"],
            "directions": f"喜神{pos.get('xi', '—')} · 财神{pos.get('cai', '—')}",
            "fu_direction": pos.get("fu", "—"),
            "auspicious_hours": good_hours_text,
        },
        "almanac_brief": {
            "zhixing": alm["zhixing"],
            "tianshen": alm["tianshen"],
            "chong": alm["chong"],
            "yi": alm["yi"][:10],
            "ji": alm["ji"][:10],
            "conflicts": conflicts,
            "vetoes": vetoes,
            "jieqi": alm["jieqi"],
            "pengzu": alm["pengzu"],
        },
        "astro_daily": astro_daily,
        "ribbon": ribbon,
    }


def calc_weekly_fortune(
    *,
    start_date: str | None = None,
    bazi_chart: dict[str, Any] | None = None,
    astro_chart: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a 7-day trend curve and highlights (fully open, zero paywall)."""
    if start_date:
        parts = start_date.strip().split("-")
        base = date(int(parts[0]), int(parts[1]), int(parts[2]))
    else:
        base = date.today()

    days = []
    for i in range(7):
        d = base + timedelta(days=i)
        snap = calc_daily_fortune(target_date=d.isoformat(), bazi_chart=bazi_chart, astro_chart=None)
        days.append({
            "date": snap["date"],
            "short_md": f"{d.month:02d}/{d.day:02d}",
            "weekday": "今天" if d == date.today() else _weekday_zh(d),
            "day_ganzhi": snap["day_ganzhi"],
            "ten_god": snap["ten_god"],
            "day_title": snap["day_title"],
            "score": snap["score"],
            "zhixing": snap["almanac_brief"]["zhixing"],
            "has_conflict": bool(snap["almanac_brief"]["conflicts"]),
        })

    best_day = max(days, key=lambda x: x["score"])
    caution_day = min(days, key=lambda x: x["score"])
    avg_score = round(sum(x["score"] for x in days) / len(days))

    return {
        "start_date": days[0]["date"],
        "end_date": days[-1]["date"],
        "avg_score": avg_score,
        "best_day": best_day,
        "caution_day": caution_day,
        "days": days,
        "weekly_summary": (
            f"未来七日整体能量均值 {avg_score} 分，高光窗口落在 {best_day['short_md']}（{best_day['day_title']} · {best_day['score']}分），"
            f"适合安排关键推进或重要会面；{caution_day['short_md']}（{caution_day['day_title']} · {caution_day['score']}分）节奏偏慎，宜收尾复盘、留足余量。"
        ),
    }
