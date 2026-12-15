"""Read-Only Tool 3: 4-Tier Bazi Fortune (Dayun → Liunian → Liuyue → Liuri) & Western Astrology Transit Engine.

Strictly enforces the ontology operational condition:
"先本命盘后行运" — requires a verified natal chart before computing fortune trends.
Provides deterministic calculations PLUS rich plain-language interpretations across all
four time scales (10-year Dayun, annual Liunian, 12 solar-term Liuyue months, and daily
Liuri calendar) plus per-aspect Western transit explanations.
"""

from __future__ import annotations

import calendar as py_calendar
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


ZHI_LIUHE = {
    "子": "丑", "丑": "子", "寅": "亥", "亥": "寅",
    "卯": "戌", "戌": "卯", "辰": "酉", "酉": "辰",
    "巳": "申", "申": "巳", "午": "未", "未": "午",
}
WEEKDAY_CN = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")

TENGOD_DECADE_GUIDE: dict[str, dict[str, Any]] = {
    "正印": {
        "theme": "沉淀蓄力与贵人提携期",
        "short": "贵人蓄力",
        "day_title": "学习日",
        "plain_desc": "这十年重心偏向学习进修、口碑沉淀、考证深造与稳固生活根基，往往更容易遇到赏识或托举你的长辈与平台。",
        "career": "适合深耕专业资质、进入规范化大平台或承担研究/顾问/教育类角色，先立口碑再扩规模。",
        "wealth": "偏稳健正薪与长期资产积累，不宜盲目追逐高波动短线投机。",
        "relationship": "渴望情绪安稳与彼此包容的关系，家庭归属感和精神默契明显升温。",
        "wellness": "注意别思虑过多或久坐乏力，规律作息与温和运动最能托住状态。",
        "day_tip": "今日印星护持，适合沉淀规划、深度学习、整理笔记或向资深前辈请益。",
    },
    "偏印": {
        "theme": "深度洞察与赛道转型期",
        "short": "洞察转型",
        "day_title": "灵感日",
        "plain_desc": "这十年思维愈发敏锐独到，容易对冷门专精领域、跨界方法论或内在自我探索产生强烈兴趣，是从众走向差异化的十年。",
        "career": "适合打造小而精的不可替代壁垒（技术专家、策划、心理/文化/研发方向），避免陷入琐碎内耗。",
        "wealth": "适合凭独特专长或创意变现，合作投资务必把权责条款写清。",
        "relationship": "个人空间需求变大，主动向亲近的人表达真实感受能避免「冷处理」误解。",
        "wellness": "留意睡眠深浅与神经紧绷，睡前减少刷屏、多亲近自然与晒太阳。",
        "day_tip": "今日直觉敏锐、适合独立思考与攻克冷门难题，避开无效社交喧嚣。",
    },
    "比肩": {
        "theme": "自立筑底与伙伴共建期",
        "short": "自立筑底",
        "day_title": "专注日",
        "plain_desc": "这十年自我意识与行动力增强，渴望把主动权握在手里；同时同辈交流与合作变多，核心课题是立好边界、精选同频搭档。",
        "career": "适合靠过硬个人实力独立扛项目、拓展平级协作或从执行者迈向核心骨干。",
        "wealth": "收入随个人产出稳步提升，但人情往来与合伙分账需提前定好规则。",
        "relationship": "注重平等对话与互相尊重，少争一时输赢、多看共同目标会让关系更松弛。",
        "wellness": "精力充沛但容易硬扛，学会合理分工与及时松弦。",
        "day_tip": "今日行动力与自主感强，适合独立推进核心任务，合伙事务先明确分工。",
    },
    "劫财": {
        "theme": "破圈竞合与资源重组期",
        "short": "破圈竞合",
        "day_title": "社交日",
        "plain_desc": "这十年社交圈层与外部竞争同步放大，行动力和胆魄显著提升，常迎来跨圈层合作或大进大出的资源重组。",
        "career": "适合市场开拓、资源撮合、销售公关或高节奏团队协同，重在把人脉流量转化为长期护城河。",
        "wealth": "现金流波动相对大，务必做好储蓄隔离与风控底线，警惕冲动消费或盲目担保借贷。",
        "relationship": "社交热闹、桃花机缘多，但亲密关系需格外注意情绪坦诚与外部界限。",
        "wellness": "节奏快、应酬易多，留意作息紊乱与情绪上头，规律运动最利泄压。",
        "day_tip": "今日人际活跃、适合拓展联络与资源协作，守好预算上限、忌冲动跟风。",
    },
    "食神": {
        "theme": "才华舒展与作品丰收期",
        "short": "才华丰收",
        "day_title": "创作日",
        "plain_desc": "这十年身心相对舒展，表达欲、审美力与创造力持续上线，是靠自身作品、手艺或口碑温和变现的黄金周期。",
        "career": "非常适合内容创作、产品打磨、研发设计、讲学咨询等需要长期作品积累的路线。",
        "wealth": "属于「以才生财」的细水长流格局，把专长做成可复用产品或稳定副业回报极佳。",
        "relationship": "相处氛围温和愉悦，共同的兴趣、美食与旅行最能增进亲密温度。",
        "wellness": "胃口与享乐欲提升，保持清淡均衡与适度有氧，避免熬夜放纵。",
        "day_tip": "今日思路松弛有灵气，最宜写方案、打磨作品、轻松会友与享受生活质感。",
    },
    "伤官": {
        "theme": "锐意创新与突破跃迁期",
        "short": "锐意突破",
        "day_title": "表达日",
        "plain_desc": "这十年不甘按部就班，渴望打破旧框架、展示个人锋芒与创造力，常伴随跳槽、转型、创业或个人品牌破圈。",
        "career": "适合走专业先锋、创意策划、技术革新或自媒体表达路线；向上沟通时多用数据与方案替代情绪化吐槽。",
        "wealth": "靠高辨识度技能与灵感溢价获取高弹性回报，但需搭配踏实落地与合同合规。",
        "relationship": "追求灵魂共鸣与高质量对话，对伴侣要求变高，多肯定对方付出少苛责细节更甜。",
        "wellness": "脑力高负荷且易心浮气躁，留出放空、冥想或出汗运动帮助情绪降温。",
        "day_tip": "今日表达锋利有创见，适合提案演示与破题创新，沟通时记得语气温润留余地。",
    },
    "正财": {
        "theme": "务实积累与稳步丰盈期",
        "short": "务实丰盈",
        "day_title": "丰收日",
        "plain_desc": "这十年心态愈发脚踏实地，看重实实在在的产出、信用积累与生活质感，是踏实耕耘、一分耕耘一分收获的周期。",
        "career": "适合深耕主业晋升、承接明确 KPI/交付目标或搭建稳定盈利模型，靠靠谱赢得信任。",
        "wealth": "主业正财稳中有升，非常适合做定投复利、置业安家或长期稳健资产配置。",
        "relationship": "重视责任感与细水长流的陪伴，务实经营家庭与伴侣共识容易开花结果。",
        "wellness": "容易为了效率连轴转，注意肩颈劳损并定期安排真正放松的休假。",
        "day_tip": "今日务实利落地，适合处理财务报销、项目交付、复盘账目与稳健储蓄规划。",
    },
    "偏财": {
        "theme": "视野开拓与多元机遇期",
        "short": "开拓机遇",
        "day_title": "机遇日",
        "plain_desc": "这十年商业嗅觉、人脉跨界与机会捕捉力显著增强，容易接触到主业之外的新赛道、合作红利或跨城跨界机遇。",
        "career": "适合商业拓展、项目撮合、投资运营或多元收入布局，核心是「宽视野 + 严筛选」。",
        "wealth": "弹性收入与阶段性红利变多，切记见好就收、落袋为安，不把全部身家押注单一风险。",
        "relationship": "慷慨大方、魅力提升，相处中保持真诚专一与清晰时间分配会让感情更稳。",
        "wellness": "行程紧凑时注意饮食节律与充分休息，别让过度外耗透支精力。",
        "day_tip": "今日视野开阔、商机敏锐，适合商务洽谈与拓展新线索，重要承诺落成书面。",
    },
    "正官": {
        "theme": "秩序晋升与口碑加冕期",
        "short": "秩序晋升",
        "day_title": "秩序日",
        "plain_desc": "这十年社会角色与责任感同步升级，容易在规范平台、管理岗位、重要考评或行业声望上迎来实质性台阶。",
        "career": "适合竞聘管理、考公考编、大项目负责、重要签约与建立个人长期专业信誉。",
        "wealth": "随职级地位与口碑稳步抬升，合规透明是最强护身符。",
        "relationship": "倾向稳定、郑重且面向长远承诺的关系，单身者亦易遇条件端方、认真交往的对象。",
        "wellness": "责任重易自律过度，允许自己偶尔不完美、及时向亲友倾诉减压。",
        "day_tip": "今日正官端方，最宜正式汇报、签约立约、推进制度与兑现重要承诺。",
    },
    "七杀": {
        "theme": "攻坚淬炼与魄力突围期",
        "short": "攻坚突围",
        "day_title": "攻坚日",
        "plain_desc": "这十年节奏紧凑、挑战与机遇并存，往往会面临高难度任务或环境大洗牌；一旦扛住压力转化为执行力，跃迁幅度也最大。",
        "career": "适合啃硬骨头、带队攻坚、业务转型或独当一面；遇急事讲究「冷静拆解、借力化压」。",
        "wealth": "伴随高难度突破带来高成长回报，切忌情绪化豪赌，一切决策先算清最坏承压线。",
        "relationship": "外在压力大时容易把紧绷情绪带回身边，学会柔和表达脆弱反而更易获得伴侣托举。",
        "wellness": "重点呵护睡眠深度与神经放松，规律力量/有氧锻炼是化解七杀压力的最佳出口。",
        "day_tip": "今日节奏偏紧，适合集中火力攻克一项最难任务；日程留 20% 缓冲，晚间早休。",
    },
}

TRANSIT_PLANET_THEME: dict[str, tuple[str, str]] = {
    "Sun": ("太阳", "点亮自信与当前阶段主焦点"),
    "Moon": ("月亮", "牵动日常情绪、居家与细腻感受"),
    "Mercury": ("水星", "影响沟通表达、学习、签约与出行"),
    "Venus": ("金星", "涉及亲密关系、审美享受与温和财运"),
    "Mars": ("火星", "带来行动力爆发、推进节奏加快或摩擦考验"),
    "Jupiter": ("木星", "放大成长空间、贵人机遇与视野拓展"),
    "Saturn": ("土星", "考验结构韧性、责任担当与长期基础"),
    "Uranus": ("天王星", "激发打破常规、灵光乍现与意外转折"),
    "Neptune": ("海王星", "增强艺术灵感与同理心，也提醒辨明现实边界"),
    "Pluto": ("冥王星", "推动深层蜕变、核心重构与力量升级"),
}

NATAL_TARGET_THEME: dict[str, str] = {
    "Sun": "核心自我、人生方向与事业舞台",
    "Moon": "内在情绪、安全感与家庭生活",
    "Mercury": "思维方式、沟通协作与学习计划",
    "Venus": "感情关系、审美偏好与人际财富",
    "Mars": "行动力、边界感与竞争魄力",
    "Jupiter": "信念视野、成长机会与长期拓展",
    "Saturn": "职业根基、自律秩序与现实责任",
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


def _compute_liuyue_list(
    q_year: int,
    dm_gan: str,
    natal_bazi: dict[str, Any],
    weakest_wx: str,
    strongest_wx: str,
) -> list[dict[str, Any]]:
    """Compute all 12 solar-term Liuyue months of `q_year` with exact Jieqi boundary & advice."""
    months: list[dict[str, Any]] = []
    day_zhi = (natal_bazi.get("day") or "  ")[1]
    month_zhi = (natal_bazi.get("month") or "  ")[1]

    for m in range(1, 13):
        mid_solar = Solar.fromYmdHms(q_year, m, 15, 12, 0, 0)
        mid_lunar = mid_solar.getLunar()
        m_gz = mid_lunar.getEightChar().getMonth()
        mg, mz = m_gz[0], m_gz[1]
        tg = compute_ten_god(dm_gan, mg)
        guide = TENGOD_DECADE_GUIDE.get(tg, TENGOD_DECADE_GUIDE["正财"])
        g_wx = GAN_WUXING.get(mg, "")
        z_wx = ZHI_WUXING.get(mz, "")

        # Exact Jie (节气令始) for this month
        jieqi_name = ""
        jieqi_date = ""
        try:
            prev_jie = mid_lunar.getPrevJie(True)
            if prev_jie:
                jieqi_name = prev_jie.getName()
                jieqi_date = prev_jie.getSolar().toYmd()[5:]
        except Exception:
            jieqi_name = ""

        clash_notes: list[str] = []
        has_clash = False
        has_harmony = False
        if day_zhi and ZHI_CHONG.get(mz) == day_zhi:
            has_clash = True
            clash_notes.append(f"流月「{mz}」冲日支「{day_zhi}」：心境、伴侣沟通或居住出行易有微调，多留包容与弹性。")
        if month_zhi and ZHI_CHONG.get(mz) == month_zhi:
            has_clash = True
            clash_notes.append(f"流月「{mz}」冲月支「{month_zhi}」：工作节奏或团队分工易有阶段调整，宜主动梳理优先级。")
        if day_zhi and ZHI_LIUHE.get(mz) == day_zhi:
            has_harmony = True
            clash_notes.append(f"流月「{mz}」与日支「{day_zhi}」六合：人际默契与事务协作顺畅度较高。")

        helps_weak = bool(
            weakest_wx
            and (g_wx == weakest_wx or z_wx == weakest_wx or WUXING_SHENG.get(g_wx) == weakest_wx)
        )
        if has_clash and not has_harmony:
            level, level_label = "caution", "宜慎调频"
        elif has_harmony or helps_weak or tg in {"正印", "食神", "正财", "正官", "偏财"}:
            level, level_label = "good", "顺畅助力"
        else:
            level, level_label = "steady", "平稳深耕"

        plain_advice = (
            f"{q_year} 年 {m} 月（{jieqi_name or '节气'}令入「{m_gz}」月，{tg}当值），主题偏向「{guide['short']}」。"
            + (
                f"五行补足原局偏弱的「{weakest_wx}」，办事推进较得力。"
                if helps_weak
                else (
                    f"月令加重原局较旺的「{strongest_wx}」，注意把节奏控稳、别透支精力。"
                    if strongest_wx and g_wx == strongest_wx and z_wx == strongest_wx
                    else "本月节奏清晰可控，适合围绕核心主线稳步交付。"
                )
            )
        )
        if not clash_notes:
            clash_notes.append("本月与原局月、日柱无正冲，外在干扰较少，可从容推进既定计划。")

        months.append({
            "month": m,
            "label": f"{m}月",
            "traditional_name": f"{mz}月",
            "jieqi_name": jieqi_name,
            "jieqi_date": jieqi_date,
            "ganzhi": m_gz,
            "gan_wuxing": g_wx,
            "zhi_wuxing": z_wx,
            "ten_god": tg,
            "theme": guide["theme"],
            "short_theme": guide["short"],
            "level": level,
            "level_label": level_label,
            "clash_notes": clash_notes,
            "plain_advice": plain_advice,
            "career_tip": guide["career"],
            "wellness_tip": guide["wellness"],
        })
    return months


def _compute_liuri_list(
    q_year: int,
    sel_month: int,
    dm_gan: str,
    natal_bazi: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compute every calendar day's Bazi Liuri Gan-Zhi, Ten-God, clash/harmony & Huangli brief."""
    days_count = py_calendar.monthrange(q_year, sel_month)[1]
    day_zhi = (natal_bazi.get("day") or "  ")[1]
    year_zhi = (natal_bazi.get("year") or "  ")[1]
    items: list[dict[str, Any]] = []

    for d_num in range(1, days_count + 1):
        sol = Solar.fromYmdHms(q_year, sel_month, d_num, 12, 0, 0)
        lun = sol.getLunar()
        d_gz = lun.getEightChar().getDay()
        dg, dz = d_gz[0], d_gz[1]
        tg = compute_ten_god(dm_gan, dg)
        guide = TENGOD_DECADE_GUIDE.get(tg, TENGOD_DECADE_GUIDE["正财"])
        iso_str = f"{q_year:04d}-{sel_month:02d}-{d_num:02d}"
        wd_idx = date(q_year, sel_month, d_num).weekday()

        relation = "neutral"
        relation_label = "平"
        rel_note = "流日地支与本命日支平和无冲，按常规步调安排日程即可。"
        if day_zhi and ZHI_LIUHE.get(dz) == day_zhi:
            relation = "harmony"
            relation_label = "合"
            rel_note = f"流日「{dz}」与本命日支「{day_zhi}」六合，人际默契、沟通合作与情绪顺畅度加分。"
        elif day_zhi and ZHI_CHONG.get(dz) == day_zhi:
            relation = "clash"
            relation_label = "冲"
            rel_note = f"流日「{dz}」冲本命日支「{day_zhi}」，日程宜留缓冲、少做情绪化争执或仓促大额决定。"
        elif year_zhi and ZHI_CHONG.get(dz) == year_zhi:
            relation = "clash"
            relation_label = "岁冲"
            rel_note = f"流日「{dz}」冲本命年支「{year_zhi}」，出行差旅或涉外沟通多留意细节核对。"

        yi_list = list(lun.getDayYi() or [])[:4]
        ji_list = list(lun.getDayJi() or [])[:3]
        jq = lun.getJieQi() or ""

        items.append({
            "date": iso_str,
            "day": d_num,
            "weekday_idx": wd_idx,
            "weekday": WEEKDAY_CN[wd_idx],
            "lunar_day": lun.getDayInChinese(),
            "jieqi": jq,
            "ganzhi": d_gz,
            "gan_wuxing": GAN_WUXING.get(dg, ""),
            "zhi_wuxing": ZHI_WUXING.get(dz, ""),
            "ten_god": tg,
            "day_title": guide["day_title"],
            "short_theme": guide["short"],
            "relation": relation,
            "relation_label": relation_label,
            "relation_note": rel_note,
            "plain_tip": guide["day_tip"],
            "yi_top": yi_list,
            "ji_top": ji_list,
        })
    return items


def _build_rich_liuri_detail(
    day_item: dict[str, Any],
    *,
    q_year: int,
    sel_month: int,
    dm_gan: str,
    natal_bazi: dict[str, Any],
    liunian_gz: str,
    weakest_wx: str,
    strongest_wx: str,
    lun: Any | None = None,
) -> dict[str, Any]:
    """Build a rich, grounded daily guidance dossier directly via lunar_python (< 0.5ms per day)."""
    d_num = int(day_item["day"])
    d_gz = str(day_item["ganzhi"])
    dg, dz = d_gz[0], d_gz[1]
    g_wx = GAN_WUXING.get(dg, "")
    z_wx = ZHI_WUXING.get(dz, "")
    tg = str(day_item["ten_god"])
    guide = TENGOD_DECADE_GUIDE.get(tg, TENGOD_DECADE_GUIDE["正财"])

    if lun is None:
        lun = Solar.fromYmdHms(q_year, sel_month, d_num, 12, 0, 0).getLunar()

    # Fast native lunar_python Huangli telemetry (< 0.4ms vs 157ms legacy wrapper)
    zhixing = ""
    tianshen_label = ""
    chong_sha = ""
    good_hours: list[str] = []
    try:
        zx = lun.getZhiXing() or ""
        if zx:
            zhixing = f"{zx}日"
        ts_name = lun.getDayTianShen() or ""
        if ts_name:
            ts_type = lun.getDayTianShenType() or ""
            ts_luck = lun.getDayTianShenLuck() or ""
            tianshen_label = f"{ts_name}（{ts_type}·{ts_luck}）"
        ch_desc = lun.getDayChongDesc() or ""
        sha_dir = lun.getDaySha() or ""
        if ch_desc:
            chong_sha = f"冲{ch_desc}" + (f" · 煞{sha_dir}" if sha_dir else "")
        for lt in (lun.getTimes() or []):
            if len(good_hours) >= 4:
                break
            try:
                if lt.getTianShenLuck() == "吉":
                    zhi_h = lt.getZhi()
                    if zhi_h:
                        label = f"{zhi_h}时"
                        if label not in good_hours:
                            good_hours.append(label)
            except Exception:
                continue
    except Exception:
        pass

    xi_dir = ""
    cai_dir = ""
    try:
        xi_dir = lun.getDayPositionXiDesc() or ""
        cai_dir = lun.getDayPositionCaiDesc() or ""
    except Exception:
        pass

    # 1. GanZhi WuXing & Ten-God mechanism
    if weakest_wx and (g_wx == weakest_wx or z_wx == weakest_wx):
        wx_note = f"当日「{d_gz}」含你原局相对偏弱的「{weakest_wx}」气，属于五行补益助力日，顺势推进重要事务更容易事半功倍。"
    elif weakest_wx and (WUXING_SHENG.get(g_wx) == weakest_wx or WUXING_SHENG.get(z_wx) == weakest_wx):
        wx_note = f"当日干支「{g_wx}{z_wx}」间接生扶你喜补的「{weakest_wx}」，适合稳步推进计划、积累人脉与成果。"
    elif strongest_wx and g_wx == strongest_wx and z_wx == strongest_wx:
        wx_note = f"当日干支叠加了原局最旺的「{strongest_wx}」气，干劲与情绪张力偏高，宜把精力集中在单一关键目标，避免急躁内耗。"
    else:
        wx_note = f"当日干支呈「{g_wx}{z_wx}」组合，气场相对平和中性，适合按既定节奏扎实交付。"

    mechanism = f"流日天干「{dg}」属{g_wx}，于你日主「{dm_gan}」为「{tg}」；地支「{dz}」属{z_wx}。{wx_note}"

    # 2. Full 4-pillar + annual interactions
    pillar_notes: list[str] = []
    for lbl, p_key in (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "time")):
        pgz = natal_bazi.get(p_key)
        if not pgz or len(pgz) < 2:
            continue
        pz = pgz[1]
        if pgz == d_gz:
            pillar_notes.append(f"流日「{d_gz}」与本命{lbl}「{pgz}」伏吟：对应领域（{lbl}）议题易被放大，适合复盘旧事与校准方向。")
        elif ZHI_CHONG.get(dz) == pz:
            area = {"year": "长辈/外出", "month": "职场/协作", "day": "情绪/伴侣", "time": "晚间/项目落地"}[p_key]
            pillar_notes.append(f"流日地支「{dz}」冲本命{lbl}「{pz}」：{area}环节容易出现临时变动或节奏微调，提前预留 20% 弹性即可化解。")
        elif ZHI_LIUHE.get(dz) == pz:
            area = {"year": "贵人/长辈", "month": "团队/工作", "day": "亲密关系/自我状态", "time": "创意/合作落地"}[p_key]
            pillar_notes.append(f"流日地支「{dz}」与本命{lbl}「{pz}」六合：{area}沟通顺畅、默契度高，适合安排关键交流与签约推进。")
    if liunian_gz and len(liunian_gz) >= 2:
        if ZHI_CHONG.get(dz) == liunian_gz[1]:
            pillar_notes.append(f"流日「{dz}」冲流年太岁「{liunian_gz[1]}」（岁破日）：大事宜缓、重要合同多核对一遍条款。")
        elif ZHI_LIUHE.get(dz) == liunian_gz[1]:
            pillar_notes.append(f"流日「{dz}」与流年「{liunian_gz[1]}」六合：借年度大势助力，适合启动重要节点或对外沟通。")
    if not pillar_notes:
        pillar_notes.append("流日干支与本命四柱及流年太岁均无正冲伏吟，外在突发性阻力小，利于专注完成手头核心任务。")

    # 3. Tailored 4-dimension daily action guide
    is_clash = day_item.get("relation") == "clash"
    is_harmony = day_item.get("relation") == "harmony"
    action_dims = [
        {
            "label": "事业推进",
            "text": (
                f"今日「{tg}」当值，适合把最关键的 1 项核心任务拆到最小行动步先推进；"
                + ("有冲克变动时先稳后快，留出返工缓冲。" if is_clash else "善用上午或黄道吉时集中攻坚。")
            ),
        },
        {
            "label": "财务决策",
            "text": (
                "今日适合记账复盘与稳健收支，避免情绪化消费或未经核验的大额承诺。"
                if is_clash or tg in {"劫财", "七杀", "伤官"}
                else f"「{tg}」气息利条理规划，适合洽谈合作条款、整理账目或推进既定财务安排。"
            ),
        },
        {
            "label": "人际沟通",
            "text": (
                "日支六合加持，主动同步进度、约谈贵人或与亲友温和交流易收获正向回响。"
                if is_harmony
                else ("今日宜先倾听再表态，重要分歧放慢半拍回复可免误解。" if is_clash else "保持清晰简洁的书面沟通，重点事项落字为凭更稳妥。")
            ),
        },
        {
            "label": "身心节奏",
            "text": guide["wellness"],
        },
    ]

    lucky_color_map = {
        "木": "青翠 · 松绿",
        "火": "朱砂 · 暖橘",
        "土": "米杏 · 鎏金",
        "金": "月白 · 银灰",
        "水": "靛青 · 黛蓝",
    }
    lucky_wx = weakest_wx or g_wx or "木"

    return {
        "mechanism": mechanism,
        "pillar_interactions": pillar_notes,
        "zhixing": zhixing,
        "tianshen": tianshen_label,
        "chong_sha": chong_sha,
        "good_hours": good_hours,
        "directions": f"喜神{xi_dir} · 财神{cai_dir}".strip(" ·") if (xi_dir or cai_dir) else "",
        "lucky_color": f"{lucky_color_map.get(lucky_wx, '青玉色')}（补{lucky_wx}）",
        "action_dims": action_dims,
    }


def calc_bazi_fortune(
    *,
    bazi_chart: dict[str, Any] | None,
    gender: str | None,
    target_year: int | None = None,
    target_date: str | None = None,
) -> dict[str, Any]:
    """Compute 4-tier Bazi Fortune: Dayun (10y) → Liunian (1y) → Liuyue (12m) → Liuri (daily)."""
    if not bazi_chart or not bazi_chart.get("solar"):
        raise PreconditionError("计算大运流年前必须先完成已核验的八字本命盘排盘。")
    if gender not in {"male", "female"}:
        raise PreconditionError("大运顺逆排需要明确性别（男/女），请补充性别信息。")

    basis = bazi_chart.get("calculation_basis") or {}
    solar_str = basis.get("effective_date") or bazi_chart["solar"]
    y, m, d = [int(x) for x in solar_str.split("-")]
    t_str = basis.get("effective_time") or bazi_chart.get("time") or "00:00"
    h, mi = [int(x) for x in t_str.split(":")]

    solar = Solar.fromYmdHms(y, m, d, h, mi, 0)
    ec = solar.getLunar().getEightChar()
    ec.setSect(1 if basis.get("late_zi_mode") == "next_day" else 2)
    gender_code = 1 if gender == "male" else 0
    yun = ec.getYun(gender_code)

    forward = yun.isForward()
    start_solar = yun.getStartSolar().toYmd()
    dayun_raw = yun.getDaYun(10)

    dm_gan = (bazi_chart.get("day_master") or {}).get("gan") or (bazi_chart.get("bazi") or {}).get("day", "甲")[0]
    raw_wx = ((bazi_chart.get("wangshuai_inputs") or {}).get("wuxing_strength")) or {}
    weakest_wx = min(raw_wx, key=lambda k: raw_wx[k]) if raw_wx else ""
    strongest_wx = max(raw_wx, key=lambda k: raw_wx[k]) if raw_wx else ""
    natal_bazi = bazi_chart.get("bazi") or {}

    dayun_list: list[dict[str, Any]] = []
    for dy in dayun_raw:
        gz = dy.getGanZhi()
        if not gz:
            continue
        tg = compute_ten_god(dm_gan, gz[0])
        guide = TENGOD_DECADE_GUIDE.get(tg, TENGOD_DECADE_GUIDE["正财"])
        g_wx = GAN_WUXING.get(gz[0], "")
        z_wx = ZHI_WUXING.get(gz[1], "")
        fills_weak = bool(weakest_wx) and weakest_wx in (g_wx, z_wx)
        supports_weak = bool(weakest_wx) and weakest_wx in (WUXING_SHENG.get(g_wx), WUXING_SHENG.get(z_wx))
        doubles_strong = bool(strongest_wx) and g_wx == z_wx == strongest_wx
        # Keep the browser implementation in sync via scripts/calendar_parity.py.
        score = max(50, min(95, 70 + 14 * fills_weak + 6 * supports_weak - 10 * doubles_strong))
        if fills_weak:
            balance_note = f"此步大运补足你原局相对偏弱的「{weakest_wx}」气，整体顺遂度与助力感较强。"
        elif supports_weak:
            balance_note = f"此步大运五行间接生扶你偏弱的「{weakest_wx}」，适合循序渐进积累成果。"
        elif doubles_strong:
            balance_note = f"此步大运加重了原本最旺的「{strongest_wx}」，做事冲劲足，但要注意张弛有度、避免过刚或内耗。"
        else:
            balance_note = f"此步大运五行呈「{g_wx}{z_wx}」组合，整体重在顺应阶段主题稳步推进。"

        dayun_list.append({
            "index": dy.getIndex(),
            "ganzhi": gz,
            "gan_wuxing": g_wx,
            "zhi_wuxing": z_wx,
            "ten_god": tg,
            "score": score,
            "theme": guide["theme"],
            "short_theme": guide["short"],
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

    # Resolve target_year / target_month / target_day consistently
    today = date.today()
    sel_month = today.month
    sel_day = today.day
    parsed_date_year: int | None = None
    if target_date:
        try:
            parsed = date.fromisoformat(target_date)
        except ValueError as exc:
            raise ValueError("请提供有效公历日期 YYYY-MM-DD。") from exc
        parsed_date_year, sel_month, sel_day = parsed.year, parsed.month, parsed.day
        if target_year is not None and target_year != parsed_date_year:
            raise ValueError("流年年份与目标日期不一致，请核对。")

    q_year = target_year or parsed_date_year or today.year
    if not (1900 <= q_year <= 2100):
        raise ValueError(f"流年目标年份 {q_year} 超出 1900–2100 支持范围。")
    sel_month = max(1, min(12, sel_month))
    max_d = py_calendar.monthrange(q_year, sel_month)[1]
    sel_day = max(1, min(max_d, sel_day))
    resolved_target_date = f"{q_year:04d}-{sel_month:02d}-{sel_day:02d}"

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

    # Tier 2: 10 years inside the active decade (or 10-year window around q_year before起运)
    if active_dayun:
        yr_start, yr_end = active_dayun["start_year"], active_dayun["end_year"]
    else:
        yr_start = max(1900, q_year - 4)
        yr_end = min(2100, yr_start + 9)

    active_decade_years: list[dict[str, Any]] = []
    for yr in range(yr_start, yr_end + 1):
        if not (1900 <= yr <= 2100):
            continue
        y_gz = Solar.fromYmdHms(yr, 6, 15, 12, 0, 0).getLunar().getEightChar().getYear()
        yg, yz = y_gz[0], y_gz[1]
        ytg = compute_ten_god(dm_gan, yg)
        yguide = TENGOD_DECADE_GUIDE.get(ytg, TENGOD_DECADE_GUIDE["正财"])
        y_clash = any(
            natal_bazi.get(k) and ZHI_CHONG.get(yz) == natal_bazi[k][1]
            for k in ("year", "month", "day", "time")
        )
        y_fuyin = any(natal_bazi.get(k) == y_gz for k in ("year", "month", "day", "time"))
        tag = "伏吟" if y_fuyin else ("冲动" if y_clash else ("助力" if weakest_wx and (GAN_WUXING.get(yg) == weakest_wx or ZHI_WUXING.get(yz) == weakest_wx) else "平稳"))
        active_decade_years.append({
            "year": yr,
            "age": max(1, yr - y + 1),
            "ganzhi": y_gz,
            "ten_god": ytg,
            "short_theme": yguide["short"],
            "has_clash": y_clash,
            "is_fuyin": y_fuyin,
            "tag": tag,
        })

    # Tier 3: All 12 solar-term Liuyue months for q_year
    liuyue_list = _compute_liuyue_list(q_year, dm_gan, natal_bazi, weakest_wx, strongest_wx)
    selected_liuyue = liuyue_list[sel_month - 1]

    # Tier 4: Daily Liuri calendar for (q_year, sel_month) with pre-attached rich detail for ALL 31 days
    # so switching any day in the calendar is 0ms on the frontend with zero HTTP requests!
    liuri_list = _compute_liuri_list(q_year, sel_month, dm_gan, natal_bazi)
    for item in liuri_list:
        item["detail"] = _build_rich_liuri_detail(
            item,
            q_year=q_year,
            sel_month=sel_month,
            dm_gan=dm_gan,
            natal_bazi=natal_bazi,
            liunian_gz=liunian_gz,
            weakest_wx=weakest_wx,
            strongest_wx=strongest_wx,
        )
    selected_liuri = dict(liuri_list[sel_day - 1])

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
        warnings.append("本命盘缺出生时辰：起运具体天数存在数小时级误差，大运、流年、流月与流日干支仍可作常规参考。")

    return {
        "system": "bazi_fortune",
        "natal_solar": solar_str,
        "gender": gender,
        "direction": "顺排" if forward else "逆排",
        "start_age_detail": f"{yun.getStartYear()}岁{yun.getStartMonth()}个月{yun.getStartDay()}天起运",
        "start_solar": start_solar,
        "dayun_list": dayun_list[:8],
        "target_year": q_year,
        "target_month": sel_month,
        "target_date": resolved_target_date,
        "active_dayun": active_dayun,
        "active_decade_years": active_decade_years,
        "liunian": {
            "year": q_year,
            "ganzhi": liunian_gz,
            "gan_wuxing": GAN_WUXING.get(ln_gan, ""),
            "zhi_wuxing": ZHI_WUXING.get(ln_zhi, ""),
            "ten_god": ln_tg,
            "theme": ln_guide["theme"],
            "interactions_with_natal": interactions,
        },
        "liuyue_list": liuyue_list,
        "selected_liuyue": selected_liuyue,
        "liuri_list": liuri_list,
        "selected_liuri": selected_liuri,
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
