"""Domain Ontology Rules: Slot Parsing, Operational Preconditions, and Conflict Logic.

Implements:
- Natural-language Chinese/ISO parsing for solar/lunar dates (including leap months),
  shichen/clock times, gender, places, activities, tarot draw parameters, and write intents.
- Hard calendar bounds validation (Bazi/Huangli: 1900-2100; Astrology: 1885-2098).
- Activity normalization against the 116-term Huangli taxonomy.
- Operational preconditions: natal chart must precede Dayun/Transit/Chart-aware Zeri.
- Mechanical conflict rules between Almanac day/hour and Bazi natal chart.
"""

from __future__ import annotations

import calendar as py_calendar
import re
from datetime import date, datetime, timedelta
from typing import Any

from backend.ontology.guardrails import detect_unsupported_system
from backend.llm.dialogue import BIRTH_HELP, CAPABILITY, declines_chart, refers_to_reading
from backend.tools.bazi_tool import lunar_to_solar
from backend.tools.divination_tool import ORACLE_CARDS, resolve_meihua
from backend.tools.tarot_tool import THREE_CARD_SPREADS
from backend.ontology.schemas import (
    BirthProfile,
    CalendarType,
    Gender,
    KnowledgeSystem,
    MockWriteType,
    ParsedRequest,
    SessionState,
    TaskIntent,
)

BAZI_MIN_YEAR = 1900
BAZI_MAX_YEAR = 2100
ASTRO_MIN_YEAR = 1885
ASTRO_MAX_YEAR = 2098

# Shichen -> representative midpoint HH:MM (standard modern mapping)
SHICHEN_TO_HHMM: dict[str, str] = {
    "早子": "00:30",
    "晚子": "23:30",
    "夜子": "23:30",
    "子": "00:30",
    "丑": "02:00",
    "寅": "04:00",
    "卯": "06:00",
    "辰": "08:00",
    "巳": "10:00",
    "午": "12:00",
    "未": "14:00",
    "申": "16:00",
    "酉": "18:00",
    "戌": "20:00",
    "亥": "22:00",
}

# Chinese numeral month/day helpers for lunar input
_CN_MONTH_MAP: dict[str, int] = {
    "正": 1, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
    "七": 7, "八": 8, "九": 9, "十": 10, "冬": 11, "十一": 11, "腊": 12, "十二": 12,
}

_CN_DAY_MAP: dict[str, int] = {
    "初一": 1, "初二": 2, "初三": 3, "初四": 4, "初五": 5,
    "初六": 6, "初七": 7, "初八": 8, "初九": 9, "初十": 10,
    "十一": 11, "十二": 12, "十三": 13, "十四": 14, "十五": 15,
    "十六": 16, "十七": 17, "十八": 18, "十九": 19, "二十": 20,
    "廿一": 21, "廿二": 22, "廿三": 23, "廿四": 24, "廿五": 25,
    "廿六": 26, "廿七": 27, "廿八": 28, "廿九": 29, "三十": 30,
    "二十一": 21, "二十二": 22, "二十三": 23, "二十四": 24, "二十五": 25,
    "二十六": 26, "二十七": 27, "二十八": 28, "二十九": 29,
}

# Modern activity -> canonical Huangli Yi/Ji terms (aligned with huangli-terms.md)
ACTIVITY_TO_HUANGLI: dict[str, list[str]] = {
    "签约": ["立券", "交易", "纳财"],
    "签合同": ["立券", "交易", "纳财"],
    "租房": ["立券", "交易", "移徙", "入宅"],
    "签租房合同": ["立券", "交易", "纳财"],
    "搬家": ["移徙", "入宅"],
    "入宅": ["入宅", "移徙"],
    "开业": ["开市", "立券", "交易"],
    "开店": ["开市", "立券"],
    "出行": ["出行"],
    "旅游": ["出行"],
    "旅行": ["出行"],
    "出差": ["出行", "赴任"],
    "结婚": ["嫁娶", "纳采"],
    "嫁娶": ["嫁娶"],
    "领证": ["嫁娶", "订盟"],
    "订婚": ["订盟", "纳采"],
    "装修": ["修造", "动土"],
    "动土": ["动土", "修造"],
    "安葬": ["安葬", "破土"],
    "面试": ["赴任", "求嗣", "会亲友"],
    "入职": ["赴任", "上官"],
    "赴任": ["赴任"],
    "交易": ["交易", "立券", "纳财"],
    "买房": ["立券", "交易", "纳财", "入宅"],
    "理发": ["理发", "剃头"],
    "祭祀": ["祭祀", "祈福"],
    "祈福": ["祈福", "祭祀"],
    "提车": ["交易", "出行"],
}

# Common Chinese / world cities quick-recognition list (augmented by cities.json at runtime)
_COMMON_PLACES = (
    "北京|上海|广州|深圳|杭州|成都|重庆|武汉|南京|西安|苏州|天津|长沙|郑州|东莞|青岛|"
    "沈阳|宁波|昆明|无锡|合肥|厦门|福州|济南|哈尔滨|长春|大连|石家庄|太原|呼和浩特|"
    "南宁|海口|贵阳|拉萨|兰州|西宁|银川|乌鲁木齐|南昌|佛山|珠海|汕头|湛江|中山|惠州|"
    "温州|嘉兴|绍兴|金华|扬州|徐州|常州|南通|烟台|威海|洛阳|开封|宜昌|襄阳|绵阳|"
    "桂林|三亚|香港|澳门|台北|高雄|丹东|漠河|喀什|伦敦|纽约|东京|新加坡|悉尼|巴黎|"
    "洛杉矶|旧金山|多伦多|温哥华|雷克雅未克|特罗姆瑟|朗伊尔城|赫尔辛基|奥斯陆|斯德哥尔摩"
)

_PLACE_RE = re.compile(
    rf"(?:生于|出生于|出生地(?:在|为|是)?|在|于|坐标|地点(?:为|是)?)?({_COMMON_PLACES})(?:市|区|县|省)?",
)

# Explicit confirm / cancel phrases in multi-turn chat or evaluation
_CONFIRM_RE = re.compile(
    r"^(确认保存|确认写入|确认创建|确认|好的请保存|好的，请保存|是的，确认保存|同意保存|确定保存|就按这个保存|确认提交)[\s！!。.]*$"
)
_CANCEL_RE = re.compile(
    r"^(取消|算了不存了|取消保存|不用保存了|不保存|先不存)[\s！!。.]*$"
)

# Earthly branches conflict / clash pairs (六冲)
ZHI_CHONG: dict[str, str] = {
    "子": "午", "午": "子",
    "丑": "未", "未": "丑",
    "寅": "申", "申": "寅",
    "卯": "酉", "酉": "卯",
    "辰": "戌", "戌": "辰",
    "巳": "亥", "亥": "巳",
}


def _parse_cn_number(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    if token in _CN_DAY_MAP:
        return _CN_DAY_MAP[token]
    if token in _CN_MONTH_MAP:
        return _CN_MONTH_MAP[token]
    digits = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if token in digits:
        return digits[token]
    if token == "十":
        return 10
    if token.startswith("十") and len(token) == 2 and token[1] in digits:
        return 10 + digits[token[1]]
    if len(token) == 2 and token[0] in digits and token[1] == "十":
        return digits[token[0]] * 10
    if len(token) == 3 and token[0] in digits and token[1] == "十" and token[2] in digits:
        return digits[token[0]] * 10 + digits[token[2]]
    return None


def _extract_dates(text: str) -> list[dict[str, Any]]:
    """Extract all solar/lunar dates from Chinese or ISO text with calendar metadata."""
    found: list[dict[str, Any]] = []
    used_spans: list[tuple[int, int]] = []

    def overlaps(s: int, e: int) -> bool:
        return any(not (e <= us or s >= ue) for us, ue in used_spans)

    # 1. Explicit Lunar dates: 农历1990年闰五月十五 / 阴历1990年腊月十五 / 农历1990-05-15
    lunar_re = re.compile(
        r"(农历|阴历)\s*(\d{4})\s*[年\-/\.]\s*(闰)?\s*(正|冬|腊|十二|十一|[一二三四五六七八九十]|\d{1,2})\s*[月\-/\.]\s*"
        r"(初[一二三四五六七八九十]|廿[一二三四五六七八九]|二十[一二三四五六七八九]|三十|二十|十[一二三四五六七八九]|\d{1,2})\s*(?:日|号)?"
    )
    for m in lunar_re.finditer(text):
        y = int(m.group(2))
        is_leap = bool(m.group(3))
        mo = _parse_cn_number(m.group(4))
        dy = _parse_cn_number(m.group(5))
        if mo is not None and dy is not None:
            found.append({
                "calendar": CalendarType.LUNAR,
                "year": y,
                "month": mo,
                "day": dy,
                "is_leap": is_leap,
                "raw": m.group(0),
                "start": m.start(),
                "end": m.end(),
            })
            used_spans.append((m.start(), m.end()))

    # 2. ISO or Chinese solar dates (4-digit year): 1998-05-12 / 1998年5月12日 / 2026/11/28
    solar_re = re.compile(
        r"(公历|阳历)?\s*(\d{4})\s*(?:年|[-/\.])\s*(\d{1,2})\s*(?:月|[-/\.])\s*(\d{1,2})\s*(?:日|号)?"
    )
    for m in solar_re.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        y, mo, dy = int(m.group(2)), int(m.group(3)), int(m.group(4))
        found.append({
            "calendar": CalendarType.SOLAR,
            "year": y,
            "month": mo,
            "day": dy,
            "is_leap": False,
            "raw": m.group(0),
            "start": m.start(),
            "end": m.end(),
        })
        used_spans.append((m.start(), m.end()))

    # 3. Colloquial 2-digit Chinese years: 98年5月12号 / 95年三月初八 / 02年7月1日
    short_year_re = re.compile(
        r"(公历|阳历|农历|阴历)?\s*(?<!\d)(\d{2})\s*年\s*(闰)?\s*"
        r"(正|冬|腊|十二|十一|[一二三四五六七八九十]|\d{1,2})\s*月\s*"
        r"(初[一二三四五六七八九十]|廿[一二三四五六七八九]|二十[一二三四五六七八九]|三十|二十|十[一二三四五六七八九]|\d{1,2})\s*(?:日|号)?"
    )
    for m in short_year_re.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        prefix = m.group(1) or ""
        yy = int(m.group(2))
        y = (2000 + yy) if yy <= 29 else (1900 + yy)
        is_leap = bool(m.group(3))
        mo = _parse_cn_number(m.group(4))
        dy = _parse_cn_number(m.group(5))
        if mo is not None and dy is not None:
            is_lunar = prefix in {"农历", "阴历"} or is_leap or m.group(5).startswith(("初", "廿"))
            found.append({
                "calendar": CalendarType.LUNAR if is_lunar else CalendarType.SOLAR,
                "year": y,
                "month": mo,
                "day": dy,
                "is_leap": is_leap,
                "raw": m.group(0),
                "start": m.start(),
                "end": m.end(),
            })
            used_spans.append((m.start(), m.end()))

    found.sort(key=lambda x: x["start"])
    return found


def _resolve_relative_date(text: str, today: date | None = None) -> str | None:
    """Resolve Chinese relative dates: 今天/明天/后天/这周六/下周一/下个月8号."""
    ref = today or date.today()
    if "今天" in text or "今日" in text or "现在" in text:
        return ref.isoformat()
    if "明天" in text or "明日" in text:
        return (ref + timedelta(days=1)).isoformat()
    if "后天" in text:
        return (ref + timedelta(days=2)).isoformat()

    wd_map = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
    wm = re.search(r"(这|本|下)周([一二三四五六日天])", text)
    if wm:
        which, wd_ch = wm.group(1), wm.group(2)
        target_wd = wd_map[wd_ch]
        cur_wd = ref.weekday()
        if which in {"这", "本"}:
            delta = (target_wd - cur_wd) % 7
            return (ref + timedelta(days=delta)).isoformat()
        delta = (7 - cur_wd) + target_wd
        return (ref + timedelta(days=delta)).isoformat()

    nm = re.search(r"下个?月\s*(\d{1,2})\s*(?:日|号)", text)
    if nm:
        day_n = int(nm.group(1))
        y, mo = (ref.year + 1, 1) if ref.month == 12 else (ref.year, ref.month + 1)
        max_d = py_calendar.monthrange(y, mo)[1]
        if 1 <= day_n <= max_d:
            return date(y, mo, day_n).isoformat()
    return None


def _extract_time(text: str) -> tuple[str | None, str | None]:
    """Extract HH:MM or Chinese colloquial/shichen time. Returns (hhmm, note)."""
    # 1. Explicit HH:MM
    m = re.search(r"(?<!\d)(\d{1,2})\s*[:：]\s*(\d{2})(?!\d)", text)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= mi <= 59:
            return f"{h:02d}:{mi:02d}", None

    # 2. Colloquial Chinese time: 早8点半 / 下午两点二十 / 晚上11点半 / 凌晨0点30分
    col_re = re.compile(
        r"(凌晨|早上|早|上午|中午|下午|傍晚|晚上|夜里|晚)?\s*"
        r"(\d{1,2}|二十[一二三]|十[一二三四五六七八九]?|[零一二两三四五六七八九])\s*"
        r"[点时]\s*(半|一刻|三刻|\d{1,2}\s*分?|[一二三四五]?十[一二三四五六七八九]?分?)?"
    )
    for cm in col_re.finditer(text):
        period, h_tok, m_tok = cm.group(1) or "", cm.group(2), cm.group(3) or ""
        # Avoid false positives like "3点原因" unless period or minute or '时' context is strong
        if not period and not m_tok and cm.group(0).endswith("点"):
            after = text[cm.end() : cm.end() + 4]
            if re.match(r"(建议|原因|说明|问题|分歧|原则|要求)", after):
                continue
        h = _parse_cn_number(h_tok)
        if h is None or h > 24:
            continue
        mi = 0
        if m_tok == "半":
            mi = 30
        elif m_tok == "一刻":
            mi = 15
        elif m_tok == "三刻":
            mi = 45
        elif m_tok:
            clean_m = m_tok.replace("分", "").strip()
            pm = _parse_cn_number(clean_m)
            if pm is not None and 0 <= pm <= 59:
                mi = pm
        if period in {"下午", "傍晚", "晚上", "夜里", "晚"} and 1 <= h <= 11:
            h += 12
        elif period == "中午" and 1 <= h <= 10:
            h += 12
        elif period == "凌晨" and h == 12:
            h = 0
        if h == 24:
            h = 0
        if 0 <= h <= 23:
            return f"{h:02d}:{mi:02d}", None

    # 3. Shichen: 早子时 / 晚子时 / 辰时 / 申时
    sc = re.search(r"(早子|晚子|夜子|[子丑寅卯辰巳午未申酉戌亥])时", text)
    if sc:
        key = sc.group(1)
        return SHICHEN_TO_HHMM[key], f"按传统时辰「{key}时」折算为代表时刻 {SHICHEN_TO_HHMM[key]}"

    return None, None


def _extract_gender(text: str) -> Gender | None:
    if re.search(r"(?:^|[，,、。\s（(])(男|男性|男命|乾造|男孩|男生)(?:$|[，,、。\s）)生])", text):
        return Gender.MALE
    if re.search(r"(?:^|[，,、。\s（(])(女|女性|女命|坤造|女孩|女生)(?:$|[，,、。\s）)生])", text):
        return Gender.FEMALE
    if "男命" in text or "乾造" in text:
        return Gender.MALE
    if "女命" in text or "坤造" in text:
        return Gender.FEMALE
    return None


def _extract_place(text: str) -> str | None:
    m = _PLACE_RE.search(text)
    if m:
        return m.group(1)
    # Also allow explicit "出生地：XXX" or "地点：XXX"
    m2 = re.search(r"(?:出生地|出生城市|地点|坐标)[：:\s为是]{1,3}([\u4e00-\u9fa5A-Za-z]{2,14})", text)
    if m2:
        cand = m2.group(1)
        if not re.match(r"^(未知|不清楚|不知道|没有|无)$", cand):
            return cand
    return None


def _extract_activity(text: str) -> tuple[str | None, str | None]:
    # Sort longer phrases first so "签租房合同" matches before "签约"
    for phrase in sorted(ACTIVITY_TO_HUANGLI.keys(), key=len, reverse=True):
        if phrase in text:
            return phrase, phrase
    # Check generic "适合XXX吗"
    m = re.search(r"(?:适合|宜不宜|好不好|可以|能不能)([\u4e00-\u9fa5]{2,8})(?:吗|不|呢|？|\?)", text)
    if m:
        raw = m.group(1)
        return raw, raw
    return None, None


_TAROT_ZH_TO_ID: dict[str, str] = {
    "愚者": "major-00", "魔术师": "major-01", "女祭司": "major-02", "皇后": "major-03",
    "皇帝": "major-04", "教皇": "major-05", "恋人": "major-06", "战车": "major-07",
    "力量": "major-08", "隐者": "major-09", "命运之轮": "major-10", "正义": "major-11",
    "倒吊人": "major-12", "死神": "major-13", "节制": "major-14", "恶魔": "major-15",
    "高塔": "major-16", "星星": "major-17", "月亮": "major-18", "太阳": "major-19",
    "审判": "major-20", "世界": "major-21",
}
for _s_key, _s_zh in (("wands", "权杖"), ("cups", "圣杯"), ("swords", "宝剑"), ("pentacles", "星币")):
    for _r_key, _r_zh in (
        ("ace", "王牌"), ("02", "二"), ("03", "三"), ("04", "四"), ("05", "五"),
        ("06", "六"), ("07", "七"), ("08", "八"), ("09", "九"), ("10", "十"),
        ("page", "侍从"), ("knight", "骑士"), ("queen", "皇后"), ("king", "国王"),
    ):
        _TAROT_ZH_TO_ID[f"{_s_zh}{_r_zh}"] = f"{_s_key}-{_r_key}"

# Longest card names first so e.g. '星币皇后' matches before '皇后'
_TAROT_ZH_PATTERN = re.compile(
    r"(" + "|".join(re.escape(k) for k in sorted(_TAROT_ZH_TO_ID, key=len, reverse=True)) + r")"
    r"\s*(?:[（(]\s*)?(正位|逆位)(?:\s*[)）])?"
)


def _extract_tarot_params(text: str) -> tuple[list[str] | None, list[str] | None, str | None, str]:
    cards: list[str] | None = None
    orientations: list[str] | None = None
    seed: str | None = None
    spread = "situation-action-outcome"

    # 1. Explicit machine tokens (allow spaces after commas so legacy handoffs never truncate!)
    cm = re.search(r"card_ids?\s*[:=]\s*([a-z0-9,\-_\s]+?)(?=[;；。\n]|$)", text, re.IGNORECASE)
    if cm:
        parsed = [c.strip().lower() for c in cm.group(1).split(",") if c.strip()]
        if parsed:
            cards = parsed
    om = re.search(r"orientations?\s*[:=]\s*([a-z,\s]+?)(?=[;；。\n]|$)", text, re.IGNORECASE)
    if om:
        parsed_o = [o.strip().lower() for o in om.group(1).split(",") if o.strip() in {"upright", "reversed"}]
        if parsed_o:
            orientations = parsed_o
    sm = re.search(r"seed\s*[:=]\s*\"?([^\s,，。;；\"（(]+)\"?", text, re.IGNORECASE)
    if sm:
        seed = sm.group(1).strip()

    # 2. Natural Chinese drawn-card parsing (e.g., "1. 过去：倒吊人（正位）")
    if not cards:
        zh_matches = _TAROT_ZH_PATTERN.findall(text)
        if len(zh_matches) >= 3:
            seen: set[str] = set()
            c_list: list[str] = []
            o_list: list[str] = []
            for name_zh, orient_zh in zh_matches:
                cid = _TAROT_ZH_TO_ID.get(name_zh)
                if cid and cid not in seen:
                    seen.add(cid)
                    c_list.append(cid)
                    o_list.append("reversed" if orient_zh == "逆位" else "upright")
                if len(c_list) == 3:
                    break
            if len(c_list) == 3:
                cards = c_list
                orientations = o_list

    # 3. Spread resolution: honor explicit spread ID or exact Chinese spread name FIRST
    sp_m = re.search(
        r"spread\s*[:=]\s*(situation-action-outcome|past-present-future|you-other-relationship|mind-body-spirit|cause-problem-advice|celtic-cross|zodiac-12)",
        text,
        re.IGNORECASE,
    )
    if sp_m:
        spread = sp_m.group(1).lower()
    elif "情境-行动-结果" in text:
        spread = "situation-action-outcome"
    elif "过去-现在-未来" in text or ("过去" in text and "未来" in text):
        spread = "past-present-future"
    elif "你-对方-关系" in text:
        spread = "you-other-relationship"
    elif "身-心-灵" in text or "身心灵" in text:
        spread = "mind-body-spirit"
    elif "原因-问题-建议" in text:
        spread = "cause-problem-advice"
    elif "凯尔特" in text:
        spread = "celtic-cross"
    elif "十二宫" in text:
        spread = "zodiac-12"
    elif "关系" in text or "感情" in text or "恋爱" in text:
        spread = "you-other-relationship"
    elif "卡住" in text or "原因" in text:
        spread = "cause-problem-advice"

    return cards, orientations, seed, spread


def validate_date_dict(d: dict[str, Any]) -> str | None:
    """Validate calendar date validity and supported year bounds."""
    y, mo, dy = d["year"], d["month"], d["day"]
    if y < 1800 or y > 2200:
        return f"年份 {y} 超出常规历法范围（八字/黄历支持 1900–2100，占星支持 1885–2098）。"
    if mo < 1 or mo > 12:
        return f"月份「{mo}」不合法，应在 1–12 之间。"
    if d["calendar"] == CalendarType.SOLAR:
        max_day = py_calendar.monthrange(y, mo)[1]
        if dy < 1 or dy > max_day:
            return f"公历 {y} 年 {mo} 月没有 {dy} 日（该月最多 {max_day} 天），请核对日期。"
    else:
        if dy < 1 or dy > 30:
            return f"农历日期「{dy}」不合法，应在初一(1)至三十(30)之间。"
        try:
            d["solar_date"] = lunar_to_solar(y, mo, dy, d["is_leap"]).toYmd()
        except ValueError as exc:
            return str(exc)
    return None


_CHITCHAT_RE = re.compile(
    r"^(你好|您好|哈喽|嗨|hi|hello|在吗|早上好|下午好|晚上好|"
    r"(你|请问你|这里|这个(助手|系统|工具|网站|产品)?)?(能|可以|会)(干什么|做什么|帮我做什么|干嘛|提供什么(服务|功能))|"
    r"(你是谁|介绍一下你自己|自我介绍|怎么用|如何使用|怎么使用这个工具|使用指南|功能介绍|帮助))[\s？?！!。.]*$",
    re.IGNORECASE,
)

_ASTRO_SIGNS_AND_TERMS = (
    r"占星|星盘|本命盘|星座|上升星座|太阳星座|月亮星座|宫位|相位|行星|尊贵|水逆|水星逆行|"
    r"白羊座|金牛座|双子座|巨蟹座|狮子座|处女座|天秤座|天蝎座|射手座|摩羯座|水瓶座|双鱼座|"
    r"Placidus|整宫制|分宫制|四轴|天顶|合盘|比较盘|组合盘|黄金黎明|容许度|北交点|南交点|星象"
)
_TAROT_TERMS = (
    r"塔罗|抽牌|抽三张|牌阵|大阿卡纳|小阿卡纳|正逆位|正位|逆位|card_id|tarot|"
    r"愚者牌?|魔术师牌?|女祭司牌?|皇后牌?|皇帝牌?|教皇牌?|恋人牌|战车牌?|隐者牌?|"
    r"命运之轮|倒吊人|死神牌?|节制牌?|恶魔牌?|高塔牌?|星星牌?|审判牌?|世界牌|"
    r"权杖|圣杯|宝剑|星币"
)
_BAZI_TERMS = (
    r"紫微斗数|紫微星|命宫主星|化禄|化忌|八字|四柱|日主|十神|喜用神|调候|穷通宝典|三命通会|滴天髓|渊海子平|子平真诠|"
    r"千里命稿|神峰通考|果老星宗|格局|纳音|天干|地支|干支|五行|藏干|正官|七杀|偏官|"
    r"正财|偏财|正印|偏印|枭神|食神|伤官|比肩|劫财|天乙贵人|文昌贵人|驿马|桃花|旬空|"
    r"立春|时辰|真太阳时|早晚子时|甲木|乙木|丙火|丁火|戊土|己土|庚金|辛金|壬水|癸水"
)
_HUANGLI_THEORY_TERMS = (
    r"黄历|老黄历|择日|择吉|看日子|吉日|黄道吉日|宜忌|冲煞|冲.*生肖|犯冲|建除|值神|"
    r"彭祖百忌|廿八宿|二十八宿|协纪辨方书|玉匣记|梅花易数|梅花心易|起卦|体用生克|六十四卦|"
    r"尚书|洪范|庶征|天人感应|白虎通义|春秋繁露|周易|易经|易經|卦辞|爻辞|卦象|卦意|解卦|卦[》的里象是有]|卦$"
)
_HUANGLI_ACTION_TERMS = (
    r"黄历|老黄历|择日|看日子|吉日|黄道吉日|宜忌|冲煞|冲.*生肖|犯冲|吉时|适不适合|适合.*吗|"
    r"讲究|测吉凶|占吉凶|搬家|签约|签合同|租房|开业|结婚|领证|入职|出行|出门|动土|入宅"
)
_EVERYDAY_STYLE_RE = re.compile(
    r"(?:我|自己)?(?:适合|应该|要不要)?穿什么颜色(?:的)?(?:衣服|衣裳)?|"
    r"什么颜色(?:的)?(?:衣服|衣裳)(?:适合|好看|显白|显气色)|"
    r"(?:穿搭|穿衣搭配|衣服搭配)(?:建议|推荐|怎么搭配|怎么穿)",
    re.IGNORECASE,
)
_EXPLICIT_TRADITIONAL_ADVICE_RE = re.compile(
    r"八字|四柱|命盘|命盤|命理|五行|喜用神|用神|占星|星盘|星盤|星座|"
    r"塔罗|塔羅|黄历|黃曆|民俗|命局"
)


def _studio_request(raw: str) -> ParsedRequest | None:
    """Keep the question separate from the studio's result and suggested instructions.

    The visible message is also what saved conversations resend on retry. Resolve
    only complete handoffs, never arbitrary book titles, card names or dates.
    """
    req = ParsedRequest(raw_text=raw)
    if raw.startswith("我想用塔罗牌占卜一件事：") and "我在灵感占卜台采用" in raw:
        req.intents = [TaskIntent.TAROT_DRAW]
        req.systems = [KnowledgeSystem.ASTROLOGY_TAROT]
        question, _, layout = raw.partition("\n\n我在灵感占卜台采用")
        req.reading_question = question.split("：", 1)[1].strip()
        spread = re.match(r"「([^」]+)」牌阵", layout)
        rows = re.findall(r"^([123])\. ([^：\n]+)：([^\n（]+)（(正位|逆位)）\s*$", layout, re.M)
        if (not spread or spread[1] not in THREE_CARD_SPREADS or [r[0] for r in rows] != ["1", "2", "3"]
                or "-".join(r[1] for r in rows) != spread[1]
                or any(r[2] not in _TAROT_ZH_TO_ID for r in rows)
                or len({r[2] for r in rows}) != 3):
            req.validation_errors.append("无法核对三张牌的位置与正逆位，请从抽牌台重新发送这组牌。")
        else:
            req.tarot_cards = [_TAROT_ZH_TO_ID[r[2]] for r in rows]
            req.tarot_orientations = ["reversed" if r[3] == "逆位" else "upright" for r in rows]
            req.tarot_spread = THREE_CARD_SPREADS[spread[1]]
        return req

    lot = re.match(r"^(?:我心中所问是「(.*?)」，)?刚才在典籍答案之书抽到\s*(.*)", raw, re.S)
    if lot:
        req.intents = [TaskIntent.ORACLE_READING]
        req.reading_question = lot[1] or ""
        for number, card in enumerate(ORACLE_CARDS, 1):
            expected = f"{card['source']} 的「{card['quote']}」（主题：{card['theme']}）"
            if lot[2].startswith(expected):
                req.oracle = {"card_no": number, **card}
                break
        if not req.oracle:
            req.validation_errors.append("签文、主题和出处无法核对，请从答案之书重新发送原签。")
        return req

    if raw.startswith("我刚通过梅花易数（") and "起得一卦" in raw:
        req.intents = [TaskIntent.MEIHUA_READING]
        req.systems = [KnowledgeSystem.HUANGLI_FOLKLORE]
        cast = re.search(
            r"）起得一卦：本卦「([^」]+)」（上([乾兑离震巽坎艮坤])下([乾兑离震巽坎艮坤])），"
            r"互卦「([^」]+)」，变卦「([^」]+)」，第\s*([1-6])\s*爻动，(.*?)。"
            r"(?:所问之事：「(.*?)」。)?请", raw, re.S)
        if cast:
            ben, upper, lower, hu, bian, moving, state, question = cast.groups()
            result = resolve_meihua(upper, lower, int(moving))
            ty = result["ti_yong"]
            expected = (f"体卦{ty['ti']['trigram']}({ty['ti']['wuxing']})、用卦{ty['yong']['trigram']}({ty['yong']['wuxing']})，"
                        f"初势「{ty['ben']['relation']}·{ty['ben']['verdict']}」，终局「{ty['bian']['relation']}·{ty['bian']['verdict']}」")
            if state == expected and [ben, hu, bian] == [result[k]["name"] for k in ("ben_gua", "hu_gua", "bian_gua")]:
                req.meihua = result
                req.reading_question = question or ""
        if not req.meihua:
            req.validation_errors.append("卦名、动爻和体用关系无法核对，请从起卦页重新发送原卦。")
        return req
    return None


def parse_user_request(text: str, session: SessionState) -> ParsedRequest:
    """Step 1 Ontology Parser: identify intents, extract slots, validate bounds & preconditions."""
    raw = (text or "").strip()
    if studio := _studio_request(raw.replace("\r\n", "\n")):
        return studio
    req = ParsedRequest(raw_text=raw)

    # Explicit confirmation / cancellation of pending mock write
    has_pending = any(a.status == "pending" for a in session.pending_actions.values())
    if has_pending and _CONFIRM_RE.match(raw):
        req.intents = [TaskIntent.CONFIRM_ACTION]
        return req
    if has_pending and _CANCEL_RE.match(raw):
        req.intents = [TaskIntent.CANCEL_ACTION]
        return req

    # Greetings / capability introduction (instant helpful response, never "insufficient evidence")
    if _CHITCHAT_RE.match(raw) or CAPABILITY.fullmatch(re.sub(r"\s+", "", raw)):
        req.intents = [TaskIntent.CHITCHAT]
        return req

    if declines_chart(raw):
        return ParsedRequest(raw_text=raw, intents=[TaskIntent.DIALOGUE])

    # Intent classification via comprehensive domain signals
    wants_bazi = bool(re.search(rf"({_BAZI_TERMS})", raw))
    wants_dayun = bool(re.search(r"(大运|流年|起运|十年运|今年运势|明年运势|202\d年运势|运程)", raw))
    wants_astro = bool(re.search(rf"({_ASTRO_SIGNS_AND_TERMS})", raw, re.IGNORECASE))
    wants_transit = bool(re.search(r"(行运|推运|太阳弧|次限推运|近期星象|过境|transit)", raw, re.IGNORECASE))
    wants_almanac_action = bool(re.search(rf"({_HUANGLI_ACTION_TERMS})", raw))
    wants_huangli_theory = bool(re.search(rf"({_HUANGLI_THEORY_TERMS})", raw))
    wants_tarot = bool(re.search(rf"({_TAROT_TERMS})", raw, re.IGNORECASE))
    wants_meihua = bool(re.search(r"(梅花易数|起一卦|时间起卦|附.*起卦)", raw))
    wants_solar_arc = bool(re.search(r"(太阳弧|次限推运)", raw))
    req.want_cast_meihua = wants_meihua
    req.want_solar_arc = wants_solar_arc

    # Detect explicit mock write intents (supports both VO and 把-constructions)
    if re.search(r"(存个?提醒|设个?提醒|创建提醒|加个?提醒|记个?提醒|保存提醒|建个?.*提醒|帮我记下来.*日子|把.*提醒.{0,6}(保存|存|写|建))", raw):
        req.write_intents.append(MockWriteType.CREATE_ALMANAC_REMINDER)
    if re.search(r"((保存|存入|记录|归档).{0,8}(命盘|档案|生辰|资料)|把.{0,12}(命盘|档案|生辰|资料).{0,8}(保存|存入|记录|归档))", raw):
        req.write_intents.append(MockWriteType.SAVE_PROFILE)
    if re.search(r"((保存|存入|记录|归档).{0,8}(占卜|抽牌|解读|推演|排盘)?记录|把.{0,12}(占卜|抽牌|解读|推演|排盘)?记录.{0,8}(保存|存入|记录|归档))", raw):
        req.write_intents.append(MockWriteType.SAVE_DIVINATION_RECORD)

    # Reference to previously remembered chart
    reuse_signal = bool(re.search(r"(刚才的?命盘|上面的?命盘|我的命盘|结合命盘|按我的八字|按我的星盘|顺便看|接着看|再帮我看|上轮)", raw))
    req.reuse_existing_profile = reuse_signal and (session.profile is not None)

    # Extract dates & classify them into birth_date vs target_date
    dates = _extract_dates(raw)
    for d in dates:
        err = validate_date_dict(d)
        if err:
            req.validation_errors.append(err)

    birth_date_dict: dict[str, Any] | None = None
    target_date_dict: dict[str, Any] | None = None

    pending = session.pending_request
    birth_cue = bool(re.search(r"出生|生于|生日|生辰|生在", raw))
    if session.last_almanac and not birth_cue and not (wants_bazi or wants_astro or wants_dayun or wants_transit):
        if re.search(r"^(那|换成|改成|改到|再看|换到|换到哪天)", raw) and (dates or _resolve_relative_date(raw)):
            wants_almanac_action = True
    if pending and TaskIntent.ALMANAC_ZERI in pending.intents and not birth_cue and dates:
        wants_almanac_action = True

    if len(dates) >= 2:
        if len(dates) > 2 or (not birth_cue and wants_almanac_action and not (wants_bazi or wants_astro)):
            req.validation_errors.append("请每次提供一个待查日期。如果还要核对个人命盘，请注明哪个是出生日期。")
        else:
            birth_date_dict, target_date_dict = dates
            if re.search(r"生于|出生于|出生日期", raw[dates[0]["end"]:dates[1]["start"]]) or "出生" in raw[dates[1]["end"]:]:
                birth_date_dict, target_date_dict = dates[1], dates[0]
    elif len(dates) == 1:
        d0 = dates[0]
        if not birth_cue and (wants_almanac_action or wants_transit or (wants_dayun and session.profile)):
            target_date_dict = d0
        else:
            birth_date_dict = d0

    # Relative date keywords for target_date (今天/明天/后天/这周六/下周一/下个月8号)
    if target_date_dict is None and (wants_almanac_action or wants_transit):
        rel = _resolve_relative_date(raw)
        if rel:
            req.target_date = rel
        elif re.search(r"下个?月\s*\d{1,2}\s*(?:日|号)", raw):
            req.validation_errors.append("下个月没有这个日期，请核对。")

    if target_date_dict and not req.validation_errors:
        req.target_date = target_date_dict.get("solar_date") or f"{target_date_dict['year']:04d}-{target_date_dict['month']:02d}-{target_date_dict['day']:02d}"

    # Extract target year for Liunian/Transit
    ym = re.search(r"(20\d{2}|19\d{2})\s*年(?:流年|大运|运势|行运)", raw)
    if ym:
        req.target_year = int(ym.group(1))
    elif "明年" in raw:
        req.target_year = date.today().year + 1
    elif "今年" in raw or "当年" in raw:
        req.target_year = date.today().year
    elif req.target_date:
        req.target_year = int(req.target_date[:4])

    for match in re.finditer(r"(?<!\d)(\d{1,2})\s*[:：]\s*(\d{2})(?!\d)", raw):
        if int(match[1]) > 23 or int(match[2]) > 59:
            req.validation_errors.append("时间应在 00:00 至 23:59 之间，请核对时分。")
    hhmm, _time_note = _extract_time(raw)
    gender = _extract_gender(raw)
    place = _extract_place(raw)
    req.clear_birth_time = bool(re.search(r"不知道时辰|时辰未知|忘了几点|不确定时辰|没有出生时间|不知道几点", raw))
    birth_time = birth_place = None
    if birth_date_dict and target_date_dict:
        for index, item in enumerate(dates):
            segment = raw[item["end"]:dates[index + 1]["start"] if index + 1 < len(dates) else None]
            if item == birth_date_dict:
                birth_time, birth_place = _extract_time(segment)[0], _extract_place(segment)
            else:
                req.target_time, req.target_place = _extract_time(segment)[0], _extract_place(segment)
    elif not birth_date_dict and (wants_almanac_action or wants_transit or target_date_dict):
        req.target_time, req.target_place = hhmm, place
    elif birth_date_dict or wants_bazi or wants_astro or pending or session.profile:
        birth_time, birth_place = hhmm, place

    if birth_date_dict or gender or birth_time or birth_place or req.clear_birth_time:
        bdate_str = (
            f"{birth_date_dict['year']:04d}-{birth_date_dict['month']:02d}-{birth_date_dict['day']:02d}"
            if birth_date_dict
            else None
        )
        req.profile_patch = BirthProfile(
            calendar=birth_date_dict["calendar"] if birth_date_dict else CalendarType.SOLAR,
            birth_date=bdate_str,
            solar_date_resolved=birth_date_dict.get("solar_date") if birth_date_dict else None,
            is_leap_month=bool(birth_date_dict["is_leap"]) if birth_date_dict else False,
            birth_time=birth_time,
            gender=gender,
            birth_place=birth_place,
        )

    act_norm, act_raw = _extract_activity(raw)
    if not act_norm and wants_almanac_action and not birth_cue:
        if pending and TaskIntent.ALMANAC_ZERI in pending.intents:
            act_norm = pending.activity
        elif session.last_almanac and re.search(r"那|换|改|再看|还是|同样", raw):
            act_norm = (session.last_almanac.get("assessment") or {}).get("activity")
    req.activity = act_norm
    req.activity_raw = act_raw

    if wants_tarot:
        cards, orients, seed, spread = _extract_tarot_params(raw)
        req.tarot_cards = cards
        req.tarot_orientations = orients
        req.tarot_seed = seed
        req.tarot_spread = spread

    # Assemble intents & target knowledge systems
    intents: list[TaskIntent] = []
    systems: list[KnowledgeSystem] = []

    # Check if user explicitly asks to DRAW tarot cards vs asking theory about a card
    wants_tarot_draw = bool(
        req.tarot_cards
        or re.search(r"(抽牌|抽三张|帮我抽|抽一张|抽取了|亲手抽出|起牌|card_id|seed=)", raw, re.IGNORECASE)
    )

    # Conceptual / classical knowledge Q&A (no birth date, no target date, not asking to draw/cast)
    is_theory_qa = bool(
        re.search(
            r"(什么是|是什么|什么意思|啥意思|有哪些|怎么看|怎么算|怎么查|怎么调候|怎么论|怎么起卦|"
            r"出处|典籍|原文|口诀|讲究什么|区别|分歧|如何判定|解释一下|介绍一下|规则是什么|"
            r"代表什么|什么含义|寓意|性格怎么样|好不好用|讲什么的)",
            raw,
        )
    ) and not birth_date_dict and not target_date_dict and not req.target_date and not wants_tarot_draw and not reuse_signal

    # Also treat pure conceptual "某星座/某塔罗牌/某术语" questions without personal calculation cues as KNOWLEDGE_QA
    has_personal_cue = bool(
        re.search(
            r"(排八字|排盘|排个|批八字|算八字|想看八字|想算命|^算命$|排星盘|排本命盘|看我的|算出我的|推演|我的大运|我的行运|帮我算|帮我排|帮我看|给我排|给我算|接着看|接着帮我看)",
            raw,
        )
    )
    no_personal_calc_signal = (
        not birth_date_dict
        and not target_date_dict
        and not req.target_date
        and req.target_year is None
        and not wants_tarot_draw
        and not reuse_signal
        and not has_personal_cue
    )

    everyday_style = bool(_EVERYDAY_STYLE_RE.search(raw)) and not (
        _EXPLICIT_TRADITIONAL_ADVICE_RE.search(raw)
        or wants_bazi or wants_dayun or wants_astro or wants_transit
        or wants_almanac_action or wants_huangli_theory or wants_tarot or wants_meihua
        or reuse_signal or birth_date_dict or target_date_dict or req.target_date
        or req.write_intents or has_personal_cue
    )

    if not (req.write_intents or wants_tarot_draw or dates or has_personal_cue or detect_unsupported_system(raw)
            or re.search(r"《|原文|出处|重新|再抽|再起", raw)) and (
            BIRTH_HELP.search(raw) or refers_to_reading(raw, session)):
        return ParsedRequest(raw_text=raw, intents=[TaskIntent.DIALOGUE])

    # Positive domain signals select a tool. Unmarked prose, including short
    # follow-ups, is conversation and must not acquire a default Bazi query.
    traditional = bool(re.search(
        r"《[^》]+》|典籍|原文|古籍|出处|古文|"
        r"排盘|算命|命理|命盘|日柱|时柱|年柱|月柱|生肖|五行|十二地支|节气|农历|公历|紫微|斗数|用神|"
        r"抽签|求签|签文|解签|占卜|解牌|解盘|今日运势|运势如何|婚配|生辰", raw))
    # '适合…吗' alone often occurs in unrelated conversation.
    calendar_request = wants_huangli_theory or (wants_almanac_action and (
        act_norm in ACTIVITY_TO_HUANGLI or re.search(r"吉时|测吉凶|占吉凶|讲究|领证|结婚|出行|搬家|入职|出门|签约|开业|动土|入宅|租房", raw)))
    detail = bool(req.profile_patch and (pending or session.profile) and (
        birth_cue or req.clear_birth_time or re.fullmatch(r"(?:性别[为是：:]?)?[男女](?:性|生)?[。]?", raw)
        or re.search(r"改成|改为|更正|补充|时刻|出生地|^[上下早晚午夜凌\d]+[点时:：]", raw)))
    birth_details = birth_date_dict and re.fullmatch(
        r"(?:我的?|我是|生于|出生于?)?(?:公历|阳历|农历|阴历)?[\d年月日号./:\s，,早上晚午下凌晨点时分男女闰初一二三四五六七八九十正冬腊-]+", raw)
    if not (everyday_style or traditional or wants_bazi or wants_dayun or wants_astro or wants_transit
            or calendar_request or wants_tarot or wants_tarot_draw or wants_meihua or req.write_intents
            or birth_cue or detail or detect_unsupported_system(raw)
            or birth_details or (dates and pending)):
        return ParsedRequest(raw_text=raw, intents=[TaskIntent.DIALOGUE])

    if everyday_style:
        intents.append(TaskIntent.EVERYDAY_ADVICE)
    elif (is_theory_qa or no_personal_calc_signal) and not req.write_intents and not detect_unsupported_system(raw):
        intents.append(TaskIntent.KNOWLEDGE_QA)
        if wants_astro or wants_transit or wants_tarot:
            systems.append(KnowledgeSystem.ASTROLOGY_TAROT)
        if wants_huangli_theory or wants_almanac_action or wants_meihua:
            systems.append(KnowledgeSystem.HUANGLI_FOLKLORE)
        if wants_bazi or wants_dayun:
            systems.append(KnowledgeSystem.BAZI_CLASSICS)
        if not systems:
            systems.append(KnowledgeSystem.BAZI_CLASSICS)
    else:
        unsupported = detect_unsupported_system(raw)
        if wants_bazi:
            intents.append(TaskIntent.BAZI_NATAL)
            systems.append(KnowledgeSystem.BAZI_CLASSICS)
        if wants_dayun:
            intents.append(TaskIntent.BAZI_FORTUNE)
            if KnowledgeSystem.BAZI_CLASSICS not in systems:
                systems.append(KnowledgeSystem.BAZI_CLASSICS)
        if wants_astro:
            intents.append(TaskIntent.ASTRO_NATAL)
            systems.append(KnowledgeSystem.ASTROLOGY_TAROT)
        if wants_transit:
            intents.append(TaskIntent.ASTRO_TRANSIT)
            if KnowledgeSystem.ASTROLOGY_TAROT not in systems:
                systems.append(KnowledgeSystem.ASTROLOGY_TAROT)
        if wants_tarot_draw or (wants_tarot and not is_theory_qa):
            intents.append(TaskIntent.TAROT_DRAW)
            if KnowledgeSystem.ASTROLOGY_TAROT not in systems:
                systems.append(KnowledgeSystem.ASTROLOGY_TAROT)
        if wants_almanac_action:
            intents.append(TaskIntent.ALMANAC_ZERI)
            systems.append(KnowledgeSystem.HUANGLI_FOLKLORE)
            if session.bazi_chart or birth_date_dict or reuse_signal:
                if KnowledgeSystem.BAZI_CLASSICS not in systems:
                    systems.append(KnowledgeSystem.BAZI_CLASSICS)

        # Generic "排盘" OR explicit birth info without naming system -> default to natal chart (ONLY if not unsupported)
        if not intents and not unsupported and (
            "排盘" in raw
            or "算命" in raw
            or "命盘" in raw
            or (birth_details and not pending)
            or (birth_date_dict is not None and re.search(r"(出生|生于|生日|生辰|性格|事业|感情|优势|特点|解读|分析|看看我)", raw))
        ):
            intents.append(TaskIntent.BAZI_NATAL)
            systems.append(KnowledgeSystem.BAZI_CLASSICS)
            if birth_date_dict is not None and birth_place:
                intents.append(TaskIntent.ASTRO_NATAL)
                systems.append(KnowledgeSystem.ASTROLOGY_TAROT)

        if not intents and req.write_intents:
            if MockWriteType.CREATE_ALMANAC_REMINDER in req.write_intents:
                intents.append(TaskIntent.ALMANAC_ZERI)
                systems.append(KnowledgeSystem.HUANGLI_FOLKLORE)
            elif session.bazi_chart:
                intents.append(TaskIntent.BAZI_NATAL)
                systems.append(KnowledgeSystem.BAZI_CLASSICS)
            elif session.astro_chart:
                intents.append(TaskIntent.ASTRO_NATAL)
                systems.append(KnowledgeSystem.ASTROLOGY_TAROT)

        if len(set(systems)) >= 2:
            intents.append(TaskIntent.CROSS_SYSTEM)

    if not intents:
        intents.append(TaskIntent.KNOWLEDGE_QA)
        systems.append(KnowledgeSystem.BAZI_CLASSICS)

    supplemental = bool(req.profile_patch and not (wants_astro or wants_dayun or wants_transit
                        or wants_almanac_action or wants_tarot or req.write_intents or is_theory_qa))
    if supplemental and pending:
        intents = pending.intents.copy()
        systems = pending.systems.copy()
        req.target_year = req.target_year or pending.target_year
        req.target_date = req.target_date or pending.target_date
    elif supplemental and session.profile and not birth_date_dict:
        intents, systems = [], []
        if session.bazi_chart:
            intents.append(TaskIntent.BAZI_NATAL)
            systems.append(KnowledgeSystem.BAZI_CLASSICS)
        if session.astro_chart:
            intents.append(TaskIntent.ASTRO_NATAL)
            systems.append(KnowledgeSystem.ASTROLOGY_TAROT)
    req.intents = intents or [TaskIntent.KNOWLEDGE_QA]
    req.systems = list(dict.fromkeys(systems))
    if not req.systems and TaskIntent.EVERYDAY_ADVICE not in req.intents:
        req.systems = [KnowledgeSystem.BAZI_CLASSICS]
    req.knowledge_query = raw

    effective = merge_profile(session.profile, req.profile_patch, req.clear_birth_time)
    effective_birth_date = (effective.solar_date_resolved or effective.birth_date) if effective else None
    effective_gender = effective.gender if effective else None

    needs_birth = any(
        i in req.intents
        for i in (
            TaskIntent.BAZI_NATAL,
            TaskIntent.BAZI_FORTUNE,
            TaskIntent.ASTRO_NATAL,
            TaskIntent.ASTRO_TRANSIT,
        )
    )

    if needs_birth and not effective_birth_date and not req.validation_errors:
        req.missing_fields.append("出生日期（公历或农历年月日）")

    # Dayun calculation strictly needs gender
    if TaskIntent.BAZI_FORTUNE in req.intents and effective_birth_date and not effective_gender:
        req.missing_fields.append("性别（男/女，用于确定大运顺逆排方向）")

    # Partial birth info like "1998年出生，帮我排八字" (year only, missing month/day)
    if (
        needs_birth
        and not effective_birth_date
        and re.search(r"(19\d{2}|20\d{2})\s*年", raw)
        and "出生日期（公历或农历年月日）" not in req.missing_fields
    ):
        req.missing_fields.append("具体出生月份与日期（及出生时辰）")

    # Almanac without target date -> default to today ONLY if user says "今天/最近/近期",
    # otherwise if asking specific date without valid date, ask or use today with warning
    if (
        TaskIntent.ALMANAC_ZERI in req.intents
        and not req.target_date
        and not req.validation_errors
    ):
        # Allow "这周六/下周一/近期" or missing date to ask for exact date if ambiguous
        if re.search(r"(选个日子|挑个日子|哪天合适|具体哪天)", raw):
            req.missing_fields.append("拟定备选日期（如 YYYY-MM-DD）")
        else:
            previous_date = ((session.last_almanac or {}).get("almanac") or {}).get("solar")
            req.target_date = previous_date if previous_date and re.search(r"那天|同一天|刚才|提醒", raw) else date.today().isoformat()

    # Calendar year bounds enforcement
    if effective_birth_date and not req.validation_errors:
        by = int(effective_birth_date[:4])
        if (TaskIntent.BAZI_NATAL in req.intents or TaskIntent.BAZI_FORTUNE in req.intents) and not (
            BAZI_MIN_YEAR <= by <= BAZI_MAX_YEAR
        ):
            req.validation_errors.append(
                f"八字排盘仅支持 {BAZI_MIN_YEAR}–{BAZI_MAX_YEAR} 年，您输入的出生年份 {by} 超出支持区间，系统不进行手算替代。"
            )
        if (TaskIntent.ASTRO_NATAL in req.intents or TaskIntent.ASTRO_TRANSIT in req.intents) and not (
            ASTRO_MIN_YEAR <= by <= ASTRO_MAX_YEAR
        ):
            req.validation_errors.append(
                f"西洋占星历表仅支持 {ASTRO_MIN_YEAR}–{ASTRO_MAX_YEAR} 年，您输入的出生年份 {by} 超出支持区间，无法出盘。"
            )

    if req.target_date and not req.validation_errors:
        ty = int(req.target_date[:4])
        if TaskIntent.ALMANAC_ZERI in req.intents and not (BAZI_MIN_YEAR <= ty <= BAZI_MAX_YEAR):
            req.validation_errors.append(
                f"黄历择日仅支持 {BAZI_MIN_YEAR}–{BAZI_MAX_YEAR} 年，目标年份 {ty} 超出支持范围。"
            )
        if TaskIntent.ASTRO_TRANSIT in req.intents and not (ASTRO_MIN_YEAR <= ty <= ASTRO_MAX_YEAR):
            req.validation_errors.append(
                f"占星行运仅支持 {ASTRO_MIN_YEAR}–{ASTRO_MAX_YEAR} 年，目标年份 {ty} 超出支持范围。"
            )

    return req


def merge_profile(existing: BirthProfile | None, patch: BirthProfile | None,
                  clear_time: bool = False) -> BirthProfile | None:
    """A different date or calendar starts a fresh profile, including the leap flag."""
    if not patch:
        return existing.model_copy(deep=True) if existing else None
    if not existing or (existing.birth_date and patch.birth_date and (
        patch.birth_date != existing.birth_date or patch.calendar != existing.calendar
        or patch.is_leap_month != existing.is_leap_month
    )):
        merged = patch.model_copy(deep=True)
    else:
        data = existing.model_dump()
        for field in ("name", "birth_date", "birth_time", "gender", "birth_place", "lat", "lon", "tz"):
            if getattr(patch, field) is not None:
                data[field] = getattr(patch, field)
        if patch.birth_date:
            data.update(calendar=patch.calendar, is_leap_month=patch.is_leap_month,
                        solar_date_resolved=patch.solar_date_resolved or patch.birth_date)
        merged = BirthProfile(**data)
    if clear_time:
        merged.birth_time = None
    if merged != existing:
        merged.verified = False
    return merged


def evaluate_almanac_bazi_conflicts(
    almanac: dict[str, Any],
    bazi: dict[str, Any] | None,
    activity: str | None = None,
    weather: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Mechanical conflict & veto assessment aligning zhanshi-jixiong SKILL.md rules."""
    yi = almanac.get("yi") or []
    ji = almanac.get("ji") or []
    xiongsha = almanac.get("xiongsha") or []
    jishen = almanac.get("jishen") or []
    chong_zodiac = (almanac.get("chong") or {}).get("zodiac")
    cur_sc = almanac.get("current_shichen") or {}
    cur_sc_chong = cur_sc.get("chong_zodiac")
    tianshen = almanac.get("tianshen") or {}

    mapped_terms = ACTIVITY_TO_HUANGLI.get(activity or "", [])
    matched_yi = [t for t in mapped_terms if t in yi]
    matched_ji = [t for t in mapped_terms if t in ji]

    conflicts: list[dict[str, Any]] = []
    vetoes: list[dict[str, Any]] = []
    irresolvable_veto = False

    # 1. Natal zodiac clash (day or current shichen) — counted ONCE if both layer 1 & 2 see it
    if bazi:
        user_zodiac = bazi.get("zodiac")
        if user_zodiac and chong_zodiac == user_zodiac:
            msg = f"当日冲煞（冲{chong_zodiac}）正冲当事人属相（属{user_zodiac}），属传统择日不可解之凶警示。"
            conflicts.append({"type": "zodiac_day_clash", "severity": "high", "detail": msg})
            vetoes.append({"rule": "#1 正冲本命生肖(日)", "detail": msg, "irresolvable": True})
            irresolvable_veto = True
        elif user_zodiac and cur_sc_chong == user_zodiac:
            msg = f"拟定时辰（{cur_sc.get('shichen_label', '')}）冲{cur_sc_chong}，正冲当事人属相（属{user_zodiac}）。"
            conflicts.append({"type": "zodiac_hour_clash", "severity": "high", "detail": msg})
            vetoes.append({"rule": "#1 正冲本命生肖(时)", "detail": msg, "irresolvable": True})
            irresolvable_veto = True

        # Day-branch vs Natal day-branch / month-branch clash (六冲)
        day_zhi = ((almanac.get("bazi_of_day") or {}).get("day") or "  ")[-1:]
        natal_day_zhi = ((bazi.get("bazi") or {}).get("day") or "  ")[-1:]
        natal_month_zhi = ((bazi.get("bazi") or {}).get("month") or "  ")[-1:]
        if day_zhi and natal_day_zhi and ZHI_CHONG.get(day_zhi) == natal_day_zhi:
            conflicts.append({
                "type": "day_pillar_clash",
                "severity": "medium",
                "detail": f"流日地支「{day_zhi}」与本命日支「{natal_day_zhi}」相冲（{day_zhi}{natal_day_zhi}冲），变动感较强。",
            })
        if day_zhi and natal_month_zhi and ZHI_CHONG.get(day_zhi) == natal_month_zhi:
            conflicts.append({
                "type": "month_pillar_clash",
                "severity": "medium",
                "detail": f"流日地支「{day_zhi}」冲本命月令「{natal_month_zhi}」（冲提纲），宜预留缓冲时间。",
            })

    # 2. Classic major xiongsha: 月破 / 四废 / 往亡 (for travel) / 归忌
    hit_major_sha = [s for s in ("月破", "四废") if s in xiongsha]
    if activity in {"出行", "旅游", "旅行", "出差"} and "往亡" in xiongsha:
        hit_major_sha.append("往亡")
    if hit_major_sha:
        msg = f"当日凶神见「{'、'.join(hit_major_sha)}」，依《协纪辨方书》为重要忌煞。"
        vetoes.append({"rule": "#2 重要凶煞", "detail": msg, "irresolvable": True})
        irresolvable_veto = True

    # 3. Day 黑道 + Current hour 凶 (operational cautious threshold)
    if tianshen.get("type") == "黑道" and cur_sc.get("luck") == "凶":
        vetoes.append({
            "rule": "#3 日时叠凶(审慎判据)",
            "detail": f"当日值神{tianshen.get('name')}属黑道，且拟定时辰{cur_sc.get('shichen_label')}为凶（本系统审慎判据，非典籍原文）。",
            "irresolvable": False,
        })

    # 4. Extreme weather reality safety risk
    if weather and (weather.get("wuxing") or {}).get("is_extreme_any"):
        vetoes.append({
            "rule": "#4 极端天气现实风险",
            "detail": "气象数据显示当日存在极端天气风险，现实安全优先于民俗择日。",
            "irresolvable": False,
        })

    # 5. ji contains 诸事不宜 OR (yi contains 馀事勿取 and activity not in yi)
    if "诸事不宜" in ji:
        vetoes.append({"rule": "#5 忌栏诸事不宜", "detail": "黄历忌栏标注「诸事不宜」。", "irresolvable": True})
        irresolvable_veto = True
    elif "馀事勿取" in yi and mapped_terms and not matched_yi:
        vetoes.append({
            "rule": "#5 馀事勿取",
            "detail": f"黄历宜栏标注「馀事勿取」，且「{activity}」不在当日宜项中。",
            "irresolvable": False,
        })

    # Base color from activity match + jianchu (zhixing)
    jianchu = almanac.get("zhixing") or almanac.get("jianchu", "")
    if matched_yi and not matched_ji:
        base_tendency = "偏吉"
    elif matched_ji and not matched_yi:
        base_tendency = "偏凶"
    elif matched_yi and matched_ji:
        base_tendency = "分歧"
    else:
        if jianchu in {"成", "开", "定"}:
            base_tendency = "偏吉"
        elif jianchu in {"破", "危", "闭"}:
            base_tendency = "偏凶"
        else:
            base_tendency = "偏平"

    # Tier determination (exact top-down rule)
    if len(vetoes) >= 2 or irresolvable_veto:
        verdict = "凶·宜改期"
    elif len(vetoes) == 1 or base_tendency in {"偏凶", "分歧"} or len(conflicts) > 0:
        verdict = "平·宜谨慎"
    elif base_tendency == "偏吉":
        verdict = "吉"
    else:
        verdict = "平·宜谨慎"

    de_sheng_sha = [s for s in ("天德", "月德", "天赦", "天德合", "月德合") if s in jishen]

    return {
        "activity": activity,
        "mapped_huangli_terms": mapped_terms,
        "matched_yi": matched_yi,
        "matched_ji": matched_ji,
        "base_tendency": base_tendency,
        "verdict": verdict,
        "conflicts": conflicts,
        "vetoes": vetoes,
        "mitigating_jishen": de_sheng_sha,
        "has_bazi_cross_check": bazi is not None,
    }
