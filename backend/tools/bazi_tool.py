"""Read-Only Tool 1: Deterministic Bazi (Four Pillars) Calculator.

Upgrades Know-your-fate's bazi capability:
- Supports BOTH solar and lunar inputs (including leap months via Lunar.fromYmdHms).
- Validates leap-month existence explicitly (never silently falls back).
- Provides offline longitude-based true solar time reference & boundary warning.
- Handles early/late Zi hour (23:00-23:59) and Lichun vs Lunar-New-Year boundary note.
- Pure read-only deterministic facts; no side effects.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

_VENDOR_DIR = str(Path(__file__).resolve().parent / "vendor")
if _VENDOR_DIR not in sys.path:
    sys.path.insert(0, _VENDOR_DIR)

from lunar_python import Lunar, LunarYear, Solar  # type: ignore[import-not-found]

_CITIES_PATH = Path(__file__).resolve().parent / "data" / "cities.json"
_CITIES: dict[str, dict[str, Any]] = json.loads(_CITIES_PATH.read_text(encoding="utf-8"))

GAN_WUXING = {
    "甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
    "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水",
}
GAN_YINYANG = {
    "甲": "阳", "乙": "阴", "丙": "阳", "丁": "阴", "戊": "阳",
    "己": "阴", "庚": "阳", "辛": "阴", "壬": "阳", "癸": "阴",
}
ZHI_WUXING = {
    "子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
    "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水",
}
ZODIAC = {
    "子": "鼠", "丑": "牛", "寅": "虎", "卯": "兔", "辰": "龙", "巳": "蛇",
    "午": "马", "未": "羊", "申": "猴", "酉": "鸡", "戌": "狗", "亥": "猪",
}
MONTH_ZHI_WANG = {
    "寅": "木", "卯": "木", "巳": "火", "午": "火",
    "申": "金", "酉": "金", "亥": "水", "子": "水",
    "辰": "土", "未": "土", "戌": "土", "丑": "土",
}
WUXING_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
WUXING_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def compute_ten_god(day_master: str, target_gan: str) -> str:
    """Exact Ten-God relationship of target_gan relative to day_master."""
    dm_wx = GAN_WUXING.get(day_master, "")
    tg_wx = GAN_WUXING.get(target_gan, "")
    same_pol = GAN_YINYANG.get(day_master) == GAN_YINYANG.get(target_gan)
    if dm_wx == tg_wx:
        return "比肩" if same_pol else "劫财"
    if WUXING_SHENG.get(dm_wx) == tg_wx:
        return "食神" if same_pol else "伤官"
    if WUXING_KE.get(dm_wx) == tg_wx:
        return "偏财" if same_pol else "正财"
    if WUXING_KE.get(tg_wx) == dm_wx:
        return "七杀" if same_pol else "正官"
    if WUXING_SHENG.get(tg_wx) == dm_wx:
        return "偏印" if same_pol else "正印"
    return "正印"

YIMA_BY_ZHI = {
    "申": "寅", "子": "寅", "辰": "寅",
    "寅": "申", "午": "申", "戌": "申",
    "巳": "亥", "酉": "亥", "丑": "亥",
    "亥": "巳", "卯": "巳", "未": "巳",
}
TIANYI_BY_GAN = {
    "甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
    "乙": ("子", "申"), "己": ("子", "申"),
    "丙": ("亥", "酉"), "丁": ("亥", "酉"),
    "壬": ("卯", "巳"), "癸": ("卯", "巳"),
    "辛": ("午", "寅"),
}
TAOHUA_BY_ZHI = {
    "申": "酉", "子": "酉", "辰": "酉",
    "寅": "卯", "午": "卯", "戌": "卯",
    "巳": "午", "酉": "午", "丑": "午",
    "亥": "子", "卯": "子", "未": "子",
}
WENCHANG_BY_GAN = {
    "甲": "巳", "乙": "午", "丙": "申", "丁": "酉", "戊": "申",
    "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯",
}

HIDE_GAN_WEIGHT = (1.0, 0.5, 0.3)
STEM_WEIGHT = 1.0


def _wuxing_relation(subject: str, obj: str) -> str:
    if subject == obj:
        return "比和"
    if WUXING_SHENG.get(subject) == obj:
        return "生"
    if WUXING_SHENG.get(obj) == subject:
        return "被生"
    if WUXING_KE.get(subject) == obj:
        return "克"
    if WUXING_KE.get(obj) == subject:
        return "被克"
    return "无关"


def _pillar(gan: str, zhi: str, nayin: str, shishen_gan: str, hide_gan: list[str], shishen_zhi: list[str]) -> dict[str, Any]:
    return {
        "ganzhi": gan + zhi,
        "gan": gan,
        "zhi": zhi,
        "gan_wuxing": GAN_WUXING[gan],
        "zhi_wuxing": ZHI_WUXING[zhi],
        "nayin": nayin,
        "shishen_gan": shishen_gan,
        "hide_gan": list(hide_gan),
        "shishen_zhi": list(shishen_zhi),
        "zodiac": ZODIAC[zhi],
    }


def _wuxing_strength(pillars: list[dict[str, Any] | None]) -> dict[str, float]:
    score = {wx: 0.0 for wx in "木火土金水"}
    for p in pillars:
        if p is None:
            continue
        score[GAN_WUXING[p["gan"]]] += STEM_WEIGHT
        for i, hg in enumerate(p["hide_gan"]):
            w = HIDE_GAN_WEIGHT[i] if i < len(HIDE_GAN_WEIGHT) else HIDE_GAN_WEIGHT[-1]
            score[GAN_WUXING[hg]] += w
    return {wx: round(v, 2) for wx, v in score.items()}


def _hour_to_shichen_index(hour: int) -> int:
    return (hour + 1) // 2


_PROVINCE_PREFIX_RE = re.compile(r"^.{2,8}?(?:省|维吾尔自治区|回族自治区|壮族自治区|自治区)")
_ADMIN_SUFFIXES = ("特别行政区", "自治州", "地区", "市", "盟", "区", "县")


def _strip_admin_suffix(text: str) -> str:
    s = text.strip()
    for suffix in _ADMIN_SUFFIXES:
        if s.endswith(suffix) and len(s) > len(suffix) + 1:
            return s[: -len(suffix)]
    return s


def lookup_city_offline(place: str | None) -> dict[str, Any] | None:
    if not place:
        return None
    clean = place.strip()
    if not clean:
        return None

    # 1. Exact key match (e.g. "杭州", "吉林", "London")
    if clean in _CITIES:
        return {"key": clean, **_CITIES[clean]}

    # 2. Strip administrative suffix ("杭州市" -> "杭州", "香港特别行政区" -> "香港")
    stripped = _strip_admin_suffix(clean)
    if stripped in _CITIES:
        return {"key": stripped, **_CITIES[stripped]}

    # 3. Strip leading province/autonomous region ("吉林省长春市" -> "长春", not "吉林")
    without_prov = _PROVINCE_PREFIX_RE.sub("", clean).strip()
    if without_prov and without_prov != clean:
        if without_prov in _CITIES:
            return {"key": without_prov, **_CITIES[without_prov]}
        stripped_wp = _strip_admin_suffix(without_prov)
        if stripped_wp in _CITIES:
            return {"key": stripped_wp, **_CITIES[stripped_wp]}
        # Substring match within city portion after province (longest key first)
        matches = [k for k in _CITIES if k in without_prov]
        if matches:
            best = max(matches, key=len)
            return {"key": best, **_CITIES[best]}

    # 4. Substring match on full string (longest key first, e.g. "大理白族自治州" -> "大理")
    matches = [k for k in _CITIES if k in clean]
    if matches:
        best = max(matches, key=len)
        return {"key": best, **_CITIES[best]}

    # 5. Match against display_name (e.g. "Hangzhou" / "浙江省杭州市")
    clean_lower = clean.lower()
    for k, v in _CITIES.items():
        if clean_lower in str(v.get("display_name", "")).lower():
            return {"key": k, **v}
    return None


def lunar_to_solar(year: int, month: int, day: int, is_leap_month: bool,
                   hour: int = 0, minute: int = 0) -> Solar:
    """Use one validated conversion for natal, transit and almanac tools."""
    if not 1 <= month <= 12 or not 1 <= day <= 30:
        raise ValueError("请核对农历月份和日期。")
    ly = LunarYear.fromYear(year)
    leap_m = ly.getLeapMonth()
    if is_leap_month:
        if leap_m != month:
            raise ValueError(
                f"农历 {year} 年没有闰{month}月（该年闰月为：{'闰' + str(leap_m) + '月' if leap_m else '无闰月'}），请核对日期。"
            )
        lunar_month = -month
    else:
        lunar_month = month
    try:
        lunar_in = Lunar.fromYmdHms(year, lunar_month, day, hour, minute, 0)
    except Exception as exc:
        raise ValueError(f"农历日期无效（{year}年{'闰' if is_leap_month else ''}{month}月{day}日）：{exc}") from exc
    return lunar_in.getSolar()


def calc_bazi(
    *,
    birth_date: str,
    calendar: str = "solar",
    is_leap_month: bool = False,
    birth_time: str | None = None,
    gender: str | None = None,
    birth_place: str | None = None,
    use_true_solar_time: bool = False,
    late_zi_mode: str = "same_day",
    dst_adjust: bool = False,
) -> dict[str, Any]:
    """Compute deterministic Bazi natal chart from solar or lunar birth data."""
    if calendar not in {"solar", "lunar"} or (calendar == "solar" and is_leap_month):
        raise ValueError("请核对历法，闰月标记仅用于农历。")
    if late_zi_mode not in {"same_day", "next_day"}:
        raise ValueError("晚子时换日模式无效。")
    parts = birth_date.strip().split("-")
    if len(parts) != 3:
        raise ValueError(f"日期格式错误「{birth_date}」，需为 YYYY-MM-DD。")
    year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
    if not (1900 <= year <= 2100):
        raise ValueError(f"八字排盘仅支持 1900–2100 年，收到年份 {year}。")

    has_time = birth_time is not None and str(birth_time).strip() != ""
    hour, minute = 0, 0
    if has_time:
        tp = str(birth_time).strip().split(":")
        if len(tp) != 2:
            raise ValueError(f"时间格式错误「{birth_time}」，需为 HH:MM。")
        hour, minute = int(tp[0]), int(tp[1])
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(f"时间超出范围：{birth_time}")

    warnings: list[str] = []

    if calendar == "lunar":
        solar = lunar_to_solar(year, month, day, is_leap_month, hour, minute)
        lunar = solar.getLunar()
    else:
        try:
            date(year, month, day)
        except ValueError as exc:
            raise ValueError(f"公历日期无效（{birth_date}）：{exc}") from exc
        solar = Solar.fromYmdHms(year, month, day, hour, minute, 0)
        lunar = solar.getLunar()

    city = lookup_city_offline(birth_place)
    eff_solar = solar
    if has_time and (dst_adjust or (use_true_solar_time and city)):
        shift_min = 0.0
        if dst_adjust:
            shift_min -= 60.0
            warnings.append("已开启夏令时校正：出生钟点回拨 60 分钟后排盘。")
        if use_true_solar_time and city:
            lon_offset = round((city["lon"] - 120.0) * 4.0, 1)
            shift_min += lon_offset
            warnings.append(
                f"已开启真太阳时排盘：{city['display_name']}（东经 {city['lon']}°）经度校正 {lon_offset:+.1f} 分钟。"
            )
        if shift_min != 0.0:
            adj_calc_dt = datetime(solar.getYear(), solar.getMonth(), solar.getDay(), hour, minute) + timedelta(minutes=shift_min)
            eff_solar = Solar.fromYmdHms(
                adj_calc_dt.year, adj_calc_dt.month, adj_calc_dt.day, adj_calc_dt.hour, adj_calc_dt.minute, 0
            )
            lunar = eff_solar.getLunar()

    ec = lunar.getEightChar()
    # sect=2: early/late Zi (23:00-23:59 day pillar stays same); sect=1: 23:00 starts next day
    ec.setSect(1 if late_zi_mode == "next_day" else 2)

    year_p = _pillar(
        ec.getYearGan(), ec.getYearZhi(), ec.getYearNaYin(),
        ec.getYearShiShenGan(), ec.getYearHideGan(), ec.getYearShiShenZhi(),
    )
    month_p = _pillar(
        ec.getMonthGan(), ec.getMonthZhi(), ec.getMonthNaYin(),
        ec.getMonthShiShenGan(), ec.getMonthHideGan(), ec.getMonthShiShenZhi(),
    )
    day_p = _pillar(
        ec.getDayGan(), ec.getDayZhi(), ec.getDayNaYin(),
        ec.getDayShiShenGan(), ec.getDayHideGan(), ec.getDayShiShenZhi(),
    )
    time_p = None
    if has_time:
        time_p = _pillar(
            ec.getTimeGan(), ec.getTimeZhi(), ec.getTimeNaYin(),
            ec.getTimeShiShenGan(), ec.getTimeHideGan(), ec.getTimeShiShenZhi(),
        )
    else:
        warnings.append("未提供出生时辰：时柱置空，仅作三柱（六字）分析，绝不编造时柱。")

    if has_time and eff_solar.getHour() == 23:
        if late_zi_mode == "next_day":
            warnings.append("排盘时刻落于晚子时（23:00–23:59）：按传统流派已将日柱切换为次日干支。")
        else:
            warnings.append("排盘时刻落于晚子时（23:00–23:59）：采用早晚子时法，日柱不换日，时干按次日五鼠遁推算。")

    # True solar time longitude reference
    tst_ref = None
    if city and has_time:
        offset_min = round((city["lon"] - 120.0) * 4.0, 1)
        base_dt = datetime(solar.getYear(), solar.getMonth(), solar.getDay(), hour, minute)
        adj_dt = base_dt + timedelta(minutes=offset_min)
        crossed = _hour_to_shichen_index(base_dt.hour) != _hour_to_shichen_index(adj_dt.hour)
        tst_ref = {
            "place": city["display_name"],
            "lon": city["lon"],
            "longitude_offset_minutes": offset_min,
            "approx_true_solar_time": adj_dt.strftime("%H:%M"),
            "crosses_shichen_boundary": crossed,
        }
        if crossed:
            warnings.append(
                f"经度真太阳时提示：{city['display_name']}（东经 {city['lon']}°）较东八区平太阳时约偏移 {offset_min:+.1f} 分钟，"
                f"参考真太阳时约 {adj_dt.strftime('%H:%M')}，可能跨越时辰分界，请留意两种时柱流派差异。"
            )
    elif birth_place and not city:
        warnings.append(f"出生地「{birth_place}」未命中离线城市经度表，按标准钟点排盘。")

    # Lichun vs Lunar New Year boundary note
    lunar_year_gz = lunar.getYearInGanZhi()
    year_boundary_note = ""
    if lunar_year_gz != year_p["ganzhi"]:
        year_boundary_note = (
            f"正月初一与立春分界提示：农历年干支为「{lunar_year_gz}年（属{lunar.getYearShengXiao()}）」，"
            f"但八字年柱以立春为界，本造年柱为「{year_p['ganzhi']}」。"
        )
        warnings.append(year_boundary_note)

    # Solar term (JieQi) boundary proximity warning
    prev_jq = lunar.getPrevJie()
    next_jq = lunar.getNextJie()
    jieqi_info = {
        "prev_jie": {"name": prev_jq.getName(), "time": prev_jq.getSolar().toYmdHms()},
        "next_jie": {"name": next_jq.getName(), "time": next_jq.getSolar().toYmdHms()},
    }
    solar_ymd = f"{solar.getYear():04d}-{solar.getMonth():02d}-{solar.getDay():02d}"
    if eff_solar.toYmd() in {prev_jq.getSolar().toYmd(), next_jq.getSolar().toYmd()}:
        if not has_time:
            warnings.append("缺少时辰，交节日暂按零点列出年柱和月柱，补充时刻后需重新核对。")
        warnings.append(
            f"节气交界日提示：出生当日恰逢节气交接（{prev_jq.getName()} {prev_jq.getSolar().toYmdHms()} / "
            f"{next_jq.getName()} {next_jq.getSolar().toYmdHms()}），月柱与年柱精确取决于交节前后具体时刻。"
        )

    pillars = [year_p, month_p, day_p, time_p]
    day_gan = day_p["gan"]
    month_zhi = month_p["zhi"]
    wang_wuxing = MONTH_ZHI_WANG[month_zhi]
    day_wuxing = GAN_WUXING[day_gan]
    all_zhi = [p["zhi"] for p in pillars if p is not None]

    yima_zhi = YIMA_BY_ZHI[year_p["zhi"]]
    tianyi_zhi = TIANYI_BY_GAN[day_gan]
    taohua_zhi = TAOHUA_BY_ZHI[year_p["zhi"]]
    wenchang_zhi = WENCHANG_BY_GAN[day_gan]

    return {
        "calculation_basis": {
            "effective_date": eff_solar.toYmd(),
            "effective_time": eff_solar.toYmdHms()[11:16] if has_time else None,
            "late_zi_mode": late_zi_mode,
            "longitude_adjusted": bool(use_true_solar_time and city and has_time),
            "dst_adjusted": bool(dst_adjust and has_time),
        },
        "input_calendar": calendar,
        "input_date": birth_date,
        "input_is_leap_month": is_leap_month,
        "solar": solar_ymd,
        "time": f"{hour:02d}:{minute:02d}" if has_time else None,
        "has_time": has_time,
        "gender": gender,
        "birth_place": city["display_name"] if city else birth_place,
        "lunar": {
            "label": lunar.toString(),
            "year_ganzhi": lunar_year_gz,
            "month_chinese": ("闰" if lunar.getMonth() < 0 else "") + lunar.getMonthInChinese() + "月",
            "day_chinese": lunar.getDayInChinese(),
            "is_leap_month": lunar.getMonth() < 0,
        },
        "zodiac": lunar.getYearShengXiao(),
        "year_boundary_note": year_boundary_note,
        "bazi": {
            "year": year_p["ganzhi"],
            "month": month_p["ganzhi"],
            "day": day_p["ganzhi"],
            "time": time_p["ganzhi"] if time_p else None,
        },
        "pillars": {"year": year_p, "month": month_p, "day": day_p, "time": time_p},
        "day_master": {
            "gan": day_gan,
            "wuxing": day_wuxing,
            "yinyang": GAN_YINYANG[day_gan],
        },
        "wangshuai_inputs": {
            "month_zhi": month_zhi,
            "month_wang_wuxing": wang_wuxing,
            "de_ling": day_wuxing == wang_wuxing,
            "month_to_day_master": _wuxing_relation(wang_wuxing, day_wuxing),
            "wuxing_strength": _wuxing_strength(pillars),
        },
        "shensha": {
            "yima": {"zhi": yima_zhi, "present": yima_zhi in all_zhi},
            "tianyi": {"zhi": list(tianyi_zhi), "present": [z for z in tianyi_zhi if z in all_zhi]},
            "taohua": {"zhi": taohua_zhi, "present": taohua_zhi in all_zhi},
            "wenchang": {"zhi": wenchang_zhi, "present": wenchang_zhi in all_zhi},
        },
        "benming_nayin": year_p["nayin"],
        "benming_nayin_wuxing": year_p["nayin"][-1],
        "xun_kong": ec.getDayXunKong(),
        "jieqi": jieqi_info,
        "true_solar_time_ref": tst_ref,
        "warnings": warnings,
    }
