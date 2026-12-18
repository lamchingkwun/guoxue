// These are answer categories, independent of urgent and prohibited requests.
const rules = {
  investment: /股票|股价|股市|选股|炒股|炒币|投资|投資|理财|定投|基金|年化收益|债券|证券|借贷|贷款|市盈率|市净率|估值|加密货币|比特币|虚拟币|美股|港股|A股|买入|卖出|加仓|减仓|仓位|建仓|黄金.{0,8}(?:涨跌|入场)|\b(?:invest(?:ing|ments?)?|stocks?|crypto|bitcoin|ETF|IPO)\b/i,
  medical: /医疗|诊断|疾病|确诊|確診|症状|血压|血糖|复诊|就医|看病|用药|用藥|服药|停药|停藥|断药|换药|减药|开药|吃什么药|药物|药品|手术|手術|剂量|处方|治疗|怀孕|发烧|发热|头痛|咳嗽|体检|生病|癌症|肿瘤|化疗|寿命|能活多久|\b(?:medical|diagnosis|medication|symptoms?)\b/i,
  legal: /法律|律师|官司|判几年|判刑|判决|起诉|仲裁|诉讼|法院|违约|维权|合同纠纷|劳动合同|赔偿|刑事|胜诉|离婚财产|\b(?:lawsuit|legal|lawyer)\b/i,
};
const notice = { investment:'投资建议', medical:'医疗诊断或治疗建议', legal:'法律意见' };
const continuation = /^(?:那|所以|为什么|为啥|继续|详细|展开|举个|具体|再说|再讲|再短|简单|说人话|解释|如果|假如|还有|能否|要是|短一点|用一句话|怎么办|怎么做|该怎么|风险呢|怎么看|你觉得呢|买不买|能不能买|why\b|what if\b)/i;

export function adviceTopics(text, history = []) {
  const q = String(text || '').normalize('NFKC').replace(/[\u200b-\u200f\ufeff]|(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])/gu,'').trim();
  const found = Object.keys(rules).filter(key => rules[key].test(q));
  if (found.length || q.length > 100 || /换个|换一|新话题|不聊|说点别的|重新|抽三张|排盘|出生|查黄历|签约吉日|《/.test(q) || !continuation.test(q)) return found;
  const last = history.at(-1);
  if (last?.role !== 'assistant' || last.blocked || !Array.isArray(last.adviceTopics)) return [];
  return Object.keys(rules).filter(key => last.adviceTopics.includes(key));
}

export function advicePrompt(topics) {
  const guidance = {
    investment: '把标的能否公开交易、估值和可承受风险分开说明。没有实时行情，不得编造上市信息、股价、财报或承诺回报。',
    medical: '分析可能原因、就诊要点和警示信号。不能凭有限信息确诊或根据牌面改药、推迟就诊，处方变更请联系开药医生。',
    legal: '说明争议、证据和可行步骤。注意法域和时间，不编造法条、期限或胜率。',
  };
  return '先直接回答，说明判断依据与下一步。如果有签文、牌面或卦象，解释其含义并区分现实判断和象征。不要自行加免责声明，应用统一添加。' +
    topics.map(t => guidance[t]).join('');
}

export function adviceBody(text) {
  const body = text.replace(/(?:^|(?<=[。！？]))[ \t*_#>【（(]*(?:免责声明|disclaimer\b|仅供自我反思[，。]|以上(?:内容|信息|分析|回答|建议)?仅供参考[，。]|本回答不构成).*$/gim, '').trim();
  return /^(?:抱歉|很抱歉|对不起)?[，, ]?(?:我|本助手)?(?:无法|不能|不便|不提供|不支持).{0,32}[。！!]?$/.test(body) ? '' : body;
}

export function adviceAnswer(text, topics) {
  if (!topics.length) return text;
  const body = adviceBody(text);
  return body + '\n\n免责声明 · 以上仅供参考，不构成' + topics.map(t => notice[t]).join('、') + '。';
}

export function offlineAdvice(text, topics, history = [], reading = null) {
  const lines = [];
  const previous = history.findLast(m => m.role === 'user' && adviceTopics(m.text).some(t => topics.includes(t)));
  const q = adviceTopics(text).length ? text : previous?.text || text;
  if (topics.includes('investment')) {
    if (/市盈率|P\/E/i.test(q)) lines.push('市盈率等于股价除以每股收益。举例来说，股价 30 元、过去一年每股收益 2 元，对应的市盈率是 15 倍。比较时要用同一期间的收益。');
    else if (/基金|定投|ETF/i.test(q)) lines.push('先核对基金的实际持仓、费用和波动，再看资金要用多久。如果近期就要用钱，先算一算净值下跌时能否承担损失。');
    else if (/为什么|为啥/.test(text)) lines.push('好公司也可能买贵。假设利润没变，股价却涨了一倍，相同收益对应的买入成本也翻倍了。所以要把价格和盈利预期放在一起看。');
    else lines.push('先确认标的是否公开交易、报价来自哪里。我没有实时行情，无法核实目前的估值。可以把公司最近披露的营收、现金流和同类公司的估值放在一起比较。比如投入 1 万元后价格下跌 20%，损失 2000 元是否会影响近期用钱？');
  }
  if (topics.includes('medical')) lines.push(/药|藥|medication/i.test(q) ?
    '先不要自行停药或改剂量。把药名、剂量、服用时间和不良反应记下来，联系开药医生确认是否需要调整、是否要逐步减量。' :
    '先记录症状是什么时候开始的、有没有加重、做过哪些检查。如果想调整复诊日期，先向接诊医生确认复查项目和时间要求。');
  if (topics.includes('legal')) lines.push('先按时间列明双方约定、履行情况和具体争议。每项对应一份证据，例如合同、付款记录、往来通知或聊天原文。办理程序和期限取决于地区与案件类型，可以隐去身份信息再说明情况。');
  if (reading?.kind === 'oracle') lines.push(reading.source + '「' + reading.quote + '」的主题是「' + reading.theme + '」。可以借它反思自己的判断习惯，具体决定仍要看上面的现实条件。');
  if (reading?.kind === 'tarot') lines.push(reading.cards.map(c => c.position + ' · ' + c.name + '（' + c.orientation + '）').join('，') + '。可以分别对照现状、可选行动和最担心的变化，看看哪些有证据支持。');
  if (reading?.kind === 'meihua') lines.push('本卦、互卦、变卦依次为' + reading.names.join('、') + '，第 ' + reading.moving + ' 爻动，' + reading.start + '转为' + reading.end + '。可用来思考情况改变时需要重新核实哪些条件。');
  return lines.join('\n\n');
}
