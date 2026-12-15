#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_lunar_common.py —— zhanshi-jixiong 脚本共用底座。

职责：
  1. 注入 vendor/ 下的 lunar-python（离线自包含，无需 pip install）
  2. 干支 / 五行 / 先天八卦 / 六十四卦 常量表
  3. 统一的 CLI 参数解析、错误退出、输出约定

错误约定（对齐 .claude/rules/common/coding-style.md：显式处理、不静默吞错）：
  退出码 0 成功 · 2 参数/日期格式错 · 3 日期超出支持范围 · 4 依赖缺失 · 5 运行期失败(网络等)
  失败时向 stdout 打印 {"error": "..."} 便于调用方（LLM）解析，同时向 stderr 打印人读信息。

本模块不做任何 I/O 副作用（除 fail() 主动退出），所有函数返回新对象，不原地修改入参。
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from typing import NoReturn

# ---------------------------------------------------------------- vendor 注入

_VENDOR_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor")

EXIT_OK = 0
EXIT_BAD_ARGS = 2
EXIT_OUT_OF_RANGE = 3
EXIT_MISSING_DEP = 4
EXIT_RUNTIME = 5      # 运行期失败（网络/数据源不可用等），非用户输入错误

# lunar-python 支持范围（其农历表覆盖区间；超出会给出错误或不可靠结果）
MIN_YEAR = 1900
MAX_YEAR = 2100


def fail(message: str, code: int) -> NoReturn:
    """
    显式失败：stdout 出结构化 error JSON，stderr 出人读信息，非 0 退出。绝不静默。

    标注 NoReturn 是必要的：调用方（如 parse_date_arg）在 fail() 之后直接使用变量，
    若类型检查器不知道本函数永不返回，会误报 possibly-undefined；更重要的是，
    这条契约锁死了「fail() 必定终止进程」——将来若改成可返回，调用方会真的 UnboundLocalError。
    """
    print(json.dumps({"error": message}, ensure_ascii=False))
    print(message, file=sys.stderr)
    sys.exit(code)


def load_lunar():
    """导入 vendored lunar-python。缺失即显式失败，不做静默降级。"""
    if _VENDOR_DIR not in sys.path:
        sys.path.insert(0, _VENDOR_DIR)
    try:
        from lunar_python import Solar  # noqa: WPS433 (运行时导入是 vendor 注入的必要条件)
    except ImportError as exc:
        fail(
            f"vendored lunar-python 缺失或损坏（{exc}）。"
            f"应存在于 {_VENDOR_DIR}/lunar_python/",
            EXIT_MISSING_DEP,
        )
    return Solar


# ---------------------------------------------------------------- 干支 / 五行

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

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
SHICHEN_NAME = {
    "子": "夜半", "丑": "鸡鸣", "寅": "平旦", "卯": "日出", "辰": "食时", "巳": "隅中",
    "午": "日中", "未": "日昳", "申": "哺时", "酉": "日入", "戌": "黄昏", "亥": "人定",
}

# 五行生克：SHENG[a] = a 所生者；KE[a] = a 所克者
WUXING_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
WUXING_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def wuxing_relation(subject: str, obj: str) -> str:
    """subject 对 obj 的五行关系。返回：比和/生/被生/克/被克。纯函数。"""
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


def year_boundary_note(lunar_year_ganzhi: str, pillar_year_ganzhi: str, zodiac: str) -> str:
    """
    生肖/农历年干支按**农历正月初一**翻年；八字**年柱**按**立春**翻年。
    两者每年有约两周不一致（正月初一与立春之间）。不一致时返回提示语，否则空串。
    不提示会让上层把「属兔」与「年柱壬寅」当成矛盾或张冠李戴。
    """
    if lunar_year_ganzhi == pillar_year_ganzhi:
        return ""
    return (f"注意：农历年干支为{lunar_year_ganzhi}（生肖{zodiac}，按正月初一起算），"
            f"而八字年柱为{pillar_year_ganzhi}（按立春起算）——"
            f"此日处于正月初一与立春之间，二者本就不同，非计算错误。")

def zhi_index(z: str) -> int:
    """地支序数：子=1 … 亥=12（梅花起卦用）。"""
    return ZHI.index(z) + 1


def hour_to_zhi(hour: int) -> str:
    """时辰地支。23:00-00:59 → 子。"""
    return ZHI[((hour + 1) // 2) % 12]


# ---------------------------------------------------------------- 先天八卦

# 先天八卦数（梅花易数起卦用）：乾1 兑2 离3 震4 巽5 坎6 艮7 坤8
XIANTIAN_NUM_TO_TRIGRAM = {1: "乾", 2: "兑", 3: "离", 4: "震", 5: "巽", 6: "坎", 7: "艮", 8: "坤"}
TRIGRAM_TO_XIANTIAN_NUM = {v: k for k, v in XIANTIAN_NUM_TO_TRIGRAM.items()}

# 三爻，自下而上（初爻, 二爻, 三爻），1=阳 0=阴
TRIGRAM_LINES = {
    "乾": (1, 1, 1), "兑": (1, 1, 0), "离": (1, 0, 1), "震": (1, 0, 0),
    "巽": (0, 1, 1), "坎": (0, 1, 0), "艮": (0, 0, 1), "坤": (0, 0, 0),
}
LINES_TO_TRIGRAM = {v: k for k, v in TRIGRAM_LINES.items()}

TRIGRAM_WUXING = {
    "乾": "金", "兑": "金", "离": "火", "震": "木",
    "巽": "木", "坎": "水", "艮": "土", "坤": "土",
}
TRIGRAM_SYMBOL = {
    "乾": "☰", "兑": "☱", "离": "☲", "震": "☳",
    "巽": "☴", "坎": "☵", "艮": "☶", "坤": "☷",
}
TRIGRAM_IMAGE = {
    "乾": "天", "兑": "泽", "离": "火", "震": "雷",
    "巽": "风", "坎": "水", "艮": "山", "坤": "地",
}

# 六十四卦：(上卦, 下卦) -> (通行本序号, 卦名)
# 上卦=外卦（四五六爻），下卦=内卦（初二三爻）。序号为《周易》通行本（King Wen）卦序。
HEXAGRAM = {
    ("乾", "乾"): (1, "乾为天"),   ("乾", "兑"): (10, "天泽履"),   ("乾", "离"): (13, "天火同人"),
    ("乾", "震"): (25, "天雷无妄"), ("乾", "巽"): (44, "天风姤"),   ("乾", "坎"): (6, "天水讼"),
    ("乾", "艮"): (33, "天山遁"),   ("乾", "坤"): (12, "天地否"),

    ("兑", "乾"): (43, "泽天夬"),   ("兑", "兑"): (58, "兑为泽"),   ("兑", "离"): (49, "泽火革"),
    ("兑", "震"): (17, "泽雷随"),   ("兑", "巽"): (28, "泽风大过"), ("兑", "坎"): (47, "泽水困"),
    ("兑", "艮"): (31, "泽山咸"),   ("兑", "坤"): (45, "泽地萃"),

    ("离", "乾"): (14, "火天大有"), ("离", "兑"): (38, "火泽睽"),   ("离", "离"): (30, "离为火"),
    ("离", "震"): (21, "火雷噬嗑"), ("离", "巽"): (50, "火风鼎"),   ("离", "坎"): (64, "火水未济"),
    ("离", "艮"): (56, "火山旅"),   ("离", "坤"): (35, "火地晋"),

    ("震", "乾"): (34, "雷天大壮"), ("震", "兑"): (54, "雷泽归妹"), ("震", "离"): (55, "雷火丰"),
    ("震", "震"): (51, "震为雷"),   ("震", "巽"): (32, "雷风恒"),   ("震", "坎"): (40, "雷水解"),
    ("震", "艮"): (62, "雷山小过"), ("震", "坤"): (16, "雷地豫"),

    ("巽", "乾"): (9, "风天小畜"),  ("巽", "兑"): (61, "风泽中孚"), ("巽", "离"): (37, "风火家人"),
    ("巽", "震"): (42, "风雷益"),   ("巽", "巽"): (57, "巽为风"),   ("巽", "坎"): (59, "风水涣"),
    ("巽", "艮"): (53, "风山渐"),   ("巽", "坤"): (20, "风地观"),

    ("坎", "乾"): (5, "水天需"),    ("坎", "兑"): (60, "水泽节"),   ("坎", "离"): (63, "水火既济"),
    ("坎", "震"): (3, "水雷屯"),    ("坎", "巽"): (48, "水风井"),   ("坎", "坎"): (29, "坎为水"),
    ("坎", "艮"): (39, "水山蹇"),   ("坎", "坤"): (8, "水地比"),

    ("艮", "乾"): (26, "山天大畜"), ("艮", "兑"): (41, "山泽损"),   ("艮", "离"): (22, "山火贲"),
    ("艮", "震"): (27, "山雷颐"),   ("艮", "巽"): (18, "山风蛊"),   ("艮", "坎"): (4, "山水蒙"),
    ("艮", "艮"): (52, "艮为山"),   ("艮", "坤"): (23, "山地剥"),

    ("坤", "乾"): (11, "地天泰"),   ("坤", "兑"): (19, "地泽临"),   ("坤", "离"): (36, "地火明夷"),
    ("坤", "震"): (24, "地雷复"),   ("坤", "巽"): (46, "地风升"),   ("坤", "坎"): (7, "地水师"),
    ("坤", "艮"): (15, "地山谦"),   ("坤", "坤"): (2, "坤为地"),
}


# 六十四卦「短卦名」（通行本本名，如 序3 → 屯）。全名见 HEXAGRAM。
# 与 references/liushisi-gua.md §2 的卦名列逐一对应，供交叉检索。
HEXAGRAM_SHORT_NAME = dict(enumerate("""
    乾 坤 屯 蒙 需 讼 师 比
    小畜 履 泰 否 同人 大有 谦 豫
    随 蛊 临 观 噬嗑 贲 剥 复
    无妄 大畜 颐 大过 坎 离 咸 恒
    遯 大壮 晋 明夷 家人 睽 蹇 解
    损 益 夬 姤 萃 升 困 井
    革 鼎 震 艮 渐 归妹 丰 旅
    巽 兑 涣 节 中孚 小过 既济 未济
""".split(), start=1))


def hexagram_of(upper: str, lower: str) -> dict:
    """由上下卦名取卦。返回新 dict。"""
    num, name = HEXAGRAM[(upper, lower)]
    return {
        "name": name,                              # 全名，如「水雷屯」
        "short_name": HEXAGRAM_SHORT_NAME[num],    # 本名，如「屯」——references 按此列检索
        "index": num,
        "upper": upper,
        "lower": lower,
        "symbol": TRIGRAM_SYMBOL[upper] + TRIGRAM_SYMBOL[lower],
    }


def hexagram_lines(upper: str, lower: str) -> tuple:
    """六爻自下而上：下卦三爻 + 上卦三爻。"""
    return TRIGRAM_LINES[lower] + TRIGRAM_LINES[upper]


def trigram_of_lines(lines: tuple) -> str:
    return LINES_TO_TRIGRAM[tuple(lines)]


# ---------------------------------------------------------------- CLI 帮助

def parse_date_arg(token: str) -> date:
    """'YYYY-MM-DD' → date。格式错或超范围即显式失败。"""
    try:
        parts = token.split("-")
        if len(parts) != 3:
            raise ValueError("需三段")
        y, m, d = (int(p) for p in parts)
        parsed = date(y, m, d)
    except (ValueError, TypeError) as exc:
        fail(f"日期格式应为 YYYY-MM-DD（例 2026-07-09），收到 {token!r}：{exc}", EXIT_BAD_ARGS)
    if not (MIN_YEAR <= parsed.year <= MAX_YEAR):
        fail(f"仅支持 {MIN_YEAR}–{MAX_YEAR} 年，收到 {parsed.year}", EXIT_OUT_OF_RANGE)
    return parsed


def parse_time_arg(token: str) -> tuple:
    """'HH:MM' → (hour, minute)。格式错即显式失败（不静默回退到 0 点）。"""
    try:
        chunks = token.split(":")
        hour = int(chunks[0])
        minute = int(chunks[1]) if len(chunks) > 1 else 0
    except (ValueError, IndexError) as exc:
        fail(f"时刻格式应为 HH:MM（例 14:30），收到 {token!r}：{exc}", EXIT_BAD_ARGS)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        fail(f"时刻越界：{token!r}", EXIT_BAD_ARGS)
    return hour, minute


def emit(payload: dict, human_text: str, want_json: bool) -> None:
    """统一输出：--json 只出 JSON；否则人读 + 末行 JSON（沿用 zhougong 脚本约定）。"""
    if want_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print(human_text)
    print()
    print(json.dumps(payload, ensure_ascii=False))
