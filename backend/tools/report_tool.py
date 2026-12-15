"""Read-Only Panoramic Life Report Generator (沉浸式全景深度报告引擎).

Synthesizes deterministic Bazi + Ziwei Doushu + Western Astrology facts + Hybrid RAG
classical citations into a structured, plain-language multi-chapter magazine report:
- Plain-language persona headline & 3 modern tags
- 5-Element Radar Scores (0-100)
- 80-Year Life Dayun Curve (8 clickable decades with transparent scores & themes)
- 12-Month Annual Fortune Heatmap for target year
- 4 Accessible Plain-Language Chapters + Collapsible Verifiable Classical Citations
"""

from __future__ import annotations

from datetime import date
from typing import Any

from backend.ontology.schemas import KnowledgeSystem
from backend.rag.retriever import HybridKnowledgeBase
from backend.tools.astro_tool import calc_astrology
from backend.tools.bazi_tool import GAN_WUXING, WUXING_KE, WUXING_SHENG, ZHI_WUXING, calc_bazi
from backend.tools.daily_tool import compute_ten_god
from backend.tools.fortune_tool import calc_bazi_fortune
from backend.tools.knowledge_tool import search_knowledge
from backend.tools.ziwei_tool import calc_ziwei
from lunar_python import Solar  # type: ignore[import-not-found]

DM_PLAIN_PROFILE: dict[str, dict[str, Any]] = {
    "甲": {"title": "挺拔向阳的开拓构建者", "tags": ["有原则", "重成长", "扛事担当"], "core": "像一棵向上生长的大树，天生重视方向感、原则和长远空间，不甘长期被琐碎束缚。"},
    "乙": {"title": "外柔内韧的协调生长者", "tags": ["高情商", "善借力", "韧性强"], "core": "像柔韧的藤萝花草，表面温和好相处，骨子里适应力极强，擅长在复杂环境里迂回突围。"},
    "丙": {"title": "明朗热忱的感染赋能者", "tags": ["热心直爽", "有感染力", "行动力强"], "core": "像自带光热的太阳，坦率大方、情绪外显，擅长点燃团队气氛，但要留意别因为太热情而透支精力。"},
    "丁": {"title": "温润敏锐的深耕匠心者", "tags": ["洞察细腻", "重精神共鸣", "专注持久"], "core": "像温暖专注的烛火，外表克制温和、内心感受深刻，极擅长把一件事细细打磨出温度与质感。"},
    "戊": {"title": "厚重守信的稳健托底者", "tags": ["重信用", "大局稳重", "包容力强"], "core": "像厚实沉稳的山峦，讲信用、有责任感、抗波动能力强，别人很容易把重要事情交给你托底。"},
    "己": {"title": "细腻务实的滋养耕耘者", "tags": ["踏实细心", "善规划", "包容体贴"], "core": "像沃土田园，注重实际落地与长期积累，心思周密且有耐心，往往在日积月累中建立护城河。"},
    "庚": {"title": "果敢利落的破局执行者", "tags": ["重效率", "讲义气", "抗压果断"], "core": "像历经锤炼的精金，处事干脆、是非分明、遇到难题不躲闪，越在清晰目标下越能展现锋芒。"},
    "辛": {"title": "精致敏锐的品质打磨者", "tags": ["审美在线", "原则分明", "自尊细腻"], "core": "像温润珠玉，对品质、细节和体面有天然高要求，思维清澈敏锐，适合靠专业辨识度立身。"},
    "壬": {"title": "豁达灵动的跨界探索者", "tags": ["视野宏大", "善变通", "学习快"], "core": "像奔流不息的江河，头脑活络、包容度高、适应新事物极快，关键是给自己设定清晰的主航道。"},
    "癸": {"title": "静水深流的直觉策划者", "tags": ["共情深刻", "善谋略", "温柔坚定"], "core": "像润物无声的雨露，直觉与共情力很强，善于以柔克刚、润物细无声地推动事情发生。"},
}

DECADE_THEME_BY_TENGOD = {
    "正印": ("沉淀蓄力期", "学习考证、贵人提携、建立口碑与稳固底盘的十年"),
    "偏印": ("洞察蜕变期", "深耕专业壁垒、切换认知维度、形成独特方法论的十年"),
    "比肩": ("自立协作期", "明确个人立场、与同频伙伴共建项目、靠自身实力立足的十年"),
    "劫财": ("破冰拓展期", "高频社交、资源整合与主动拓局的十年，重在守好财务边界"),
    "食神": ("才华丰收期", "作品输出、审美与生活质感齐升、节奏舒展自在的十年"),
    "伤官": ("锐意创新期", "打破旧框架、跨界跃迁与展现个人锋芒的十年，留意沟通柔和度"),
    "正财": ("务实积累期", "收入稳步增长、踏实交付与夯实家庭生活根基的十年"),
    "偏财": ("机遇跃升期", "商业嗅觉敏锐、副业/合作机遇增多的十年，宜控风险稳增长"),
    "正官": ("秩序晋升期", "承担管理职责、社会认同度提升、步入规范发展快车道的十年"),
    "七杀": ("攻坚突破期", "高目标高挑战、在压力中快速跃升段位的十年，注意劳逸结合"),
}

MONTH_NAMES = ["正月(寅)", "二月(卯)", "三月(辰)", "四月(巳)", "五月(午)", "六月(未)", "七月(申)", "八月(酉)", "九月(戌)", "十月(亥)", "冬月(子)", "腊月(丑)"]


def _solar_mid_date_for_month(year: int, month_idx: int) -> date:
    """Mid-month solar date safely inside each of the 12 Chinese solar-term months (寅..丑)."""
    # 0=寅(Feb 15) .. 10=子(Dec 15), 11=丑(next Jan 15)
    cal_month = month_idx + 2
    if cal_month <= 12:
        return date(year, cal_month, 15)
    return date(year + 1, 1, 15)


def generate_panoramic_report(
    *,
    kb: HybridKnowledgeBase,
    profile_name: str,
    birth_date: str,
    calendar: str = "solar",
    is_leap_month: bool = False,
    birth_time: str | None = None,
    gender: str | None = None,
    birth_place: str | None = None,
    target_year: int | None = None,
    use_true_solar_time: bool = False,
    late_zi_mode: str = "same_day",
    dst_adjust: bool = False,
    enable_network_geocode: bool = False,
) -> dict[str, Any]:
    """Generate a rich, plain-language, chart-visualized panoramic life report."""
    q_year = target_year or date.today().year
    bazi = calc_bazi(
        birth_date=birth_date,
        calendar=calendar,
        is_leap_month=is_leap_month,
        birth_time=birth_time,
        gender=gender,
        birth_place=birth_place,
        use_true_solar_time=use_true_solar_time,
        late_zi_mode=late_zi_mode,
        dst_adjust=dst_adjust,
    )
    astro = calc_astrology(
        birth_date=bazi["solar"],
        birth_time=birth_time,
        birth_place=birth_place,
        enable_network_geocode=enable_network_geocode,
    )
    ziwei = calc_ziwei(
        birth_date=birth_date,
        calendar=calendar,
        is_leap_month=is_leap_month,
        birth_time=birth_time,
        gender=gender,
    )

    dm_gan = bazi["day_master"]["gan"]
    dm_wx = bazi["day_master"]["wuxing"]
    month_zhi = bazi["bazi"]["month"][1]
    dm_info = DM_PLAIN_PROFILE.get(dm_gan, DM_PLAIN_PROFILE["己"])

    # 1. Five-Element Radar (0-100 normalized)
    raw_wx = bazi["wangshuai_inputs"]["wuxing_strength"]
    max_wx = max(1.0, max(raw_wx.values()))
    strongest_wx = max(raw_wx, key=lambda k: raw_wx[k])
    weakest_wx = min(raw_wx, key=lambda k: raw_wx[k])
    radar = [
        {
            "element": wx,
            "raw": raw_wx[wx],
            "score": round(min(100, 18 + (raw_wx[wx] / max_wx) * 82)),
        }
        for wx in ("木", "火", "土", "金", "水")
    ]

    # 2. 80-Year Life Dayun Curve
    fortune_data = None
    dayun_curve: list[dict[str, Any]] = []
    if birth_time and gender in {"male", "female"}:
        fortune_data = calc_bazi_fortune(bazi_chart=bazi, gender=gender, target_year=q_year)
        for dy in fortune_data["dayun_list"]:
            gz = dy["ganzhi"]
            tg = dy["ten_god"]
            theme_title, theme_desc = DECADE_THEME_BY_TENGOD.get(tg, ("平稳发展期", "稳扎稳打、循序推进"))
            dayun_curve.append({
                "index": dy["index"],
                "ganzhi": gz,
                "start_age": dy["start_age"],
                "end_age": dy["end_age"],
                "start_year": dy["start_year"],
                "end_year": dy["end_year"],
                "ten_god": tg,
                "theme": theme_title,
                "desc": theme_desc,
                "score": dy["score"],
                "is_current": dy["start_year"] <= q_year <= dy["end_year"],
            })

    # 3. 12-Month Annual Fortune Heatmap
    monthly_heatmap: list[dict[str, Any]] = []
    for m_idx in range(12):
        md = _solar_mid_date_for_month(q_year, m_idx)
        ec_m = Solar.fromYmdHms(md.year, md.month, md.day, 12, 0, 0).getLunar().getEightChar()
        m_gz = ec_m.getMonth()
        tg = compute_ten_god(dm_gan, m_gz[0])
        g_wx, z_wx = GAN_WUXING[m_gz[0]], ZHI_WUXING[m_gz[1]]
        sc = 68
        if g_wx == weakest_wx or z_wx == weakest_wx:
            sc += 15
        elif WUXING_SHENG.get(g_wx) == weakest_wx:
            sc += 8
        if g_wx == strongest_wx and z_wx == strongest_wx:
            sc -= 11
        sc = max(48, min(95, sc))
        theme_short = DECADE_THEME_BY_TENGOD.get(tg, ("平稳期", ""))[0].replace("期", "")
        monthly_heatmap.append({
            "month_no": m_idx + 1,
            "label": MONTH_NAMES[m_idx],
            "ganzhi": m_gz,
            "ten_god": tg,
            "focus": theme_short,
            "score": sc,
            "level": "high" if sc >= 80 else ("low" if sc <= 58 else "mid"),
        })

    # 4. Grounded Classical Citations from the local knowledge base
    bz_rag = search_knowledge(kb=kb, system=KnowledgeSystem.BAZI_CLASSICS, query=f"{dm_gan}{dm_wx} {month_zhi}月 调候 格局", top_k=3)
    at_sun = (astro.get("summary") or {}).get("sun_sign", "")
    at_moon = (astro.get("summary") or {}).get("moon_sign", "")
    at_rag = search_knowledge(kb=kb, system=KnowledgeSystem.ASTROLOGY_TAROT, query=f"{at_sun} {at_moon} 性格 事业", top_k=2)

    # The mid-year stem and branch do not depend on a birth hour or cycle direction.
    year_label = Solar.fromYmdHms(q_year, 6, 15, 12, 0, 0).getLunar().getEightChar().getYear()
    current_cycle = next((item for item in dayun_curve if item["is_current"]), None)
    # 5. Plain-Language Magazine Chapters
    de_ling_plain = "出生在旺相的月份，天生自带一股底气与主见" if bazi["wangshuai_inputs"]["de_ling"] else "出生在需要借力的季节，更懂得审时度势与团队协作"
    asc_sign = (astro.get("summary") or {}).get("asc_sign") or ""
    asc_text = f"，外在第一印象带着{asc_sign}的气质" if asc_sign else ""
    zw_ming = ziwei["ming_summary"]

    chapters = [
        {
            "id": "personality",
            "title": "一、性格底色与自我觉察",
            "badge": "核心画像",
            "plain_summary": f"你属于「{dm_info['title']}」。{dm_info['core']}八字上看你{de_ling_plain}；紫微命宫主星落「{zw_ming}」，占星上太阳{at_sun}、月亮{at_moon}{asc_text}——三套视角叠加，勾勒出一个既有内在韧性、又注重现实体验的立体人格。",
            "insights": [
                f"五行能量分布中，「{strongest_wx}」最充沛（{raw_wx[strongest_wx]}），这是你最容易信手拈来的天赋优势；而「{weakest_wx}」相对偏弱（{raw_wx[weakest_wx]}），往往是你在压力下最需要主动补足的平衡点。",
                f"月亮落在{at_moon}，代表你私下恢复能量和追求情绪安全感的方式往往比外表更细腻深沉。",
                f"紫微斗数属「{ziwei['bureau']}」，身宫落于「{ziwei['shen_palace_name']}」，说明随着阅历增长，你后半程的重心与成就感会愈发向「{ziwei['shen_palace_name']}」对应领域汇聚。",
            ],
            "actions": [
                f"日常主动亲近「{weakest_wx}」对应的环境与习惯，有助于让过于紧绷的优势能量得到柔和平衡。",
                "把重要想法定期写下来复盘，避免在心里独自消化过度而错失沟通窗口。",
            ],
            "citations": bz_rag["chunks"][:2],
        },
        {
            "id": "career",
            "title": "二、事业赛道与协作定位",
            "badge": "天赋与职场",
            "plain_summary": f"在事业与价值实现上，你的紫微官禄宫见「{'、'.join(ziwei['guanlu_stars']) or '借宫平稳'}」、财帛宫见「{'、'.join(ziwei['caibo_stars']) or '稳健积累'}」，配合太阳{at_sun}的务实推进力，最适合能够发挥「{dm_info['tags'][0]}」与「{dm_info['tags'][1]}」的长期型赛道。",
            "insights": [
                "比起纯靠运气博弈的短线项目，有清晰交付标准、能持续沉淀个人作品与口碑的专业方向更能放大你的复利。",
                f"所选年份在「{current_cycle['theme']}」阶段，可回看已有的工作记录。" if current_cycle else "先从近期工作中找一个具体例子，判断这些描述是否适用。",
                f"结合{q_year}年十二月能量热力图，全年高能量月份集中在「{'、'.join(m['label'] for m in sorted(monthly_heatmap, key=lambda x: -x['score'])[:3])}」，适合主动争取核心项目或对外亮相。",
            ],
            "actions": [
                "用 90 天为周期设定可量化的阶段里程碑，让自己的稳定输出被外部清晰看见。",
                "在团队中主动承担「结构梳理」或「关键节点收口」角色，最容易建立不可替代的信任感。",
            ],
            "citations": at_rag["chunks"][:2],
        },
        {
            "id": "relationship",
            "title": "三、情感沟通与人际边界",
            "badge": "关系相处",
            "plain_summary": f"感情与亲密关系里，紫微夫妻宫呈现「{'、'.join(ziwei['fuqi_stars']) or '平和重默契'}」，八字日支为「{bazi['bazi']['day'][1]}」（配偶宫），搭配月亮{at_moon}，说明你真正渴望的不是浮于表面的热闹，而是情绪稳妥、彼此尊重节奏的深度陪伴。",
            "insights": [
                "你往往用实际行动表达关心，但有时不太习惯第一时间把脆弱和委屈说出口。",
                "当生活或工作压力大时，提前告诉亲近的人「我今天需要安静消化一会儿」，能避免绝大多数无谓误会。",
            ],
            "actions": [
                "建立「先说感受、再谈方案」的沟通习惯，让亲密关系多一分柔软缓冲。",
                "如需进一步对照具体某位伴侣或伙伴的相处节奏，可直接使用「双人合盘」工作台查看互补与磨合点。",
            ],
            "citations": bz_rag["chunks"][2:3],
        },
        {
            "id": "annual",
            "title": f"四、{q_year} 年度节奏与行动清单",
            "badge": f"{q_year} 年运",
            "plain_summary": (
                f"{q_year} 年为流年「{year_label}」"
                + (f"，当前行「{fortune_data['active_dayun']['ganzhi']}」十年大运（{fortune_data['active_dayun']['start_age']}–{fortune_data['active_dayun']['end_age']}岁）" if fortune_data and fortune_data.get("active_dayun") else "")
                + "。月度分数用于比较传统规则下的差异，不能预测实际成败。"
            ),
            "insights": (
                fortune_data["liunian"]["interactions_with_natal"]
                if fortune_data and fortune_data["liunian"]["interactions_with_natal"]
                else ["未提供完整生辰与性别，已略过大运顺逆和起运推算。" if not fortune_data else "未发现当前规则覆盖的流年干支关系。"]
            ),
            "actions": [
                f"可用图中分数较高的月份（{'、'.join(m['label'] for m in sorted(monthly_heatmap, key=lambda x: -x['score'])[:2])}）回顾自己的目标和现实条件。",
                f"在节奏偏慎的月份（{'、'.join(m['label'] for m in sorted(monthly_heatmap, key=lambda x: x['score'])[:2])}）预留预算与时间缓冲，多复盘少硬冲。",
                "本报告依据传统历法、紫微安星与西洋星历整理，仅供民俗文化学习与自我觉察参考，重大现实决策请结合客观条件理性判断。",
            ],
            "citations": [],
        },
    ]

    if not birth_time:
        chapters[0]["plain_summary"] = f"日柱为{bazi['bazi']['day']}，日主为{dm_gan}，属{dm_wx}。时辰未知，按午间参考分界，未排时柱与紫微宫位。"
        chapters[0]["insights"] = ["遇到节气交接日，年柱、月柱可能随出生时间变化。"]
        chapters[1]["plain_summary"] = "从最近一项任务开始，记录独立工作和团队协作分别带来的收获。"
        chapters[2]["plain_summary"] = "回想一次感到被理解的对话，找出其中有帮助的具体做法。"
        chapters[2]["insights"] = ["先问对方希望得到倾听，还是希望一起想办法。"]

    return {
        "report_type": "panoramic",
        "title": f"{profile_name} · 命理全景深度报告（{q_year}）",
        "profile_name": profile_name,
        "target_year": q_year,
        "headline": dm_info["title"],
        "tags": dm_info["tags"],
        "meta": {
            "solar": bazi["solar"],
            "lunar": bazi["lunar"]["label"] if "label" in bazi["lunar"] else f"{bazi['lunar']['year_ganzhi']}年{bazi['lunar']['month_chinese']}{bazi['lunar']['day_chinese']}",
            "birth_time": birth_time or "时辰未知",
            "gender": {"male": "男", "female": "女"}.get(str(gender or ""), ""),
            "birth_place": birth_place or "",
            "bazi": bazi["bazi"],
            "astro_summary": astro.get("summary") or {},
            "ziwei_bureau": ziwei["bureau"] if birth_time else "时辰待补",
            "ziwei_ming": ziwei["ming_summary"] if birth_time else "未排",
        },
        "radar": radar,
        "strongest_wx": strongest_wx,
        "weakest_wx": weakest_wx,
        "dayun_curve": dayun_curve,
        "monthly_heatmap": monthly_heatmap,
        "chapters": chapters,
    }
