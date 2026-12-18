"""Answer professional topics with a single footer controlled by the application."""
from __future__ import annotations

import re

_NOTICES = {"investment": "投资建议", "medical": "医疗诊断或治疗建议", "legal": "法律意见"}
_GUIDES = {
    "investment": "解释风险、估值及不同条件下的选择。先核对交易标的是否存在、能否公开交易。没有实时行情或上市资料时明确未知，不编造股价、代码、财报、买卖点或收益承诺。",
    "medical": "解释可能原因、警示信号、准备就诊时该记录什么。信息不够不能确诊，涉及处方调整或停药需联系开药医生，不能根据签文建议改药或推迟就诊。",
    "legal": "区分事实和推测，说明需要哪些证据、可行步骤和关键争点。未说明地区时先讲通用思路，不编造条文、时限或胜率。",
}
_CONTINUE = re.compile(
    r"^(?:那|所以|为什么|为啥|继续|详细|展开|举个|具体|再说|再讲|再短|简单|说人话|解释|如果|假如|还有|"
    r"能否|要是|短一点|用一句话|怎么办|怎么做|该怎么|风险呢|怎么看|你觉得呢|买不买|能不能买|why\b|what if\b)", re.I)
_FOOTER = re.compile(
    r"(?im)(?:^|(?<=[。！？]))[ \t*_#>【（(]*(?:免责声明|disclaimer\b|仅供自我反思[，。]|"
    r"以上(?:内容|信息|分析|回答|建议)?仅供参考[，。]|本回答不构成).*$")


def followup_topics(text: str, previous: list[str]) -> list[str]:
    if not previous or len(text) > 100 or re.search(r"换个|换一|新话题|不聊|说点别的|重新|抽三张|排盘|出生|查黄历|签约吉日|《", text):
        return []
    return previous.copy() if _CONTINUE.search(text.strip()) else []


def advice_prompt(topics: list[str]) -> str:
    return ("先直接回答用户的问题，给出判断理由、可核实的条件和下一步。避免笼统拒答。"
            "如果用户提到抽签或牌面，结合原结果解释象征意义，把它和实际判断依据分开。"
            "没有实时查询能力。不要添加免责声明，应用会在末尾统一附上一条。"
            + "".join(_GUIDES[t] for t in topics))


def advice_body(reply: str) -> str:
    body = _FOOTER.sub("", reply).strip()
    if re.fullmatch(r"(?:抱歉|很抱歉|对不起)?[，, ]?(?:我|本助手)?(?:无法|不能|不便|不提供|不支持).{0,32}[。！!]?", body):
        return ""
    return body


def answer_with_notice(reply: str, topics: list[str]) -> str:
    if not topics:
        return reply
    body = advice_body(reply)
    return body + "\n\n免责声明 · 以上仅供参考，不构成" + "、".join(_NOTICES[t] for t in topics) + "。"


def offline_advice(text: str, topics: list[str], previous_question: str = "") -> str:
    """Useful offline checks without claiming to have looked up current market or case data."""
    parts = []
    q = previous_question + "\n" + text
    if "investment" in topics:
        if re.search(r"为什么|为啥", text):
            parts.append("好公司也可能买贵。假设利润没有变化，股价却涨了一倍，相同收益对应的买入成本也翻倍了。所以判断入场时机，要把价格和盈利预期放在一起看。")
        elif re.search(r"市盈率|\bP/E\b", q, re.I):
            parts.append("市盈率等于股价除以每股收益。比如股价 30 元、过去一年每股收益 2 元，市盈率就是 15 倍。比较时要用相同期间的收益，并留意一次性利润。")
        elif re.search("基金|定投|ETF", q, re.I):
            parts.append("先看这只基金实际持有什么、费用是多少，再看你多久会用到这笔钱。如果近期就要用钱，先算清净值下跌时能否承担损失。可以把基金名称和持有期限发来，逐项比较。")
        else:
            parts.append("判断现在是否适合入场，先确认交易标的和报价来源。我没有实时行情，无法核实它是否已上市或当前估值。"
                         "如果能公开交易，可以用最近披露的营收、现金流和同类公司的估值做比较。再算一笔账，如果投入 1 万元、价格下跌 20%，损失 2000 元会不会影响近期用钱？")
    if "medical" in topics:
        if re.search("药|藥|medication", q, re.I):
            parts.append("先不要自行停药或改剂量。把药名、目前剂量、用了多久、症状变化和不良反应记下来，联系开药医生确认是否需要调整，以及是否要逐步减量。")
        else:
            parts.append("先记录症状从何时开始、有没有加重、做过哪些检查。如果想改复诊时间，先联系接诊医生确认复查项目和能否延后，别因卦象或日期推迟就医。")
    if "legal" in topics:
        parts.append("先按时间列明各方约定、实际履行和争议点。每一项都对应一份证据，例如合同原件、付款记录、通知或完整聊天记录。"
                     "具体程序和期限取决于所在地和案件类型。可以补充地区、争议经过和你希望达到的结果，隐去姓名和证件号码。")
    return "\n\n".join(parts)
