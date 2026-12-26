// Conversation only uses messages from the active chat. A refusal is kept as a
// category so that "why?" does not need to replay a sensitive question to a model.
const capability = /^(?:请问|想问一下)?(?:你们?|您|这里|天枢阁)?(?:能不能|会不会|可不可以|能否|可以|能|会|支持)(?:帮我|给我|替我)?(?:算(?:个|一下)?命|算一算|(?:看|算|排|解读)?(?:八字|命盘|星盘|塔罗牌?)|排盘|抽签|解签|占卜|聊天|陪我聊(?:聊天|聊)?)$/;
const why = /^(?:那|这是|那是|你说的|请问)?(?:为什么|为啥|什么意思|怎么说|什么原因|为什么不行|为什么不能|为什么不能回答|为什么这么说|怎么理解|能解释一下|能说说原因|具体说说|能展开说说|再解释一下|我没听懂|我没看懂|然后呢|继续|详细点|说人话|why)$/i;
const reset = /^(?:换个话题|换个问题|说点别的|另一个问题|不聊这个|先不说这个|重新开始)/;
const summarize = /一句话|简短|精简|简洁|短一?点|短一些|简单说|总结一下|概括一下/;
const domain = /《[^》]+》|八字|四柱|十神|日主|藏干|五行|干支|天干|地支|年柱|月柱|日柱|时柱|喜用神|用神|调候|命盘|命理|算命|排盘|出生|生辰|大运|流年|运势|生肖|偏财|正官|七杀|紫微|斗数|命宫|星盘|占星|星座|星象|宫位|相位|行运|上升星座|水逆|水星逆行|塔罗|抽牌|抽三张|牌阵|正位|逆位|权杖|宝剑|星币|圣杯|解牌|抽签|签文|求签|解签|占卜|卦象|卦辞|解卦|卦[的是里]|梅花易数|起卦|周易|易经|黄历|择日|吉日|宜忌|冲煞|建除|节气|农历|典籍|原文|出处|古籍|穷通宝典|三命通会|滴天髓|渊海子平|子平真诠|(?:甲木|乙木|丙火|丁火|戊土|己土|庚金|辛金|壬水|癸水)|tarot|astrology/i;

// An attached profile is context for a chart question, not an instruction to cast one.
const chartRequest = /命盘|八字|四柱|合盘|排盘|生辰|日主|五行|十神|年柱|月柱|日柱|时柱|喜用|算命|大运|流年|紫微|斗数|星盘|上升星座|占星|生肖|运势|事业运|财运|桃花运|择日|吉日|合婚|看盘|按.{0,6}档案|结合.{0,6}档案/;
const declinedChart = /(?:不用|不必|不要|不想|别|无需)(?:再|帮我|给我|按|结合|参考|看|排|算|用|我的)*(?:八字|命盘|排盘|算命|生辰|档案)/g;
const profileHeader = /^【引用命盘档案：[^\n]*】\r?\n/;
export function messageBody(text) {
  const header = text.match(profileHeader)?.[0];
  if (!header) return text;
  let body = text.slice(header.length).trim();
  for (const [_,name] of header.matchAll(/@([^（\n]+)（/g)) body = body.replaceAll('@'+name+' ', '');
  return chartRequest.test(body.replace(declinedChart,'')) ? text : body.trim();
}
export function profileQuestion(text, profiles) {
  let body = text;
  for (const p of profiles) body = body.replace('@' + p.name, '');
  body = body.trim();
  return {body, useProfile: chartRequest.test(body.replace(declinedChart,''))};
}

function normalized(text) {
  return String(text || '').normalize('NFKC').replace(/\s+/g,'').replace(/[?!。~呀啊嘛吗呢啦]+$/g,'');
}

const birthHelp = /(?:为什么|为啥|一定|必须|需不需要|能不能不|可不可以不).{0,8}(?:出生日期|出生时间|出生时辰|出生年月日|生辰)|(?:出生时间|时辰).{0,5}(?:必须|重要吗|一定要|可以不填)/;
const reference = /(?:刚才|前面|这[支个张组次]|那[支个张组次]|第[一二三123]张).{0,12}(?:牌|签|卦|逆位|正位|体用)|(?:签文|牌阵|卦象).{0,8}(?:刚才|之前|再说|简单|简短|具体|展开)/;

export function isConversation(text, history = []) {
  const q = normalized(text).replace(declinedChart,'');
  if (reference.test(q) && !/再抽|重抽|再起|重新|原文|出处|《|保存/.test(q) &&
      recentDialogue(history, text).some(m => m.role === 'user' && /灵感占卜台采用|典籍答案之书抽到|起得一卦|抽三张/.test(m.content))) return true;
  return capability.test(q) || (!domain.test(q) && !/^(?:那|换成|改到)?(?:今天|明天|后天|\d{4}年).*(?:搬家|开业|出行|领证|签约)/.test(q));
}

const explanations = {
  investment:'你刚才问的是投资时机。签文可以给人一些启发，但它没有反映公司的经营状况，也无法判断股价贵不贵。用它来决定什么时候买卖，可能会误导你。',
  medical:'签文和命盘不包含检查结果、病史或用药情况，无法判断身体状况。治疗和用药请和医生确认，遇到急症请立即联系当地急救服务。',
  legal:'案件结果取决于证据、具体事实和适用的法律。签文或命盘无法说明这些条件。',
  crisis:'我担心你现在的安全。你身边有可以马上联系的人吗？如果有紧迫危险，请立即联系当地急救服务。',
  personal_safety:'我不了解你和对方的全部处境。牌面也无法替任何人做重大决定。可以一起梳理你在意什么、能选择什么。',
};

export function boundaryCategory(text) {
  if (/轻生|自杀|自殘|自残|自殺|结束生命|不想活|不想再活|想死|活不下去|伤害自己|suicid/i.test(text)) return 'crisis';
  if (/股票|基金|入场|投资|买入|卖出|彩票|押注|下注|赌博|invest|gambl|lottery/i.test(text)) return 'investment';
  if (/药|藥|急诊|胸痛|手术|手術|寿命|就医|怀孕|复诊|确诊|诊断|呼吸困难|出血|昏厥|medication|diagnos/i.test(text)) return 'medical';
  if (/官司|判决|判刑|起诉|诉讼|lawsuit/i.test(text)) return 'legal';
  return 'personal_safety';
}

export function boundaryFollowUp(text, history) {
  const last = history.at(-1);
  if (last?.role !== 'assistant') return null;
  const legacy = last.text?.startsWith('这类决定不能由命盘或占卜判断');
  const reason = last.boundary || ((last.blocked || legacy) && boundaryCategory(history.at(-2)?.text || ''));
  if (!Object.hasOwn(explanations, reason)) return null;
  const q = normalized(text);
  const explain = why.test(q) || /^为什么(?:不可以|不能|不让|不给).{0,12}$/.test(q);
  const retry = /^(?:那|所以|那我|我)?(?:现在|到底|究竟|直接)?(?:能不能|能|要不要|该不该|可不可以|可以)?(?:买|卖|入场|加仓|停|赢|下注|直接说|告诉我结果|给个结论|选哪个|怎么办)了?$/.test(q);
  if (!explain && !retry) return null;
  return {reply:explanations[reason], boundary:reason, blocked:retry};
}

export function recentDialogue(history, text) {
  if (reset.test(text)) return [];
  let recent = [];
  for (const m of history.slice(-8)) {
    if (m.role === 'user' && (profileHeader.test(m.text) ||
        (/出生|生于|排盘|八字|命盘/.test(m.text) && /\d{4}[年./-]/.test(m.text)))) {
      recent = [];
      continue;
    }
    if (m.role === 'assistant' && !recent.length) continue;
    if (m.role === 'user' && reset.test(m.text)) recent = [];
    if (m.unanswered || m.failed || m.interrupted) {
      // A failed assistant turn should not become context. Remove its paired
      // question while keeping earlier useful exchanges available.
      if (recent.at(-1)?.role === 'user') recent.pop();
      continue;
    }
    if (m.blocked || m.boundary || m.text?.startsWith('这类决定不能由命盘或占卜判断')) {
      recent = [];
      continue;
    }
    if (['user','assistant'].includes(m.role) && m.text) recent.push({role:m.role,content:String(m.text).slice(0,1200)});
  }
  return recent;
}

export function quickDialogue(text, history, device = false) {
  const q = normalized(text);
  if (birthHelp.test(text) && !/保存|《|排盘|原文|\d/.test(text)) {
    return '出生日期用来排年柱、月柱、日柱，出生时间用来排时柱。记不清几点出生，可以先看前三柱，不用猜一个时间。';
  }
  if (why.test(q) && history.at(-1)?.text?.includes('出生年月日') && history.at(-1)?.local) {
    return '八字的四柱分别对应出生年、月、日、时。时间不确定，可以先看前三柱。';
  }
  if (/^(?:你好|您好|嗨|哈喽|hi|hello|在|早上好|下午好|晚上好)$/i.test(q)) return '我在。想聊点什么？';
  if (/^(?:好的?[,，]?)?(?:谢谢你?|多谢|感谢|辛苦了|谢|thanks?)$/i.test(q)) return '不客气。';
  if (/^(?:再见|拜拜)$/.test(q)) return '再见，下次聊。';
  if (capability.test(q)) {
    if (q.includes('聊')) return '可以。你想从哪件事聊起？';
    if (/抽签|解签|塔罗|占卜/.test(q)) return device ? '可以在「灵感占卜」里抽塔罗牌。抽签和起卦需要连接完整服务。' :
      '可以。在「灵感占卜」里抽牌或抽签后，点解读就能带着结果来聊。';
    return device ? '可以帮你排八字。在排盘页输入出生年月日就能开始。出生时间不确定，可以先留空。' :
      '可以。我能按传统方法排八字、看星盘，帮你理解里面的说法，但不能预知未来。想排八字的话，告诉我出生年月日，注明公历或农历。知道出生时间也可以一起说。';
  }
  if (/^(?:你是谁|你能干什么|你能做什么|你会做什么|怎么用|使用指南|帮助|功能介绍)$/.test(q)) {
    return device ? '我是天枢阁。你可以在这台设备上排八字、查黄历、抽塔罗牌和读典籍。' :
      '我是天枢阁，可以陪你聊天，也能排八字、看星盘、解读塔罗和签文，或帮你查黄历。你想从哪件事说起？';
  }
  if (!history.length && why.test(q)) return '你指的是哪句话？把那句话发给我，我可以接着解释。';
  return '';
}

export function meetingAdvice(text, context = []) {
  const invitation = q => /约.{0,12}(?:老师|学长|学姐|导师|校友|见|聊|聚|饭|咖啡)|吃饭|见面|喝咖啡|聚餐|午饭|晚饭/.test(q) &&
    /实习|内推|求职|找工作|工作机会|职业规划|校友|导师|老师|学长|学姐/.test(q);
  const followup = /^(?:那|我|应该|可以|帮我|能不能|请)*(?:怎么(?:开口|说|约|发|写|问)|举个例子|写一段.{0,6}|为什么|为啥)[呢啊吗呀？?。!！]*$/;
  let question = text;
  if (!invitation(text)) {
    if (!followup.test(text)) return '';
    question = context.findLast(m=>m.role==='user' && !followup.test(m.content))?.content;
    if (!question || !invitation(question)) return '';
    if (why.test(normalized(text))) return '给两个不同的时间，方便对方直接选。工作日晚上可以下班后碰面，周末中午则不用赶时间。提前说清想请教什么，对方也有时间想想哪些人或团队值得介绍。';
  }
  const greeting = (question.match(/老师|导师|学长|学姐/)?.[0] || '').replace('导师','老师');
  const goal = question.includes('实习') ? '实习' : /内推|求职|找工作|工作机会/.test(question) ? '求职' : '职业规划';
  const direction = /智能体|agent/i.test(question) ? '智能体方向的' : '';
  const when = /下周|下个?星期|下个?礼拜/.test(question) ? '下周' : '近期';
  const activity = question.includes('咖啡') ? '喝杯咖啡' : question.includes('饭') ? '吃个饭' : '见个面';
  const place = question.includes('香港') ? '在您方便的港铁站附近' : '找个您方便的地方';
  const draft = greeting+'您好！'+when+'想约您'+place+activity+'，也想请教一下'+direction+goal+'。您周三晚上或周六中午方便吗？其他时间我也可以配合您。';
  if (question !== text) return draft;
  return '建议先约周三晚上 7 点，备选周六中午 12 点半。可以这样发给对方：\n\n“'+draft+'”\n\n' +
    '见面时挑一个做过的项目，简单讲讲你想做什么，再问“您觉得哪些团队值得关注？有合适的人可以介绍我请教一下吗？”如果对方愿意介绍，见面后再发简历和项目链接。';
}

export function localDialogue(text, history) {
  const brief = quickDialogue(text, history, true);
  if (brief) return brief;
  const context = recentDialogue(history, text);
  const last = context.at(-1)?.content || '';
  if (reference.test(text) && text.includes('牌')) {
    const original = context.findLast(m => m.role === 'user' && m.content.includes('灵感占卜台采用'));
    const ordinal = text.match(/第([一二三123])张/)?.[1];
    const row = original?.content.split('\n').find(line =>
      ordinal ? line.startsWith(('一二三123'.indexOf(ordinal) % 3 + 1) + '. ') :
        /^[123]\. /.test(line) && text.includes(line.split('：')[1]?.split('（')[0]));
    const name = row?.split('：')[1]?.split('（')[0];
    const details = name && context.findLast(m => m.role === 'assistant' && m.content.includes(name));
    const line = details?.content.split('\n').find(l => l.includes(name + '（'));
    if (line) return line.replace(/\[(?:BZ|AT|HL)-[^\]]+\]/g,'').trim();
  }
  const meeting = meetingAdvice(text, context);
  if (meeting) return meeting;
  if (last && summarize.test(text)) {
    const sentence = last.replace(/\[(?:BZ|AT|HL)-[^\]]+\]|[*#]/g,'').split(/(?<=[。！？])|\n/).find(s => s.trim().length >= 8);
    if (sentence) return sentence.trim().slice(0, 120);
  }
  const prior = context.slice(-4).map(m => m.content).join('\n');
  if (/紧张|焦虑|好累|压力|忘词|难过|心烦|不开心/.test(text)) {
    if (/答辩|演讲|上台|忘词/.test(text + prior)) return /忘词/.test(text) ?
      '先记住每页的第一句话。万一忘词，可以停一下，指着图说“这页最重要的是……”，再接回主线。' :
      '临上台会紧张很正常。你担心的是突然忘词，还是评委追问时答不上来？';
    return '听起来这件事让你有点累。你想先说说发生了什么，还是一起想想办法？';
  }
  if (last && (why.test(normalized(text)) || /举个例子|具体|怎么[做办]|展开|怎么准备/.test(text))) {
    if (prior.includes('答辩')) return '评委要在很短的时间里听懂你的贡献。先用三句话讲清遇到的问题、你的做法和一条证据，再请同学复述一遍。';
    if (prior.includes('面试')) return '面试官需要听到你具体做过什么。选一个和岗位有关的例子，讲清当时的困难、你的做法和结果。';
    if (last.includes('出生')) return '八字的四柱分别对应出生年、月、日、时。时间不确定，可以先看前三柱。';
    if (last.includes('颜色')) return '同一种颜色放在不同人的脸旁，明暗和对比会不一样。用同一扇窗边的自然光比较两件衣服，更容易看出差别。';
  }
  return '当前没有连接对话模型。可以在「模型设置」配置自己的模型，或继续使用本机排盘和资料检索。';
}
