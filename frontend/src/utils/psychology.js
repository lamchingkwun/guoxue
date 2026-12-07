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

// CBT Cognitive Reframing: map any Ten-God / energy score into empowering Tactical Stance + 3-Min Micro-Action
const TEN_GOD_STANCES = {
  七杀: {
    stanceTitle: '锐锋攻坚态',
    sealGlyph: '攻坚',
    mantra: '把紧迫感收束为一枚破冰刀锋，先攻下今日最硬的一块骨头。',
    reframeNote: '七杀当值常伴挑战与压力信号——心理学上这正是高唤醒攻坚窗口，专注单一核心任务最易出彩。',
    microAction: {
      title: '写下今天最想逃避的那 1 件事，只推进前 3 分钟',
      detail: '无需追求完美，打开文档或发出第一条确认消息，行动瞬间即打破压力循环。',
    },
    pitfall: '忌在情绪紧绷时与人硬碰硬，先深呼吸 6 秒再回复敏感消息。',
  },
  正官: {
    stanceTitle: '秩序定盘态',
    sealGlyph: '定盘',
    mantra: '以清晰边界与稳健节拍说话，秩序感就是你今日的底气。',
    reframeNote: '正官主规矩、公信与兑现，极适合推进正式事务、对齐预期与建立长期信用。',
    microAction: {
      title: '用 3 分钟梳理今日 Top 3 必达项并删去 1 件琐事',
      detail: '把模糊的待办变成具体截止时间，掌控感会立刻回流。',
    },
    pitfall: '忌过度自我苛责，完成 80% 即可先交付再迭代。',
  },
  比肩: {
    stanceTitle: '和光协作态',
    sealGlyph: '和光',
    mantra: '平等并进、笃定立场，既借同频之力，也守自我节拍。',
    reframeNote: '比肩象征同侪呼应与主体意识，适合坦诚合作、交换视角，同时避免盲目攀比。',
    microAction: {
      title: '主动向一位信任的伙伴同步进度或送出一句真诚认可',
      detail: '正向连接能快速放大今日协作气场，减少孤军奋战的内耗。',
    },
    pitfall: '忌陷入无意义的横向比较，只与昨天的自己对齐进度。',
  },
  劫财: {
    stanceTitle: '巧借东风态',
    sealGlyph: '借势',
    mantra: '人情流动虽快，守好底线与钱包，就能把热闹化为助力。',
    reframeNote: '劫财带来社交活跃与外部变量，是拓展视野的好时机，同时适合为时间与开销设好护栏。',
    microAction: {
      title: '盘点今日 1 项最易超支的时间或金钱黑洞，提前设上限',
      detail: '在冲动答应邀约或下单前，给自己留出 10 分钟冷静缓冲期。',
    },
    pitfall: '忌碍于面子替他人扛下超出边界的承诺。',
  },
  食神: {
    stanceTitle: '自在生花态',
    sealGlyph: '生花',
    mantra: '松弛里藏着最高级的创造力，顺着兴致把好点子落地。',
    reframeNote: '食神主温和表达、审美滋养与心流产出，越放松反而越能做出打动人的作品。',
    microAction: {
      title: '给自己 3 分钟纯享片刻：泡一杯热饮或随手记下 3 个灵感',
      detail: '先照顾好身心舒展度，接下来的工作会自然进入心流。',
    },
    pitfall: '忌因贪图舒适把关键收尾一推再推，定个轻闹钟即可两全。',
  },
  伤官: {
    stanceTitle: '破界灵感态',
    sealGlyph: '破界',
    mantra: '思维锋利如剑，把犀利洞察用于作品创新，而非情绪争辩。',
    reframeNote: '伤官带来极强的直觉、表达欲与破旧立新能量，最怕压抑憋闷，最宜创意输出。',
    microAction: {
      title: '花 3 分钟把脑中最想吐槽或改进的 1 个痛点写成解决方案',
      detail: '把批判能量转化为建设性表达，你的锋芒会立刻赢得掌声。',
    },
    pitfall: '忌话赶话脱口而出伤人金句，重要反馈先「先肯定再建议」。',
  },
  正财: {
    stanceTitle: '耕耘丰收态',
    sealGlyph: '丰收',
    mantra: '一分务实一分回响，专注可复利的小事，稳稳把成果落袋。',
    reframeNote: '正财主踏实回报与现实落地，不求一夜奇谋，今日每一步精进都有清晰复利。',
    microAction: {
      title: '用 3 分钟收口一件拖着未结的小账、邮件或待办尾项',
      detail: '清掉认知残留（蔡格尼克负担），心智带宽瞬间扩容。',
    },
    pitfall: '忌被高收益噱头分心，守住主业节奏就是最佳策略。',
  },
  偏财: {
    stanceTitle: '灵动机遇态',
    sealGlyph: '机缘',
    mantra: '保持触角敞开，新信息与跨界机会正藏在意外的交谈里。',
    reframeNote: '偏财主灵活机敏、跨界资源与流动机会，适合多看多问、小步试错验证新方向。',
    microAction: {
      title: '花 3 分钟主动联系一位很久没聊但很欣赏的跨界朋友',
      detail: '弱连接往往携带意想不到的信息增量与灵感火花。',
    },
    pitfall: '忌战线铺得太散，看到 3 个机会时只挑 1 个小步验证。',
  },
  正印: {
    stanceTitle: '静水滋养态',
    sealGlyph: '滋养',
    mantra: '向内蓄水、沉静阅读，今天最珍贵的生产力是允许自己被滋养。',
    reframeNote: '正印主贵人庇护、深度学习与身心修复，适合复盘沉淀、向长辈/导师请益或早睡回血。',
    microAction: {
      title: '关掉消息弹窗 3 分钟，静心读完 1 段好文字或闭目调息',
      detail: '让神经系统切回副交感修复态，思路会比硬扛清晰三倍。',
    },
    pitfall: '忌思虑过多却迟迟不动手，想通 1 个要点就先记下来。',
  },
  偏印: {
    stanceTitle: '幽微洞察态',
    sealGlyph: '洞察',
    mantra: '独处并非孤立，敏锐直觉正在帮你看清表象之下的真问题。',
    reframeNote: '偏印主深度思考、非对称灵感与直觉敏锐，适合安静研究难题，忌在喧闹社交里勉强迎合。',
    microAction: {
      title: '用 3 分钟在纸上写下此刻最困扰你的 1 件事与它的反面视角',
      detail: '把脑中打转的念头视觉化写出来，情绪浓度会立刻减半。',
    },
    pitfall: '忌过度脑补他人未说出口的负面评价，先以事实为准。',
  },
};

export function buildDailyCbtStance(daily) {
  if (!daily) return null;
  const tg = String(daily.ten_god || '').trim();
  const base = TEN_GOD_STANCES[tg] || {
    stanceTitle: daily.score >= 80 ? '乘风顺势态' : daily.score >= 65 ? '稳步明心态' : '藏锋蓄能态',
    sealGlyph: daily.score >= 80 ? '顺势' : daily.score >= 65 ? '明心' : '藏锋',
    mantra: daily.tagline || '顺应今日干支节律，守住专注与松弛的黄金平衡。',
    reframeNote: '运势起伏本如四季流转，高潮宜乘势推进，平缓宜静心积蓄。',
    microAction: {
      title: '花 3 分钟整理桌面与今日唯一核心目标',
      detail: '从一件确定能完成的小事开始，为全天建立正向惯性。',
    },
    pitfall: '忌同时开启过多线程导致精力分散，一次只做一件事。',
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
    const yStr = dt.toISOString().slice(0, 10);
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
  {
    key: 'calm',
    mood: 'calm',
    label: '心里有点乱',
    sub: '帮我理清头绪',
    prompt: '我最近心里有点乱、思绪很杂，请结合我的本命盘与当下流日干支，用温和安定的语气帮我理出今天最该先放下的 1 件事和最该抓住的 1 个支点。',
  },
  {
    key: 'focus',
    mood: 'focus',
    label: '面临二选一',
    sub: '看当下气运倾向',
    prompt: '我现在面临一个重要抉择（二选一），请结合我的本命五行喜忌与近期流月节律，帮我拆解判断框架与行动时机，而非替我盲目下定论。',
  },
  {
    key: 'breakthrough',
    mood: 'breakthrough',
    label: '最近总内耗',
    sub: '给我定心锚点',
    prompt: '最近有些莫名精神内耗、容易自我怀疑，请结合我的四柱性格底色与西洋占星月亮/上升特质，从典籍与心理学双视角给我一份温柔有力的定心锚点。',
  },
  {
    key: 'mystic',
    mood: 'mystic',
    label: '看三个月窗口',
    sub: '提前卡位机遇',
    prompt: '请结合我的本命盘与接下来的流月干支走势，帮我前瞻未来三个月最值得聚焦的机会窗口与需要提前留意的节奏节点。',
  },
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
    const iso = d.toISOString().slice(0, 10);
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

