"""Read a completed draw against exact local entries. Never generate a new draw here."""
from __future__ import annotations

import re
from typing import Any

from backend.ontology.schemas import CitationChunk, KnowledgeSystem
from backend.llm.advice import offline_advice
from backend.tools.divination_tool import ORACLE_CARDS


def _table_rows(chunks, system, key):
    for chunk in chunks:
        if chunk["system"] != system or key not in chunk["excerpt"]:
            continue
        rows = [line.strip("|").split("|") for line in chunk["excerpt"].splitlines() if line.startswith("|")]
        if not rows:
            continue
        header = [s.strip() for s in rows[0]]
        if key not in header:
            continue
        for row in rows[2:]:
            if len(row) == len(header):
                yield dict(zip(header, (s.strip() for s in row))), chunk


def reading_sources(facts: dict[str, Any], chunks) -> list[CitationChunk]:
    """Match IDs and orientation columns, even when several cards occupy one chunk."""
    sources = {}
    if tarot := facts.get("tarot"):
        rows = {row["id"]: (row, c) for row, c in _table_rows(chunks, KnowledgeSystem.ASTROLOGY_TAROT, "逆位关键词")
                if "id" in row and "正位关键词" in row}
        for card in tarot["spread"]["cards"]:
            entry = rows.get(card["card_id"])
            if not entry:
                continue
            row, c = entry
            if row.get("中文名") != card["name_zh"]:
                continue
            keywords = row[card["orientation"] + "关键词"]
            phrases = (re.split(r"[（；⚠]", keywords)[0].strip() or keywords).split("、")
            card["meaning"] = "、".join(phrases[:3])
            card["source_id"] = c["chunk_id"]
            sources[c["chunk_id"]] = c
    if mh := facts.get("meihua"):
        rows = {row["序"]: (row, c) for row, c in _table_rows(chunks, KnowledgeSystem.HUANGLI_FOLKLORE, "卦义速断")
                if "序" in row}
        for key in ("ben_gua", "hu_gua", "bian_gua"):
            gua = mh[key]
            entry = rows.get(str(gua["index"]))
            if entry and entry[0].get("全名(历法规则)") == gua["name"]:
                row, c = entry
                gua.update(meaning=row["卦义速断"], source_id=c["chunk_id"])
                sources[c["chunk_id"]] = c
        rule = "体卦为主，用卦为事"
        for c in chunks:
            if c["system"] == KnowledgeSystem.HUANGLI_FOLKLORE and rule in c["excerpt"]:
                mh.update(rule=rule, source_id=c["chunk_id"])
                sources[c["chunk_id"]] = c
                break
    return [CitationChunk(**c) for c in sources.values()]


# A rehearsal, conversation, etc. has different evidence of progress. Use only
# observable checks, including when no model is available.
_SCENARIOS = (
    ("答辩|路演|汇报|演讲|展示|评委", "评委能否听懂你的核心贡献，并在追问时看到证据",
     "对照评分表，给每个评分点配一条数据或一个例子",
     "选出一个最想让评委记住的结论，删去与它无关的铺垫。如果是团队答辩，先统一说法",
     "请同学扮演评委，连续追问两次，练到能先给结论再说明依据"),
    ("面试|应聘|求职|招聘|入职|岗位", "你的经历能否对应岗位要求",
     "圈出岗位说明中最重要的两项能力", "给每项能力各选一个你亲自解决过的问题",
     "请朋友追问你具体做了什么，录下回答并删掉空泛的形容词"),
    ("考试|考研|复习|考公|考证|笔试|学习", "在限时条件下，哪些题能稳定做对",
     "把最近的失分按知识缺口和时间不足分开", "选最常失分的一类题，限时重做",
     "隔一天换一道同类型的题，不看答案再做一遍"),
    ("感情|关系|恋爱|爱情|复合|喜欢|相处|对象|表白|联系|沟通|约会|谈话|前任|找我|桃花", "双方是否愿意把期待说清楚并付诸行动",
     "把对方实际说过的话和你的猜测分开", "说清你希望改变的一件事，问对方是否愿意试试",
     "看双方是否都愿意兑现约定，给对方保留拒绝和考虑的空间"),
    ("工作|跳槽|转岗|职业|升职|事业|项目|合作|创业|签约", "目标、投入和回报是否说得清楚",
     "把现状和新方案的时间成本列在一起", "和相关的人确认分工、交付时间和验收标准",
     "先试做一个规模小、能撤回的任务，再根据实际反馈决定是否继续"),
    ("比赛|竞赛|晋级|获奖|决赛", "现场能否稳定发挥出平时的水平",
     "对照比赛规则找出最容易丢分的一项", "集中练习这个薄弱环节，预留出错后的调整时间",
     "按正式赛程完整模拟一次，记录失分原因再复盘"),
    ("出行|旅行|出发|搬家|搬迁", "计划遇到临时变化时有没有余地",
     "核对时间、地点和不可更改的安排", "把最紧的一段行程放宽", "提前确认备用路线和取消条件"),
)
_DEFAULT = ("", "什么变化能说明事情正在往你希望的方向发展",
            "把已经发生的事和你担心会发生的事分开写", "选一个今天能做、代价小且能撤回的尝试",
            "约定一个复盘时间，看看出现了哪些新事实，再决定是否继续")


def scenario(question: str):
    return next((s for s in _SCENARIOS if re.search(s[0], question)), _DEFAULT)


def _quote(item):
    if not item.get("source_id"):
        return ""
    return f"“{item.get('rule') or item['meaning']}” [{item['source_id']}]"


def _application(meaning: str, position: str, index: int, actions) -> str:
    action = actions[min(index, 2)]
    if position == "对方":
        return "这只是你对对方的一种印象。可以直接问问对方的想法"
    if re.search("焦虑|担忧|恐惧|复原|失眠|忧虑|恐慌|不安", meaning):
        return f"与其反复设想最坏的结果，不如把担心变成一次验证。{action}"
    if re.search("偏见|不公|真相|失衡|公正|盲目|幻觉|欺骗|迷惑", meaning):
        return f"先检查自己的判断有没有忽略关键事实，别急着猜测别人会怎样评价你。{action}"
    if re.search("抉择|选择|结合|合作|联盟|伙伴|和谐|分歧|争执|冲突", meaning):
        return f"这张牌提醒你做取舍，分清哪些事必须达成一致，哪些可以暂时放下。{action}"
    if re.search("疲惫|透支|过载|负担|停滞|休息|困境|停顿", meaning):
        return f"先减少同时推进的事情，把精力留给最重要的一步。{action}"
    if re.search("成功|胜利|喜悦|圆满|收获|成就|认可", meaning):
        return f"可以对已有进展保持信心，再给自己一次检验成果的机会。{action}"
    if re.search("开始|契机|萌芽|起点|冒险|创造|行动力|旅程", meaning):
        return f"与其等所有条件成熟，可以先做个小尝试。{action}"
    return action


def _tarot_lines(tarot, focus, actions):
    cards = tarot["spread"]["cards"]
    outcome = cards[-1]
    takeaway = (outcome.get("meaning") or "").split("、")[0]
    if outcome["position"] in ("结果", "未来") and takeaway:
        if re.search("走出焦虑|走出悲伤|放下忧虑|释放压力", takeaway):
            yield f"这组牌偏向先紧张、后缓和。{outcome['name_zh']}{outcome['orientation']}指向压力缓解，能否顺利还要看你的准备和实际反馈。"
        else:
            yield f"{outcome['name_zh']}在{outcome['position']}位的关键词是「{takeaway}」。可以把它当成一种可能的走向。"
        yield f"要判断进展，重点看{focus}。"
    else:
        yield f"这组牌可以帮你梳理一个关键问题，{focus}？"
    for i, c in enumerate(cards):
        label = f"{c['position']} · {c['name_zh']}（{c['orientation']}）"
        meaning = c.get("meaning", "")
        action = _application(meaning, c["position"], i, actions)
        if not meaning:
            yield f"- **{label}**  这张牌的牌义暂时无法核对。"
            continue
        yield f"- **{label}**  {_quote(c)}。{action}。"


_RELATION = {
    "用生体": "可以借助外部反馈，主动请人指出盲点",
    "体生用": "需要持续投入，先给时间和精力设个上限",
    "用克体": "外部条件可能形成压力，提前准备一个备选方案",
    "体克用": "有可主动调整的空间，先解决自己能控制的部分",
    "体用比和": "双方节奏相近，仍要把下一步说清楚",
}


def _lot_action(lot, question, check, act, review):
    """Apply the lot's emphasis to a single exercise instead of reciting a checklist."""
    constrained = lot["grade"] in ("蓄势", "慎行")
    if re.search("答辩|演讲|路演|汇报|展示", question):
        if constrained:
            return ("做一次限时演练，把发言时间缩短一半。只能讲一页时，留下什么结论、哪条证据？"
                    "请听众复述这两点。说不清的地方，就是正式上场前最值得改的一页。")
        if re.search("盟|合|诚|家|切磋|共振|感应", lot["theme"]):
            return "找一位不了解项目的人听开场，请他用自己的话复述你解决了什么问题。你们理解不同的地方，优先改成具体例子。"
        return "把最有说服力的一项成果放到开头。讲完后让听众指出支持这个结论的证据，看看哪一步还需要解释。"
    if constrained:
        return f"如果时间或精力只够做一件事，先从这里入手。{check}。暂时搁置能等的部分，再看最大的阻碍是否减轻。"
    if lot["grade"] == "中平":
        return f"先给自己留一次观察的机会。{review}。有了反馈再决定是否调整原计划。"
    return f"可以先小范围试一次。{act}。接着，{review}。"


def offline_reading(facts: dict[str, Any]) -> str:
    question = facts["reading_question"]
    pattern, focus, check, act, review = scenario(question)
    # Never repeat an untrusted question as Markdown, a quotation or a prediction.
    topic = re.search(pattern, question) if pattern else None
    subject = f"这次{topic[0]}" if topic else "这件事"
    lines = []
    topics = facts.get("advice_topics")
    if topics:
        lines.append(offline_advice(question, topics))
        if lot := facts.get("oracle"):
            lines.append(f"**第 {lot['card_no']} 签 · {lot['theme']}**  {lot['source']}「{lot['quote']}」")
            if "investment" in topics:
                lines.append(f"把「{lot['theme']}」放在投资里，可以理解为坚持自己的核查标准。即使看好一家公司，也要单独判断现在的价格是否合理。")
            else:
                lines.append(f"可以把「{lot['theme']}」当作整理思路的提示。把担心的事列出来，一项项对照已有证据。")
        if tarot := facts.get("tarot"):
            for card in tarot["spread"]["cards"]:
                lines.append(f"- **{card['position']} · {card['name_zh']}（{card['orientation']}）**  {_quote(card)}")
            lines.append("可以对照这组牌想想，哪些预期来自事实，哪些来自担心或期待。")
            if ast := facts.get("astro"):
                summary = ast["summary"]
                signs = [label + summary[k] for label, k in (("太阳", "sun_sign"), ("月亮", "moon_sign"), ("上升", "asc_sign")) if summary.get(k)]
                lines.append("本轮星盘为" + "、".join(signs) + "。星座位置不能验证现实中的风险。")
        if mh := facts.get("meihua"):
            ty = mh["ti_yong"]
            lines.append(f"第 {mh['moving_yao']} 爻动，初势{ty['ben']['relation']}，变卦{ty['bian']['relation']}。")
            for key, label in (("ben_gua", "本卦"), ("hu_gua", "互卦"), ("bian_gua", "变卦")):
                gua = mh[key]
                lines.append(f"- **{label} · {gua['name']}**  {_quote(gua)}")
        return "\n\n".join(lines)
    if tarot := facts.get("tarot"):
        lines.extend(_tarot_lines(tarot, focus, (check, act, review)))
        if ast := facts.get("astro"):
            s = ast["summary"]
            signs = [label + s[k] for label, k in (("太阳", "sun_sign"), ("月亮", "moon_sign"), ("上升", "asc_sign")) if s.get(k)]
            links = [c["name_zh"] for c in tarot["correspondence"]["cards"] if c["resonances"]]
            if links:
                lines.append(f"星盘中{'、'.join(signs)}。按黄金黎明的对应规则，{'、'.join(links)}与本命盘有对应，不能据此提高对结果的把握。")
            else:
                lines.append(f"星盘中{'、'.join(signs)}。这组牌与本命盘没有直接对应。")
    elif lot := facts.get("oracle"):
        if question:
            if re.search("比赛|竞赛|晋级|获奖|名次", question):
                lines.append(f"这支签给{subject}的提醒是「{lot['theme']}」。签文无法判断名次，准备时可以重点看{focus}。")
            else:
                lines.append(f"{subject}可以从「{lot['theme']}」来理解。关键在于{focus}。")
        lines.extend([f"**第 {lot['card_no']} 签 · {lot['theme']}**  {lot['source']}「{lot['quote']}」", lot["hint"]])
        if question:
            lines.append(_lot_action(lot, question, check, act, review))
        else:
            lines.append(f"想一件最近拿不准的事，{act}。{review}。")
    elif mh := facts.get("meihua"):
        ty = mh["ti_yong"]
        start, end = ty["ben"]["relation"], ty["bian"]["relation"]
        lines.append(f"第 {mh['moving_yao']} 爻动。{start}，{_RELATION[start]}。"
                     + (f"变卦仍是{end}。" if start == end else f"变卦转为{end}，{_RELATION[end]}。"))
        for key, label, action in (("ben_gua", "本卦", check), ("hu_gua", "互卦", act), ("bian_gua", "变卦", review)):
            gua = mh[key]
            hint = ORACLE_CARDS[gua["index"] - 1]["theme"]
            lines.append(f"- **{label} · {gua['name']}**  {_quote(gua) or hint}。{action}。")
        if mh.get("rule"):
            lines.append(f"体用规则  {_quote(mh)}。")
    if topic and not facts.get("oracle"):
        lines[0] = f"关于{topic[0]}，" + lines[0]
    lines.append("仅供自我反思，实际结果取决于现实条件。")
    return "\n\n".join(lines)
