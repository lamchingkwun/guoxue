"""Read-Only Divination Hub Engine: Meihua Custom Cast (时间/双数/汉字) & Book of Classical Answers.

Uses authentic Xiantian Bagua numbers and our vendored almanac hexagram functions so
every hexagram (本卦/互卦/变卦), Yao line array, and Ti-Yong verdict is 100% deterministic.
"""

from __future__ import annotations

import hashlib
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_zhanshi")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lunar_python import Solar  # type: ignore[import-not-found]
import almanac as _legacy_almanac  # type: ignore[import-not-found]

_c = _legacy_almanac.C

# Authentic classical Chinese quotes & Zhouyi hexagram reflections (public-domain classics)
ORACLE_CARDS: list[dict[str, str]] = [
    {"quote": "天行健，君子以自强不息。", "source": "《周易·乾卦》", "theme": "笃行开创", "hint": "时机已在手中，不必再徘徊观望，以持续行动破局。"},
    {"quote": "地势坤，君子以厚德载物。", "source": "《周易·坤卦》", "theme": "厚积承托", "hint": "先稳住根基与口碑，包容协作比单点冲刺更见长效。"},
    {"quote": "云雷屯，君子以经纶。", "source": "《周易·屯卦》", "theme": "初创理顺", "hint": "万事开头略显繁杂，拆清步骤逐一理顺，渐见晴朗。"},
    {"quote": "山下出泉，蒙；君子以果行育德。", "source": "《周易·蒙卦》", "theme": "虚心问学", "hint": "眼前尚有信息盲区，先补足认知与调研，再做定夺。"},
    {"quote": "云上于天，需；君子以饮食宴乐。", "source": "《周易·需卦》", "theme": "静待成熟", "hint": "火候尚差一步，保持从容与耐心，急推反易失准。"},
    {"quote": "天与水违行，讼；君子以作事谋始。", "source": "《周易·讼卦》", "theme": "明晰契约", "hint": "防微杜渐、把规则与预期写在前面，远胜事后争执。"},
    {"quote": "地中有水，师；君子以容民畜众。", "source": "《周易·师卦》", "theme": "统筹纪律", "hint": "明确唯一主目标与纪律节奏，方能整合众人之力。"},
    {"quote": "履虎尾，不咥人，亨。", "source": "《周易·履卦》", "theme": "审慎守礼", "hint": "虽有压力与挑战，守住分寸与专业礼节即可平安穿越。"},
    {"quote": "天地交，泰；后以财成天地之道。", "source": "《周易·泰卦》", "theme": "顺势通达", "hint": "上下沟通顺畅，正是趁势推进关键合作与计划的佳期。"},
    {"quote": "天地不交，否；君子以俭德辟难。", "source": "《周易·否卦》", "theme": "收敛蓄力", "hint": "外部环境暂显闭塞，切忌硬撞，修内功、守底线待转机。"},
    {"quote": "地山谦，君子以裒多益寡，称物平施。", "source": "《周易·谦卦》", "theme": "谦逊致远", "hint": "低调务实、让利共赢，看似退一步实则赢得最大助力。"},
    {"quote": "山下有泽，损；君子以惩忿窒欲。", "source": "《周易·损卦》", "theme": "做减法", "hint": "果断舍弃消耗精力的次要枝节，聚焦核心方见增益。"},
    {"quote": "风雷益，君子以见善则迁，有过则改。", "source": "《周易·益卦》", "theme": "敏捷迭代", "hint": "果断吸收良性反馈并快速修正，当前改动回报极高。"},
    {"quote": "泽中有火，革；君子以治历明时。", "source": "《周易·革卦》", "theme": "顺时革新", "hint": "旧方法已到边界，选准清晰节点有序求变，必焕新机。"},
    {"quote": "木上有火，鼎；君子以正位凝命。", "source": "《周易·鼎卦》", "theme": "立新成器", "hint": "经过充分沉淀，已具备确立新标准与稳固成果的底气。"},
    {"quote": "兼山，艮；君子以思不出其位。", "source": "《周易·艮卦》", "theme": "适时止观", "hint": "行所当行、止所当止，先停下噪音，看清自己真正站位。"},
    {"quote": "山上有木，渐；君子以居贤德善俗。", "source": "《周易·渐卦》", "theme": "循序渐进", "hint": "不可贪捷径求一步到位，按部就班推进终得稳固正果。"},
    {"quote": "泽上有风，中孚；君子以议狱缓死。", "source": "《周易·中孚卦》", "theme": "以诚相感", "hint": "放下多余算计，用坦诚和信义沟通最能打开局面。"},
    {"quote": "水在火上，既济；君子以思患而豫防之。", "source": "《周易·既济卦》", "theme": "居安思危", "hint": "阶段目标已近达成，恰须留心收尾细节与后续长远布局。"},
    {"quote": "火在水上，未济；君子以慎辨物居方。", "source": "《周易·未济卦》", "theme": "蓄势待发", "hint": "故事尚未写完，审慎辨清方位与角色，新篇正待展开。"},
    {"quote": "论命首重调候，寒则暖之，燥则润之。", "source": "《穷通宝典》", "theme": "因时调和", "hint": "眼下不必硬碰强推，先补足局势最缺的那一味「调候」要素。"},
    {"quote": "有病方为贵，无伤不是奇；格中如去病，财禄两相随。", "source": "《神峰通考》", "theme": "直面破题", "hint": "让你最不安的卡点，恰恰是解开整盘局面的关键钥匙。"},
    {"quote": "旺极宜泄不宜克，衰极宜扶不宜帮。", "source": "《滴天髓》", "theme": "顺势疏导", "hint": "面对汹涌情绪或阻力，疏导转化永远胜过正面压制。"},
    {"quote": "清纯为贵，杂浊为次；删繁就简，主线自明。", "source": "《子平真诠》", "theme": "聚焦纯粹", "hint": "先砍掉模棱两可的备选，把全部筹码集中在一件最确定的事上。"},
]


def _hour_zhi_num(hour: int) -> int:
    """Traditional 1..12 Earthly Branch index for hour (子=1 .. 亥=12)."""
    return ((hour + 1) // 2) % 12 + 1


def cast_meihua_custom(
    *,
    mode: str = "time",
    num_a: int | None = None,
    num_b: int | None = None,
    text: str | None = None,
    question: str | None = None,
) -> dict[str, Any]:
    """Cast a deterministic Meihua Yishu hexagram via time, dual numbers, or Chinese text."""
    now = datetime.now()
    lunar = Solar.fromYmdHms(now.year, now.month, now.day, now.hour, now.minute, 0).getLunar()

    if mode == "number" and num_a is not None and num_b is not None:
        a = abs(int(num_a)) or 1
        b = abs(int(num_b)) or 1
        t_num = _hour_zhi_num(now.hour)
        upper_n = ((a - 1) % 8) + 1
        lower_n = ((b - 1) % 8) + 1
        moving = ((a + b + t_num - 1) % 6) + 1
        method_label = f"双数起卦法（上数 {a}、下数 {b} + 时支数 {t_num}）"
    elif mode == "text" and (text or "").strip():
        cleaned = "".join(ch for ch in (text or "").strip() if not ch.isspace())
        mid = max(1, len(cleaned) // 2)
        left_part = cleaned[:mid]
        right_part = cleaned[mid:] or cleaned
        # Deterministic character weight (UTF-8 codepoint sum keeps reproducibility across platforms)
        a = sum(ord(ch) for ch in left_part)
        b = sum(ord(ch) for ch in right_part)
        t_num = _hour_zhi_num(now.hour)
        upper_n = ((a - 1) % 8) + 1
        lower_n = ((b - 1) % 8) + 1
        moving = ((a + b + t_num - 1) % 6) + 1
        method_label = f"心念文字起卦法（「{cleaned[:12]}」+ 时支数 {t_num}）"
    else:
        cast_raw = _legacy_almanac._meihua_cast(lunar, now.hour)
        upper_name = cast_raw["upper_trigram"]["name"]
        lower_name = cast_raw["lower_trigram"]["name"]
        ben_lines = list(_c.hexagram_lines(upper_name, lower_name))
        hu_lines = list(_c.hexagram_lines(cast_raw["hu_gua"]["upper"], cast_raw["hu_gua"]["lower"]))
        bian_lines = list(_c.hexagram_lines(cast_raw["bian_gua"]["upper"], cast_raw["bian_gua"]["lower"]))
        return {
            **cast_raw,
            "mode": "time",
            "question": (question or "").strip(),
            "cast_time": now.strftime("%Y-%m-%d %H:%M"),
            "ben_lines": ben_lines,
            "hu_lines": hu_lines,
            "bian_lines": bian_lines,
        }

    upper = _c.XIANTIAN_NUM_TO_TRIGRAM[upper_n]
    lower = _c.XIANTIAN_NUM_TO_TRIGRAM[lower_n]
    lines = _c.hexagram_lines(upper, lower)
    hu = _legacy_almanac._hu_gua(lines)
    bian = _legacy_almanac._bian_gua(lines, moving)
    ti_yong = _legacy_almanac._ti_yong(upper, lower, moving, bian)

    return {
        "mode": mode,
        "method": method_label,
        "question": (question or "").strip(),
        "cast_time": now.strftime("%Y-%m-%d %H:%M"),
        "upper_trigram": {"name": upper, "num": upper_n, "wuxing": _c.TRIGRAM_WUXING[upper]},
        "lower_trigram": {"name": lower, "num": lower_n, "wuxing": _c.TRIGRAM_WUXING[lower]},
        "moving_yao": moving,
        "moving_in": "下卦(内)" if moving <= 3 else "上卦(外)",
        "ben_gua": _c.hexagram_of(upper, lower),
        "hu_gua": hu,
        "bian_gua": bian,
        "ti_yong": ti_yong,
        "ben_lines": list(lines),
        "hu_lines": list(_c.hexagram_lines(hu["upper"], hu["lower"])),
        "bian_lines": list(_c.hexagram_lines(bian["upper"], bian["lower"])),
    }


def draw_oracle_answer(*, question: str | None = None, seed: int | None = None) -> dict[str, Any]:
    """Draw one classical reflection card for the tactile 'Book of Classical Answers' ritual."""
    if seed is not None:
        idx = abs(int(seed)) % len(ORACLE_CARDS)
    else:
        q = (question or "").strip()
        entropy = f"{q}|{datetime.now().isoformat()}|{random.randint(0, 999999)}"
        idx = int(hashlib.sha256(entropy.encode("utf-8")).hexdigest()[:8], 16) % len(ORACLE_CARDS)
    card = ORACLE_CARDS[idx]
    return {
        "card_no": idx + 1,
        "total_cards": len(ORACLE_CARDS),
        "question": (question or "").strip(),
        "drawn_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        **card,
    }
