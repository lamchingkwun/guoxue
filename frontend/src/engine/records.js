import { calcLocalBaziQuick, calcLocalDailyFate, calcLocalFortune } from './localBaziEngine.js';
import { localDate, randomId } from '../utils/preferences.js';

export function profileSummary(profile) {
  const chart = calcLocalBaziQuick(profile);
  return {
    has_profile: true,
    profile: { ...profile, verified: true },
    bazi_summary: { pillars: chart.bazi, day_master: chart.day_master.gan + chart.day_master.wuxing },
  };
}

export function weeklyReport(iso, summary) {
  const days = [];
  const date = new Date(iso + 'T12:00:00');
  for (let i = 0; i < 7; i++, date.setDate(date.getDate() + 1)) {
    const d = calcLocalDailyFate({
      target_date: localDate(date), profile: summary?.profile,
      bazi_pillars: summary?.bazi_summary?.pillars,
    });
    days.push({ ...d, short_md: d.date.slice(5).replace('-', '/'), zhixing: d.almanac_brief.zhixing.replace(/日$/, '') });
  }
  const sorted = [...days].sort((a, b) => b.score - a.score);
  return {
    start_date: iso, end_date: days[6].date, days, best_day: sorted[0], caution_day: sorted[6],
    avg_score: Math.round(days.reduce((sum, d) => sum + d.score, 0) / days.length),
    weekly_summary: '分数来自传统规则，不能预测实际结果。选择一天查看计算依据与反思提示。',
  };
}

export function localReport(input) {
  if (input.use_true_solar_time || input.dst_adjust) throw new Error('时间校正需要连接完整服务。');
  const chart = calcLocalBaziQuick(input);
  const year = Number(input.target_year);
  const fortune = calcLocalFortune({ ...input, bazi_pillars: chart.bazi, target_date: year + '-06-15' }).bazi_fortune;
  return {
    id: 'local-' + randomId(), report_type: 'local_bazi', created_at: new Date().toISOString(),
    title: input.profile_name + ' · ' + year + ' 年四柱笔记', profile_name: input.profile_name,
    target_year: year, headline: Object.values(chart.bazi).filter(Boolean).join(' · '),
    meta: { solar: chart.solar, bazi: chart.bazi, birth_time: input.birth_time },
    chapters: [
      { title: '历法计算', plain_summary: chart.solar + '，农历' + chart.lunar + '。日柱的天干为' +
        chart.day_master.gan + '，对应' + chart.day_master.wuxing + '。' + (chart.has_time ? '' : '时辰未知，省略时柱。') },
      { title: '五行计数', plain_summary: Object.entries(chart.wuxing_counts).map(([k, v]) => k + ' ' + v).join('  ·  ') + '。只统计可见干支，未按月令加权。' },
      { title: year + ' 年的传统解读', plain_summary: fortune.liunian.ganzhi + '年 · ' + fortune.liunian.ten_god +
        '。传统主题为「' + fortune.liunian.theme + '」。回想一个支持它的经历，再找一个反例。' },
    ],
  };
}

export function listBookmarks(chats) {
  return chats.flatMap(c => c.messages.filter(m => m.bookmarked).map(m => ({
    id: m.id, content: m.text || '', conv_title: c.title,
  })));
}

export function safeChats(chats) {
  return chats.filter(c => c.messages?.length).map(c => ({
    id: c.id, title: c.title, updatedAt: c.updatedAt, sessionSummary: c.sessionSummary,
    messages: c.messages.map(m => ({
      ...m, text: m.text ?? m.content ?? '', pendingActions: [], executedActions: [], streaming: false,
    })),
  }));
}

const snapshotGroups = ['profiles', 'reports', 'conversations', 'moods'];
const snapshotKey = (group, row) => group === 'moods' ? row.target_date : row.id;

export function mergeRecoverySnapshot(previous, current) {
  const snapshot = { ...current };
  for (const group of snapshotGroups) {
    const key = (row) => snapshotKey(group, row);
    const rows = new Map((previous?.[group] || []).map(record => [key(record), record]));
    for (const record of current[group] || []) rows.set(key(record), record);
    snapshot[group] = [...rows.values()];
  }
  const primary = current.profiles?.find(p => p.is_primary) || snapshot.profiles.find(p => p.is_primary);
  snapshot.profiles = snapshot.profiles.map(p => ({...p, is_primary: p.id === primary?.id}));
  return snapshot;
}

export function missingSnapshotRecords(snapshot, current, groups = snapshotGroups) {
  return groups.some(group => {
    if (!Array.isArray(current[group])) return false;
    const keys = new Set(current[group].map(row => snapshotKey(group, row)));
    return snapshot?.[group]?.some(row => !keys.has(snapshotKey(group, row)));
  });
}

export function recoveryRecords(snapshot, current) {
  const missing = { ...snapshot };
  for (const group of snapshotGroups) {
    const keys = new Set((current[group] || []).map(row => snapshotKey(group, row)));
    missing[group] = (snapshot[group] || []).filter(row => !keys.has(snapshotKey(group, row)));
  }
  if (current.profiles?.some(p => p.is_primary)) {
    missing.profiles = missing.profiles.map(profile => ({...profile, is_primary: false}));
  }
  return missing;
}

export function validateBackup(data) {
  if (data?.schema !== 'suanmin_v2_backup') throw new Error('无法识别此备份版本。');
  for (const group of ['profiles', 'reports', 'conversations']) {
    const rows = data[group];
    if (!Array.isArray(rows) || rows.some(r => typeof r?.id !== 'string' || !r.id)) throw new Error('备份缺少必要的记录标识。');
    if (new Set(rows.map(r => r.id)).size !== rows.length) throw new Error('备份中含有重复记录标识。');
  }
  if (data.profiles.filter(p=>p.is_primary).length > 1) throw new Error('备份中存在多个主档案。');
  if (data.moods != null && (!Array.isArray(data.moods) || data.moods.some(m => !m?.id || !m.target_date))) {
    throw new Error('心情记录格式有误。');
  }
  for (const p of data.profiles) {
    if (typeof p.name !== 'string') throw new Error('档案缺少名称。');
    calcLocalBaziQuick(p);
  }
  for (const c of data.conversations) {
    if (!Array.isArray(c.messages) || c.messages.some(m => !['user', 'assistant'].includes(m?.role) ||
      typeof (m.text ?? m.content) !== 'string')) throw new Error('对话格式有误。');
  }
  for (const r of data.reports) {
    if (!r.title || !Array.isArray(r.chapters) || r.chapters.some(c => !c?.title)) throw new Error('报告不完整。');
  }
  return data;
}
