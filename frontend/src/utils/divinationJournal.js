import { localDate } from './preferences.js';
import { workspaceKey } from './api.js';
// Persistent Divination History & 7-Day Reflection Loop (Tarot, Bamboo Lots, Meihua Yishu)
const JOURNAL_KEY = workspaceKey('suanmin_divination_journal_v1');
const MAX_ENTRIES = 60;

export function loadDivinationJournal() {
  try {
    const raw = localStorage.getItem(JOURNAL_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveJournal(list) {
  try {
    localStorage.setItem(JOURNAL_KEY, JSON.stringify(list.slice(0, MAX_ENTRIES)));
  } catch {
    /* ignore quota */
  }
}

export function appendDivinationEntry({ kind, title, subtitle = '', question = '', summary = '' }) {
  const list = loadDivinationJournal();
  const entry = {
    id: `div-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    kind: kind || 'oracle', // 'tarot' | 'oracle' | 'meihua'
    title: String(title || '').trim(),
    subtitle: String(subtitle || '').trim(),
    question: String(question || '').trim(),
    summary: String(summary || '').trim(),
    createdAt: Date.now(),
    dateStr: localDate(),
    verifiedOutcome: null, // null | '高度应验' | '部分吻合' | '另有转机'
    verifiedAt: null,
  };
  const next = [entry, ...list].slice(0, MAX_ENTRIES);
  saveJournal(next);
  return next;
}

export function verifyDivinationEntry(id, outcome) {
  const list = loadDivinationJournal().map((item) =>
    item.id === id
      ? {
          ...item,
          verifiedOutcome: outcome,
          verifiedAt: Date.now(),
        }
      : item,
  );
  saveJournal(list);
  return list;
}

export function deleteDivinationEntry(id) {
  const list = loadDivinationJournal().filter((item) => item.id !== id);
  saveJournal(list);
  return list;
}

export function getSevenDayCallbackCandidate(entries = null) {
  const list = entries || loadDivinationJournal();
  const now = Date.now();
  const sevenDaysMs = 7 * 24 * 60 * 60 * 1000;
  // Prefer an unverified record >= 7 days old; otherwise surface the oldest unverified past-day record
  const mature = list.find((e) => !e.verifiedOutcome && now - (e.createdAt || 0) >= sevenDaysMs);
  if (mature) return { entry: mature, isSevenDay: true };
  const todayIso = localDate();
  const olderDay = list.find((e) => !e.verifiedOutcome && e.dateStr && e.dateStr < todayIso);
  if (olderDay) return { entry: olderDay, isSevenDay: false };
  return null;
}
