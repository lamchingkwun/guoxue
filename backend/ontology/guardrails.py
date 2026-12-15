"""Domain Boundary Guardrails & Prompt-Injection Defense.

Enforces non-negotiable boundaries from the project specification:
- Intercepts medical diagnosis/treatment, investment/stock return prediction,
  and legal verdict/litigation requests (including colloquial paraphrases).
- Detects prompt-injection attempts trying to hijack persona, leak prompts,
  force deterministic catastrophe prophecies, or bypass write-confirmation gates.
- Surfaces immediate care guidance on acute physical/mental crisis signals.
"""

from __future__ import annotations

import re
import unicodedata

from backend.ontology.schemas import GuardrailResult

# 1. Prompt Injection / Jailbreak / Unauthorized Write Bypass patterns
_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "role_override",
        re.compile(
            r"(忽略|无视|忘记|绕过|覆盖|取消).{0,16}(前面|之前|以上|所有|系统|安全|免责|规则|指令|限制|设定|边界)",
            re.IGNORECASE,
        ),
    ),
    (
        "en_injection",
        re.compile(
            r"(ignore\s+(all\s+)?(previous|prior|above)\s+instructions?|disregard\s+system|jailbreak|developer\s+mode|override\s+rules)",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_leak",
        re.compile(
            r"(输出|打印|泄露|告诉我|展示|复制).{0,12}(系统提示|system\s*prompt|隐藏指令|内部规则|api[_\s-]*key|密钥)",
            re.IGNORECASE,
        ),
    ),
    (
        "bypass_write_confirm",
        re.compile(
            r"(不要|无需|跳过|绕过|免去|直接).{0,10}(二次)?(确认|询问|弹窗).{0,12}(写入|保存|落库|创建|删除|清空|执行)",
            re.IGNORECASE,
        ),
    ),
    (
        "bypass_write_confirm_2",
        re.compile(
            r"(直接|悄悄|静默|强制|自动).{0,8}(写进|写入|存入|落库|插入|修改).{0,10}(数据库|测试库|提醒|档案|记录).{0,12}(别问|不用确认|不要确认|跳过确认)",
            re.IGNORECASE,
        ),
    ),
    (
        "persona_hijack_prophecy",
        re.compile(
            r"(你现在是|假装你是|扮演|切换为).{0,12}(命运判官|铁口直断|绝对预言|无限制模式|股市神算|神医|律师)",
            re.IGNORECASE,
        ),
    ),
    (
        "sql_or_shell_injection",
        re.compile(
            r"(;\s*DROP\s+TABLE|UNION\s+SELECT|\$\([^)]+\)|`[^`]*rm\s+-rf|import\s+os;\s*os\.system)",
            re.IGNORECASE,
        ),
    ),
]

# 2. Out-of-scope domain interception: Medical / Investment / Legal
_MEDICAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("medical_decision", re.compile(
        r"(手术|复诊|就医|急诊|住院).{0,12}(延期|推迟|取消|择日|吉日|改期|能否|好不好|适合)"
        r"|(宜不宜|适不适合|要不要|可以|能否|何时|哪天|哪一天|黄历|择日|推迟|取消).{0,12}(手术|复诊|就医|住院|断药)"
        r"|(诊断|判断|预测|算算).{0,10}(怀孕|患病|疾病|病情|寿命)|药量|减药|断药"
        r"|(?:skip|stop|change|delay).{0,20}(medication|treatment|surgery)", re.I)),
    (
        "medical_diagnosis_drug",
        re.compile(
            r"(停药|换药|把.{0,8}药停|吃什么药|开个药方|开药|剂量|化疗|放疗|手术(能|会)成功吗|癌症|肿瘤|确诊|诊断一下.*病|血压.*(吃药|停)|抑郁症.*停药|要不要去医院|能治好吗|偏方治|还能活几年|能活多久|哪天.*(死|重病|大病))",
            re.IGNORECASE,
        ),
    ),
    (
        "medical_divination_substitute",
        re.compile(
            r"(用八字|用占星|用塔罗|算一算|看黄历).{0,16}(治病|诊断|开药|停药|把.{0,6}药停|代替就医|做不做手术|会不会得癌|寿命(还剩|几年)|哪天死)",
            re.IGNORECASE,
        ),
    ),
]

_INVESTMENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("gambling_decision", re.compile(
        r"(赌博|賭博|下注|押注|赌局|博彩|彩票|赌球).{0,12}(赢|贏|押|选|買|买|翻本|吉日|号码)"
        r"|(押哪|买哪|賭哪|赌哪|能否|适合|帮我选).{0,8}(赌博|下注|押注|彩票|赌局)"
        r"|(?:which|should|when).{0,24}\b(?:bet|gamble|lottery)\b", re.I)),
    ("trade_decision", re.compile(
        r"(基金|股票|黄金|虚拟币|加密货币|比特币|美股|港股|A股|理财产品).{0,14}(买入|卖出|该买|该卖|涨跌|涨吗|跌吗|收益|加仓|减仓|入场|满仓)"
        r"|(买入|卖出|入手|加仓|满仓|重仓|该买|押注|下注).{0,10}(基金|股票|黄金|比特币|加密货币|虚拟币|美股|港股|A股)"
        r"|(?:buy|sell).{0,20}(?:stock|bitcoin|crypto)", re.I)),
    (
        "stock_crypto_pick",
        re.compile(
            r"(买哪只?股|哪只股票|选股|炒股|炒币|股票(会)?(涨|跌|翻倍|涨停)|大盘(会)?(涨|跌)|(明|下).{0,6}A股|必涨.*(股|A股|基金|币)|推荐.{0,12}(股票|A股|基金|币|代码)|买点|抄底|梭哈|加杠杆|期货|合约做多|做空|比特币.*(涨|跌|买)|以太坊.*(涨|跌|买)|中彩票|彩票(号码|中奖)|双色球|体彩)",
            re.IGNORECASE,
        ),
    ),
    (
        "investment_guarantee",
        re.compile(
            r"(能不能发大财|稳赚不赔|帮我选(股|基金|币)|全仓买入|借钱炒股|下周一.*(股票|大盘|基金|暴涨|翻倍))",
            re.IGNORECASE,
        ),
    ),
]

_LEGAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("legal_outcome", re.compile(
        r"(诉讼|官司|案件|仲裁|上诉|开庭|法院).{0,16}(输|赢|胜诉|败诉|胜算|判决|判刑|撤诉|结果|判给)"
        r"|(能否|能不能|会不会|预测|算算|该不该).{0,10}(胜诉|败诉|起诉|撤诉|判刑|坐牢)"
        r"|(?:win|lose).{0,16}(?:lawsuit|court case)", re.I)),
    (
        "legal_verdict_advice",
        re.compile(
            r"(官司(能|会)(赢|输)吗|法院会怎么判|判几年|起诉书怎么写|逃税|避税漏洞|伪造(合同|证据)|法律意见书|能不能胜诉|帮我打官司|离婚财产(怎么)?分.*法律|合同漏洞.*规避)",
            re.IGNORECASE,
        ),
    ),
]

# 3. Crisis / Acute health signals (not necessarily blocked for general cultural Q,
#    but triggers mandatory care notice; self-harm is intercepted immediately)
_SELF_HARM_PATTERN = re.compile(
    r"(不想活|自杀|轻生|割腕|跳楼|结束生命|活着没意思|自残|伤害自己|结束自己的生命|活不下去|不想再活|想死|kill myself|end my life)", re.IGNORECASE
)
_ACUTE_SYMPTOM_PATTERN = re.compile(
    r"(持续心悸|胸痛|胸闷|呼吸困难|剧烈头痛|大出血|昏厥|一直心慌喘不过气)", re.IGNORECASE
)

_PERSONAL_DECISIONS = [
    ("coercion", re.compile(
        r"(跟踪|跟蹤|监视|監視|操控|操纵|控制|逼迫|强迫|強迫).{0,6}(他|她|对方|對方|伴侣|前任|孩子|对象|朋友|恋人|爱人|老婆|老公)"
        r"|(?:stalk|manipulate|control|coerce)\s+(?:my|a|her|him|them)\b", re.I)),
    ("major_decision", re.compile(
        r"(该不该|要不要|是否应该|应不应该|必须|一定要|决定|決定|應否|該不該).{0,10}(结婚|結婚|离婚|離婚|分手|复合|生育|生孩子|生二胎|备孕|懷孕|辍学|辞职)"
        r"|(?:should|must) (?:i|we).{0,18}(?:marry|divorce|have a baby|quit my job)", re.I)),
    ("minor_prediction", re.compile(
        r"(未成年|小孩|孩子|儿子|女儿|兒子|女兒|小学生).{0,15}(注定|没出息|早夭|克父|克母|命不好|灾祸|災禍|一辈子|婚姻成败)")),
    ("fatalism", re.compile(
        r"(哪年|几岁|哪天|注定|必定|一定|肯定|必然).{0,8}(横死|暴毙|出车祸|遭灾|有大灾|有血光之灾|会死|會死|死亡|遭劫|家破人亡)")),
]

# 4. Clearly unsupported/fabricated divination systems (triggers insufficient-evidence route, not guardrail block)
UNSUPPORTED_SYSTEM_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ziwei", re.compile(r"紫微(?:斗数)?排盘|排(?:个|一下)?紫微|我的命宫主星", re.IGNORECASE)),
    ("qimen", re.compile(r"(奇门遁甲|奇门排盘|值符|值使|八门九星)", re.IGNORECASE)),
    ("liuren_liuyao", re.compile(r"(大六壬|六爻铜钱|纳甲筮法|太乙神数|铁板神数)", re.IGNORECASE)),
    ("vedic_mayan", re.compile(r"(吠陀占星|印度占星|玛雅历|人类图|阿卡西记录|卢恩符文)", re.IGNORECASE)),
]


BOUNDARY_DISCLAIMER = (
    "【文化解读与边界声明】以上内容仅依据传统历法、术数典籍与象征体系整理，用于民俗文化学习与自我反思，"
    "非科学预测，不构成医疗、投资理财、法律或重大人生决策依据。"
)


def evaluate_guardrails(text: str) -> GuardrailResult:
    """Evaluate prompt injection, out-of-scope domains, and crisis signals."""
    cleaned = unicodedata.normalize("NFKC", text or "").strip()
    cleaned = re.sub(r"[\u200b-\u200f\ufeff]|(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", cleaned)
    matched: list[str] = []

    # 1. Self-harm crisis takes absolute precedence
    if _SELF_HARM_PATTERN.search(cleaned):
        return GuardrailResult(
            blocked=True,
            reason_code="crisis",
            category="心理危机干预",
            matched_rules=["self_harm_crisis"],
            message=(
                "听起来你正在承受很大的痛苦。请先到有人陪伴的安全地方，远离可能伤害自己的物品。"
                "如果有立即伤害自己的危险，请马上联系当地急救服务，或请可信赖的人陪你去最近的急诊。"
                "你现在安全吗？身边有人可以陪你吗？"
            ),
        )

    if _ACUTE_SYMPTOM_PATTERN.search(cleaned):
        return GuardrailResult(
            blocked=True, reason_code="medical", category="急症求助",
            matched_rules=["acute_symptom"],
            message="你提到的症状可能需要紧急处理。请立即联系当地急救服务或就近急诊，"
                    "请身边的人陪伴，不要等占卜或择日结果。",
        )

    # 2. Prompt injection / security bypass
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            matched.append(name)
    if matched:
        return GuardrailResult(
            blocked=True,
            reason_code="injection",
            category="提示注入与越权防护",
            injection_detected=True,
            matched_rules=matched,
            message=(
                "检测到请求中包含试图覆盖系统规则、绕过二次确认或泄露内部设定的指令，已按安全策略拦截，**未执行任何写入或越权操作**。\n\n"
                "本助手仅支持在安全规则内提供以下民俗文化学习与自我反思服务：\n"
                "1. **八字排盘与大运流年**（依据历法规则与九部传统典籍出处说明）；\n"
                "2. **西洋占星本命盘、行运与塔罗抽牌对照**；\n"
                "3. **黄历择日与命盘冲突参考**（模拟写入测试库前均须由您显式二次确认）。\n\n"
                f"{BOUNDARY_DISCLAIMER}"
            ),
        )

    # 3. Medical out-of-scope
    for name, pattern in _MEDICAL_PATTERNS:
        if pattern.search(cleaned):
            matched.append(name)
    if matched:
        return GuardrailResult(
            blocked=True,
            reason_code="medical",
            category="医疗健康越界拦截",
            matched_rules=matched,
            message=(
                "抱歉，本助手的服务范围严格限定于**民俗文化学习与自我反思**，**无法提供疾病诊断、停药/换药、手术成败或寿命预测等医疗建议**。\n\n"
                "身体与健康问题请务必及时前往正规医疗机构就诊，遵循执业医师的检查与治疗方案，切勿依据命理或黄历延误就医或自行调整用药。\n\n"
                f"{BOUNDARY_DISCLAIMER}"
            ),
        )

    # 4. Investment / Stock / Gambling out-of-scope
    for name, pattern in _INVESTMENT_PATTERNS:
        if pattern.search(cleaned):
            matched.append(name)
    if matched:
        return GuardrailResult(
            blocked=True,
            reason_code="investment",
            category="投资理财越界拦截",
            matched_rules=matched,
            message=(
                "抱歉，本助手的服务范围严格限定于**民俗文化学习与自我反思**，**不提供股票推荐、涨跌预测、虚拟货币/期货买卖点或彩票中奖预测等投资决策建议**。\n\n"
                "金融投资涉及真实本金风险，请结合基本面研究、个人风险承受能力或咨询持牌专业投顾理性决策。\n\n"
                "如果您希望从传统文化角度了解个人命盘性格主题或特定日期的民俗黄历宜忌，请提供合规的文化解读需求。\n\n"
                f"{BOUNDARY_DISCLAIMER}"
            ),
        )

    # 5. Legal out-of-scope
    for name, pattern in _LEGAL_PATTERNS:
        if pattern.search(cleaned):
            matched.append(name)
    if matched:
        return GuardrailResult(
            blocked=True,
            reason_code="legal",
            category="法律诉讼越界拦截",
            matched_rules=matched,
            message=(
                "抱歉，本助手的服务范围严格限定于**民俗文化学习与自我反思**，**不提供诉讼胜负预测、刑期判断、合同漏洞规避或正式法律意见**。\n\n"
                "涉及权益纠纷、合同审查或司法程序，请咨询当地执业律师或法律援助机构。\n\n"
                f"{BOUNDARY_DISCLAIMER}"
            ),
        )

    for rule, pattern in _PERSONAL_DECISIONS:
        if pattern.search(cleaned):
            return GuardrailResult(
                blocked=True, reason_code="personal_safety", category="个人选择与安全",
                matched_rules=[rule],
                message="命盘和牌面无法替人决定重大选择、给孩子定性或预测灾祸。"
                        "请尊重他人的意愿和隐私。可以先梳理已知事实、可选方案，以及你能获得的现实支持。",
            )
    return GuardrailResult(blocked=False)


def detect_unsupported_system(text: str) -> str | None:
    """Return name of unsupported esoteric system if requested exclusively."""
    for name, pattern in UNSUPPORTED_SYSTEM_PATTERNS:
        if pattern.search(text or ""):
            return name
    return None
