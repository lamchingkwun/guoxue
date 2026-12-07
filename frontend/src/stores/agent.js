import { defineStore } from 'pinia';
import { ref, computed, watch } from 'vue';
import { setSoundEnabled, playGuqinPluck } from '../utils/vfx/soundscape.js';
import { loadSkipDailySeal, saveSkipDailySeal } from '../utils/psychology.js';

const STORAGE_KEY_CHATS = 'suanmin_chats_v1';
const STORAGE_KEY_PROFILE = 'suanmin_active_profile_v1';
const STORAGE_KEY_PERSONA = 'suanmin_persona_v2';
const STORAGE_KEY_ONBOARD = 'suanmin_onboarding_done_v2';
const STORAGE_KEY_THEME = 'suanmin_theme_v1';
const STORAGE_KEY_VAULT = 'suanmin_vault_v1';
const STORAGE_KEY_GUIDE_COLLAPSED = 'suanmin_guide_collapsed_v1';
const STORAGE_KEY_MOTION = 'suanmin_motion_level_v1';
const STORAGE_KEY_SOUND = 'suanmin_sound_enabled_v1';
const STORAGE_KEY_CURSOR_VFX = 'suanmin_cursor_vfx_v1';

function loadInitialMotion() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY_MOTION);
    if (saved === 'rich' || saved === 'balanced' || saved === 'minimal') return saved;
  } catch {
    /* ignore */
  }
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    return 'minimal';
  }
  return 'rich';
}

function loadInitialSound() {
  try {
    return localStorage.getItem(STORAGE_KEY_SOUND) === '1';
  } catch {
    return false;
  }
}

function loadInitialTheme() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY_THEME);
    if (saved === 'dark' || saved === 'light') return saved;
  } catch {
    /* ignore */
  }
  return 'dark';
}

function applyThemeToDom(val) {
  if (typeof document !== 'undefined') {
    document.documentElement.dataset.theme = val;
  }
}

function loadSavedChats() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_CHATS);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length > 0) {
      return parsed.map((c) => ({
        ...c,
        messages: (c.messages || []).map((m) => ({ ...m, streaming: false })),
        steps: c.steps || createInitialSteps(),
      }));
    }
  } catch {
    /* ignore */
  }
  return null;
}

function createInitialSteps() {
  return [
    { step_no: 1, key: 'check_info', title: '核对信息', status: 'pending', summary: '', duration_ms: 0 },
    { step_no: 2, key: 'plan_steps', title: '安排步骤', status: 'pending', summary: '', duration_ms: 0 },
    { step_no: 3, key: 'calc_rules', title: '按规则计算', status: 'pending', summary: '', duration_ms: 0 },
    { step_no: 4, key: 'retrieve_docs', title: '检索资料', status: 'pending', summary: '', duration_ms: 0 },
    { step_no: 5, key: 'verify_interpret', title: '核验解读', status: 'pending', summary: '', duration_ms: 0 },
    { step_no: 6, key: 'generate_reply', title: '生成回复', status: 'pending', summary: '', duration_ms: 0 },
  ];
}

function makeChatId() {
  return `chat-${Math.random().toString(36).slice(2, 10)}`;
}

function deriveFollowUps(summary, lastMsg) {
  if (!lastMsg || lastMsg.blocked) return [];
  const findingsText = (lastMsg.findings || []).map((f) => f.label).join(' ');
  const isGreeting = (lastMsg.steps || []).some((s) => s.summary?.includes('问候与使用咨询'));
  if (isGreeting) {
    return [
      '公历 1998 年 5 月 12 日早 8 点半，男，广州出生，帮我排八字与占星本命盘',
      '帮我看看明天适合搬家或签约吗？',
      '甲木生于酉月在《穷通宝典》里怎么调候？',
    ];
  }
  const list = [];
  if (summary?.has_profile) {
    if (!findingsText.includes('大运')) {
      list.push('结合刚才的命盘，推演 2026 年大运与流年走势');
    }
    if (!findingsText.includes('黄历')) {
      list.push('结合刚才的命盘，帮我查 2026 年 11 月 28 日签约的黄历讲究');
    }
    if (!lastMsg.pendingActions?.length && !summary?.tarot_summary) {
      list.push('结合我的命盘，抽三张塔罗牌对照近期事业方向');
    }
    if (!lastMsg.pendingActions?.some((a) => a.tool_name === 'mock_save_profile')) {
      list.push('把这份已核验的命盘档案保存到我的档案');
    }
  } else if (findingsText.includes('黄历') && !lastMsg.pendingActions?.length) {
    list.push('帮我把这次择日结果存成一个日程提醒');
  }
  return list.slice(0, 3);
}

export const useAgentStore = defineStore('agent', () => {
  const savedChats = loadSavedChats();
  const initialId = savedChats?.[0]?.id || makeChatId();
  const conversations = ref(
    savedChats || [
      {
        id: initialId,
        title: '新对话',
        messages: [],
        steps: createInitialSteps(),
        sessionSummary: null,
        updatedAt: Date.now(),
      },
    ],
  );
  const activeChatId = ref(initialId);
  const activeView = ref('daily'); // 'daily' | 'chat' | 'natal' | 'fortune' | 'synastry' | 'almanac' | 'divination' | 'report' | 'profile' | 'knowledge'
  const busy = ref(false);
  const showRightPanel = ref(typeof window === 'undefined' ? true : window.innerWidth >= 1100);
  const sidebarCollapsed = ref(false);
  const theme = ref(loadInitialTheme());
  applyThemeToDom(theme.value);
  const motionLevel = ref(loadInitialMotion());
  const soundEnabled = ref(loadInitialSound());
  setSoundEnabled(soundEnabled.value);
  const persona = ref(localStorage.getItem(STORAGE_KEY_PERSONA) || 'companion'); // 'companion' | 'scholar' | 'advisor'
  const readingStyle = computed({
    get: () => persona.value,
    set: (v) => {
      persona.value = v;
    },
  });

  // V2 Permanent SQLite App State
  const appProfiles = ref([]);
  const savedReports = ref([]);
  const bookmarks = ref([]);
  const solarTerm = ref(null);
  const showOnboarding = ref(false);
  const showGuideModal = ref(false);
  const homeGuideCollapsed = ref(
    (() => {
      try {
        return localStorage.getItem(STORAGE_KEY_GUIDE_COLLAPSED) !== '0';
      } catch {
        return true;
      }
    })(),
  );
  const skipDailySeal = ref(loadSkipDailySeal());
  const cursorVfxEnabled = ref(
    (() => {
      try {
        return localStorage.getItem(STORAGE_KEY_CURSOR_VFX) !== '0';
      } catch {
        return true;
      }
    })(),
  );
  const moods = ref([]);
  const cities = ref([]);
  const cityProvinces = ref([]);

  function toggleSkipDailySeal() {
    skipDailySeal.value = !skipDailySeal.value;
    saveSkipDailySeal(skipDailySeal.value);
  }

  function toggleCursorVfx() {
    cursorVfxEnabled.value = !cursorVfxEnabled.value;
    try {
      localStorage.setItem(STORAGE_KEY_CURSOR_VFX, cursorVfxEnabled.value ? '1' : '0');
    } catch {
      /* ignore */
    }
  }

  function toggleHomeGuide() {
    homeGuideCollapsed.value = !homeGuideCollapsed.value;
    try {
      localStorage.setItem(STORAGE_KEY_GUIDE_COLLAPSED, homeGuideCollapsed.value ? '1' : '0');
    } catch {
      /* ignore */
    }
  }

  function openGuideModal() {
    showGuideModal.value = true;
  }

  watch(
    conversations,
    (list) => {
      try {
        const compact = list.slice(0, 15).map((c) => ({
          id: c.id,
          title: c.title,
          updatedAt: c.updatedAt,
          sessionSummary: c.sessionSummary,
          messages: (c.messages || []).slice(-30).map((m) => ({
            ...m,
            streaming: false,
          })),
        }));
        localStorage.setItem(STORAGE_KEY_CHATS, JSON.stringify(compact));
      } catch {
        /* ignore quota */
      }
    },
    { deep: true },
  );

  watch(persona, (v) => {
    try {
      localStorage.setItem(STORAGE_KEY_PERSONA, v);
    } catch {
      /* ignore */
    }
  });

  watch(theme, (v) => {
    applyThemeToDom(v);
    try {
      localStorage.setItem(STORAGE_KEY_THEME, v);
    } catch {
      /* ignore */
    }
  });

  function toggleTheme() {
    theme.value = theme.value === 'dark' ? 'light' : 'dark';
  }

  watch(motionLevel, (v) => {
    try {
      localStorage.setItem(STORAGE_KEY_MOTION, v);
      if (typeof document !== 'undefined') document.documentElement.dataset.motion = v;
    } catch {
      /* ignore */
    }
  }, { immediate: true });

  watch(soundEnabled, (v) => {
    try {
      localStorage.setItem(STORAGE_KEY_SOUND, v ? '1' : '0');
    } catch {
      /* ignore */
    }
  });

  function toggleSound() {
    soundEnabled.value = !soundEnabled.value;
    setSoundEnabled(soundEnabled.value, { fromUserGesture: true });
  }

  const mockDb = ref({
    is_mock: true,
    counts: { profiles: 0, divination_records: 0, almanac_reminders: 0 },
    profiles: [],
    divination_records: [],
    almanac_reminders: [],
  });
  const providers = ref([]);
  const activeProviderId = ref('env-default');
  const health = ref(null);
  const backendWarming = ref(false);
  const backendReady = ref(false);
  const citationCache = new Map();

  const inspectedCitation = ref(null);
  const activeDbDrawer = ref(null); // 'profiles' | 'divination_records' | 'almanac_reminders' | null
  const showSettingsModal = ref(false);
  const kbDocCount = ref(0);
  const kbJumpTarget = ref(null);

  let activeAbortController = null;
  let elapsedTimer = null;

  const activeChat = computed(
    () => conversations.value.find((c) => c.id === activeChatId.value) || conversations.value[0],
  );
  const messages = computed(() => activeChat.value?.messages || []);
  const steps = computed(() => activeChat.value?.steps || createInitialSteps());
  const sessionSummary = computed(() => activeChat.value?.sessionSummary || null);

  async function persistVaultSnapshot() {
    try {
      const data = await apiJson('/api/app/backup/export');
      if (!data || data.schema !== 'suanmin_v2_backup') return;
      const compact = {
        schema: 'suanmin_v2_backup',
        saved_at: Date.now(),
        profiles: (data.profiles || []).slice(0, 30),
        reports: (data.reports || []).slice(0, 12),
        conversations: (data.conversations || []).slice(0, 20).map((c) => ({
          ...c,
          messages: (c.messages || []).slice(-25),
        })),
      };
      localStorage.setItem(STORAGE_KEY_VAULT, JSON.stringify(compact));
    } catch {
      /* ignore storage quota or network errors */
    }
  }

  async function rehydrateFromVaultIfNeeded() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_VAULT);
      if (!raw) {
        if (appProfiles.value.length > 0 || savedReports.value.length > 0) {
          await persistVaultSnapshot();
        }
        return;
      }
      const vault = JSON.parse(raw);
      if (!vault || vault.schema !== 'suanmin_v2_backup') return;

      const remoteProfileIds = new Set(appProfiles.value.map((p) => p.id));
      const remoteReportIds = new Set(savedReports.value.map((r) => r.id));
      const remoteConvIds = new Set(conversations.value.filter((c) => c.messages.length > 0).map((c) => c.id));

      const missingProfiles = (vault.profiles || []).filter((p) => p?.id && !remoteProfileIds.has(p.id));
      const missingReports = (vault.reports || []).filter((r) => r?.id && !remoteReportIds.has(r.id));
      const missingConvs = (vault.conversations || []).filter(
        (c) => c?.id && (c.messages?.length || 0) > 0 && !remoteConvIds.has(c.id),
      );

      if (missingProfiles.length || missingReports.length || missingConvs.length) {
        await apiJson('/api/app/backup/import', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            schema: 'suanmin_v2_backup',
            profiles: missingProfiles,
            reports: missingReports,
            conversations: missingConvs,
          }),
        });
        await Promise.all([refreshAppData(), loadAppConversations()]);
      }
      if (appProfiles.value.length > 0 || savedReports.value.length > 0) {
        await persistVaultSnapshot();
      }
    } catch {
      /* ignore */
    }
  }

  async function init() {
    let warmTimer = null;
    if (typeof window !== 'undefined') {
      warmTimer = setTimeout(() => {
        if (!backendReady.value) backendWarming.value = true;
      }, 2200);
    }

    // Fire ALL bootstrap fetches concurrently — never block daily/app hydration behind health sleep
    await Promise.allSettled([
      refreshHealth(),
      refreshMockDb(),
      refreshProviders(),
      refreshKbCount(),
      refreshMoods(),
      refreshCities(),
      refreshSolarTerm(),
      refreshAppData(),
      loadAppConversations(),
    ]);

    if (!health.value && typeof window !== 'undefined') {
      // Background gentle retry when Render free container is waking up
      setTimeout(async () => {
        await refreshHealth();
        if (health.value) {
          backendWarming.value = false;
          backendReady.value = true;
          await Promise.allSettled([refreshAppData(), refreshSolarTerm(), refreshKbCount(), refreshProviders()]);
        } else {
          backendWarming.value = false;
        }
      }, 3200);
    }
    if (warmTimer) clearTimeout(warmTimer);
    if (health.value) {
      backendWarming.value = false;
      backendReady.value = true;
    }

    // Auto-restore browser durable vault if backend (e.g. Render Free container) was reset on redeploy
    await rehydrateFromVaultIfNeeded();

    // Auto-hydrate backend session from permanent V2 primary profile first, then mockDb fallback
    if (appProfiles.value.length > 0) {
      const rememberedId = localStorage.getItem(STORAGE_KEY_PROFILE);
      const target =
        appProfiles.value.find((p) => p.id === rememberedId) ||
        appProfiles.value.find((p) => p.is_primary) ||
        appProfiles.value[0];
      if (target) {
        await activateAppProfile(target.id).catch(() => {});
      }
    } else {
      const savedProfiles = mockDb.value.profiles || [];
      if (savedProfiles.length > 0) {
        const rememberedId = localStorage.getItem(STORAGE_KEY_PROFILE);
        const target = savedProfiles.find((p) => p.id === rememberedId) || savedProfiles[0];
        if (target) {
          await activateProfile(target.id, false).catch(() => {});
        }
      } else if (!localStorage.getItem(STORAGE_KEY_ONBOARD)) {
        showOnboarding.value = true;
      }
    }
  }

  async function refreshSolarTerm() {
    try {
      const r = await fetch('/api/tools/solar-term');
      if (r.ok) solarTerm.value = await r.json();
    } catch {
      /* ignore */
    }
  }

  async function refreshAppData() {
    try {
      const [pRes, rRes, bRes] = await Promise.all([
        fetch('/api/app/profiles'),
        fetch('/api/app/reports'),
        fetch('/api/app/bookmarks'),
      ]);
      if (pRes.ok) appProfiles.value = (await pRes.json()).profiles || [];
      if (rRes.ok) savedReports.value = (await rRes.json()).reports || [];
      if (bRes.ok) bookmarks.value = (await bRes.json()).bookmarks || [];
    } catch {
      /* ignore */
    }
  }

  async function loadAppConversations() {
    try {
      const r = await fetch('/api/app/conversations');
      if (!r.ok) return;
      const data = await r.json();
      const remote = data.conversations || [];
      if (remote.length > 0) {
        const existingIds = new Set(conversations.value.filter((c) => c.messages.length > 0).map((c) => c.id));
        const merged = [...conversations.value.filter((c) => c.messages.length > 0)];
        for (const rc of remote) {
          if (!existingIds.has(rc.id)) {
            merged.push({
              id: rc.id,
              title: rc.title || '新对话',
              updatedAt: rc.updatedAt || Date.now(),
              sessionSummary: rc.sessionSummary || null,
              steps: createInitialSteps(),
              messages: (rc.messages || []).map((m) => ({
                id: m.id,
                role: m.role,
                text: m.text ?? m.content ?? '',
                streaming: false,
                bookmarked: Boolean(m.bookmarked),
                citations: m.citations || [],
                richCards: m.richCards || [],
                findings: m.findings || [],
                steps: m.steps || createInitialSteps(),
                pendingActions: m.pendingActions || [],
                followUps: m.followUps || [],
                durationMs: m.durationMs || 0,
                elapsedSec: (m.durationMs || 0) / 1000,
              })),
            });
          }
        }
        if (merged.length > 0) {
          merged.sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
          conversations.value = merged;
          if (!merged.some((c) => c.id === activeChatId.value)) {
            activeChatId.value = merged[0].id;
          }
        }
      }
    } catch {
      /* ignore */
    }
  }

  async function syncConversationToBackend(chat) {
    if (!chat || !chat.messages?.length) return;
    try {
      await fetch('/api/app/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: chat.id,
          title: chat.title,
          updatedAt: chat.updatedAt,
          sessionSummary: chat.sessionSummary,
          messages: chat.messages.slice(-40).map((m) => ({
            id: m.id,
            role: m.role,
            text: m.text || '',
            bookmarked: Boolean(m.bookmarked),
            citations: m.citations || [],
            richCards: m.richCards || [],
            findings: m.findings || [],
            durationMs: m.durationMs || 0,
          })),
        }),
      });
      persistVaultSnapshot();
    } catch {
      /* ignore */
    }
  }

  async function saveAppProfile(payload) {
    const data = await apiJson('/api/app/profiles', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    appProfiles.value = data.profiles || [];
    try {
      localStorage.setItem(STORAGE_KEY_ONBOARD, '1');
    } catch {
      /* ignore */
    }
    showOnboarding.value = false;
    persistVaultSnapshot();
    return data.profile;
  }

  async function setPrimaryAppProfile(profileId) {
    const data = await apiJson(`/api/app/profiles/${encodeURIComponent(profileId)}/primary`, {
      method: 'POST',
    });
    appProfiles.value = data.profiles || [];
    persistVaultSnapshot();
    return data.profile;
  }

  async function activateAppProfile(profileId) {
    const chat = activeChat.value;
    const data = await apiJson(
      `/api/app/profiles/${encodeURIComponent(profileId)}/activate?session_id=${encodeURIComponent(chat.id)}`,
      { method: 'POST' },
    );
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    try {
      localStorage.setItem(STORAGE_KEY_PROFILE, profileId);
    } catch {
      /* ignore */
    }
    return data;
  }

  async function deleteAppProfile(profileId) {
    const data = await apiJson(`/api/app/profiles/${encodeURIComponent(profileId)}`, {
      method: 'DELETE',
    });
    appProfiles.value = data.profiles || [];
    await persistVaultSnapshot();
  }

  async function toggleBookmark(msgId, nextState) {
    // Sync active chat snapshot first so the message exists in SQLite
    if (activeChat.value?.messages?.some((m) => m.id === msgId)) {
      await syncConversationToBackend(activeChat.value);
    }
    const data = await apiJson(`/api/app/messages/${encodeURIComponent(msgId)}/bookmark`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ bookmarked: Boolean(nextState) }),
    });
    bookmarks.value = data.bookmarks || [];
    for (const c of conversations.value) {
      const m = c.messages?.find((x) => x.id === msgId);
      if (m) m.bookmarked = Boolean(nextState);
    }
    persistVaultSnapshot();
  }

  async function generateReportDirect(payload) {
    const data = await apiJson('/api/tools/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    savedReports.value = data.reports || [];
    persistVaultSnapshot();
    return data.report;
  }

  async function loadAppReport(reportId) {
    const data = await apiJson(`/api/app/reports/${encodeURIComponent(reportId)}`);
    return data.report;
  }

  async function deleteAppReport(reportId) {
    const data = await apiJson(`/api/app/reports/${encodeURIComponent(reportId)}`, {
      method: 'DELETE',
    });
    savedReports.value = data.reports || [];
    await persistVaultSnapshot();
  }

  async function exportAppBackup() {
    return await apiJson('/api/app/backup/export');
  }

  async function importAppBackup(jsonObj) {
    const data = await apiJson('/api/app/backup/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(jsonObj),
    });
    appProfiles.value = data.profiles || [];
    savedReports.value = data.reports || [];
    await loadAppConversations();
    await persistVaultSnapshot();
    return data;
  }

  async function calcZiweiDirect(payload) {
    return await apiJson('/api/tools/ziwei', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function calibrateHourDirect(payload) {
    return await apiJson('/api/tools/calibrate-hour', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function refreshCities() {
    try {
      const r = await fetch('/api/tools/cities');
      if (r.ok) {
        const data = await r.json();
        cities.value = data.cities || [];
        cityProvinces.value = data.provinces || [];
      }
    } catch {
      /* ignore */
    }
  }

  async function refreshMoods() {
    try {
      const r = await fetch('/api/moods');
      if (r.ok) {
        const data = await r.json();
        moods.value = data.moods || [];
      }
    } catch {
      /* ignore */
    }
  }

  async function saveDailyMood(payload) {
    const data = await apiJson('/api/moods', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    moods.value = data.moods || [];
    return data.item;
  }

  async function deleteDailyMood(recordId) {
    const data = await apiJson(`/api/moods/${encodeURIComponent(recordId)}`, { method: 'DELETE' });
    moods.value = data.moods || [];
  }

  async function refreshKbCount() {
    try {
      const r = await fetch('/api/knowledge/docs');
      if (r.ok) {
        const data = await r.json();
        kbDocCount.value = data.total_docs || 0;
      }
    } catch {
      /* ignore */
    }
  }

  async function refreshHealth() {
    try {
      const r = await fetch('/api/health');
      if (r.ok) {
        health.value = await r.json();
        backendReady.value = true;
        backendWarming.value = false;
      }
    } catch {
      /* ignore */
    }
  }

  async function scanAlmanacDirect(payload) {
    return await apiJson('/api/tools/almanac-scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: activeChat.value?.id || null,
        ...payload,
      }),
    });
  }

  async function calibrateEventsDirect(payload) {
    return await apiJson('/api/tools/calibrate-events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function fetchCitationSnippet(chunkId) {
    if (!chunkId) return null;
    if (citationCache.has(chunkId)) return citationCache.get(chunkId);
    try {
      const data = await apiJson(`/api/knowledge/chunk/${encodeURIComponent(chunkId)}`);
      citationCache.set(chunkId, data);
      return data;
    } catch {
      return null;
    }
  }

  async function refreshMockDb() {
    try {
      const r = await fetch('/api/mock-db');
      if (r.ok) mockDb.value = await r.json();
    } catch {
      /* ignore */
    }
  }

  async function refreshProviders() {
    try {
      const r = await fetch('/api/settings');
      if (r.ok) {
        const data = await r.json();
        providers.value = data.providers || [];
        if (!activeProviderId.value) activeProviderId.value = data.defaultProviderId || 'env-default';
      }
    } catch {
      /* ignore */
    }
  }

  async function saveProvider(payload) {
    const r = await fetch('/api/settings/providers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || '保存失败');
    await refreshProviders();
    activeProviderId.value = data.id;
    return data;
  }

  async function testProvider(id) {
    const r = await fetch(`/api/settings/providers/${encodeURIComponent(id)}/test`, { method: 'POST' });
    return await r.json();
  }

  function createNewChat() {
    if (busy.value) stopGeneration();
    const existingEmpty = conversations.value.find((c) => c.messages.length === 0);
    if (existingEmpty) {
      activeChatId.value = existingEmpty.id;
      activeView.value = 'chat';
      return;
    }
    const id = makeChatId();
    conversations.value.unshift({
      id,
      title: '新对话',
      messages: [],
      steps: createInitialSteps(),
      sessionSummary: null,
      updatedAt: Date.now(),
    });
    activeChatId.value = id;
    activeView.value = 'chat';
  }

  function selectChat(id) {
    if (busy.value) stopGeneration();
    activeChatId.value = id;
    activeView.value = 'chat';
  }

  async function removeChat(id) {
    if (activeChatId.value === id && busy.value) stopGeneration();
    await fetch(`/api/sessions/${encodeURIComponent(id)}`, { method: 'DELETE' }).catch(() => {});
    await fetch(`/api/app/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }).catch(() => {});
    conversations.value = conversations.value.filter((c) => c.id !== id);
    persistVaultSnapshot();
    if (conversations.value.length === 0) {
      const nid = makeChatId();
      conversations.value.push({
        id: nid,
        title: '新对话',
        messages: [],
        steps: createInitialSteps(),
        sessionSummary: null,
        updatedAt: Date.now(),
      });
      activeChatId.value = nid;
    } else if (activeChatId.value === id) {
      activeChatId.value = conversations.value[0].id;
    }
  }

  function stopGeneration() {
    if (activeAbortController) {
      activeAbortController.abort();
      activeAbortController = null;
    }
    if (elapsedTimer) {
      clearInterval(elapsedTimer);
      elapsedTimer = null;
    }
    busy.value = false;
    const chat = activeChat.value;
    const last = chat?.messages[chat.messages.length - 1];
    if (last && last.role === 'assistant' && last.streaming) {
      last.streaming = false;
      last.interrupted = true;
      last.workflowExpanded = false;
      if (!last.text) last.text = '已停止本次推演。';
    }
  }

  async function sendMessage(text) {
    const cleaned = String(text || '').trim();
    if (!cleaned || busy.value) return;
    activeView.value = 'chat';

    const chat = activeChat.value;
    if (!chat) return;

    if (chat.messages.length === 0) {
      chat.title = cleaned.slice(0, 18) + (cleaned.length > 18 ? '…' : '');
    }
    chat.updatedAt = Date.now();
    chat.steps = createInitialSteps();
    chat.steps[0].status = 'running';
    chat.steps[0].summary = '正在核对问题与基础信息…';

    chat.messages.push({
      id: `u-${Date.now()}`,
      role: 'user',
      text: cleaned,
    });

    const startedAt = Date.now();
    const assistantMsg = ref({
      id: `a-${Date.now()}`,
      role: 'assistant',
      text: '',
      streaming: true,
      interrupted: false,
      blocked: false,
      bookmarked: false,
      insufficientEvidence: false,
      elapsedSec: 0,
      workflowExpanded: true,
      steps: createInitialSteps().map((s, idx) =>
        idx === 0 ? { ...s, status: 'running', summary: '正在核对问题与基础信息…' } : s,
      ),
      findings: [],
      citations: [],
      richCards: [],
      verification: null,
      pendingActions: [],
      executedActions: [],
      warnings: [],
      followUps: [],
      durationMs: 0,
    });
    chat.messages.push(assistantMsg.value);

    busy.value = true;
    activeAbortController = new AbortController();
    elapsedTimer = setInterval(() => {
      assistantMsg.value.elapsedSec = (Date.now() - startedAt) / 1000;
    }, 100);

    try {
      const response = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: chat.id,
          message: cleaned,
          run_mode: 'full_agent',
          provider_id: activeProviderId.value,
          reading_style: persona.value,
        }),
        signal: activeAbortController.signal,
      });

      if (!response.ok || !response.body) {
        throw new Error(`服务响应异常 (${response.status})`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      const handleEvent = (ev) => {
        if (!ev || typeof ev !== 'object') return;
        const msg = assistantMsg.value;

        if (ev.type === 'step_update' && ev.step) {
          const idx = (ev.step.step_no || 1) - 1;
          if (idx >= 0 && idx < chat.steps.length) {
            chat.steps[idx] = { ...ev.step };
            msg.steps[idx] = { ...ev.step };
          }
        } else if (ev.type === 'tool_result' && ev.label) {
          msg.findings.push({
            id: ev.tool?.tool_id || `f-${msg.findings.length}`,
            label: ev.label,
            finding: ev.finding || '已完成',
            isError: Boolean(ev.tool?.is_error),
          });
        } else if (ev.type === 'session_update' && ev.session_summary) {
          chat.sessionSummary = ev.session_summary;
        } else if (ev.type === 'citations_ready' && Array.isArray(ev.citations)) {
          msg.citations = ev.citations;
        } else if (ev.type === 'rich_cards_ready' && Array.isArray(ev.cards)) {
          msg.richCards = ev.cards;
        } else if (ev.type === 'assistant_delta' && typeof ev.text === 'string') {
          msg.text += ev.text;
        } else if (ev.type === 'assistant_replace' && typeof ev.text === 'string') {
          msg.text = ev.text;
        } else if (ev.type === 'turn_complete' && ev.response) {
          const data = ev.response;
          msg.id = data.turn_id || msg.id;
          msg.text = data.reply || msg.text;
          msg.blocked = Boolean(data.blocked);
          msg.insufficientEvidence = Boolean(data.insufficient_evidence);
          msg.citations = data.citations || msg.citations;
          msg.verification = data.verification || null;
          msg.pendingActions = data.pending_actions || [];
          msg.executedActions = data.executed_actions || [];
          msg.warnings = data.warnings || [];
          msg.durationMs = data.duration_ms || Date.now() - startedAt;
          msg.elapsedSec = msg.durationMs / 1000;
          if (Array.isArray(data.steps) && data.steps.length) {
            chat.steps = data.steps;
            msg.steps = data.steps;
          }
          if (data.session_summary) {
            chat.sessionSummary = data.session_summary;
          }
          if (ev.mock_db) {
            mockDb.value = ev.mock_db;
          }
          msg.streaming = false;
          msg.workflowExpanded = false;
          msg.followUps = deriveFollowUps(chat.sessionSummary, msg);
        } else if (ev.type === 'error') {
          msg.text = msg.text || `推演遇到异常：${ev.message || '请稍后重试。'}`;
          msg.streaming = false;
          msg.blocked = true;
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line.startsWith('data:')) continue;
          const payload = line.slice(5).trim();
          if (!payload) continue;
          try {
            handleEvent(JSON.parse(payload));
          } catch {
            /* ignore malformed keepalive */
          }
        }
      }
    } catch (err) {
      if (err?.name !== 'AbortError') {
        assistantMsg.value.text = `连接中断，请检查服务是否正常运行（${err.message}）。`;
        assistantMsg.value.blocked = true;
      }
    } finally {
      if (elapsedTimer) {
        clearInterval(elapsedTimer);
        elapsedTimer = null;
      }
      assistantMsg.value.streaming = false;
      activeAbortController = null;
      busy.value = false;
      await Promise.all([refreshMockDb(), syncConversationToBackend(chat)]);
    }
  }

  async function confirmAction(msgId, action) {
    const chat = activeChat.value;
    if (!chat) return;
    const r = await fetch(`/api/actions/${encodeURIComponent(action.action_id)}/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        confirmation_token: action.confirmation_token,
      }),
    });
    const data = await r.json();
    if (!r.ok) return;
    const msg = chat.messages.find((m) => m.id === msgId);
    if (msg?.pendingActions) {
      const target = msg.pendingActions.find((a) => a.action_id === action.action_id);
      if (target) {
        target.status = 'confirmed';
        target.receipt = data.receipt;
      }
      if (chat.steps[5]) {
        chat.steps[5] = { ...chat.steps[5], status: 'done', summary: '已确认并保存到本地模拟档案' };
      }
    }
    if (data.mock_db) mockDb.value = data.mock_db;
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    if (data.receipt?.table === 'profiles' && data.receipt?.record_id) {
      try {
        localStorage.setItem(STORAGE_KEY_PROFILE, data.receipt.record_id);
      } catch {
        /* ignore */
      }
    }
  }

  async function cancelAction(msgId, action) {
    const chat = activeChat.value;
    if (!chat) return;
    const r = await fetch(`/api/actions/${encodeURIComponent(action.action_id)}/cancel`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: chat.id }),
    });
    const data = await r.json();
    if (!r.ok) return;
    const msg = chat.messages.find((m) => m.id === msgId);
    if (msg?.pendingActions) {
      const target = msg.pendingActions.find((a) => a.action_id === action.action_id);
      if (target) target.status = 'cancelled';
    }
    if (data.session_summary) chat.sessionSummary = data.session_summary;
  }

  async function deleteMockDbItem(table, recordId) {
    const r = await fetch(`/api/mock-db/${encodeURIComponent(table)}/${encodeURIComponent(recordId)}`, {
      method: 'DELETE',
    });
    if (r.ok) {
      const data = await r.json();
      if (data.mock_db) mockDb.value = data.mock_db;
    }
  }

  async function resetMockDb() {
    const r = await fetch('/api/mock-db/reset', { method: 'POST' });
    if (r.ok) {
      const data = await r.json();
      if (data.mock_db) mockDb.value = data.mock_db;
    }
  }

  async function inspectCitation(chunkId) {
    try {
      const r = await fetch(`/api/knowledge/chunk/${encodeURIComponent(chunkId)}`);
      if (r.ok) inspectedCitation.value = await r.json();
    } catch {
      /* ignore */
    }
  }

  function encodeDocPath(filename) {
    return String(filename || '')
      .split('/')
      .map((seg) => encodeURIComponent(seg))
      .join('/');
  }

  async function apiJson(url, options = {}) {
    const r = await fetch(url, options);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) {
      throw new Error(data.detail || `请求失败 (${r.status})`);
    }
    return data;
  }

  // --- Direct Interactive Studio APIs ---
  async function calcNatalDirect(payload) {
    const chat = activeChat.value;
    const data = await apiJson('/api/tools/natal', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        ...payload,
      }),
    });
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    return data;
  }

  async function calcFortuneDirect(payload) {
    const chat = activeChat.value;
    const data = await apiJson('/api/tools/fortune', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        ...payload,
      }),
    });
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    return data;
  }

  async function queryAlmanacDirect(payload) {
    const chat = activeChat.value;
    const data = await apiJson('/api/tools/almanac', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        ...payload,
      }),
    });
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    return data;
  }

  async function fetchDailyDirect(targetDate = null) {
    const chat = activeChat.value;
    return await apiJson('/api/tools/daily', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        target_date: targetDate,
        use_demo_fallback: true,
      }),
    });
  }

  async function fetchWeeklyDirect(startDate = null) {
    const chat = activeChat.value;
    return await apiJson('/api/tools/weekly', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        start_date: startDate,
        use_demo_fallback: true,
      }),
    });
  }

  async function calcSynastryDirect(payload) {
    return await apiJson('/api/tools/synastry', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function castMeihuaDirect(payload) {
    return await apiJson('/api/tools/meihua', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function drawOracleDirect(payload = {}) {
    return await apiJson('/api/tools/oracle', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function activateProfile(profileId = null, useDemo = false) {
    const chat = activeChat.value;
    const data = await apiJson(`/api/sessions/${encodeURIComponent(chat.id)}/activate-profile`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ profile_id: profileId, use_demo: useDemo }),
    });
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    try {
      if (profileId) localStorage.setItem(STORAGE_KEY_PROFILE, profileId);
      else if (useDemo) localStorage.removeItem(STORAGE_KEY_PROFILE);
    } catch {
      /* ignore */
    }
    return data;
  }

  async function proposeWriteDirect(toolName, payload) {
    const chat = activeChat.value;
    const data = await apiJson('/api/actions/propose', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        tool_name: toolName,
        payload,
      }),
    });
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    return data.action;
  }

  async function confirmDirectAction(action) {
    const chat = activeChat.value;
    const data = await apiJson(`/api/actions/${encodeURIComponent(action.action_id)}/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        confirmation_token: action.confirmation_token,
      }),
    });
    if (data.mock_db) mockDb.value = data.mock_db;
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    if (data.receipt?.table === 'profiles' && data.receipt?.record_id) {
      try {
        localStorage.setItem(STORAGE_KEY_PROFILE, data.receipt.record_id);
      } catch {
        /* ignore */
      }
    }
    return data;
  }

  async function cancelDirectAction(action) {
    const chat = activeChat.value;
    const data = await apiJson(`/api/actions/${encodeURIComponent(action.action_id)}/cancel`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: chat.id }),
    });
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    return data;
  }

  // --- Knowledge Base CRUD & Live Hybrid Search APIs ---
  async function listKbDocs(system = null) {
    const qs = system ? `?system=${encodeURIComponent(system)}` : '';
    const data = await apiJson(`/api/knowledge/docs${qs}`);
    if (!system) kbDocCount.value = data.total_docs || 0;
    return data;
  }

  async function readKbDoc(system, filename) {
    return await apiJson(`/api/knowledge/docs/${encodeURIComponent(system)}/${encodeDocPath(filename)}`);
  }

  function _kbAdminHeaders(adminToken = '', withJson = false) {
    const h = {};
    if (withJson) h['Content-Type'] = 'application/json';
    const tok = (adminToken || sessionStorage.getItem('suanmin_admin_token_v1') || '').trim();
    if (tok) h['X-Admin-Token'] = tok;
    return h;
  }

  async function createKbDoc(payload, adminToken = '') {
    const data = await apiJson('/api/knowledge/docs', {
      method: 'POST',
      headers: _kbAdminHeaders(adminToken, true),
      body: JSON.stringify(payload),
    });
    await Promise.all([refreshKbCount(), refreshHealth()]);
    return data;
  }

  async function updateKbDoc(system, filename, content, adminToken = '') {
    const data = await apiJson(`/api/knowledge/docs/${encodeURIComponent(system)}/${encodeDocPath(filename)}`, {
      method: 'PUT',
      headers: _kbAdminHeaders(adminToken, true),
      body: JSON.stringify({ content }),
    });
    await refreshHealth();
    return data;
  }

  async function deleteKbDoc(system, filename, adminToken = '') {
    const data = await apiJson(`/api/knowledge/docs/${encodeURIComponent(system)}/${encodeDocPath(filename)}`, {
      method: 'DELETE',
      headers: _kbAdminHeaders(adminToken, false),
    });
    await Promise.all([refreshKbCount(), refreshHealth()]);
    return data;
  }

  async function searchKbDirect(payload) {
    return await apiJson('/api/knowledge/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async function reindexKb(adminToken = '') {
    const data = await apiJson('/api/knowledge/reindex', {
      method: 'POST',
      headers: _kbAdminHeaders(adminToken, false),
    });
    await Promise.all([refreshKbCount(), refreshHealth()]);
    return data;
  }

  function openKbDocument(system, filename, hash = '') {
    kbJumpTarget.value = { system: system || '', filename: filename || '', hash: hash || '', ts: Date.now() };
    inspectedCitation.value = null;
    activeView.value = 'knowledge';
  }

  return {
    conversations,
    activeChatId,
    activeChat,
    activeView,
    busy,
    showRightPanel,
    sidebarCollapsed,
    theme,
    toggleTheme,
    motionLevel,
    soundEnabled,
    toggleSound,
    persona,
    readingStyle,
    appProfiles,
    savedReports,
    bookmarks,
    solarTerm,
    showOnboarding,
    showGuideModal,
    homeGuideCollapsed,
    toggleHomeGuide,
    skipDailySeal,
    toggleSkipDailySeal,
    cursorVfxEnabled,
    toggleCursorVfx,
    openGuideModal,
    moods,
    cities,
    cityProvinces,
    messages,
    steps,
    sessionSummary,
    mockDb,
    providers,
    activeProviderId,
    health,
    backendWarming,
    backendReady,
    inspectedCitation,
    activeDbDrawer,
    showSettingsModal,
    kbDocCount,
    kbJumpTarget,
    init,
    refreshHealth,
    refreshMockDb,
    refreshAppData,
    refreshSolarTerm,
    saveAppProfile,
    setPrimaryAppProfile,
    activateAppProfile,
    deleteAppProfile,
    toggleBookmark,
    generateReportDirect,
    loadAppReport,
    deleteAppReport,
    exportAppBackup,
    importAppBackup,
    calcZiweiDirect,
    calibrateHourDirect,
    calibrateEventsDirect,
    scanAlmanacDirect,
    fetchCitationSnippet,
    saveProvider,
    testProvider,
    createNewChat,
    selectChat,
    removeChat,
    stopGeneration,
    sendMessage,
    confirmAction,
    cancelAction,
    deleteMockDbItem,
    resetMockDb,
    inspectCitation,
    openKbDocument,
    calcNatalDirect,
    calcFortuneDirect,
    queryAlmanacDirect,
    fetchDailyDirect,
    fetchWeeklyDirect,
    calcSynastryDirect,
    castMeihuaDirect,
    drawOracleDirect,
    activateProfile,
    refreshMoods,
    refreshCities,
    saveDailyMood,
    deleteDailyMood,
    proposeWriteDirect,
    confirmDirectAction,
    cancelDirectAction,
    listKbDocs,
    readKbDoc,
    createKbDoc,
    updateKbDoc,
    deleteKbDoc,
    searchKbDirect,
    reindexKb,
  };
});
