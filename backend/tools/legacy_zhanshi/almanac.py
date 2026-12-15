#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
almanac.py —— 事发日/时的「黄历 + 四柱 + 逐时辰吉凶」，可选梅花易数时间起卦。

完全离线（依赖 scripts/vendor/lunar_python，MIT，纯 Python）。

用法:
    python3 almanac.py 2026-07-09                 # 当日黄历 + 逐时辰
    python3 almanac.py 2026-07-09 14:30           # 附「当下时辰」定位
    python3 almanac.py 2026-07-09 14:30 --cast    # 附梅花易数时间起卦
    python3 almanac.py 2026-07-09 14:30 --json    # 只输出 JSON

输出的是**术语**（宜/忌/建除/值神/廿八宿/神煞…）；术语释义见
    references/huangli-terms.md  与  references/shensha-fangwei.md
起卦只输出**卦数与卦名**，断辞见 references/meihua-yishu.md 与 references/liushisi-gua.md

时刻语义：传入的 HH:MM 按**用户所在地的本地钟点**解释，不做真太阳时（经度）校正，
也不处理夏令时。时辰交界（每个奇数点整）附近可能相差一位时辰。

梅花起卦（--cast）只由**时刻**决定，与「谁问、问什么」无关——同一时辰同一卦。
"""
from __future__ import annotations

import sys

if __package__:
    from . import _lunar_common as C
else:
    import _lunar_common as C

# 梅花易数「时间起卦法」的常量
BAGUA_MOD = 8   # 八卦取余
YAO_MOD = 6     # 六爻取动爻

# 体用生克八法（《梅花易數·体用总诀》）。
# 键为 wuxing_relation(用五行, 体五行) 的结果 —— 即「用」对「体」的作用方向。
# 之所以给出显式断语，是因为「被生/被克」这类关系词单看极易被误读
# （`用对体=被生` 实为「用被体生」→ 体生用 → 耗损），断卦一步错则整层作废。
TIYONG_VERDICT = {
    "生":   {"relation": "用生体", "verdict": "大吉", "gloss": "他来助我，有进益之喜"},
    "被生": {"relation": "体生用", "verdict": "小凶", "gloss": "我去耗他，有耗失之患"},
    "克":   {"relation": "用克体", "verdict": "大凶", "gloss": "他来克我，诸事凶"},
    "被克": {"relation": "体克用", "verdict": "小吉", "gloss": "我能胜他，可成而费力"},
    "比和": {"relation": "体用比和", "verdict": "吉", "gloss": "百事顺遂"},
}


def _clean(items) -> list:
    """lunar-python 用 ['无'] 表示空；归一化为 []。返回新列表。"""
    if not items:
        return []
    return [x for x in items if x != "无"]


# lunar-python 的 getTimes() 返回 13 条：index 0 = 早子时(00:00-00:59)，
# index 12 = 晚子时(23:00-23:59)，中间 1..11 依次为丑…亥。
# 因此 index = (hour + 1) // 2 对 0..23 全域成立（0→0, 23→12）。
LATE_ZI_INDEX = 12


def _hour_range(idx: int) -> str:
    """时辰索引 → 钟点区间，便于用户择吉时。"""
    if idx == 0:
        return "00:00–00:59"
    if idx == LATE_ZI_INDEX:
        return "23:00–23:59"
    start = 2 * idx - 1
    return f"{start:02d}:00–{start + 1:02d}:59"


def _shichen_entry(t, idx: int) -> dict:
    """一个时辰的黄历条目。纯读取，不修改入参。"""
    gz = t.getGanZhi()
    zhi = gz[1]
    prefix = "早" if idx == 0 else ("晚" if idx == LATE_ZI_INDEX else "")
    return {
        "index": idx,
        "shichen": zhi,
        "shichen_label": f"{prefix}{zhi}时",
        "shichen_name": C.SHICHEN_NAME[zhi] + "时",
        "hour_range": _hour_range(idx),
        "ganzhi": gz,
        "tianshen": t.getTianShen(),
        "tianshen_type": t.getTianShenType(),   # 黄道 / 黑道
        "luck": t.getTianShenLuck(),            # 吉 / 凶
        "yi": _clean(t.getYi()),
        "ji": _clean(t.getJi()),
        "chong": t.getChongDesc(),
        # 该时辰所冲生肖，单列出来供「当刻是否正冲本命」做机械比对
        # （日级冲与时级冲可以不同：日冲兔而巳时冲猪，属猪者恰在临出发那一刻受冲）
        "chong_zodiac": t.getChongShengXiao(),
        "sha": t.getSha(),
    }


def _cast_numbers(lunar, hour: int) -> dict:
    """
    时间起卦法的取数（《梅花易數》卷一占例）。

    上卦 = (年支数 + 农历月 + 农历日) mod 8            （余 0 取 8）
    下卦 = (年支数 + 农历月 + 农历日 + 时支数) mod 8    （余 0 取 8）
    动爻 = (年支数 + 农历月 + 农历日 + 时支数) mod 6    （余 0 取 6，即上爻）

    年支数/时支数：子1 丑2 … 亥12（地支序数，非公历年）。月/日用**农历**数（闰月取其月数）。
    回归基线见 test_scripts.py 的「观梅占」：辰5+十二月12+十七日17+申时9 → 泽火革之泽山咸。
    """
    year_zhi = lunar.getYearZhi()
    time_zhi = C.hour_to_zhi(hour)
    year_num = C.zhi_index(year_zhi)
    month_num = abs(lunar.getMonth())   # 闰月为负数，取绝对值作月数
    day_num = lunar.getDay()
    time_num = C.zhi_index(time_zhi)

    upper_sum = year_num + month_num + day_num
    lower_sum = upper_sum + time_num
    return {
        "year_zhi": year_zhi, "year_num": year_num,
        "lunar_month": month_num, "is_leap_month": lunar.getMonth() < 0,
        "lunar_day": day_num,
        "time_zhi": time_zhi, "time_num": time_num,
        "upper_sum": upper_sum, "lower_sum": lower_sum,
        "upper_n": upper_sum % BAGUA_MOD or BAGUA_MOD,
        "lower_n": lower_sum % BAGUA_MOD or BAGUA_MOD,
        "moving": lower_sum % YAO_MOD or YAO_MOD,       # 1..6，自下而上
    }


def _hu_gua(lines: tuple) -> dict:
    """互卦（断事之中）：下互取本卦 2·3·4 爻，上互取 3·4·5 爻。lines 自下而上、1-indexed→0-indexed。"""
    return C.hexagram_of(C.trigram_of_lines(lines[2:5]), C.trigram_of_lines(lines[1:4]))


def _bian_gua(lines: tuple, moving: int) -> dict:
    """变卦（断事之末）：动爻反其阴阳，再拆上下卦。不修改入参。"""
    changed = list(lines)
    changed[moving - 1] = 1 - changed[moving - 1]
    return C.hexagram_of(C.trigram_of_lines(tuple(changed[3:6])),
                         C.trigram_of_lines(tuple(changed[0:3])))


def _ti_yong(upper: str, lower: str, moving: int, bian: dict) -> dict:
    """
    定体用并出断语。体用：**有动爻之卦为「用」**，无动爻之卦为「体」。
    断以「用对体」的作用为准（用生体大吉、用克体大凶…），变卦「用位」之卦对体断结局。
    """
    if moving <= 3:                                   # 动爻在下卦（初二三）
        yong_tri, ti_tri = lower, upper
    else:                                             # 动爻在上卦（四五六）
        yong_tri, ti_tri = upper, lower

    ti_wx = C.TRIGRAM_WUXING[ti_tri]
    yong_to_ti = C.wuxing_relation(C.TRIGRAM_WUXING[yong_tri], ti_wx)

    bian_tri = bian["upper"] if moving > 3 else bian["lower"]   # 变卦中「用」位之卦
    bian_to_ti = C.wuxing_relation(C.TRIGRAM_WUXING[bian_tri], ti_wx)

    return {
        "ti": {"trigram": ti_tri, "wuxing": ti_wx},                            # 体：占者/所问之主
        "yong": {"trigram": yong_tri, "wuxing": C.TRIGRAM_WUXING[yong_tri]},   # 用：所问之事
        "ben": {"raw": yong_to_ti, **TIYONG_VERDICT[yong_to_ti]},              # 事之初
        "bian": {"raw": bian_to_ti, **TIYONG_VERDICT[bian_to_ti]},             # 事之末
    }


def _meihua_cast(lunar, hour: int) -> dict:
    """
    梅花易数·时间起卦法。只出「卦数与卦象 + 体用断语」等确定性结果，
    卦辞与情境解释留给上层查 references/{meihua-yishu,liushisi-gua}.md。
    """
    n = _cast_numbers(lunar, hour)
    upper = C.XIANTIAN_NUM_TO_TRIGRAM[n["upper_n"]]
    lower = C.XIANTIAN_NUM_TO_TRIGRAM[n["lower_n"]]
    moving = n["moving"]

    lines = C.hexagram_lines(upper, lower)          # 自下而上 6 爻
    bian = _bian_gua(lines, moving)

    return {
        "method": "时间起卦法（年月日时）",
        "inputs": {k: n[k] for k in ("year_zhi", "year_num", "lunar_month", "is_leap_month",
                                     "lunar_day", "time_zhi", "time_num",
                                     "upper_sum", "lower_sum")},
        "upper_trigram": {"name": upper, "num": n["upper_n"], "wuxing": C.TRIGRAM_WUXING[upper]},
        "lower_trigram": {"name": lower, "num": n["lower_n"], "wuxing": C.TRIGRAM_WUXING[lower]},
        "moving_yao": moving,
        "moving_in": "下卦(内)" if moving <= 3 else "上卦(外)",
        "ben_gua": C.hexagram_of(upper, lower),     # 本卦：断事之初
        "hu_gua": _hu_gua(lines),                   # 互卦：断事之中
        "bian_gua": bian,                           # 变卦：断事之末
        "ti_yong": _ti_yong(upper, lower, moving, bian),
        "note": "体用断语已按《梅花易數·体用总诀》展开，直接采用 ti_yong.ben/bian 的 relation 与 verdict，"
                "不要从 raw 关系词自行推导方向。卦辞见 references/liushisi-gua.md。",
    }


def compute(g, hour, minute, want_cast: bool) -> dict:
    Solar = C.load_lunar()
    h = 0 if hour is None else hour
    m = 0 if minute is None else minute
    lunar = Solar.fromYmdHms(g.year, g.month, g.day, h, m, 0).getLunar()
    ec = lunar.getEightChar()

    raw_times = lunar.getTimes()
    if len(raw_times) != LATE_ZI_INDEX + 1:
        # 若 upstream 改变了时辰条数，(hour+1)//2 的索引映射即失效 —— 显式失败，不静默错配。
        C.fail(f"lunar-python getTimes() 返回 {len(raw_times)} 条，预期 {LATE_ZI_INDEX + 1} 条；"
               f"时辰索引映射失效", C.EXIT_MISSING_DEP)
    times = [_shichen_entry(t, i) for i, t in enumerate(raw_times)]

    payload = {
        "solar": g.isoformat(),
        "time": None if hour is None else f"{hour:02d}:{minute:02d}",
        "lunar": {
            "label": lunar.toString(),
            "year_ganzhi": lunar.getYearInGanZhi(),
            "month_ganzhi": lunar.getMonthInGanZhi(),
            "day_ganzhi": lunar.getDayInGanZhi(),
            "zodiac": lunar.getYearShengXiao(),
            "is_leap_month": lunar.getMonth() < 0,
            # 年柱(bazi_of_day.year)按立春起算，此处 year_ganzhi/zodiac 按正月初一起算
            "year_boundary_note": C.year_boundary_note(
                lunar.getYearInGanZhi(), ec.getYear(), lunar.getYearShengXiao()),
        },
        # 事发时刻四柱：月柱按节气分（非农历月），日柱为真日柱
        "bazi_of_day": {
            "year": ec.getYear(), "month": ec.getMonth(),
            "day": ec.getDay(), "time": None if hour is None else ec.getTime(),
        },
        "yi": _clean(lunar.getDayYi()),
        "ji": _clean(lunar.getDayJi()),
        "zhixing": lunar.getZhiXing(),                 # 建除十二值星
        "tianshen": {                                  # 值日十二神
            "name": lunar.getDayTianShen(),
            "type": lunar.getDayTianShenType(),        # 黄道 / 黑道
            "luck": lunar.getDayTianShenLuck(),        # 吉 / 凶
        },
        "xiu": {                                       # 二十八宿
            "full": lunar.getXiu() + lunar.getZheng() + lunar.getAnimal(),
            "xiu": lunar.getXiu(),
            "luck": lunar.getXiuLuck(),
        },
        "pengzu": {"gan": lunar.getPengZuGan(), "zhi": lunar.getPengZuZhi()},
        "chong": {                                     # 冲煞
            "desc": lunar.getDayChongDesc(),
            "zodiac": lunar.getDayChongShengXiao(),
            "sha": lunar.getDaySha(),
        },
        "jishen": _clean(lunar.getDayJiShen()),        # 吉神宜趋
        "xiongsha": _clean(lunar.getDayXiongSha()),    # 凶神宜忌
        "positions": {
            "xi": lunar.getDayPositionXiDesc(),
            "cai": lunar.getDayPositionCaiDesc(),
            "fu": lunar.getDayPositionFuDesc(),
            "tai": lunar.getDayPositionTai(),
        },
        "nine_star": lunar.getDayNineStar().toString(),
        "jieqi": {
            "prev": [lunar.getPrevJieQi().getName(), lunar.getPrevJieQi().getSolar().toYmd()],
            "next": [lunar.getNextJieQi().getName(), lunar.getNextJieQi().getSolar().toYmd()],
        },
        "times": times,
        # `index` 随行输出：择时建议只应推荐 index 大于 current_shichen.index 的时辰
        # （同一天里 index 严格按时间先后 0..12 排列），避免推荐已经过去的吉时。
        "auspicious_hours": [
            {"index": t["index"], "shichen": t["shichen_label"], "hour_range": t["hour_range"],
             "ganzhi": t["ganzhi"], "tianshen": t["tianshen"], "yi": t["yi"]}
            for t in times if t["luck"] == "吉"
        ],
    }

    if hour is not None:
        # index = (hour+1)//2 覆盖 0..23 → 0..12，正确区分早/晚子时
        payload["current_shichen"] = times[(hour + 1) // 2]

    if want_cast:
        if hour is None:
            C.fail("--cast 需要时刻参数（梅花时间起卦须用时支）：almanac.py <日期> <HH:MM> --cast",
                   C.EXIT_BAD_ARGS)
        payload["cast"] = _meihua_cast(lunar, hour)

    return payload


def human(o: dict) -> str:
    lines = [
        f"公历: {o['solar']}" + (f" {o['time']}" if o["time"] else ""),
        f"农历: {o['lunar']['label']}（{o['lunar']['zodiac']}年）",
        f"四柱: {o['bazi_of_day']['year']} {o['bazi_of_day']['month']} "
        f"{o['bazi_of_day']['day']} {o['bazi_of_day']['time'] or '—'}",
        "",
        f"宜: {'、'.join(o['yi']) or '（无）'}",
        f"忌: {'、'.join(o['ji']) or '（无）'}",
        f"建除值星: {o['zhixing']}    值日神: {o['tianshen']['name']}"
        f"（{o['tianshen']['type']}·{o['tianshen']['luck']}）",
        f"二十八宿: {o['xiu']['full']}（{o['xiu']['luck']}）    九星: {o['nine_star']}",
        f"冲煞: 冲{o['chong']['zodiac']} {o['chong']['desc']}，煞{o['chong']['sha']}",
        f"彭祖百忌: {o['pengzu']['gan']}；{o['pengzu']['zhi']}",
        f"吉神宜趋: {'、'.join(o['jishen']) or '（无）'}",
        f"凶神宜忌: {'、'.join(o['xiongsha']) or '（无）'}",
        f"方位: 喜神{o['positions']['xi']} 财神{o['positions']['cai']} 福神{o['positions']['fu']}",
        f"胎神: {o['positions']['tai']}",
        f"节气: {o['jieqi']['prev'][0]}({o['jieqi']['prev'][1]}) → {o['jieqi']['next'][0]}({o['jieqi']['next'][1]})",
        "黄道吉时: " + ("、".join(
            f"{h['shichen']}{h['hour_range']}（{h['tianshen']}）" for h in o["auspicious_hours"]
        ) or "（无）"),
    ]
    cur = o.get("current_shichen")
    if cur:
        lines.append(
            f"当下时辰: {cur['shichen_label']} {cur['hour_range']}（{cur['ganzhi']}）"
            f"{cur['tianshen']}·{cur['tianshen_type']}·{cur['luck']}，冲{cur['chong']}"
        )
        lines.append(f"　　该时辰宜: {'、'.join(cur['yi']) or '（无）'}")
        lines.append(f"　　该时辰忌: {'、'.join(cur['ji']) or '（无）'}")
    cast = o.get("cast")
    if cast:
        ty = cast["ti_yong"]
        lines += [
            "",
            f"【梅花易数·{cast['method']}】",
            f"上卦 {cast['upper_trigram']['name']}({cast['upper_trigram']['num']})  "
            f"下卦 {cast['lower_trigram']['name']}({cast['lower_trigram']['num']})  "
            f"动爻 第{cast['moving_yao']}爻（在{cast['moving_in']}）",
            f"本卦 {cast['ben_gua']['name']} → 互卦 {cast['hu_gua']['name']} → 变卦 {cast['bian_gua']['name']}",
            f"体卦 {ty['ti']['trigram']}({ty['ti']['wuxing']})  用卦 {ty['yong']['trigram']}({ty['yong']['wuxing']})",
            f"事之初: {ty['ben']['relation']} → {ty['ben']['verdict']}（{ty['ben']['gloss']}）",
            f"事之末: 变卦{ty['bian']['relation']} → {ty['bian']['verdict']}（{ty['bian']['gloss']}）",
        ]
    return "\n".join(lines)


def main(argv) -> int:
    want_json = "--json" in argv
    want_cast = "--cast" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]

    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return C.EXIT_BAD_ARGS

    g = C.parse_date_arg(args[0])
    hour = minute = None
    if len(args) > 1:
        hour, minute = C.parse_time_arg(args[1])

    payload = compute(g, hour, minute, want_cast)
    C.emit(payload, human(payload), want_json)
    return C.EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv))
