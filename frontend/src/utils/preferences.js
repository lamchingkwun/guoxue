export function readSetting(key, fallback = '') {
  try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; }
}

export function writeSetting(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, String(value));
    return true;
  } catch { return false; }
}

// The previous version saved its automatic device heuristic as if the user
// had chosen it. From now on only persist deliberate changes.
export const MOTION_PREFERENCE = 'suanmin_motion_preference_v2';
export function motionPreference() {
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    return 'minimal';
  }
  const chosen = readSetting(MOTION_PREFERENCE);
  if (['rich', 'balanced', 'minimal'].includes(chosen)) return chosen;
  return readSetting('suanmin_motion_level_v1') === 'minimal' ? 'minimal' : 'rich';
}

export function localDate(date = new Date()) {
  const n = date.getTime() - date.getTimezoneOffset() * 60000;
  return new Date(n).toISOString().slice(0, 10);
}

export function randomId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), v => v.toString(16).padStart(2, '0')).join('');
}

const metricsKey = 'suanmin_metrics_v1';
export const counters = ['visit', 'sample', 'calculate', 'save', 'question', 'source', 'report', 'share', 'failure', 'return'];
export function readMetrics() {
  try { return JSON.parse(readSetting(metricsKey, '{}')) || {}; } catch { return {}; }
}
export function countEvent(type) {
  if (!counters.includes(type) || readSetting('suanmin_metrics_consent') !== '1') return;
  const data = readMetrics();
  if (type === 'visit') {
    const today = localDate();
    if (data.day && data.day !== today) data.return = (data.return || 0) + 1;
    data.day = today;
  }
  data[type] = (data[type] || 0) + 1;
  writeSetting(metricsKey, JSON.stringify(data));
}
