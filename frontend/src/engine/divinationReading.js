import { THREE_CARD_SPREADS } from '../utils/tarotDeck.js';
import { getTarotCardMeaning } from '../utils/tarotMeanings.js';

// Keep the resolved draw in memory for the current turn. Never shuffle or cast here.
export function tarotReading({ question, spreadKey, picks }) {
  const spread = THREE_CARD_SPREADS[spreadKey];
  return {
    kind: 'tarot', question, spread: spread.nameZh,
    cards: picks.map(({card, reversed}, i) => ({
      position: spread.positions[i], name: card.nameZh, orientation: reversed ? '逆位' : '正位',
      meaning: getTarotCardMeaning(card.id, reversed).summary,
    })),
  };
}

export function oracleReading({ question, source, quote, theme, hint }) {
  return { kind: 'oracle', question, source, quote, theme, hint };
}

export function meihuaReading({ question, ben_gua, hu_gua, bian_gua, moving_yao, ti_yong }) {
  return { kind: 'meihua', question, moving: moving_yao,
    names: [ben_gua.name, hu_gua.name, bian_gua.name],
    start: ti_yong.ben.relation, end: ti_yong.bian.relation };
}

const contexts = [
  [/答辩|演讲|路演|汇报|展示/, '按评分标准检查每个结论有没有证据。请同学扮演评委，追问最薄弱的一点，练习用一句结论和一项数据回答。'],
  [/求职|面试|应聘|入职/, '圈出岗位最看重的两项能力，分别准备一个亲自解决问题的例子，再练习回答对结果的追问。'],
  [/考研|复习|考试|考公|学习/, '挑最近常错的一类题，限时做一遍。隔天换题再试，比较两次失分的原因。'],
  [/感情|关系|沟通|联系|恋爱|相处|谈话|喜欢|复合/, '把实际发生的事和你的猜测分开，说清希望改变的一件事。等对方回应，给双方留出考虑的空间。'],
  [/工作|项目|合作|事业|转岗|跳槽|签约/, '先明确双方期待的交付结果和时间成本。约一次短谈，确认最重要的条件能否兑现，再考虑下一步。'],
  [/比赛|获奖|晋级/, '先找出比赛规则里最容易失分的一项，按正式赛程模拟一遍，记录失分原因再练一次。'],
  [/出行|旅行|搬家|搬迁/, '先核对不可更改的安排，为时间最紧的一段准备备选路线，出发前再确认一次。'],
];

function contextFor(question) {
  return contexts.find(([pattern]) => pattern.test(question));
}

export function localReading(reading) {
  const { question, kind } = reading;
  const context = contextFor(question);
  const topic = context && question.match(context[0])[0];
  const lines = [];
  if (kind === 'tarot') {
    const final = reading.cards.at(-1);
    const outcome = ['结果', '未来'].includes(final.position);
    if (outcome) lines.push('从' + final.position + '位的' + final.name + '（' + final.orientation + '）看，' + final.meaning);
    for (const c of reading.cards) {
      if (c === final && outcome) continue;
      const label = '**' + c.position + ' · ' + c.name + '（' + c.orientation + '）**';
      lines.push(label + '  ' + c.meaning);
    }
  } else if (kind === 'oracle') {
    lines.push('**' + reading.theme + '**  ' + reading.source + '「' + reading.quote + '」', reading.hint);
  } else {
    const [ben, hu, bian] = reading.names;
    const relation = {
      '用生体':'可以借助外部反馈', '体生用':'留意精力消耗', '用克体':'提前准备备选方案',
      '体克用':'先解决自己能控制的部分', '体用比和':'适合先沟通分工',
    };
    lines.push('本卦' + ben + '，第 ' + reading.moving + ' 爻动，互卦' + hu + '，变卦' + bian + '。',
      '起初为' + reading.start + '，' + relation[reading.start] + '。变化后为' + reading.end + '，' + relation[reading.end] + '。');
  }
  if (context) lines.push('关于' + topic + '，' + context[1]);
  else lines.push('写下最希望看到的一个变化，选一件今天就能试的小事，明天再看实际反馈。');
  lines.push('仅供自我反思，实际结果取决于现实条件。');
  return lines.join('\n\n');
}

export function acceptsReading(reading, text) {
  const plain = text.replace(/[\s*#]/g, '');
  const topic = contextFor(reading.question)?.[0];
  if (!plain || (topic && !topic.test(plain)) || /(?:一定|保证|必定|百分之百|100%).{0,5}(?:赢|输|成功|获奖|通过|复合|录取|失败)/.test(plain)) return false;
  if (reading.kind === 'tarot') return reading.cards.every(c =>
    plain.includes(c.name + '（' + c.orientation + '）') || plain.includes(c.name + c.orientation));
  if (reading.kind === 'oracle') return plain.includes(reading.theme) || plain.includes(reading.quote.slice(0,3));
  return [...reading.names, reading.start, reading.end, reading.moving + '爻'].every(part => plain.includes(part));
}
