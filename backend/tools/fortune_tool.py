"""Read-Only Tool 3: Bazi Dayun/Liunian & Western Astrology Transit/Solar-Arc Calculator.

Strictly enforces the ontology operational condition:
"先本命盘后行运" — requires a verified natal chart before computing fortune trends.
Provides deterministic calculations PLUS structured plain-language interpretations
for direct in-page reading (10-year Dayun themes, 4-dimension annual advice, and
per-aspect Western transit explanations).
"""

from __future__ import annotations

import sys
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_astro")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lunar_python import Solar  # type: ignore[import-not-found]
import solar_arc as _legacy_solar_arc  # type: ignore[import-not-found]
import transit as _legacy_transit  # type: ignore[import-not-found]

from backend.ontology.rules import ZHI_CHONG
from backend.tools.astro_tool import PLANET_CN_MAP, SIGN_CN_MAP
from backend.tools.bazi_tool import GAN_WUXING, WUXING_SHENG, ZHI_WUXING, compute_ten_god


class PreconditionError(ValueError):
    """Raised when operational precondition (e.g., natal chart required first) is not met."""


TENGOD_DECADE_GUIDE: dict[str, dict[str, Any]] = {
    "正印": {
        "theme": "沉淀蓄力与贵人提携期",
        "plain_desc": "这十年重心偏向学习进修、口碑沉淀、考证深造与稳固生活根基，往往更容易遇到赏识或托举你的长辈与平台。",
        "career": "适合深耕专业资质、进入规范化大平台或承担研究/顾问/教育类角色，先立口碑再扩规模。",
        "wealth": "偏稳健正薪与长期资产积累，不宜盲目追逐高波动短线投机。",
        "relationship": "渴望情绪安稳与彼此包容的关系，家庭归属感和精神默契明显升温。",
        "wellness": "注意别思虑过多或久坐乏力，规律作息与温和运动最能托住状态。",
    },
    "偏印": {
        "theme": "深度洞察与赛道转型期",
        "plain_desc": "这十年思维愈发敏锐独到，容易对冷门专精领域、跨界方法论或内在自我探索产生强烈兴趣，是从众走向差异化的十年。",
        "career": "适合打造小而精的不可替代壁垒（技术专家、策划、心理/文化/研发方向），避免陷入琐碎内耗。",
        "wealth": "适合凭独特专长或创意变现，合作投资务必把权责条款写清。",
        "relationship": "个人空间需求变大，主动向亲近的人表达真实感受能避免「冷处理」误解。",
        "wellness": "留意睡眠深浅与神经紧绷，睡前减少刷屏、多亲近自然与晒太阳。",
    },
    "比肩": {
        "theme": "自立筑底与伙伴共建期",
        "plain_desc": "这十年自我意识与行动力增强，渴望把主动权握在手里；同时同辈交流与合作变多，核心课题是立好边界、精选同频搭档。",
        "career": "适合靠过硬个人实力独立扛项目、拓展平级协作或从执行者迈向核心骨干。",
        "wealth": "收入随个人产出稳步提升，但人情往来与合伙分账需提前定好规则。",
        "relationship": "注重平等对话与互相尊重，少争一时输赢、多看共同目标会让关系更松弛。",
        "wellness": "精力充沛但容易硬扛，学会合理分工与及时松弦。",
    },
    "劫财": {
        "theme": "社交破冰与资源整合期",
        "plain_desc": "这十年外部互动高频、圈层快速拓展，机会常在人群与跨界链接中出现；关键是保持定力、守住现金流与节奏边界。",
        "career": "适合商务拓展、市场运营、团队带教或借势破局，拿主意前多做二次核对。",
        "wealth": "进账管道增多但开销与诱惑也多，建议把核心储蓄与日常流动资金分开管理。",
        "relationship": "人缘活跃、容易结识新朋友，亲密关系里更要多给伴侣清晰的安全感与陪伴。",
        "wellness": "应酬与情绪起伏偏多，定期留出独处放空的时间恢复元气。",
    },
    "食神": {
        "theme": "才华舒展与作品丰收期",
        "plain_desc": "这十年整体节奏相对从容舒展，审美、表达力与生活质感同步抬升，很适合把脑子里的好点子做成看得见的作品。",
        "career": "利于内容创作、产品打磨、设计策划、品牌服务或以口碑驱动的长期赛道。",
        "wealth": "靠才华与服务口碑自然带财，越专注提升交付品质，复利越明显。",
        "relationship": "氛围温和愉悦，共同探索美食、旅行或审美爱好能让感情迅速升温。",
        "wellness": "心态较放松，留意饮食节制与保持适度有氧运动。",
    },
    "伤官": {
        "theme": "锐意创新与突破跃迁期",
        "plain_desc": "这十年不甘按部就班，渴望打破旧框架、展示个人锋芒与创造力，常伴随着跳槽、转行、创业或个人品牌破圈。",
        "career": "极利于创新研发、表达演讲、自媒体、咨询或从零到一开新局；向上沟通注意柔和留余地。",
        "wealth": "创意与技术溢价空间大，但避免因一时意气仓促辞职或冲动消费。",
        "relationship": "对精神契合与才华欣赏要求高，沟通时先共情再提意见能少走弯路。",
        "wellness": "精力外放消耗快，注意护嗓护肝、避免熬夜过度亢奋。",
    },
    "正财": {
        "theme": "务实积累与稳步兑现期",
        "plain_desc": "这十年心态更加踏实落地，重视投入产出比、实际交付与家庭生活品质，是把前期努力一步步变现成稳定成果的十年。",
        "career": "适合在清晰目标下深耕本职、争取加薪晋升或打理现金流清晰的实业与服务。",
        "wealth": "正财主线清晰，记账规划、定投积累与主业深耕最容易看到扎实回报。",
        "relationship": "感情趋向务实长久，讨论生活规划、居住安家与责任分担更容易达成共识。",
        "wellness": "工作投入度高，记得把休息和体检也纳入日程计划。",
    },
    "偏财": {
        "theme": "商业嗅觉与跨界机遇期",
        "plain_desc": "这十年视野打开、对市场机会与人脉资源更敏锐，常出现副业、项目分红、跨界合作或出差拓展等灵活机缘。",
        "career": "适合业务开拓、资源撮合、商业化操盘或多元收入探索，重在挑准高胜率机会。",
        "wealth": "偏财与流动性机会增加，务必严控单笔风险敞口，见好就收落袋为安。",
        "relationship": "相处大方风趣、社交机会多，用心经营长期默契比一时新鲜感更珍贵。",
        "wellness": "奔波节奏加快，注意肠胃与作息规律。",
    },
    "正官": {
        "theme": "秩序进阶与职权认可期",
        "plain_desc": "这十年责任感与社会认同感显著增强，更容易进入规范体系、承担管理职责、获得职称/晋升或建立稳定社会形象。",
        "career": "适合竞聘管理岗、考公考编、承接重点标杆项目，用专业与信用赢得上级信任。",
        "wealth": "随职位与信用等级稳步抬升，合规透明的财务规划最稳妥。",
        "relationship": "偏重真诚与责任感，单身者易在职场、学习或熟人引荐中遇到靠谱对象。",
        "wellness": "责任压力变重，学会在工作之外彻底切换下班模式，放松肩颈与情绪。",
    },
    "七杀": {
        "theme": "攻坚破局与段位跃升期",
        "plain_desc": "这十年目标更高、外部节奏更快，看似压力与挑战加大，但也是最容易倒逼出爆发力、实现能力与身价跃迁的黄金磨砺期。",
        "career": "适合接手硬骨头项目、负责业务增长/变革或独立带队攻坚，先拆小目标再逐一拿下。",
        "wealth": "高挑战伴随高回报潜力，但要守住风险底线、避免盲目加杠杆。",
        "relationship": "情绪张力偏强，遇到压力别把工作焦躁带回家，坦诚求助反而更拉近距离。",
        "wellness": "重点管理压力激素与睡眠，力量训练或快走释放紧绷感效果极佳。",
    },
}

TRANSIT_PLANET_THEME = {
    "Saturn": ("土星（秩序与沉淀）", "带来现实检验、责任升级与长期结构搭建，虽感压力但能帮你打下牢靠地基"),
    "Jupiter": ("木星（扩张与机缘）", "放大视野、贵人助力与跨界机会，适合主动出击、学习进修与对外曝光"),
    "Uranus": ("天王星（革新与突破）", "触发跳脱常规的想法与突发转折，鼓励你更新工作方式与思维框架"),
    "Neptune": ("海王星（灵感与直觉）", "增强共情、艺术审美与精神向往，落地决策时记得多核对客观细节"),
    "Pluto": ("冥王星（重塑与深潜）", "推动深层自我蜕变与旧模式清理，适合断舍离并聚焦真正核心的长期目标"),
    "Mars": ("火星（行动与推进）", "点燃执行魄力与冲劲，注意控制急躁情绪、把能量投向具体任务"),
    "Sun": ("太阳（聚焦与点亮）", "把近期注意力与个人存在感聚焦到该领域，适合主动表达与展示"),
    "Venus": ("金星（和谐与关系）", "柔化人际氛围、提升审美与合作顺滑度，利于沟通协调与情感升温"),
    "Mercury": ("水星（沟通与思辨）", "活跃信息交流、方案讨论与文书签约，留意细节核对"),
    "Moon": ("月亮（情绪与日常）", "牵动当日心情起伏与居家生活节奏，提醒你照料当下感受"),
}

NATAL_TARGET_THEME = {
    "Sun": "个人核心目标、自信与事业方向",
    "Moon": "内在情绪、安全感与日常居家状态",
    "Mercury": "思维判断、学习效率与沟通表达",
    "Venus": "亲密关系、社交人缘与财务审美",
    "Mars": "行动力、竞争节奏与精力分配",
    "Jupiter": "长远格局、学业发展与资源拓展",
    "Saturn": "职业边界、责任架构与抗压底盘",
    "ASC": "外在形象、个人状态与新开端",
    "MC": "公众口碑、职业高度与人生里程碑",
}


def _describe_aspect_plain(hit: dict[str, Any]) -> tuple[str, str]:
    a = hit.get("a", "")
    b = hit.get("b", "")
    asp = str(hit.get("aspect", ""))
    a_lbl, a_eff = TRANSIT_PLANET_THEME.get(a, (hit.get("a_cn", a), "牵动当前阶段议题"))
    b_domain = NATAL_TARGET_THEME.get(b, f"本命{hit.get('b_cn', b)}对应的生命领域")

    if any(k in asp for k in ("拱", "三合", "六合", "trine", "sextile")):
        tone = "顺畅助力型相位"
        meaning = f"行运{a_lbl}与你的{b_domain}形成和谐共鸣，{a_eff}，近期在这方面容易事半功倍。"
        advice = "顺势推进关键事项、主动链接资源或推进合作，把握这段低阻力窗口。"
    elif any(k in asp for k in ("刑", "四分", "冲", "对分", "square", "opposition")):
        tone = "张力磨砺型相位"
        meaning = f"行运{a_lbl}对你的{b_domain}形成拉扯与考验，{a_eff}，容易感受到节奏加快或需要做出取舍。"
        advice = "放慢拍板节奏，先分清轻重缓急与边界，把外界压力转化为升级自身能力的契机。"
    else:
        tone = "焦点启动型相位"
        meaning = f"行运{a_lbl}直接点亮你的{b_domain}，{a_eff}，相关议题成为近期最核心的主线。"
        advice = "集中精力把这一领域最重要的一两件事做透，避免同时分散战线。"
    return f"【{tone}】{meaning}", advice


def _translate_interaction_plain(raw_it: str) -> str:
    if "伏吟" in raw_it:
        return f"{raw_it}——意味着流年主题与该宫位能量强烈叠加，容易出现旧事重提、重要节点复盘或人生阶段再确认，宜稳中求进。"
    if "年柱" in raw_it and "冲" in raw_it:
        return f"{raw_it}——年柱关联外在环境、出差远行与长辈事务，今年容易有环境变动、差旅增多或家庭事务需照应，提前留出弹性即可。"
    if "月柱" in raw_it and "冲" in raw_it:
        return f"{raw_it}——月柱关联职场平台、团队架构与生活节奏，今年容易遇到岗位调整、业务变化或主动寻求新赛道，宜提前做好技能与退路准备。"
    if "日柱" in raw_it and "冲" in raw_it:
        return f"{raw_it}——日柱关联个人心境、伴侣互动与居住环境，今年易有搬家出行或关系沟通议题，保持耐心、少说气话最能化解摩擦。"
    if "时柱" in raw_it and "冲" in raw_it:
        return f"{raw_it}——时柱关联项目落地、创意输出与晚辈/下属协作，今年收尾交付环节建议多留检查时间。"
    return raw_it


def calc_bazi_fortune(
    *,
    bazi_chart: dict[str, Any] | None,
    gender: str | None,
    target_year: int | None = None,
) -> dict[str, Any]:
    """Compute Bazi Dayun (10-year major luck cycles) and Liunian (annual luck) using lunar-python."""
    if not bazi_chart or not bazi_chart.get("solar"):
        raise PreconditionError("计算大运流年前必须先完成已核验的八字本命盘排盘。")
    if gender not in {"male", "female"}:
        raise PreconditionError("大运顺逆排需要明确性别（男/女），请补充性别信息。")

    solar_str = bazi_chart["solar"]
    y, m, d = [int(x) for x in solar_str.split("-")]
    t_str = bazi_chart.get("time") or "00:00"
    h, mi = [int(x) for x in t_str.split(":")]

    solar = Solar.fromYmdHms(y, m, d, h, mi, 0)
    ec = solar.getLunar().getEightChar()
    ec.setSect(2)
    gender_code = 1 if gender == "male" else 0
    yun = ec.getYun(gender_code)

    forward = yun.isForward()
    start_solar = yun.getStartSolar().toYmd()
    dayun_raw = yun.getDaYun(10)

    dm_gan = (bazi_chart.get("day_master") or {}).get("gan") or (bazi_chart.get("bazi") or {}).get("day", "甲")[0]
    raw_wx = ((bazi_chart.get("wangshuai_inputs") or {}).get("wuxing_strength")) or {}
    weakest_wx = min(raw_wx, key=lambda k: raw_wx[k]) if raw_wx else ""
    strongest_wx = max(raw_wx, key=lambda k: raw_wx[k]) if raw_wx else ""

    dayun_list: list[dict[str, Any]] = []
    for dy in dayun_raw:
        gz = dy.getGanZhi()
        if not gz:
            continue
        tg = compute_ten_god(dm_gan, gz[0])
        guide = TENGOD_DECADE_GUIDE.get(tg, TENGOD_DECADE_GUIDE["正财"])
        g_wx = GAN_WUXING.get(gz[0], "")
        z_wx = ZHI_WUXING.get(gz[1], "")
        balance_note = ""
        if weakest_wx and (g_wx == weakest_wx or z_wx == weakest_wx):
            balance_note = f"此步大运补足你原局相对偏弱的「{weakest_wx}」气，整体顺遂度与助力感较强。"
        elif weakest_wx and (WUXING_SHENG.get(g_wx) == weakest_wx or WUXING_SHENG.get(z_wx) == weakest_wx):
            balance_note = f"此步大运五行间接生扶你偏弱的「{weakest_wx}」，适合循序渐进积累成果。"
        elif strongest_wx and g_wx == strongest_wx and z_wx == strongest_wx:
            balance_note = f"此步大运加重了原本最旺的「{strongest_wx}」，做事冲劲足，但要注意张弛有度、避免过刚或内耗。"
        else:
            balance_note = f"此步大运五行呈「{g_wx}{z_wx}」组合，整体重在顺应阶段主题稳步推进。"

        dayun_list.append({
            "index": dy.getIndex(),
            "ganzhi": gz,
            "gan_wuxing": g_wx,
            "zhi_wuxing": z_wx,
            "ten_god": tg,
            "theme": guide["theme"],
            "plain_desc": guide["plain_desc"],
            "balance_note": balance_note,
            "dimensions": {
                "career": guide["career"],
                "wealth": guide["wealth"],
                "relationship": guide["relationship"],
                "wellness": guide["wellness"],
            },
            "start_age": dy.getStartAge(),
            "end_age": dy.getEndAge(),
            "start_year": dy.getStartYear(),
            "end_year": dy.getEndYear(),
        })

    q_year = target_year or date.today().year
    if not (1900 <= q_year <= 2100):
        raise ValueError(f"流年目标年份 {q_year} 超出 1900–2100 支持范围。")

    ln_ec = Solar.fromYmdHms(q_year, 6, 15, 12, 0, 0).getLunar().getEightChar()
    liunian_gz = ln_ec.getYear()
    ln_gan, ln_zhi = liunian_gz[0], liunian_gz[1]
    ln_tg = compute_ten_god(dm_gan, ln_gan)
    ln_guide = TENGOD_DECADE_GUIDE.get(ln_tg, TENGOD_DECADE_GUIDE["正财"])

    active_dayun = None
    for item in dayun_list:
        if item["start_year"] <= q_year <= item["end_year"]:
            active_dayun = item
            break

    # Cross-check interactions between Liunian & Natal chart
    natal_bazi = bazi_chart.get("bazi") or {}
    interactions: list[str] = []
    for pillar_label, key in (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "time")):
        pgz = natal_bazi.get(key)
        if not pgz:
            continue
        if pgz == liunian_gz:
            interactions.append(f"流年{liunian_gz}与本命{pillar_label}{pgz}伏吟（干支相同）")
        if ZHI_CHONG.get(ln_zhi) == pgz[1]:
            interactions.append(f"流年地支「{ln_zhi}」冲本命{pillar_label}地支「{pgz[1]}」（{ln_zhi}{pgz[1]}冲）")

    interaction_plain = (
        [_translate_interaction_plain(it) for it in interactions]
        if interactions
        else ["本年流年干支与原局四柱没有直接正冲或伏吟，外部突发干扰较少，整体更适合按自己的既定计划稳步深耕。"]
    )

    if active_dayun:
        overview = (
            f"{q_year} 年为流年「{liunian_gz}」（{ln_tg}当值），落在你「{active_dayun['ganzhi']}」十年大运（{active_dayun['start_age']}–{active_dayun['end_age']}岁 · {active_dayun['theme']}）之内。"
            f"大运决定十年主旋律，流年决定这一年的具体触发点：今年整体偏重「{ln_guide['theme'].replace('期', '')}」，"
            + (
                "流年与原局有冲合引动，属于主动求变、顺势调整节奏的一年。"
                if interactions
                else "原局引动平和，属于扎实推进、把长期事情做出实效的一年。"
            )
        )
    else:
        overview = (
            f"{q_year} 年为流年「{liunian_gz}」（{ln_tg}当值），尚处于起运前阶段，整体以自然成长、打牢身心与学业底盘为主。"
        )

    warnings = list(bazi_chart.get("warnings") or [])
    if not bazi_chart.get("has_time"):
        warnings.append("本命盘缺出生时辰：起运具体天数存在数小时级误差，大运序列与流年干支仍可作常规参考。")

    return {
        "system": "bazi_fortune",
        "natal_solar": solar_str,
        "gender": gender,
        "direction": "顺排" if forward else "逆排",
        "start_age_detail": f"{yun.getStartYear()}岁{yun.getStartMonth()}个月{yun.getStartDay()}天起运",
        "start_solar": start_solar,
        "dayun_list": dayun_list[:8],
        "target_year": q_year,
        "active_dayun": active_dayun,
        "liunian": {
            "year": q_year,
            "ganzhi": liunian_gz,
            "gan_wuxing": GAN_WUXING.get(ln_gan, ""),
            "zhi_wuxing": ZHI_WUXING.get(ln_zhi, ""),
            "ten_god": ln_tg,
            "theme": ln_guide["theme"],
            "interactions_with_natal": interactions,
        },
        "interpretation": {
            "overview": overview,
            "liunian_plain": ln_guide["plain_desc"].replace("这十年", f"{q_year} 这一年"),
            "interaction_plain": interaction_plain,
            "dimensions": [
                {"key": "career", "title": "事业与学业", "text": ln_guide["career"]},
                {"key": "wealth", "title": "财务与资源", "text": ln_guide["wealth"]},
                {"key": "relationship", "title": "情感与人际", "text": ln_guide["relationship"]},
                {"key": "wellness", "title": "身心与节奏", "text": ln_guide["wellness"]},
            ],
        },
        "warnings": warnings,
    }


def calc_astro_fortune(
    *,
    astro_chart: dict[str, Any] | None,
    target_date: str | None = None,
    target_time: str | None = None,
    tz_name: str | None = None,
    include_solar_arc: bool = False,
) -> dict[str, Any]:
    """Compute Western Astrology transits (and optional solar arc) against a verified natal chart."""
    if not astro_chart or not astro_chart.get("planets"):
        raise PreconditionError("推演占星行运前必须先完成已核验的占星本命盘排盘。")

    t_date_str = target_date or date.today().isoformat()
    parts = t_date_str.split("-")
    ty, tm, td = int(parts[0]), int(parts[1]), int(parts[2])
    if not (1885 <= ty <= 2098):
        raise ValueError(f"占星行运仅支持 1885–2098 年，输入年份 {ty} 超出范围。")

    has_clock = bool(target_time)
    if target_time:
        tp = target_time.split(":")
        t_clock = time(int(tp[0]), int(tp[1]))
    else:
        t_clock = time(12, 0)

    zone = ZoneInfo(tz_name) if tz_name else timezone.utc
    moment = datetime.combine(date(ty, tm, td), t_clock, tzinfo=zone)

    transit_res = _legacy_transit.build_transit(
        natal=astro_chart,
        moment=moment,
        orb_preset="tight",
        include_minor=False,
    )
    if not has_clock:
        transit_res["warnings"].append("未提供行运精确时刻，按 12:00 计算；月亮行运精度受此限制。")

    # Enrich with Chinese labels + plain-language meanings for every top transit hit
    heavy_hits = []
    for hit in (transit_res.get("aspects_to_natal") or [])[:12]:
        enriched = {
            **hit,
            "a_cn": PLANET_CN_MAP.get(hit["a"], hit["a"]),
            "b_cn": PLANET_CN_MAP.get(hit["b"], hit["b"]),
        }
        plain_meaning, advice = _describe_aspect_plain(enriched)
        enriched["plain_meaning"] = plain_meaning
        enriched["advice"] = advice
        heavy_hits.append(enriched)

    heavy_only = [h for h in heavy_hits if h.get("weight") == "重"]
    if heavy_only:
        top_names = "、".join(f"行运{h['a_cn']}{h['aspect']}本命{h['b_cn']}" for h in heavy_only[:2])
        astro_summary = (
            f"在 {t_date_str} 前后，外行星共有 {len(heavy_only)} 组重点长周期行运（以「{top_names}」为核心），"
            "这类行运影响往往持续数周至数月，代表当前阶段真正需要你投入心力的主题。"
        )
    elif heavy_hits:
        astro_summary = (
            f"在 {t_date_str} 当日没有强烈的外行星紧相位，以快速内行星（日/月/水/金/火）的日常节奏微调为主，"
            "整体外在压力较轻，适合按自己舒服的步调推进日常事务。"
        )
    else:
        astro_summary = (
            f"在 {t_date_str} 当日未检出紧密行运相位，星象背景清朗平稳，是难得的自主掌控期。"
        )

    transiting_summary = {}
    for pname, pdata in (transit_res.get("transiting_planets") or {}).items():
        transiting_summary[pname] = {
            "planet_cn": PLANET_CN_MAP.get(pname, pname),
            "sign": pdata.get("sign"),
            "sign_cn": pdata.get("sign_cn") or SIGN_CN_MAP.get(pdata.get("sign", ""), ""),
            "formatted": pdata.get("formatted"),
            "retrograde": pdata.get("retrograde", False),
            "natal_house": pdata.get("natal_house"),
        }

    solar_arc_res = None
    if include_solar_arc:
        solar_arc_res = _legacy_solar_arc.build_directions(
            natal=astro_chart,
            target_date=date(ty, tm, td),
            orb=1.0,
            include_minor=False,
        )

    return {
        "system": "astro_fortune",
        "target_date": t_date_str,
        "target_utc": transit_res["target_utc"],
        "orb_note": transit_res["orb_note"],
        "transiting_summary": transiting_summary,
        "top_aspects": heavy_hits,
        "heavy_aspects": heavy_only,
        "interpretation": {
            "summary": astro_summary,
            "heavy_count": len(heavy_only),
            "total_count": len(heavy_hits),
        },
        "solar_arc": solar_arc_res,
        "warnings": transit_res.get("warnings", []),
    }
