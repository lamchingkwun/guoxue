// Authentic Chinese Mineral Pigment Wu Xing Color System
// Wood = 松翠, Fire = 朱砂, Earth = 暖赭, Metal = 钛金, Water = 靛青

export const CHAR_WUXING = {
  甲: '木', 乙: '木', 寅: '木', 卯: '木',
  丙: '火', 丁: '火', 巳: '火', 午: '火',
  戊: '土', 己: '土', 辰: '土', 戌: '土', 丑: '土', 未: '土',
  庚: '金', 辛: '金', 申: '金', 酉: '金',
  壬: '水', 癸: '水', 亥: '水', 子: '水',
};

export const WUXING_PALETTE = {
  木: { color: '#1f7a5a', bg: '#e8f5ef', border: '#bfe0d2', label: '木' },
  火: { color: '#c44933', bg: '#fdede8', border: '#f2c4b9', label: '火' },
  土: { color: '#a87628', bg: '#faf2e1', border: '#e8d4a7', label: '土' },
  金: { color: '#786b59', bg: '#f2efe9', border: '#d8d0c3', label: '金' },
  水: { color: '#24628f', bg: '#e7f2fa', border: '#bad6eb', label: '水' },
};

export function charWuxing(ch) {
  return CHAR_WUXING[String(ch || '').trim()] || '';
}

export function charStyle(ch) {
  const wx = charWuxing(ch);
  const p = WUXING_PALETTE[wx];
  if (!p) return { color: 'var(--ink-700)', background: 'var(--bg-subtle)', borderColor: 'var(--border-hairline)' };
  return {
    color: p.color,
    background: p.bg,
    borderColor: p.border,
  };
}

export function charColor(ch) {
  const wx = charWuxing(ch);
  return WUXING_PALETTE[wx]?.color || 'var(--ink-900)';
}

export function wuxingColor(wx) {
  return WUXING_PALETTE[wx]?.color || '#636e69';
}

export function splitPillar(gz) {
  const s = String(gz || '').trim();
  if (!s || s === '未知') {
    return { gan: '未', zhi: '知', unknown: true };
  }
  return {
    gan: s[0] || '',
    zhi: s[1] || '',
    ganWx: charWuxing(s[0]),
    zhiWx: charWuxing(s[1]),
    unknown: false,
  };
}
