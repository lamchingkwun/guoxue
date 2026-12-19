/**
 * Browser calendar calculations using lunar-javascript.
 * Compare representative inputs with Python via scripts/calendar_parity.py.
 */

import { Solar, Lunar, LunarUtil } from 'lunar-javascript';

export const GAN_WUXING = {
  甲: '木', 乙: '木', 丙: '火', 丁: '火', 戊: '土',
  己: '土', 庚: '金', 辛: '金', 壬: '水', 癸: '水',
};

export const ZHI_WUXING = {
  子: '水', 丑: '土', 寅: '木', 卯: '木', 辰: '土', 巳: '火',
  午: '火', 未: '土', 申: '金', 酉: '金', 戌: '土', 亥: '水',
};

export const GAN_YINYANG = {
  甲: 1, 乙: 0, 丙: 1, 丁: 0, 戊: 1, 己: 0, 庚: 1, 辛: 0, 壬: 1, 癸: 0,
};

export const WUXING_SHENG = { 木: '火', 火: '土', 土: '金', 金: '水', 水: '木' };
export const WUXING_KE = { 木: '土', 土: '水', 水: '火', 火: '金', 金: '木' };

export const ZHI_CHONG = {
  子: '午', 午: '子', 丑: '未', 未: '丑', 寅: '申', 申: '寅',
  卯: '酉', 酉: '卯', 辰: '戌', 戌: '辰', 巳: '亥', 亥: '巳',
};

export const ZHI_LIUHE = {
  子: '丑', 丑: '子', 寅: '亥', 亥: '寅', 卯: '戌', 戌: '卯',
  辰: '酉', 酉: '辰', 巳: '申', 申: '巳', 午: '未', 未: '午',
};

export const ZHI_ZODIAC = {
  子: '鼠', 丑: '牛', 寅: '虎', 卯: '兔', 辰: '龙', 巳: '蛇',
  午: '马', 未: '羊', 申: '猴', 酉: '鸡', 戌: '狗', 亥: '猪',
};

const WEEKDAY_CN = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
const WEEKDAY_JS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];

const SOLAR_TERM_POETRY = {
  立春: ['东风解冻，万象更新', 'spring'],
  雨水: ['润物无声，蓄势萌发', 'spring'],
  惊蛰: ['春雷初动，破土舒展', 'spring'],
  春分: ['昼夜均分，清和平衡', 'spring'],
  清明: ['气清景明，澄澈致远', 'spring'],
  谷雨: ['雨生百谷，深耕笃行', 'spring'],
  立夏: ['万物繁茂，势起风华', 'summer'],
  小满: ['小得盈满，进退有度', 'summer'],
  芒种: ['忙有所获，耕耘当时', 'summer'],
  夏至: ['阳极生阴，盛而不骄', 'summer'],
  小暑: ['温风始至，静心纳凉', 'summer'],
  大暑: ['烈日淬炼，厚积薄发', 'summer'],
  立秋: ['一叶知秋，收敛锋芒', 'autumn'],
  处暑: ['暑气渐止，澄心复盘', 'autumn'],
  白露: ['露凝而白，清朗通透', 'autumn'],
  秋分: ['平分秋色，收获均衡', 'autumn'],
  寒露: ['露冷风清，守正笃实', 'autumn'],
  霜降: ['草木摇落，归藏蓄能', 'autumn'],
  立冬: ['水始冰寒，静守本心', 'winter'],
  小雪: ['清寒初降，围炉思远', 'winter'],
  大雪: ['仲冬静雪，蓄势待春', 'winter'],
  冬至: ['一阳初生，静守回暖', 'winter'],
  小寒: ['寒极将尽，笃定前行', 'winter'],
  大寒: ['岁末收官，静迎新律', 'winter'],
};

const TENGOD_GUIDE = {
  比肩: {
    theme: '自主立根与同伴协作期', short: '独立深耕 · 圈层共进',
    plain: '强调自我主张、独立扛事与同辈协作，容易在专业深耕或团队合作中确立个人位置，需留意资源分配与边界感。',
    career: '适合深耕核心技能、确立个人标签或独立负责模块；合作项目务必提前写清权责与分成。',
    wealth: '正财稳健但易有同辈竞争或合伙分流，大额合作宜留书面约定。',
    relationship: '交往中更看重平等与尊重，少较劲、多换位思考，能收获并肩作战的默契。',
    wellness: '精力充沛但容易逞强硬扛，规律运动有助于释放紧绷感。',
    day_title: '自主笃行日', day_tip: '适合独立推进核心任务，保持边界感与专注力，少被外界杂音带偏。',
  },
  劫财: {
    theme: '破圈竞合与精力重构期', short: '敢拼破局 · 控好开支',
    plain: '行动魄力与社交活跃度明显上升，容易遇到竞争赛道或人脉洗牌，是锻炼胆识的阶段，核心功课是管住冲动消费与盲目担保。',
    career: '适合开拓市场、跨界联动或参与竞争性竞标，但要防止替他人做嫁衣。',
    wealth: '资金流动加快，切忌冲动跟风投资或碍于情面盲目借贷，留足现金安全垫。',
    relationship: '社交圈热闹、情绪直接，重要关系里多一分耐心倾听，少说赌气话。',
    wellness: '注意作息规律与肝火调节，高强度输出后及时放空复原。',
    day_title: '活跃破圈日', day_tip: '适合拓展人脉与推进高难度行动，消费与签约前多核对一遍细节。',
  },
  食神: {
    theme: '才华舒展与温和滋养期', short: '从容创作 · 质感生活',
    plain: '心态相对松弛通透，灵感、表达与生活品味同步提升，非常适合打磨作品、深耕兴趣副业或调整身心状态。',
    career: '利于内容输出、产品打磨、教学分享与长期复利积累，靠作品与口碑赢得信任。',
    wealth: '以专业技能与长期口碑带动温和进账，细水长流、不易大起大落。',
    relationship: '相处氛围温和融洽，容易吸引同频且懂得欣赏你的人。',
    wellness: '整体气场舒缓，留意饮食节制与轻度有氧，避免过于安逸懒散。',
    day_title: '灵感舒展日', day_tip: '适合创意构思、写作沟通、梳理方案或约见同频伙伴，享受顺畅节奏。',
  },
  伤官: {
    theme: '锐意创新与突破跃迁期', short: '打破常规 · 锋芒破圈',
    plain: '不甘按部就班，渴望打破旧框架、展示个人锋芒与创造力，常伴随跳槽、转型、创业或个人品牌破圈。',
    career: '极利于技术创新、产品重构与个人表达；向上沟通时注意措辞圆融，避免因直率引发摩擦。',
    wealth: '凭创意与稀缺能力开辟新财路，但忌情绪化辞职或孤注一掷。',
    relationship: '追求精神共鸣与新鲜感，避免因挑剔细节而忽视对方的真实心意。',
    wellness: '思绪飞快易熬夜耗神，晚间减少信息过载，给大脑留出降温时间。',
    day_title: '锐意表达日', day_tip: '适合头脑风暴与突破常规难题；对外沟通时先软化语气再亮观点。',
  },
  偏财: {
    theme: '机遇拓展与资源流转期', short: '跨界活水 · 眼光变现',
    plain: '视野更开阔、对市场和人脉机会更敏感，容易出现副业、跨界合作或阶段性业绩红利，重在见好就收与分散风险。',
    career: '适合商务拓展、跨界整合、销售增长与多线并行，用资源杠杆放大产出。',
    wealth: '偏财与机会性收入活跃，但来得快也可能去得快，先核对实际开销和可用资源。',
    relationship: '个人魅力与社交活跃度增强，保持真诚专注能避免情感分散。',
    wellness: '应酬与奔波易增多，注意肠胃养护与睡眠质量。',
    day_title: '机遇流转日', day_tip: '适合洽谈合作、链接人脉与捕捉新机会，财物往来保持账目清晰。',
  },
  正财: {
    theme: '务实耕耘与资产沉淀期', short: '稳扎稳打 · 积累复利',
    plain: '重心回归现实、秩序与长期积累，一分耕耘一分收获，非常适合夯实主业收入、置业储蓄与建立稳定生活结构。',
    career: '把流程做细、把交付做稳，容易凭可靠口碑获得持续回报或核心岗位。',
    wealth: '正财主线清晰，可以先记录收支，核对预算和近期的固定开支。',
    relationship: '情感偏向务实安定，适合认真规划共同生活与长期承诺。',
    wellness: '节奏平稳，保持规律作息与肩颈舒展即可维持好状态。',
    day_title: '务实积累日', day_tip: '适合处理账务、推进确定性交付与落实细节计划，踏实自有回报。',
  },
  七杀: {
    theme: '攻坚淬炼与魄力突围期', short: '扛压破局 · 跃升蜕变',
    plain: '外界挑战、KPI 或责任担子会明显变重，但往往也是实现阶级或能力跃升的关键窗口——化压力为执行力，越难的局越能成就你。',
    career: '适合接手硬骨头项目、转入高成长赛道或建立权威；切忌单打独斗，善用复盘与外援。',
    wealth: '高投入伴随高成长潜能，但严控杠杆与法律合规风险。',
    relationship: '自身压力大时容易把紧绷带入亲密关系，主动沟通脆弱比硬撑更能拉近距离。',
    wellness: '谨防过劳与焦虑内耗，务必保留每周固定的恢复与放空时段。',
    day_title: '攻坚日', day_tip: '今日节奏偏紧，适合集中火力攻克一项最难任务；日程留 20% 缓冲，晚间早休。',
  },
  正官: {
    theme: '秩序进阶与口碑加冕期', short: '稳步晋升 · 规范立信',
    plain: '整体偏向正轨化、规范化与声望积累，容易遇到晋升、考证、大平台机会或重要身份确立，守规则、重信用即占尽先机。',
    career: '利于体制/大厂晋升、管理岗位历练、资质认证与建立长期专业声誉。',
    wealth: '随职级与平台提升带动稳定收益，注重合规与长期信用资产。',
    relationship: '关系趋向成熟稳重，容易收获家人的认可与清晰的责任共识。',
    wellness: '自律度高但别对自己过度苛责，适当放松有助于保持持久耐力。',
    day_title: '秩序进阶日', day_tip: '适合正式会议、签约审批、考试面试与建立规范流程，大方展现专业度。',
  },
  偏印: {
    theme: '深度洞察与冷门精进期', short: '独辟蹊径 · 内观沉淀',
    plain: '直觉敏锐、思考深邃，容易对小众专业、底层规律或身心哲学产生浓厚兴趣，适合静心钻研、转型升级，避免陷入过度孤立或反复纠结。',
    career: '适合科研、算法/策略、艺术设计、咨询研究等需要独特视角的深度工作。',
    wealth: '靠小众高壁垒技能获利，避免听信晦涩难懂的偏门理财渠道。',
    relationship: '需要保留个人独处空间，与亲近之人坦诚表达边界能减少误解。',
    wellness: '注意情绪排解与户外晒太阳，防止思虑过重影响睡眠。',
    day_title: '深思洞察日', day_tip: '适合深度研究、复盘拆解复杂问题与独处充电，重大决定多听一句旁观者建议。',
  },
  正印: {
    theme: '贵人扶助与学养蓄能期', short: '厚积涵养 · 温和得助',
    plain: '外在环境相对包容友善，容易遇到导师、长辈或平台资源托举，是进修学习、考证深造、疗愈身心与积蓄长远底气的黄金阶段。',
    career: '利于学历提升、跨领域学习、品牌背书与依托成熟平台稳健发展。',
    wealth: '心态安稳不易犯大错，适合把预算优先投入到知识升级与长期保障上。',
    relationship: '情感滋养感强、彼此包容度高，家庭与亲友支持度明显增强。',
    wellness: '非常适合调养作息与身心修复，注意保持适度行动力避免拖延。',
    day_title: '蓄能贵人日', day_tip: '适合请教前辈、阅读学习、整理知识体系与照顾身心，温和推进更顺手。',
  },
};

const LUCKY_COLOR_MAP = {
  木: { name: '青翠 · 松绿', hex: '#2e7d67', tip: '生发舒展，有助唤醒专注力与创造生机' },
  火: { name: '朱砂 · 暖橘', hex: '#c85a32', tip: '明朗提神，助力表达魄力与行动推进' },
  土: { name: '米杏 · 鎏金', hex: '#b6893a', tip: '沉稳托底，帮助定神聚气与落地执行' },
  金: { name: '月白 · 银灰', hex: '#647b8c', tip: '清透果断，利于理清边界与高效决策' },
  水: { name: '靛青 · 黛蓝', hex: '#2f6b8f', tip: '清润定神，有助梳理思绪与保持冷静洞察' },
};

const ACTIVITY_TERMS = {
  签约: { yi: ['立券', '交易', '纳财', '签约', '会亲友', '开市'], ji: ['词讼', '破土', '诸事不宜'] },
  搬家: { yi: ['移徙', '入宅', '安床', '修造'], ji: ['移徙', '入宅', '破土', '诸事不宜'] },
  开业: { yi: ['开市', '立券', '交易', '纳财', '挂匾', '开张'], ji: ['开市', '诸事不宜'] },
  出行: { yi: ['出行', '旅游', '赴任', '会亲友'], ji: ['出行', '诸事不宜'] },
  领证: { yi: ['嫁娶', '纳采', '订盟', '祈福'], ji: ['嫁娶', '诸事不宜'] },
  入职: { yi: ['赴任', '出行', '立券', '求嗣', '会亲友'], ji: ['词讼', '诸事不宜'] },
  装修: { yi: ['修造', '动土', '竖柱', '上梁', '安门'], ji: ['动土', '修造', '破土', '诸事不宜'] },
  交易: { yi: ['交易', '立券', '纳财', '开市'], ji: ['交易', '破财', '诸事不宜'] },
  祈福: { yi: ['祈福', '祭祀', '斋醮', '求嗣', '开光'], ji: ['诸事不宜'] },
};

const SHICHEN_LABELS = [
  ['早子时', '00:00-00:59'],
  ['丑时', '01:00-02:59'],
  ['寅时', '03:00-04:59'],
  ['卯时', '05:00-06:59'],
  ['辰时', '07:00-08:59'],
  ['巳时', '09:00-10:59'],
  ['午时', '11:00-12:59'],
  ['未时', '13:00-14:59'],
  ['申时', '15:00-16:59'],
  ['酉时', '17:00-18:59'],
  ['戌时', '19:00-20:59'],
  ['亥时', '21:00-22:59'],
  ['晚子时', '23:00-23:59'],
];

export function computeTenGod(dmGan, otherGan) {
  if (!dmGan || !otherGan || !GAN_WUXING[dmGan] || !GAN_WUXING[otherGan]) return '';
  const dmWx = GAN_WUXING[dmGan];
  const otWx = GAN_WUXING[otherGan];
  const samePol = GAN_YINYANG[dmGan] === GAN_YINYANG[otherGan];
  if (dmWx === otWx) return samePol ? '比肩' : '劫财';
  if (WUXING_SHENG[dmWx] === otWx) return samePol ? '食神' : '伤官';
  if (WUXING_KE[dmWx] === otWx) return samePol ? '偏财' : '正财';
  if (WUXING_KE[otWx] === dmWx) return samePol ? '七杀' : '正官';
  if (WUXING_SHENG[otWx] === dmWx) return samePol ? '偏印' : '正印';
  return '';
}

function parseIsoDate(isoStr) {
  const m = String(isoStr || '').trim().match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (!m) {
    const now = new Date();
    return { y: now.getFullYear(), m: now.getMonth() + 1, d: now.getDate() };
  }
  return { y: Number(m[1]), m: Number(m[2]), d: Number(m[3]) };
}

function formatIso(y, m, d) {
  return `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
}

function daysInMonth(y, m) {
  return new Date(y, m, 0).getDate();
}

function getWeekdayIdxMon0(y, m, d) {
  const js = new Date(y, m - 1, d).getDay(); // 0=Sun..6=Sat
  return js === 0 ? 6 : js - 1;
}

function parseBirthSolar(calendar, birthDate, isLeapMonth, birthTime) {
  if (!/^\d{4}-\d{1,2}-\d{1,2}$/.test(birthDate || '')) throw new Error('请填写完整的出生日期。');
  const { y, m, d } = parseIsoDate(birthDate);
  if (m < 1 || m > 12 || d < 1 || d > (calendar === 'lunar' ? 30 : daysInMonth(y,m))) throw new Error('日期无效，请核对年月日。');
  if (birthTime && !/^(?:[01]?\d|2[0-3]):[0-5]\d$/.test(birthTime)) throw new Error('时间无效，请核对小时和分钟。');
  let hh = 12;
  let mm = 0;
  let hasTime = false;
  if (birthTime && /^\d{1,2}:\d{2}/.test(String(birthTime).trim())) {
    const parts = String(birthTime).trim().split(':');
    hh = Math.max(0, Math.min(23, Number(parts[0]) || 0));
    mm = Math.max(0, Math.min(59, Number(parts[1]) || 0));
    hasTime = true;
  }
  let solar;
  if (calendar === 'lunar') {
    const lMonth = isLeapMonth ? -Math.abs(m) : Math.abs(m);
    const lun = Lunar.fromYmdHms(y, lMonth, d, hh, mm, 0);
    solar = lun.getSolar();
  } else {
    solar = Solar.fromYmdHms(y, m, d, hh, mm, 0);
  }
  return { solar, hh, mm, hasTime };
}

/**
 * 1. Solar terms
 */
export function calcLocalSolarTerm(dateObj = new Date(), clockTime = '') {
  const y = dateObj.getFullYear();
  const m = dateObj.getMonth() + 1;
  const d = dateObj.getDate();
  const [hour,minute] = clockTime ? clockTime.split(':').map(Number) : [12,0];
  const lunar = Solar.fromYmdHms(y, m, d, hour, minute, 0).getLunar();
  const prevJq = lunar.getPrevJieQi();
  const nextJq = lunar.getNextJieQi();
  const currName = prevJq?.getName?.() || '大雪';
  const [poetry, season] = SOLAR_TERM_POETRY[currName] || ['顺时应节，观历参典', 'winter'];
  return {
    date: formatIso(y, m, d),
    lunar: lunar.toString(),
    current_term: currName,
    current_term_date: prevJq?.getSolar?.()?.toYmd?.() || '',
    next_term: nextJq?.getName?.() || '',
    next_term_date: nextJq?.getSolar?.()?.toYmd?.() || '',
    poetry,
    season,
  };
}

/**
 * 2. Four Pillars using the requested day boundary and available birth time
 */
export function calcLocalBaziQuick({
  calendar = 'solar',
  birth_date,
  is_leap_month = false,
  birth_time = '',
  gender = 'male',
  late_zi_mode = 'same_day',
} = {}) {
  const { solar, hasTime } = parseBirthSolar(calendar, birth_date, is_leap_month, birth_time);
  const lunar = solar.getLunar();
  const ec = lunar.getEightChar();
  if (late_zi_mode === 'next_day') {
    ec.setSect(1);
  } else {
    ec.setSect(2);
  }
  const yearP = ec.getYear();
  const monthP = ec.getMonth();
  const dayP = ec.getDay();
  const timeP = hasTime ? ec.getTime() : null;
  const dmGan = dayP[0];

  const wxCount = { 木: 0, 火: 0, 土: 0, 金: 0, 水: 0 };
  const pillarsList = [yearP, monthP, dayP, ...(timeP ? [timeP] : [])];
  for (const p of pillarsList) {
    if (GAN_WUXING[p[0]]) wxCount[GAN_WUXING[p[0]]] += 1;
    if (ZHI_WUXING[p[1]]) wxCount[ZHI_WUXING[p[1]]] += 1;
  }
  const sortedWx = Object.entries(wxCount).sort((a, b) => a[1] - b[1]);
  const weakest_wx = sortedWx[0][0];
  const strongest_wx = sortedWx[sortedWx.length - 1][0];

  return {
    solar: solar.toYmd(),
    lunar: lunar.toString(),
    has_time: hasTime,
    gender,
    bazi: { year: yearP, month: monthP, day: dayP, time: timeP },
    day_master: { gan: dmGan, wuxing: GAN_WUXING[dmGan] || '', yinyang: GAN_YINYANG[dmGan] ? '阳' : '阴' },
    nayin: {
      year: ec.getYearNaYin(),
      month: ec.getMonthNaYin(),
      day: ec.getDayNaYin(),
      time: hasTime ? ec.getTimeNaYin() : '未知',
    },
    ten_gods: {
      year: computeTenGod(dmGan, yearP[0]),
      month: computeTenGod(dmGan, monthP[0]),
      day: '日主',
      time: timeP ? computeTenGod(dmGan, timeP[0]) : '未知',
    },
    wuxing_counts: wxCount,
    weakest_wx,
    strongest_wx,
    zodiac: ZHI_ZODIAC[yearP[1]],
    hidden: { year: ec.getYearHideGan(), month: ec.getMonthHideGan(), day: ec.getDayHideGan(), time: hasTime ? ec.getTimeHideGan() : [] },
    xun_kong: ec.getDayXunKong(),
  };
}

function buildRichLiuriDetailLocal(dayItem, { lun, dmGan, natalBazi, liunianGz, weakestWx, strongestWx }) {
  const dGz = dayItem.ganzhi;
  const dg = dGz[0];
  const dz = dGz[1];
  const gWx = GAN_WUXING[dg] || '';
  const zWx = ZHI_WUXING[dz] || '';
  const tg = dayItem.ten_god;
  const guide = TENGOD_GUIDE[tg] || TENGOD_GUIDE.正财;

  let zhixing = '';
  let tianshen = '';
  let chong_sha = '';
  const good_hours = [];
  let xiDir = '';
  let caiDir = '';

  try {
    const zx = lun.getZhiXing() || '';
    if (zx) zhixing = `${zx}日`;
    const tsName = lun.getDayTianShen() || '';
    if (tsName) tianshen = `${tsName}（${lun.getDayTianShenType() || ''}·${lun.getDayTianShenLuck() || ''}）`;
    const chDesc = lun.getDayChongDesc() || '';
    const sha = lun.getDaySha() || '';
    if (chDesc) chong_sha = `冲${chDesc}${sha ? ` · 煞${sha}` : ''}`;
    xiDir = lun.getDayPositionXiDesc() || '';
    caiDir = lun.getDayPositionCaiDesc() || '';
    for (const lt of lun.getTimes() || []) {
      if (good_hours.length >= 4) break;
      if (lt.getTianShenLuck() === '吉') {
        const z = lt.getZhi();
        if (z && !good_hours.includes(`${z}时`)) good_hours.push(`${z}时`);
      }
    }
  } catch {
    /* ignore */
  }

  let wxNote;
  if (weakestWx && (gWx === weakestWx || zWx === weakestWx)) {
    wxNote = `当日「${dGz}」含你原局相对偏弱的「${weakestWx}」气，属于五行补益助力日，顺势推进重要事务更容易事半功倍。`;
  } else if (weakestWx && (WUXING_SHENG[gWx] === weakestWx || WUXING_SHENG[zWx] === weakestWx)) {
    wxNote = `当日干支「${gWx}${zWx}」间接生扶你喜补的「${weakestWx}」，适合稳步推进计划、积累人脉与成果。`;
  } else if (strongestWx && gWx === strongestWx && zWx === strongestWx) {
    wxNote = `当日干支叠加了原局最旺的「${strongestWx}」气，干劲与情绪张力偏高，宜把精力集中在单一关键目标，避免急躁内耗。`;
  } else {
    wxNote = `当日干支呈「${gWx}${zWx}」组合，气场相对平和中性，适合按既定节奏扎实交付。`;
  }
  const mechanism = `流日天干「${dg}」属${gWx}，于你日主「${dmGan}」为「${tg}」；地支「${dz}」属${zWx}。${wxNote}`;

  const pillar_interactions = [];
  const areaChong = { year: '长辈/外出', month: '职场/协作', day: '情绪/伴侣', time: '晚间/项目落地' };
  const areaHe = { year: '贵人/长辈', month: '团队/工作', day: '亲密关系/自我状态', time: '创意/合作落地' };
  for (const [lbl, k] of [['年柱', 'year'], ['月柱', 'month'], ['日柱', 'day'], ['时柱', 'time']]) {
    const pgz = natalBazi?.[k];
    if (!pgz || pgz.length < 2) continue;
    const pz = pgz[1];
    if (pgz === dGz) {
      pillar_interactions.push(`流日「${dGz}」与本命${lbl}「${pgz}」伏吟：对应领域（${lbl}）议题易被放大，适合复盘旧事与校准方向。`);
    } else if (ZHI_CHONG[dz] === pz) {
      pillar_interactions.push(`流日地支「${dz}」冲本命${lbl}「${pz}」：${areaChong[k]}环节容易出现临时变动或节奏微调，提前预留 20% 弹性即可化解。`);
    } else if (ZHI_LIUHE[dz] === pz) {
      pillar_interactions.push(`流日地支「${dz}」与本命${lbl}「${pz}」六合：${areaHe[k]}沟通顺畅、默契度高，适合安排关键交流与签约推进。`);
    }
  }
  if (liunianGz && liunianGz.length >= 2) {
    if (ZHI_CHONG[dz] === liunianGz[1]) {
      pillar_interactions.push(`流日「${dz}」冲流年太岁「${liunianGz[1]}」（岁破日）：大事宜缓、重要合同多核对一遍条款。`);
    } else if (ZHI_LIUHE[dz] === liunianGz[1]) {
      pillar_interactions.push(`流日「${dz}」与流年「${liunianGz[1]}」六合：借年度大势助力，适合启动重要节点或对外沟通。`);
    }
  }
  if (!pillar_interactions.length) {
    pillar_interactions.push('流日干支与本命四柱及流年太岁均无正冲伏吟，外在突发性阻力小，利于专注完成手头核心任务。');
  }

  const isClash = dayItem.relation === 'clash';
  const isHarmony = dayItem.relation === 'harmony';
  const action_dims = [
    {
      label: '事业推进',
      text: `今日「${tg}」当值，适合把最关键的 1 项核心任务拆到最小行动步先推进；${isClash ? '有冲克变动时先稳后快，留出返工缓冲。' : '善用上午或黄道吉时集中攻坚。'}`,
    },
    {
      label: '财务决策',
      text:
        isClash || ['劫财', '七杀', '伤官'].includes(tg)
          ? '今日适合记账复盘与稳健收支，避免情绪化消费或未经核验的大额承诺。'
          : `「${tg}」气息利条理规划，适合洽谈合作条款、整理账目或推进既定财务安排。`,
    },
    {
      label: '人际沟通',
      text: isHarmony
        ? '日支六合加持，主动同步进度、约谈贵人或与亲友温和交流易收获正向回响。'
        : isClash
          ? '今日宜先倾听再表态，重要分歧放慢半拍回复可免误解。'
          : '保持清晰简洁的书面沟通，重点事项落字为凭更稳妥。',
    },
    {
      label: '身心节奏',
      text: guide.wellness,
    },
  ];

  const luckyWx = weakestWx || gWx || '木';
  const colorMeta = LUCKY_COLOR_MAP[luckyWx] || LUCKY_COLOR_MAP.木;

  return {
    mechanism,
    pillar_interactions,
    zhixing,
    tianshen,
    chong_sha,
    good_hours,
    directions: [xiDir ? `喜神${xiDir}` : '', caiDir ? `财神${caiDir}` : ''].filter(Boolean).join(' · '),
    lucky_color: `${colorMeta.name}（补${luckyWx}）`,
    action_dims,
  };
}

/**
 * 3. Decade, year, month and day comparisons
 */
function dayunElementExtremes(pillars) {
  const weights = { 木: 0, 火: 0, 土: 0, 金: 0, 水: 0 };
  const hiddenWeights = [10, 5, 3];
  for (const pillar of Object.values(pillars)) {
    if (!pillar || !GAN_WUXING[pillar[0]]) continue;
    weights[GAN_WUXING[pillar[0]]] += 10;
    (LunarUtil.ZHI_HIDE_GAN[pillar[1]] || []).forEach((gan, index) => {
      weights[GAN_WUXING[gan]] += hiddenWeights[index] ?? 3;
    });
  }
  // Ordered and strict comparisons preserve the server's tie-breaking rule.
  let weakest = '木';
  let strongest = '木';
  for (const element of Object.keys(weights)) {
    if (weights[element] < weights[weakest]) weakest = element;
    if (weights[element] > weights[strongest]) strongest = element;
  }
  return { weakest, strongest };
}

export function calcLocalFortune({
  birth_date,
  calendar = 'solar',
  is_leap_month = false,
  birth_time = '',
  gender = 'male',
  target_year,
  target_date,
  bazi_pillars = null,
  late_zi_mode = 'same_day',
  calculation_basis = null,
} = {}) {
  const { solar: birthSolar, hasTime } = calculation_basis?.effective_date
    ? parseBirthSolar('solar', calculation_basis.effective_date, false, calculation_basis.effective_time)
    : parseBirthSolar(calendar, birth_date, is_leap_month, birth_time);
  const birthLunar = birthSolar.getLunar();
  const ec = birthLunar.getEightChar();
  ec.setSect((calculation_basis?.late_zi_mode || late_zi_mode) === 'next_day' ? 1 : 2);
  const birthY = birthSolar.getYear();

  const natalBazi = bazi_pillars?.day
    ? {
        year: bazi_pillars.year || ec.getYear(),
        month: bazi_pillars.month || ec.getMonth(),
        day: bazi_pillars.day || ec.getDay(),
        time: bazi_pillars.time || (hasTime ? ec.getTime() : null),
      }
    : {
        year: ec.getYear(),
        month: ec.getMonth(),
        day: ec.getDay(),
        time: hasTime ? ec.getTime() : null,
      };
  const dmGan = natalBazi.day[0];

  const wxCount = { 木: 0, 火: 0, 土: 0, 金: 0, 水: 0 };
  for (const k of ['year', 'month', 'day', 'time']) {
    const p = natalBazi[k];
    if (!p || p.length < 2) continue;
    if (GAN_WUXING[p[0]]) wxCount[GAN_WUXING[p[0]]] += 1;
    if (ZHI_WUXING[p[1]]) wxCount[ZHI_WUXING[p[1]]] += 1;
  }
  const sortedWx = Object.entries(wxCount).sort((a, b) => a[1] - b[1]);
  const weakestWx = sortedWx[0][0];
  const strongestWx = sortedWx[sortedWx.length - 1][0];

  const genderCode = gender === 'female' || gender === '女' ? 0 : 1;
  const yun = ec.getYun(genderCode);
  const forward = yun.isForward();
  const startSolar = yun.getStartSolar().toYmd();

  const parsedTarget = parseIsoDate(target_date || `${target_year || new Date().getFullYear()}-06-15`);
  const qYear = Number(target_year) || parsedTarget.y;
  const selMonth = Math.max(1, Math.min(12, parsedTarget.m));
  const selDay = Math.max(1, Math.min(daysInMonth(qYear, selMonth), parsedTarget.d));
  const resolvedTargetDate = formatIso(qYear, selMonth, selDay);

  const dayunList = [];
  const dayunElements = dayunElementExtremes(natalBazi);
  const rawDayuns = yun.getDaYun() || [];
  let seq = 1;
  for (const dy of rawDayuns) {
    const gz = dy.getGanZhi();
    if (!gz) continue;
    const g = gz[0];
    const z = gz[1];
    const tg = computeTenGod(dmGan, g);
    const guide = TENGOD_GUIDE[tg] || TENGOD_GUIDE.正财;
    const gWx = GAN_WUXING[g] || '';
    const zWx = ZHI_WUXING[z] || '';
    const { weakest, strongest } = dayunElements;
    const fillsWeak = gWx === weakest || zWx === weakest;
    const supportsWeak = WUXING_SHENG[gWx] === weakest || WUXING_SHENG[zWx] === weakest;
    const doublesStrong = gWx === strongest && zWx === strongest;
    const score = Math.max(50, Math.min(95, 70 + 14 * fillsWeak + 6 * supportsWeak - 10 * doublesStrong));
    let balance_note;
    if (fillsWeak || supportsWeak) {
      balance_note = `这步大运补益了你原局相对偏弱的「${weakest}」，整体走势偏向顺水推舟，机会感与托举感更明显。`;
    } else if (doublesStrong) {
      balance_note = `这步大运叠旺了原局最强的「${strongest}」，能量饱满有冲劲，重在疏导节奏、避免急躁过载。`;
    } else {
      balance_note = `这步大运干支呈「${gWx}${zWx}」组合，能量中性可塑，成果高度取决于主动规划与专注投入。`;
    }
    dayunList.push({
      index: seq++,
      ganzhi: gz,
      gan_wuxing: gWx,
      zhi_wuxing: zWx,
      ten_god: tg,
      score,
      start_age: dy.getStartAge(),
      end_age: dy.getEndAge(),
      start_year: dy.getStartYear(),
      end_year: dy.getEndYear(),
      theme: guide.theme,
      short_theme: guide.short,
      plain_desc: guide.plain,
      balance_note,
      dimensions: {
        career: guide.career,
        wealth: guide.wealth,
        relationship: guide.relationship,
        wellness: guide.wellness,
      },
    });
    if (dayunList.length >= 8) break;
  }

  const activeDayun = dayunList.find((d) => qYear >= d.start_year && qYear <= d.end_year) || dayunList[0] || null;

  // Annual Liunian
  const lnGz = Solar.fromYmdHms(qYear, 6, 15, 12, 0, 0).getLunar().getEightChar().getYear();
  const lnGan = lnGz[0];
  const lnZhi = lnGz[1];
  const lnTg = computeTenGod(dmGan, lnGan);
  const lnGuide = TENGOD_GUIDE[lnTg] || TENGOD_GUIDE.正财;

  const interactions = [];
  const interaction_plain = [];
  const plainInterMap = {
    year: '年柱关联外在环境、出差远行与长辈事务，今年容易有环境变动、差旅增多或家庭事务需照应，提前留出弹性即可。',
    month: '月柱关联职场平台、团队架构与生活节奏，今年容易遇到岗位调整、业务变化或主动寻求新赛道，宜提前做好技能与退路准备。',
    day: '日柱关联个人心境、伴侣互动与居住环境，今年易有搬家出行或关系沟通议题，保持耐心、少说气话最能化解摩擦。',
    time: '时柱关联项目落地、创意输出与晚辈/下属协作，今年收尾交付环节建议多留检查时间。',
  };
  for (const [lbl, k] of [['年柱', 'year'], ['月柱', 'month'], ['日柱', 'day'], ['时柱', 'time']]) {
    const pgz = natalBazi[k];
    if (!pgz || pgz.length < 2) continue;
    if (pgz === lnGz) {
      const raw = `流年${lnGz}与本命${lbl}${pgz}伏吟（干支相同）`;
      interactions.push(raw);
      interaction_plain.push(`${raw}——意味着流年主题与该宫位能量强烈叠加，容易出现旧事重提、重要节点复盘或人生阶段再确认，宜稳中求进。`);
    }
    if (ZHI_CHONG[lnZhi] === pgz[1]) {
      const raw = `流年地支「${lnZhi}」冲本命${lbl}地支「${pgz[1]}」（${lnZhi}${pgz[1]}冲）`;
      interactions.push(raw);
      interaction_plain.push(`${raw}——${plainInterMap[k]}`);
    }
  }
  if (!interaction_plain.length) {
    interaction_plain.push('本年流年干支与原局四柱没有直接正冲或伏吟，外部突发干扰较少，整体更适合按自己的既定计划稳步深耕。');
  }

  // Tier 2: 10 years inside active decade
  const yrStart = activeDayun ? activeDayun.start_year : Math.max(1900, qYear - 4);
  const yrEnd = activeDayun ? activeDayun.end_year : Math.min(2100, yrStart + 9);
  const activeDecadeYears = [];
  for (let yr = yrStart; yr <= yrEnd; yr++) {
    if (yr < 1900 || yr > 2100) continue;
    const yGz = Solar.fromYmdHms(yr, 6, 15, 12, 0, 0).getLunar().getEightChar().getYear();
    const yg = yGz[0];
    const yz = yGz[1];
    const ytg = computeTenGod(dmGan, yg);
    const yGuide = TENGOD_GUIDE[ytg] || TENGOD_GUIDE.正财;
    const yClash = ['year', 'month', 'day', 'time'].some((k) => natalBazi[k] && ZHI_CHONG[yz] === natalBazi[k][1]);
    const yFuyin = ['year', 'month', 'day', 'time'].some((k) => natalBazi[k] === yGz);
    const tag = yFuyin
      ? '伏吟'
      : yClash
        ? '冲动'
        : GAN_WUXING[yg] === weakestWx || ZHI_WUXING[yz] === weakestWx
          ? '助力'
          : '平稳';
    activeDecadeYears.push({
      year: yr,
      age: Math.max(1, yr - birthY + 1),
      ganzhi: yGz,
      ten_god: ytg,
      short_theme: yGuide.short,
      has_clash: yClash,
      is_fuyin: yFuyin,
      tag,
    });
  }

  // Tier 3: 12 solar-term Liuyue months
  const dayZhi = natalBazi.day[1];
  const monthZhi = natalBazi.month[1];
  const liuyueList = [];
  for (let m = 1; m <= 12; m++) {
    const midLun = Solar.fromYmdHms(qYear, m, 15, 12, 0, 0).getLunar();
    const mGz = midLun.getEightChar().getMonth();
    const mg = mGz[0];
    const mz = mGz[1];
    const tg = computeTenGod(dmGan, mg);
    const guide = TENGOD_GUIDE[tg] || TENGOD_GUIDE.正财;
    const gWx = GAN_WUXING[mg] || '';
    const zWx = ZHI_WUXING[mz] || '';
    let jieqi_name = '';
    let jieqi_date = '';
    try {
      const pj = midLun.getPrevJie(true);
      if (pj) {
        jieqi_name = pj.getName();
        jieqi_date = pj.getSolar().toYmd().slice(5);
      }
    } catch {
      /* ignore */
    }
    const clash_notes = [];
    let hasClash = false;
    let hasHarmony = false;
    if (ZHI_CHONG[mz] === dayZhi) {
      hasClash = true;
      clash_notes.push(`流月「${mz}」冲日支「${dayZhi}」：心境、伴侣沟通或居住出行易有微调，多留包容与弹性。`);
    }
    if (ZHI_CHONG[mz] === monthZhi) {
      hasClash = true;
      clash_notes.push(`流月「${mz}」冲月支「${monthZhi}」：工作节奏或团队分工易有阶段调整，宜主动梳理优先级。`);
    }
    if (ZHI_LIUHE[mz] === dayZhi) {
      hasHarmony = true;
      clash_notes.push(`流月「${mz}」与日支「${dayZhi}」六合：人际默契与事务协作顺畅度较高。`);
    }
    if (!clash_notes.length) {
      clash_notes.push('本月与原局月、日柱无正冲，外在干扰较少，可从容推进既定计划。');
    }
    const helpsWeak = gWx === weakestWx || zWx === weakestWx || WUXING_SHENG[gWx] === weakestWx;
    let level = 'steady';
    let level_label = '平稳深耕';
    if (hasClash && !hasHarmony) {
      level = 'caution';
      level_label = '宜慎调频';
    } else if (hasHarmony || helpsWeak || ['正印', '食神', '正财', '正官', '偏财'].includes(tg)) {
      level = 'good';
      level_label = '顺畅助力';
    }
    const plain_advice =
      `${qYear} 年 ${m} 月（${jieqi_name || '节气'}令入「${mGz}」月，${tg}当值），主题偏向「${guide.short}」。` +
      (helpsWeak
        ? `五行补足原局偏弱的「${weakestWx}」，办事推进较得力。`
        : gWx === strongestWx && zWx === strongestWx
          ? `月令加重原局较旺的「${strongestWx}」，注意把节奏控稳、别透支精力。`
          : '本月节奏清晰可控，适合围绕核心主线稳步交付。');

    liuyueList.push({
      month: m,
      label: `${m}月`,
      traditional_name: `${mz}月`,
      jieqi_name,
      jieqi_date,
      ganzhi: mGz,
      gan_wuxing: gWx,
      zhi_wuxing: zWx,
      ten_god: tg,
      theme: guide.theme,
      short_theme: guide.short,
      level,
      level_label,
      clash_notes,
      plain_advice,
      career_tip: guide.career,
      wellness_tip: guide.wellness,
    });
  }
  const selectedLiuyue = liuyueList[selMonth - 1];

  // Tier 4: ALL 28–31 days of (qYear, selMonth) with full 6-layer `detail` pre-computed (< 1.5ms!)
  const totalDays = daysInMonth(qYear, selMonth);
  const yearZhi = natalBazi.year[1];
  const liuriList = [];
  for (let dNum = 1; dNum <= totalDays; dNum++) {
    const lun = Solar.fromYmdHms(qYear, selMonth, dNum, 12, 0, 0).getLunar();
    const dGz = lun.getEightChar().getDay();
    const dg = dGz[0];
    const dz = dGz[1];
    const tg = computeTenGod(dmGan, dg);
    const guide = TENGOD_GUIDE[tg] || TENGOD_GUIDE.正财;
    const wdIdx = getWeekdayIdxMon0(qYear, selMonth, dNum);

    let relation = 'neutral';
    let relation_label = '平';
    let relation_note = '流日地支与本命日支平和无冲，按常规步调安排日程即可。';
    if (ZHI_LIUHE[dz] === dayZhi) {
      relation = 'harmony';
      relation_label = '合';
      relation_note = `流日「${dz}」与本命日支「${dayZhi}」六合，人际默契、沟通合作与情绪顺畅度加分。`;
    } else if (ZHI_CHONG[dz] === dayZhi) {
      relation = 'clash';
      relation_label = '冲';
      relation_note = `流日「${dz}」冲本命日支「${dayZhi}」，日程宜留缓冲、少做情绪化争执或仓促大额决定。`;
    } else if (ZHI_CHONG[dz] === yearZhi) {
      relation = 'clash';
      relation_label = '岁冲';
      relation_note = `流日「${dz}」冲本命年支「${yearZhi}」，出行差旅或涉外沟通多留意细节核对。`;
    }

    const dayItem = {
      date: formatIso(qYear, selMonth, dNum),
      day: dNum,
      weekday_idx: wdIdx,
      weekday: WEEKDAY_CN[wdIdx],
      lunar_day: lun.getDayInChinese(),
      jieqi: lun.getJieQi() || '',
      ganzhi: dGz,
      gan_wuxing: GAN_WUXING[dg] || '',
      zhi_wuxing: ZHI_WUXING[dz] || '',
      ten_god: tg,
      day_title: guide.day_title,
      short_theme: guide.short,
      relation,
      relation_label,
      relation_note,
      plain_tip: guide.day_tip,
      yi_top: (lun.getDayYi() || []).slice(0, 4),
      ji_top: (lun.getDayJi() || []).slice(0, 3),
    };
    dayItem.detail = buildRichLiuriDetailLocal(dayItem, {
      lun,
      dmGan,
      natalBazi,
      liunianGz: lnGz,
      weakestWx,
      strongestWx,
    });
    liuriList.push(dayItem);
  }
  const selectedLiuri = liuriList[selDay - 1];

  const overview = activeDayun
    ? `${qYear} 年为流年「${lnGz}」（${lnTg}当值），落在你「${activeDayun.ganzhi}」十年大运（${activeDayun.start_age}–${activeDayun.end_age}岁 · ${activeDayun.theme}）之内。大运决定十年主旋律，流年决定这一年的具体触发点：今年整体偏重「${lnGuide.theme.replace('期', '')}」，${interactions.length ? '流年与原局有冲合引动，属于主动求变、顺势调整节奏的一年。' : '原局引动平和，属于扎实推进、把长期事情做出实效的一年。'}`
    : `${qYear} 年为流年「${lnGz}」（${lnTg}当值），尚处于起运前阶段，整体以自然成长、打牢身心与学业底盘为主。`;

  return {
    bazi_fortune: {
      system: 'bazi_fortune',
      _local_engine: true,
      natal_solar: birthSolar.toYmd(),
      gender,
      direction: forward ? '顺排' : '逆排',
      start_age_detail: `${yun.getStartYear()}岁${yun.getStartMonth()}个月${yun.getStartDay()}天起运`,
      start_solar: startSolar,
      dayun_list: dayunList,
      target_year: qYear,
      target_month: selMonth,
      target_date: resolvedTargetDate,
      active_dayun: activeDayun,
      active_decade_years: activeDecadeYears,
      liunian: {
        year: qYear,
        ganzhi: lnGz,
        gan_wuxing: GAN_WUXING[lnGan] || '',
        zhi_wuxing: ZHI_WUXING[lnZhi] || '',
        ten_god: lnTg,
        theme: lnGuide.theme,
        interactions_with_natal: interactions,
      },
      liuyue_list: liuyueList,
      selected_liuyue: selectedLiuyue,
      liuri_list: liuriList,
      selected_liuri: selectedLiuri,
      interpretation: {
        overview,
        liunian_plain: `${qYear} 这一年${lnGuide.plain}`,
        interaction_plain,
        dimensions: [
          { key: 'career', title: '事业与学业', text: lnGuide.career },
          { key: 'wealth', title: '财务与资源', text: lnGuide.wealth },
          { key: 'relationship', title: '情感与人际', text: lnGuide.relationship },
          { key: 'wellness', title: '身心与节奏', text: lnGuide.wellness },
        ],
      },
      warnings: hasTime ? [] : ['本命盘缺出生时辰：起运具体天数存在数小时级误差，大运、流年、流月与流日干支仍可作常规参考。'],
    },
    astro_fortune: null,
    errors: [],
  };
}

/**
 * 4. Traditional almanac
 */
export function calcLocalAlmanac({ target_date, target_time = null, activity = '签约', bazi_pillars = null, includeTimes = true } = {}) {
  const { y, m, d } = parseIsoDate(target_date);
  const sol = Solar.fromYmdHms(y, m, d, 12, 0, 0);
  const lun = sol.getLunar();
  const ec = lun.getEightChar();

  const yi = lun.getDayYi() || [];
  const ji = lun.getDayJi() || [];
  const zhixing = lun.getZhiXing() || '平';
  const tianshen = {
    name: lun.getDayTianShen() || '',
    type: lun.getDayTianShenType() || '',
    luck: lun.getDayTianShenLuck() || '',
  };
  const chong = {
    desc: lun.getDayChongDesc() || '',
    zodiac: lun.getDayChongShengXiao() || '',
    sha: lun.getDaySha() || '',
  };

  // Activity matching & veto / natal cross-check
  const actSpec = ACTIVITY_TERMS[activity] || { yi: [activity], ji: ['诸事不宜'] };
  const matched_yi = yi.filter((t) => actSpec.yi.some((k) => t.includes(k) || k.includes(t)));
  const matched_ji = ji.filter((t) => actSpec.ji.some((k) => t.includes(k) || k.includes(t)));

  const vetoes = [];
  const conflicts = [];
  if (ji.includes('诸事不宜') || yi.includes('诸事不宜')) {
    vetoes.push({ rule: '忌栏诸事不宜', detail: '黄历忌栏标注「诸事不宜」，重要仪式宜优先改期。' });
  }
  if (['破', '闭'].includes(zhixing)) {
    vetoes.push({ rule: `建除${zhixing}日`, detail: `当日建除为「${zhixing}日」，传统择日一般不宜大兴喜事或重大签约。` });
  }

  const has_bazi_cross_check = Boolean(bazi_pillars?.year && bazi_pillars?.day);
  if (has_bazi_cross_check) {
    const dayZhi = ec.getDay()[1];
    const natalYearZhi = bazi_pillars.year[1];
    const natalDayZhi = bazi_pillars.day[1];
    if (ZHI_CHONG[dayZhi] === natalYearZhi) {
      conflicts.push({
        type: 'year_clash',
        detail: `当日冲生肖${ZHI_ZODIAC[natalYearZhi] || natalYearZhi}（流日「${dayZhi}」冲本命年支「${natalYearZhi}」），重要事项建议改期或避开冲时。`,
      });
    }
    if (ZHI_CHONG[dayZhi] === natalDayZhi) {
      conflicts.push({
        type: 'day_clash',
        detail: `当日地支「${dayZhi}」正冲本命日支「${natalDayZhi}」，情绪与合作易生反复，决策留出缓冲更稳妥。`,
      });
    }
  }

  let score = 68;
  if (tianshen.luck === '吉') score += 10;
  else score -= 6;
  if (['成', '开', '定', '满', '除'].includes(zhixing)) score += 8;
  if (['破', '危', '闭'].includes(zhixing)) score -= 12;
  if (matched_yi.length) score += 14;
  if (matched_ji.length) score -= 18;
  if (vetoes.length) score -= 22;
  if (conflicts.length) score -= 18 * conflicts.length;
  score = Math.max(16, Math.min(98, score));

  let verdict = '平 · 常规可用';
  if (vetoes.length || conflicts.length >= 2 || score < 46) verdict = '凶 · 宜改期';
  else if (conflicts.length === 1 || matched_ji.length || score < 64) verdict = '慎 · 留意冲忌';
  else if (score >= 80) verdict = '吉 · 推荐优选';
  else verdict = '小吉 · 顺势可行';

  // 13 Shichen table (skip during 30-day heatmap scan for 10x speedup)
  let times = [];
  let current_shichen = null;
  if (includeTimes) {
    const rawTimes = lun.getTimes() || [];
    let curHour = -1;
    if (target_time && /^\d{1,2}:\d{2}/.test(String(target_time))) {
      curHour = Number(String(target_time).split(':')[0]);
    }
    times = rawTimes.slice(0, 13).map((lt, idx) => {
      const [lbl, rng] = SHICHEN_LABELS[idx] || [`${lt.getZhi()}时`, ''];
      return {
        index: idx,
        shichen_label: lbl,
        hour_range: rng,
        ganzhi: lt.getGanZhi(),
        tianshen: lt.getTianShen(),
        luck: lt.getTianShenLuck(),
        chong_zodiac: lt.getChongShengXiao(),
      };
    });
    if (curHour >= 0) {
      const sIdx = curHour === 0 ? 0 : curHour === 23 ? 12 : Math.floor((curHour + 1) / 2);
      current_shichen = times[sIdx] || null;
    }
  }

  return {
    _local_engine: true,
    almanac: {
      solar: formatIso(y, m, d),
      lunar: {
        label: `${lun.getYearInChinese()}年${lun.getMonthInChinese()}月${lun.getDayInChinese()}`,
        year_ganzhi: ec.getYear(),
        month_ganzhi: ec.getMonth(),
        day_ganzhi: ec.getDay(),
      },
      zhixing,
      tianshen,
      chong,
      yi,
      ji,
      times,
      current_shichen,
      cast: null,
    },
    assessment: {
      verdict,
      score,
      matched_yi,
      matched_ji,
      vetoes,
      conflicts,
      has_bazi_cross_check,
    },
  };
}

/**
 * 5. Compare dates over a calendar range
 */
export function scanLocalAlmanac30Days({ start_date, days = 30, activity = '签约', bazi_pillars = null } = {}) {
  const { y, m, d } = parseIsoDate(start_date);
  const baseDate = new Date(y, m - 1, d, 12, 0, 0);
  const calendar = [];
  const has_bazi_profile = Boolean(bazi_pillars?.year && bazi_pillars?.day);

  for (let i = 0; i < days; i++) {
    const cur = new Date(baseDate.getTime() + i * 86400000);
    const iso = formatIso(cur.getFullYear(), cur.getMonth() + 1, cur.getDate());
    const res = calcLocalAlmanac({ target_date: iso, activity, bazi_pillars, includeTimes: false });
    const sc = res.assessment.score;
    const hasConflict = res.assessment.conflicts.length > 0;
    const level = sc >= 76 && !hasConflict ? 'good' : sc < 52 || hasConflict ? 'bad' : 'steady';
    const reasons = [];
    if (res.assessment.matched_yi.length) reasons.push(`宜${res.assessment.matched_yi.slice(0, 2).join('·')}`);
    if (res.almanac.tianshen.luck === '吉') reasons.push(`${res.almanac.tianshen.name}黄道`);
    reasons.push(`建除${res.almanac.zhixing}日`);
    if (hasConflict) reasons.push('冲本命');

    calendar.push({
      date: iso,
      short_md: `${cur.getMonth() + 1}/${cur.getDate()}`,
      weekday: WEEKDAY_JS[cur.getDay()],
      lunar_label: res.almanac.lunar.label,
      zhixing: res.almanac.zhixing,
      verdict: res.assessment.verdict,
      score: sc,
      level,
      has_bazi_conflict: hasConflict,
      reason: reasons.slice(0, 3).join(' · '),
    });
  }

  const top_days = [...calendar].sort((a, b) => b.score - a.score).slice(0, 3);
  return {
    _local_engine: true,
    start_date: calendar[0]?.date || start_date,
    end_date: calendar[calendar.length - 1]?.date || start_date,
    days: calendar.length,
    activity,
    has_bazi_profile,
    auspicious_count: calendar.filter((x) => x.level === 'good').length,
    top_days,
    calendar,
  };
}

/**
 * 6. Daily reading and seven-day comparison
 */
export function calcLocalDailyFate({ target_date, profile = null, bazi_pillars = null, astro_summary = null } = {}) {
  const { y, m, d } = parseIsoDate(target_date);
  const dtObj = new Date(y, m - 1, d, 12, 0, 0);
  const sol = Solar.fromYmdHms(y, m, d, 12, 0, 0);
  const lun = sol.getLunar();
  const ec = lun.getEightChar();
  const dayGz = ec.getDay();

  // Resolve active natal pillars (user profile or demo fallback)
  let pillars = bazi_pillars;
  let isDemo = !profile && !bazi_pillars;
  let profileLabel = profile?.name || '体验命盘 · 戊寅';
  let weakestWx = '水';
  if (!pillars?.day) {
    if (profile?.birth_date) {
      const quick = calcLocalBaziQuick({
        calendar: profile.calendar || 'solar',
        birth_date: profile.birth_date,
        is_leap_month: Boolean(profile.is_leap_month),
        birth_time: profile.birth_time || '',
        gender: profile.gender || 'male',
      });
      pillars = quick.bazi;
      weakestWx = quick.weakest_wx;
      isDemo = false;
    } else {
      pillars = { year: '戊寅', month: '丁巳', day: '己未', time: '戊辰' };
      weakestWx = '水';
      isDemo = true;
    }
  } else {
    const wc = { 木: 0, 火: 0, 土: 0, 金: 0, 水: 0 };
    for (const k of ['year', 'month', 'day', 'time']) {
      const p = pillars[k];
      if (!p || p.length < 2) continue;
      if (GAN_WUXING[p[0]]) wc[GAN_WUXING[p[0]]] += 1;
      if (ZHI_WUXING[p[1]]) wc[ZHI_WUXING[p[1]]] += 1;
    }
    weakestWx = Object.entries(wc).sort((a, b) => a[1] - b[1])[0][0];
  }

  const dmGan = pillars.day[0];
  const dayZhi = pillars.day[1];
  const tg = computeTenGod(dmGan, dayGz[0]) || '正印';
  const guide = TENGOD_GUIDE[tg] || TENGOD_GUIDE.正印;

  const scoreForDate = (dateIns) => {
    const l = Solar.fromYmdHms(dateIns.getFullYear(), dateIns.getMonth() + 1, dateIns.getDate(), 12, 0, 0).getLunar();
    const gz = l.getEightChar().getDay();
    const dg = gz[0];
    const dz = gz[1];
    const gWx = GAN_WUXING[dg];
    const zWx = ZHI_WUXING[dz];
    const curTg = computeTenGod(dmGan, dg);
    const base = 76, min = 52, max = 96;
    const items = [];
    const factors = [];
    const adjust = (delta, label, reason, legacy, gap = ' ') => {
      items.push({ delta, label, reason });
      factors.push(`${legacy}${gap}(${delta > 0 ? '+' : ''}${delta})`);
    };
    if (gWx === weakestWx || zWx === weakestWx) {
      adjust(9, '五行 · 补益', `流日「${gz}」含命盘中偏弱的「${weakestWx}」`,
        `流日「${gz}」补足原局喜用「${weakestWx}」`, '');
    } else if (WUXING_SHENG[gWx] === weakestWx) {
      adjust(5, '五行 · 生扶', `日干属${gWx}，${gWx}生${weakestWx}，生扶命盘中偏弱的「${weakestWx}」`,
        `日干生扶原局偏弱「${weakestWx}」`, '');
    }
    if (ZHI_LIUHE[dz] === dayZhi) {
      adjust(8, '地支 · 六合', `流日「${dz}」与本命日支「${dayZhi}」为六合`, `日支「${dz}${dayZhi}」六合贵人顺畅`);
    } else if (ZHI_CHONG[dz] === dayZhi) {
      adjust(-10, '地支 · 相冲', `流日「${dz}」与本命日支「${dayZhi}」相冲`,
        `流日「${dz}」冲本命日支「${dayZhi}」，宜放慢节奏`);
    }
    if (['正印', '食神', '正财', '正官', '偏财'].includes(curTg)) {
      adjust(4, `十神 · ${curTg}`, `日主「${dmGan}」遇流日天干「${dg}」，按${curTg}加分`, `十神「${curTg}」主事助力`);
    } else if (['七杀', '劫财'].includes(curTg)) {
      adjust(-3, `十神 · ${curTg}`, `日主「${dmGan}」遇流日天干「${dg}」，按${curTg}减分`,
        `十神「${curTg}」张力偏高，适合集中攻坚`);
    }
    if (l.getDayTianShenLuck() === '吉') {
      const deity = l.getDayTianShen();
      adjust(3, `值神 · ${deity}`, `${deity}属于黄道值神`, `黄道值神「${deity}」`, '');
    }
    const raw = items.reduce((score, item) => score + item.delta, base);
    return { score: Math.max(min, Math.min(max, raw)), gz, tg: curTg, factors, lunar: l,
      breakdown: { base, min, max, items } };
  };

  const todayCalc = scoreForDate(dtObj);
  const prevCalc = scoreForDate(new Date(dtObj.getTime() - 86400000));

  // Build 7-day ribbon (-3..+3)
  const ribbon = [];
  for (let offset = -3; offset <= 3; offset++) {
    const rd = new Date(dtObj.getTime() + offset * 86400000);
    const rc = scoreForDate(rd);
    ribbon.push({
      date: formatIso(rd.getFullYear(), rd.getMonth() + 1, rd.getDate()),
      short_date: `${rd.getMonth() + 1}/${rd.getDate()}`,
      weekday: WEEKDAY_JS[rd.getDay()],
      ganzhi: rc.gz,
      score: rc.score,
      ten_god: rc.tg,
      is_selected: offset === 0,
    });
  }

  const luckyMeta = LUCKY_COLOR_MAP[weakestWx] || LUCKY_COLOR_MAP.水;
  const goodHours = [];
  for (const lt of lun.getTimes() || []) {
    if (goodHours.length >= 3) break;
    if (lt.getTianShenLuck() === '吉') {
      const z = `${lt.getZhi()}时`;
      if (!goodHours.includes(z)) goodHours.push(z);
    }
  }

  return {
    _local_engine: true,
    date: formatIso(y, m, d),
    weekday: WEEKDAY_JS[dtObj.getDay()],
    lunar_label: `${lun.getYearInChinese()}年${lun.getMonthInChinese()}月${lun.getDayInChinese()}`,
    day_ganzhi: dayGz,
    ten_god: tg,
    day_title: guide.day_title,
    tagline: guide.short,
    score: todayCalc.score,
    score_breakdown: todayCalc.breakdown,
    prev_score: prevCalc.score,
    score_factors: todayCalc.factors.length ? todayCalc.factors : ['今日干支与原局平和呼应，按既定步调扎实推进'],
    summary: `今日流日「${dayGz}」（${tg}当值），${guide.day_tip}`,
    suggest: [
      guide.career.split('；')[0],
      `善用今日黄道吉时（${goodHours.join(' / ') || '辰时 / 午时'}）处理最重要的一件事`,
      `留意「${luckyMeta.name}」对应「${weakestWx}」气场调节节奏`,
    ],
    avoid: [
      todayCalc.factors.some((f) => f.includes('冲')) ? '日支逢冲，避免情绪化争执或仓促拍板大额事务' : '避免同时摊开过多战线分散精力',
      `黄历所忌：${(lun.getDayJi() || []).slice(0, 3).join('、') || '急躁冒进'}`,
    ],
    active_profile: {
      is_demo: isDemo,
      label: profileLabel,
      bazi: pillars,
      astro_summary: astro_summary || { sun_sign: '—', moon_sign: '—' },
    },
    lucky: {
      wuxing: weakestWx,
      color_hex: luckyMeta.hex,
      color_name: luckyMeta.name,
      color_tip: luckyMeta.tip,
      directions: `喜神${lun.getDayPositionXiDesc() || '东南'} · 财神${lun.getDayPositionCaiDesc() || '正东'}`,
      fu_direction: lun.getDayPositionFuDesc() || '正北',
      auspicious_hours: goodHours.join(' / ') || '辰时 / 午时 / 未时',
    },
    astro_daily: {
      sun_sign: astro_summary?.sun_sign || '—',
      moon_sign: astro_summary?.moon_sign || '—',
      lunar_phase: {
        name: `农历${lun.getDayInChinese()}`,
        note: `本地毫秒历法已即时算出干支与黄历`,
      },
      energy_bars: [
        { label: '行动推进', score: Math.min(96, Math.max(54, todayCalc.score + (['七杀', '伤官', '劫财'].includes(tg) ? 5 : 0))) },
        { label: '沟通灵感', score: Math.min(96, Math.max(54, todayCalc.score + (['食神', '偏财', '正印'].includes(tg) ? 4 : -2))) },
        { label: '情绪稳定', score: Math.min(96, Math.max(54, todayCalc.score + (ZHI_CHONG[dayGz[1]] === dayZhi ? -6 : 3))) },
        { label: '专注深度', score: Math.min(96, Math.max(54, todayCalc.score + (['正印', '偏印', '正官', '正财'].includes(tg) ? 4 : -1))) },
      ],
      top_aspects: [],
    },
    almanac_brief: {
      zhixing: `${lun.getZhiXing() || '平'}日`,
      tianshen: {
        name: lun.getDayTianShen() || '',
        type: lun.getDayTianShenType() || '',
        luck: lun.getDayTianShenLuck() || '',
      },
      chong: {
        desc: lun.getDayChongDesc() || '',
        sha: lun.getDaySha() || '',
      },
      yi: (lun.getDayYi() || []).slice(0, 6),
      ji: (lun.getDayJi() || []).slice(0, 5),
      pengzu: {
        gan: lun.getPengZuGan() || '',
        zhi: lun.getPengZuZhi() || '',
      },
    },
    ribbon,
  };
}
