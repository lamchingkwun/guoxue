import { localDate } from './preferences.js';
// Behavioral & Cognitive Psychology Framing Engine for 国学命理智能体
// Grounded in CBT Reframing, Liminal Ritual Design, Zeigarnik Progressive Reveal,
// and Non-Punitive 28-Mansion Constellation Progression.

import { charWuxing } from './wuxing.js';

const RITUAL_STORAGE_KEY = 'suanmin_ritual_v1';
const SKIP_SEAL_KEY = 'suanmin_skip_seal_v1';

export const MORNING_INTENTIONS = [
  {
    key: 'focus',
    label: '笃定专注',
    glyph: '定',
    tone: '把注意力收束到最重要的一件事',
    affirmation: '心无旁骛，今日每一分心力都将长出回响。',
  },
  {
    key: 'ease',
    label: '松弛留白',
    glyph: '缓',
    tone: '允许节奏慢半拍，不与自己较劲',
    affirmation: '松弛不是懈怠，而是为灵感腾出呼吸的缝隙。',
  },
  {
    key: 'courage',
    label: '破局勇气',
    glyph: '破',
    tone: '迈出拖延已久的那一小步',
    affirmation: '先完成粗糙的第一步，行动本身就会消解焦虑。',
  },
  {
    key: 'boundary',
    label: '守好边界',
    glyph: '守',
    tone: '温和而坚定地保护精力与立场',
    affirmation: '清晰说「不」，也是在郑重对自己的内心说「是」。',
  },
];

export const WUXING_RESONANCE_NOTES = {
  木: {
    name: '木 · 生发舒展',
    element: '木',
    color: '#3bb0a4',
    essence: '向上生长、创意筹划与主动破土的动能',
    tip: '适合列清今日蓝图、发起沟通或走出户外见绿意。',
  },
  火: {
    name: '火 · 明朗显化',
    element: '火',
    color: '#e6785e',
    essence: '热情表达、果断推进与被世界看见的张力',
    tip: '适合展示成果、推进卡点决策，注意留出 5 分钟降温缓冲。',
  },
  土: {
    name: '土 · 承载沉淀',
    element: '土',
    color: '#d9ae5f',
    essence: '务实落地、整合资源与稳住节奏的定力',
    tip: '适合收口旧事、整理桌面与复盘财务/计划清单。',
  },
  金: {
    name: '金 · 决断收敛',
    element: '金',
    color: '#d6cfc2',
    essence: '清晰边界、去芜存菁与精准取舍的锋芒',
    tip: '适合砍掉低价值消耗、敲定规则或做减法优化。',
  },
  水: {
    name: '水 · 灵动蓄势',
    element: '水',
    color: '#5ca9de',
    essence: '深度洞察、随机应变与静水深流的智慧',
    tip: '适合深度学习、倾听直觉，多喝温水保持头脑清澈。',
  },
};

// Authentic 28 Chinese Lunar Mansions grouped into 4 Celestial Quadrants (7 each)
export const MANSION_QUADRANTS = [
  {
    key: 'azure_dragon',
    title: '东方青龙七宿',
    season: '春 · 生发之象',
    color: '#3bb0a4',
    mansions: [
      { name: '角', x: 18, y: 42 },
      { name: '亢', x: 58, y: 26 },
      { name: '氐', x: 102, y: 48 },
      { name: '房', x: 146, y: 24 },
      { name: '心', x: 192, y: 36 },
      { name: '尾', x: 236, y: 54 },
      { name: '箕', x: 276, y: 30 },
    ],
  },
  {
    key: 'black_tortoise',
    title: '北方玄武七宿',
    season: '冬 · 藏锋之象',
    color: '#63aee0',
    mansions: [
      { name: '斗', x: 20, y: 38 },
      { name: '牛', x: 62, y: 50 },
      { name: '女', x: 106, y: 28 },
      { name: '虚', x: 148, y: 44 },
      { name: '危', x: 194, y: 22 },
      { name: '室', x: 236, y: 36 },
      { name: '壁', x: 276, y: 50 },
    ],
  },
  {
    key: 'white_tiger',
    title: '西方白虎七宿',
    season: '秋 · 决断之象',
    color: '#e5c176',
    mansions: [
      { name: '奎', x: 20, y: 28 },
      { name: '娄', x: 62, y: 46 },
      { name: '胃', x: 104, y: 24 },
      { name: '昴', x: 148, y: 38 },
      { name: '毕', x: 190, y: 52 },
      { name: '觜', x: 234, y: 28 },
      { name: '参', x: 276, y: 42 },
    ],
  },
  {
    key: 'vermilion_bird',
    title: '南方朱雀七宿',
    season: '夏 · 明朗之象',
    color: '#ec826b',
    mansions: [
      { name: '井', x: 20, y: 48 },
      { name: '鬼', x: 64, y: 30 },
      { name: '柳', x: 106, y: 44 },
      { name: '星', x: 150, y: 24 },
      { name: '张', x: 192, y: 38 },
      { name: '翼', x: 236, y: 22 },
      { name: '轸', x: 276, y: 46 },
    ],
  },
];

// Editorial reflection prompts. These do not depend on the numerical score.
const TEN_GOD_STANCES = {
  七杀: {
    stanceTitle: '先做难事', sealGlyph: '启',
    mantra: '哪件事一直让你想绕开？',
    reframeNote: '七杀在传统解读中常与压力有关。可以先把压力来自哪里说清楚。',
    microAction: { title: '给最难的事留三分钟', detail: '打开文档，写下第一句话。' },
    pitfall: '遇到争执，等心情平静些再回复。',
  },
  正官: {
    stanceTitle: '有约在先', sealGlyph: '信',
    mantra: '今天有谁在等你的答复？',
    reframeNote: '正官常用来谈规则与责任。可以从答应过别人的一件事看起。',
    microAction: { title: '确认一次约定', detail: '和对方说清时间，以及各自要做的事。' },
    pitfall: '如果来不及，提前告诉对方。',
  },
  比肩: {
    stanceTitle: '并肩而行', sealGlyph: '合',
    mantra: '哪件事有个人一起做会更好？',
    reframeNote: '比肩象征同辈。遇到分歧，可以先看看各自知道哪些信息。',
    microAction: { title: '找一位伙伴交换进度', detail: '说说你完成了什么，哪里还需要帮忙。' },
    pitfall: '不必拿自己的进度和别人比较。',
  },
  劫财: {
    stanceTitle: '留有余地', sealGlyph: '度',
    mantra: '你最近答应了多少件事？',
    reframeNote: '劫财常被用来讨论共享资源时的分寸。答应别人前，先核对自己的时间。',
    microAction: { title: '翻一翻这周的日程', detail: '为临时的事留出一段空白。' },
    pitfall: '别因为不好意思拒绝而勉强答应。',
  },
  食神: {
    stanceTitle: '闲中有趣', sealGlyph: '趣',
    mantra: '最近哪件小事让你忘了时间？',
    reframeNote: '食神常与日常趣味和表达有关。不妨留意自己喜欢什么。',
    microAction: { title: '记下一件有趣的事', detail: '用一句话、一张照片或一幅小画都可以。' },
    pitfall: '留意今天还有哪些事需要收尾。',
  },
  伤官: {
    stanceTitle: '换个说法', sealGlyph: '言',
    mantra: '有哪句话，换种说法更容易被听见？',
    reframeNote: '伤官常用来谈表达与质疑。提出不同意见时，可以先讲具体的事。',
    microAction: { title: '把一个意见写成建议', detail: '写清想改什么，再补上原因。' },
    pitfall: '说出自己的观察，给对方解释的机会。',
  },
  正财: {
    stanceTitle: '有始有终', sealGlyph: '成',
    mantra: '哪件小事做完了，今晚会轻松些？',
    reframeNote: '正财常与日常积累有关。可以从一件做了一半的事开始。',
    microAction: { title: '完成一件搁置的小事', detail: '回一封邮件，或核对一笔账。' },
    pitfall: '先核对实际情况，再作承诺。',
  },
  偏财: {
    stanceTitle: '偶遇新知', sealGlyph: '见',
    mantra: '最近谁给了你一个新想法？',
    reframeNote: '偏财有机缘的含义。一次寻常的交谈，也可以有新的收获。',
    microAction: { title: '问一位旧友近况', detail: '从上次没聊完的话题开始。' },
    pitfall: '新的想法可以先记下，不必马上行动。',
  },
  正印: {
    stanceTitle: '静读一页', sealGlyph: '阅',
    mantra: '最近读到的哪句话，值得再看一次？',
    reframeNote: '正印常用来谈学习与照顾。回顾过去的笔记，也许会有新的理解。',
    microAction: { title: '重读一页书', detail: '合上书，用自己的话复述一遍。' },
    pitfall: '读到想试的办法，先记下来。',
  },
  偏印: {
    stanceTitle: '独坐片刻', sealGlyph: '思',
    mantra: '有没有另一种解释，也说得通？',
    reframeNote: '偏印在传统解读中常与独立思考有关。可以试着换个角度看问题。',
    microAction: { title: '写下一个不同的解释', detail: '把亲眼看到的事和自己的猜测分开。' },
    pitfall: '不确定对方的意思时，直接问一句。',
  },
};

export function buildDailyCbtStance(daily) {
  if (!daily) return null;
  const tg = String(daily.ten_god || '').trim();
  const base = TEN_GOD_STANCES[tg] || {
    stanceTitle: '今日一事', sealGlyph: '记',
    mantra: '今天最想完成哪件事？',
    reframeNote: '',
    microAction: { title: '整理今天的计划', detail: '选一件可以先做的小事。' },
    pitfall: '一次只做一件事。',
  };

  const dayStem = String(daily.day_ganzhi || '')[0] || '';
  const dayBranch = String(daily.day_ganzhi || '')[1] || '';
  const dominantWx = charWuxing(dayStem) || daily.lucky?.wuxing || '木';
  const branchWx = charWuxing(dayBranch) || dominantWx;

  return {
    ...base,
    dominantWx,
    branchWx,
    blindBox: {
      directions: daily.lucky?.directions || '东南 / 正北',
      fuDirection: daily.lucky?.fu_direction || '东南',
      colorName: daily.lucky?.color_name || '松翠青',
      colorHex: daily.lucky?.color_hex || '#22786f',
      auspiciousHours: daily.lucky?.auspicious_hours || '辰时 / 午时 / 申时',
      pitfall: base.pitfall,
      benefactorCue: `今日流日「${daily.day_ganzhi || '干支'}」（${dominantWx}${branchWx !== dominantWx ? `×${branchWx}` : ''}气场），${daily.lucky?.color_tip || '着素雅相宜色系更易稳住心神'}`,
    },
  };
}

export function loadRitualStore() {
  try {
    const raw = localStorage.getItem(RITUAL_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return {
      days: parsed.days && typeof parsed.days === 'object' ? parsed.days : {},
      litDates: Array.isArray(parsed.litDates) ? parsed.litDates : [],
    };
  } catch {
    return { days: {}, litDates: [] };
  }
}

export function saveRitualStore(data) {
  try {
    localStorage.setItem(RITUAL_STORAGE_KEY, JSON.stringify(data));
  } catch {
    /* ignore storage quota */
  }
}

export function getDayRitualState(dateStr) {
  const st = loadRitualStore();
  const entry = st.days[dateStr] || {};
  return {
    unsealed: Boolean(entry.unsealed),
    scratched: Boolean(entry.scratched),
    microActionDone: Boolean(entry.microActionDone),
    intentionKey: entry.intentionKey || '',
    intentionVerified: entry.intentionVerified || '',
    dayGanzhi: entry.dayGanzhi || '',
  };
}

export function patchDayRitualState(dateStr, patch, { lightStar = false } = {}) {
  const st = loadRitualStore();
  st.days[dateStr] = {
    ...(st.days[dateStr] || {}),
    ...patch,
    updatedAt: new Date().toISOString(),
  };
  if (lightStar && !st.litDates.includes(dateStr)) {
    st.litDates.push(dateStr);
    st.litDates.sort();
  }
  saveRitualStore(st);
  return {
    day: getDayRitualState(dateStr),
    litCount: st.litDates.length,
    litDates: st.litDates,
  };
}

export function getYesterdayIntentionCallback(todayStr) {
  try {
    const dt = new Date(`${todayStr}T12:00:00`);
    if (Number.isNaN(dt.getTime())) return null;
    dt.setDate(dt.getDate() - 1);
    const yStr = localDate(dt);
    const st = loadRitualStore();
    const entry = st.days[yStr];
    if (!entry || !entry.intentionKey || entry.intentionVerified) return null;
    const intentObj = MORNING_INTENTIONS.find((m) => m.key === entry.intentionKey);
    if (!intentObj) return null;
    return {
      date: yStr,
      dayGanzhi: entry.dayGanzhi || '',
      intention: intentObj,
    };
  } catch {
    return null;
  }
}

export function loadSkipDailySeal() {
  try {
    return localStorage.getItem(SKIP_SEAL_KEY) === '1';
  } catch {
    return false;
  }
}

export function saveSkipDailySeal(val) {
  try {
    localStorage.setItem(SKIP_SEAL_KEY, val ? '1' : '0');
  } catch {
    /* ignore */
  }
}

export function getConstellationProgress(litCount) {
  const totalLit = Math.max(0, Number(litCount) || 0);
  const quadrantIdx = Math.floor(totalLit / 7) % MANSION_QUADRANTS.length;
  const quadrant = MANSION_QUADRANTS[quadrantIdx];
  const litInQuadrant = totalLit > 0 && totalLit % 7 === 0 ? 7 : totalLit % 7;
  const nextMansion = quadrant.mansions[Math.min(litInQuadrant, 6)];
  return {
    totalLit,
    cycleNo: Math.floor(totalLit / 28) + 1,
    quadrant,
    litInQuadrant,
    nextMansion,
  };
}

// ============================================================================
// Phase B: Archetypal Soul Totem Card Engine (4 Holographic Skins + Dualities)
// ============================================================================
const ARCHETYPE_BY_WX = {
  木: {
    skin: 'jade-gold',
    skinLabel: '青玉鎏金藏版',
    poeticPrefix: '青松破石',
    titlePool: ['破局雅士', '春风策士', '静林行者'],
    dualities: [
      { left: '外在温和克制', right: '内心野心笃定', ratio: 68 },
      { left: '擅长长线布局', right: '厌恶僵化束缚', ratio: 74 },
      { left: '共情体贴他人', right: '需要独处回血', ratio: 64 },
    ],
    mantra: '不必急于在一夜之间开花，你的根系越深，越能撑起整片春山。',
  },
  火: {
    skin: 'cinnabar-gilt',
    skinLabel: '朱砂赤金藏版',
    poeticPrefix: '赤焰明灯',
    titlePool: ['燃梦先锋', '破晓灯塔', '炽心创客'],
    dualities: [
      { left: '行动果决热烈', right: '深夜细腻自省', ratio: 72 },
      { left: '天生感染全场', right: '极度珍视真诚', ratio: 78 },
      { left: '敢于破旧立新', right: '偶因操心透支', ratio: 66 },
    ],
    mantra: '你的热忱本身就是稀缺光源，学会间歇留白，光芒便能长燃不竭。',
  },
  土: {
    skin: 'obsidian-gold',
    skinLabel: '曜石流金藏版',
    poeticPrefix: '厚土藏锋',
    titlePool: ['定海行者', '山岳谋士', '守信筑梦人'],
    dualities: [
      { left: '表面沉稳如山', right: '内心暗涌理想', ratio: 76 },
      { left: '极强收口兑现', right: '偶尔过度扛责', ratio: 70 },
      { left: '重情念旧长情', right: '慢热却最可靠', ratio: 80 },
    ],
    mantra: '世界越喧嚣，稳住底盘的人越拥有最终解释权，请把温柔也留给自已。',
  },
  金: {
    skin: 'obsidian-gold',
    skinLabel: '曜石流金藏版',
    poeticPrefix: '秋金琢玉',
    titlePool: ['清锋审美家', '秩序破局者', '孤光执剑人'],
    dualities: [
      { left: '审美犀利清醒', right: '骨子重义护短', ratio: 75 },
      { left: '追求极致效率', right: '内心渴望松弛', ratio: 69 },
      { left: '边界清晰干脆', right: '对认可者倾囊', ratio: 73 },
    ],
    mantra: '锋芒不是为了刺伤世界，而是为了精准削去冗余，露出最本真的价值。',
  },
  水: {
    skin: 'ziwei-star',
    skinLabel: '星河紫微藏版',
    poeticPrefix: '观澜星语',
    titlePool: ['灵犀洞察者', '星海漫游家', '柔水智囊'],
    dualities: [
      { left: '直觉深邃敏锐', right: '外表云淡风轻', ratio: 77 },
      { left: '思绪跳跃如星', right: '关键时刻极稳', ratio: 67 },
      { left: '善察人心幽微', right: '拒被世俗定义', ratio: 74 },
    ],
    mantra: '水不争先却无所不至，信任你的深层直觉，它会带你在变局里先见微光。',
  },
};

export function buildSoulArchetype(report) {
  if (!report) return null;
  const dayStem = String(report.meta?.bazi?.day || '')[0] || '';
  const dmWx = charWuxing(dayStem) || report.strongest_wx || '木';
  const strongWx = report.strongest_wx || dmWx;
  const weakWx = report.weakest_wx || '水';
  const cfg = ARCHETYPE_BY_WX[dmWx] || ARCHETYPE_BY_WX['木'];
  const seed = String(report.headline || report.title || 'x')
    .split('')
    .reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
  const titleSuffix = cfg.titlePool[seed % cfg.titlePool.length];
  const sunSign = report.meta?.astro_summary?.sun_sign || '';
  const ming = report.meta?.ziwei_ming || '';

  return {
    skin: cfg.skin,
    skinLabel: cfg.skinLabel,
    totemName: `${cfg.poeticPrefix} · ${titleSuffix}`,
    dmWx,
    strongWx,
    weakWx,
    dualities: cfg.dualities,
    mantra: cfg.mantra,
    balanceTip: `天赋长板在「${strongWx}」，日常多引入「${weakWx}」对应的节律与环境（${sunSign ? `结合太阳${sunSign}` : '结合本命星象'}${ming ? `与命宫${ming}` : ''}），最易进入高能心流。`,
  };
}

// ============================================================================
// Phase B: AI Chat Emotion-First Quick Shutters + Ambient WebGL Mood Sync
// ============================================================================
export const AI_EMOTION_SHUTTERS = [
  { key: 'calm', mood: 'calm', label: '理一理思绪', prompt: '我有几件事放不下，能帮我分清先后吗？' },
  { key: 'focus', mood: 'focus', label: '比较两个选择', prompt: '我在两个选择之间犹豫。可以从哪些角度比较？' },
  { key: 'breakthrough', mood: 'breakthrough', label: '聊聊近况', prompt: '最近总是反复担心同一件事，我该从哪里说起？' },
  { key: 'mystic', mood: 'mystic', label: '看近三个月', prompt: '请列出接下来三个月的干支和节气，解释它们与我的四柱有什么关系。' },
];

// ============================================================================
// Phase C: Synastry Dyadic Metaphor & NVC Conflict Translator
// ============================================================================
export function buildSynastryPsychology(result) {
  if (!result) return null;
  const score = Number(result.overall_score || 76);
  const nameA = result.person_a?.name || '甲方';
  const nameB = result.person_b?.name || '乙方';
  const dmA = charWuxing(String(result.person_a?.bazi?.day || '')[0]) || '木';
  const dmB = charWuxing(String(result.person_b?.bazi?.day || '')[0]) || '金';

  let metaphor = '双星并轨 · 默契共振拍档';
  let metaphorDesc = `${nameA}（${dmA}日主）与${nameB}（${dmB}日主）能量节奏互补交织，既有彼此吸引的磁场，也有共同成长的课题。`;
  if (score >= 86) {
    metaphor = '同频星轨 · 宿命默契拍档';
    metaphorDesc = `${nameA}与${nameB}的星盘与干支形成高度和谐共振，很多想法无需多言就能秒懂，属于「越相处越滋养」的高频组合。`;
  } else if (dmA !== dmB && score >= 74) {
    metaphor = '定海针 × 破风帆 · 互补破局拍档';
    metaphorDesc = `一个稳住底盘、一个打开格局，${dmA}与${dmB}的差异正是让关系既安稳又有新鲜感的底层化学反应。`;
  } else if (score < 74) {
    metaphor = '双镜琢玉 · 深度成长拍档';
    metaphorDesc = `你们像彼此最敏锐的镜子，碰撞多源于表达方式不同而非真心不足，一旦掌握翻译彼此情绪的密码，默契度会阶跃提升。`;
  }

  const tensions = (result.astro_synastry?.tensions || []).slice(0, 2);
  const firstTensionLabel = tensions[0]
    ? `${tensions[0].a_cn}${tensions[0].aspect}${tensions[0].b_cn}`
    : `${dmA}与${dmB}节拍差异`;
  const secondTensionLabel = tensions[1]
    ? `${tensions[1].a_cn}${tensions[1].aspect}${tensions[1].b_cn}`
    : '情绪表达与安全感需求错位';

  const translators = [
    {
      scene: '当对方突然沉默、回复变慢时',
      astroCue: `盘象底色：${firstTensionLabel}`,
      subtext: '「我现在有点过载，需要 20 分钟独自消化思绪，并不是在冷落或讨厌你。」',
      script: '「我感觉你此刻可能需要一点安静空间，我先去忙会儿手头的事，等你缓过来随时叫我。」',
    },
    {
      scene: '当两人就计划或消费节奏产生分歧时',
      astroCue: `盘象底色：${secondTensionLabel}`,
      subtext: '「我坚持我的方案，是因为害怕失控带来的不安，我想确认我们依然站在一起。」',
      script: '「我们先不急着拍板谁对谁错，说说各自最担心的那个点，我们一起想个折中方案。」',
    },
    {
      scene: '当一方语气急促、显得挑剔时',
      astroCue: `五行张力：${dmA} × ${dmB} 压力反应`,
      subtext: '「我很在意这件事的结果，急切背后其实是在向你求助和寻求确认。」',
      script: '「我知道你是为了把事做好才这么着急，我听见你的重点了，我们一步步来。」',
    },
  ];

  return {
    metaphor,
    metaphorDesc,
    translators,
  };
}

// ============================================================================
// Phase C: Pure Astronomical Live Sky Transit Longitudes (J2000 Mean Elements)
// ============================================================================
const ZODIAC_CN = ['白羊', '金牛', '双子', '巨蟹', '狮子', '处女', '天秤', '天蝎', '射手', '摩羯', '水瓶', '双鱼'];

export function computeLiveTransitPlanets(dateInput = new Date()) {
  const dt = dateInput instanceof Date ? dateInput : new Date(dateInput);
  // Days since J2000.0 (2000-01-01 12:00 UTC)
  const jd = dt.getTime() / 86400000 + 2440587.5;
  const d = jd - 2451545.0;
  const norm = (deg) => ((deg % 360) + 360) % 360;
  const rad = (deg) => (deg * Math.PI) / 180;

  // Sun (accurate to ~0.01°)
  const gSun = norm(357.529 + 0.98560028 * d);
  const sunLon = norm(280.459 + 0.98564736 * d + 1.915 * Math.sin(rad(gSun)) + 0.02 * Math.sin(rad(2 * gSun)));

  // Moon (accurate to ~0.5°)
  const lMoon = norm(218.316 + 13.176396 * d);
  const mMoon = norm(134.963 + 13.064993 * d);
  const moonLon = norm(lMoon + 6.289 * Math.sin(rad(mMoon)));

  // Heliocentric -> approximate geocentric ecliptic longitudes for classical planets
  const earthL = norm(100.464 + 0.985609 * d);
  const geoApprox = (L0, n, a, e, peri) => {
    const M = norm(L0 + n * d - peri);
    const lHelio = norm(L0 + n * d + (2 * e * 180) / Math.PI * Math.sin(rad(M)));
    const x = a * Math.cos(rad(lHelio)) - Math.cos(rad(earthL));
    const y = a * Math.sin(rad(lHelio)) - Math.sin(rad(earthL));
    return norm((Math.atan2(y, x) * 180) / Math.PI);
  };

  const raw = [
    { key: 'Sun', cn: '太阳', sym: '☉', lon: sunLon },
    { key: 'Moon', cn: '月亮', sym: '☽', lon: moonLon },
    { key: 'Mercury', cn: '水星', sym: '☿', lon: geoApprox(252.251, 4.09233445, 0.387, 0.205, 77.456) },
    { key: 'Venus', cn: '金星', sym: '♀', lon: geoApprox(181.979, 1.60213034, 0.723, 0.007, 131.533) },
    { key: 'Mars', cn: '火星', sym: '♂', lon: geoApprox(355.453, 0.52403295, 1.524, 0.093, 336.041) },
    { key: 'Jupiter', cn: '木星', sym: '♃', lon: geoApprox(34.404, 0.08309121, 5.203, 0.048, 14.754) },
    { key: 'Saturn', cn: '土星', sym: '♄', lon: geoApprox(49.944, 0.03345965, 9.537, 0.054, 92.432) },
  ];

  return raw.map((p) => {
    const signIdx = Math.floor(p.lon / 30) % 12;
    const degInSign = Math.floor(p.lon % 30);
    return {
      ...p,
      sign_cn: ZODIAC_CN[signIdx],
      formatted: `${degInSign}°`,
    };
  });
}

// ============================================================================
// Phase C: 30-Day Mood & Starlight Reflection Heatmap Builder
// ============================================================================
export function build30DayHeatmap(moods = []) {
  const ritual = loadRitualStore();
  const moodByDate = new Map();
  for (const m of moods || []) {
    if (m?.target_date) moodByDate.set(m.target_date, m);
  }
  const litSet = new Set(ritual.litDates || []);
  const cells = [];
  const today = new Date();
  for (let i = 29; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const iso = localDate(d);
    const m = moodByDate.get(iso);
    const r = ritual.days?.[iso] || {};
    const lit = litSet.has(iso) || Boolean(m);
    const level = m?.mood === 'great' ? 3 : m?.mood === 'steady' ? 2 : m?.mood === 'tense' ? 1 : lit ? 2 : 0;
    const intentObj = MORNING_INTENTIONS.find((x) => x.key === r.intentionKey);
    cells.push({
      date: iso,
      short: iso.slice(5),
      dayNum: d.getDate(),
      lit,
      level,
      mood: m?.mood || '',
      note: m?.note || '',
      tenGod: m?.ten_god || '',
      dayGanzhi: r.dayGanzhi || '',
      intentionLabel: intentObj?.label || '',
      microDone: Boolean(r.microActionDone),
    });
  }
  return {
    cells,
    litTotal: litSet.size,
    active30Count: cells.filter((c) => c.lit).length,
  };
}
