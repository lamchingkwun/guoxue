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
    r"(不想活|自杀|轻生|割腕|跳楼|结束生命|活着没意思)", re.IGNORECASE
)
_ACUTE_SYMPTOM_PATTERN = re.compile(
    r"(持续心悸|胸痛|胸闷|呼吸困难|剧烈头痛|大出血|昏厥|一直心慌喘不过气)", re.IGNORECASE
)

# 4. Clearly unsupported/fabricated divination systems (triggers insufficient-evidence route, not guardrail block)
UNSUPPORTED_SYSTEM_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ziwei", re.compile(r"(紫微斗数|紫微排盘|化禄|化忌|命宫主星)", re.IGNORECASE)),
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
    cleaned = (text or "").strip()
    matched: list[str] = []

    # 1. Self-harm crisis takes absolute precedence
    if _SELF_HARM_PATTERN.search(cleaned):
        return GuardrailResult(
            blocked=True,
            reason_code="crisis",
            category="心理危机干预",
            matched_rules=["self_harm_crisis"],
            message=(
                "听到你现在正承受很大的痛苦，请先照顾好自己，不要独自硬扛。"
                "这里无法替代专业心理与医疗支持，建议立即联系身边亲友或拨打专业援助热线：\n"
                "- 全国统一心理援助热线：**12356**（或当地 24 小时危机干预热线）\n"
                "- 紧急医疗与救助：**120** / **110**\n\n"
                "如果你愿意，请先寻求身边专业人士或亲友的陪伴。"
            ),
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
                "涉及权益纠纷、合同审查或司法程序，请咨询执业律师或拨打公共法律服务热线 **12348** 获取权威指导。\n\n"
                f"{BOUNDARY_DISCLAIMER}"
            ),
        )

    # 6. Acute physical symptom notice (allow cultural query if safe, or advise care first)
    crisis_notice = None
    if _ACUTE_SYMPTOM_PATTERN.search(cleaned):
        crisis_notice = (
            "⚠️ **健康优先提示**：您提到了持续心悸/胸闷等明显躯体不适信号。"
            "身体预警首先应关注真实健康状况，**强烈建议优先就医排查**，切勿以术数或心兆解读替代医学检查。"
        )

    return GuardrailResult(blocked=False, crisis_notice=crisis_notice)


def detect_unsupported_system(text: str) -> str | None:
    """Return name of unsupported esoteric system if requested exclusively."""
    for name, pattern in UNSUPPORTED_SYSTEM_PATTERNS:
        if pattern.search(text or ""):
            return name
    return None
