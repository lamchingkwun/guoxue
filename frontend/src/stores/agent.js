import { deviceOnly, workspaceKey, isStaticPagesWithoutBackend, getApiBase } from '../utils/api.js';
import { localDate, randomId, readSetting, writeSetting, countEvent, motionPreference, MOTION_PREFERENCE } from '../utils/preferences.js';
import { profileSummary, weeklyReport, localReport, listBookmarks, safeChats, validateBackup, mergeRecoverySnapshot, missingSnapshotRecords } from '../engine/records.js';
import { defineStore } from 'pinia';
import { ref, computed, watch } from 'vue';
import { setSoundEnabled, playGuqinPluck } from '../utils/vfx/soundscape.js';
import { loadSkipDailySeal, saveSkipDailySeal } from '../utils/psychology.js';
import staticCitiesData from '../data/cities.json';
import { boundaryCategory, boundaryFollowUp, isConversation, localDialogue, meetingAdvice, messageBody, recentDialogue, quickDialogue } from '../engine/dialogue.js';
import { adviceTopics, adviceAnswer, offlineAdvice } from '../engine/advice.js';
import {
  calcLocalSolarTerm, calcLocalBaziQuick, calcLocalDailyFate,
  calcLocalFortune,
  calcLocalAlmanac,
  scanLocalAlmanac30Days,
} from '../engine/localBaziEngine.js';
import {
  getChunkLocal,
  searchLocalKb,
  listLocalKbDocs, readLocalKbDoc,
  prefetchLocalKb,
} from '../engine/localKbEngine.js';
import {
  loadDirectLlmConfig,
  saveDirectLlmConfig,
  isDirectLlmReady,
  runDirectBrowserChat, routeKbSystem, sensitiveTopic, isEverydayStyleQuestion, offlineStyleAdvice,
} from '../engine/directLlmClient.js';

const STORAGE_KEY_CHATS = workspaceKey('suanmin_chats_v1');
const STORAGE_KEY_PROFILE = workspaceKey('suanmin_active_profile_v1');
const STORAGE_KEY_PERSONA = 'suanmin_persona_v2';
const STORAGE_KEY_ONBOARD = 'suanmin_onboarding_done_v2';
const STORAGE_KEY_THEME = 'suanmin_theme_v1';
const STORAGE_KEY_VAULT = workspaceKey('suanmin_vault_v1');
const STORAGE_KEY_GUIDE_COLLAPSED = 'suanmin_guide_collapsed_v1';
const STORAGE_KEY_SOUND = 'suanmin_sound_enabled_v1';
const STORAGE_KEY_CURSOR_VFX = 'suanmin_cursor_vfx_v1';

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
  return 'light';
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
  return 'chat-' + randomId();
}

function deriveFollowUps(summary, lastMsg) {
  if (!lastMsg || lastMsg.blocked || lastMsg.conversational || lastMsg.insufficientEvidence) return [];
  const findingsText = (lastMsg.findings || []).map((f) => f.label).join(' ');
  const list = [];
  if (summary?.has_profile) {
    if (!findingsText.includes('大运')) {
      list.push('结合刚才的命盘，看看今年的大运和流年');
    }
    if (!findingsText.includes('黄历')) {
      list.push('结合刚才的命盘，看看明天签约的黄历讲究');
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

function loadCachedVaultHydration() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_VAULT);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed && parsed.schema === 'suanmin_v2_backup') return parsed;
  } catch {
    /* ignore */
  }
  return null;
}

const _hydratedVault = typeof window !== 'undefined' ? loadCachedVaultHydration() : null;

export const useAgentStore = defineStore('agent', () => {
  const initialized = ref(false);
  const pendingDraft = ref('');
  const unlinkedChat = ref(null);
  const deviceMode = deviceOnly();
  const storageNotice = ref('');
  const selectedId = ref(readSetting(STORAGE_KEY_PROFILE));
  function changeStorageMode(desired) {
    if (!desired && isStaticPagesWithoutBackend()) {
      storageNotice.value = '请先在设置的高级连接中填写应用服务地址。';
      return;
    }
    if (busy.value || !window.confirm(desired ? '切到独立的本机档案并重新加载？远端记录会保留。' :
      '连接 ' + (getApiBase() || location.origin) + ' 并重新加载？此模式的档案和对话会保存在该服务。')) return;
    if (writeSetting('suanmin_device_only', desired ? '1' : '0')) window.location.reload();
    else storageNotice.value = '浏览器禁止保存偏好。';
  }
  const savedChats = deviceMode && _hydratedVault?.conversations?.length ? _hydratedVault.conversations : loadSavedChats();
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
  const motionLevel = ref(motionPreference());
  const soundEnabled = ref(loadInitialSound());
  setSoundEnabled(soundEnabled.value);
  const persona = ref(readSetting(STORAGE_KEY_PERSONA) || 'companion'); // 'companion' | 'scholar' | 'advisor'
  const readingStyle = computed({
    get: () => persona.value,
    set: (v) => {
      persona.value = v;
    },
  });

  // V2 Permanent SQLite App State (0ms Sync Hydration from local vault + static local engines)
  const appProfiles = ref(_hydratedVault?.profiles || []);
  const savedReports = ref(_hydratedVault?.reports || []);
  const bookmarks = ref(deviceMode ? listBookmarks(conversations.value) : []);
  const solarTerm = ref(calcLocalSolarTerm());
  const directLlmConfig = ref(loadDirectLlmConfig());
  const isDirectAiActive = computed(() => isDirectLlmReady(directLlmConfig.value));

  function updateDirectLlmConfig(nextCfg) {
    directLlmConfig.value = saveDirectLlmConfig(nextCfg);
    return directLlmConfig.value;
  }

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
        return localStorage.getItem(STORAGE_KEY_CURSOR_VFX) === '1';
      } catch {
        return true;
      }
    })(),
  );
  const moods = ref(deviceMode ? _hydratedVault?.moods || [] : []);
  const cities = ref(staticCitiesData.cities || []);
  const cityProvinces = ref(staticCitiesData.provinces || []);

  function toggleSkipDailySeal() {
    skipDailySeal.value = !skipDailySeal.value;
    saveSkipDailySeal(skipDailySeal.value);
  }

  function toggleCursorVfx() {
    cursorVfxEnabled.value = !cursorVfxEnabled.value;
    try {
      localStorage.setItem(STORAGE_KEY_CURSOR_VFX, cursorVfxEnabled.value ? '1' : '0');
    } catch (error) {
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

  const noSpace = '浏览器未能保存记录，请导出备份并检查剩余空间。';
  function persistDevice(changes = {}) {
    const snapshot = {
      schema: 'suanmin_v2_backup', exported_at: new Date().toISOString(),
      profiles: appProfiles.value, reports: savedReports.value,
      conversations: safeChats(conversations.value), moods: moods.value, ...changes,
    };
    if (!writeSetting(STORAGE_KEY_VAULT, JSON.stringify(snapshot))) {
      storageNotice.value = noSpace;
      throw new Error(noSpace);
    }
  }

  watch(conversations, (list) => {
    if (busy.value) return;
    if (deviceMode) {
      bookmarks.value = listBookmarks(list);
      try { persistDevice(); } catch { /* persistent banner */ }
    } else if (!writeSetting(STORAGE_KEY_CHATS, JSON.stringify(safeChats(list)))) {
      storageNotice.value = noSpace;
    }
  }, { deep: true });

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

  watch(motionLevel, (v, previous) => {
    if (previous !== undefined) writeSetting(MOTION_PREFERENCE, v);
    if (typeof document !== 'undefined') document.documentElement.dataset.motion = v;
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
  const connectionFailed = ref(false);
  let bootPromise = null;
  const citationCache = new Map();

  const inspectedCitation = ref(null);
  const activeDbDrawer = ref(null); // 'profiles' | 'divination_records' | 'almanac_reminders' | null
  const showSettingsModal = ref(false);
  const kbDocCount = ref(50);
  const kbJumpTarget = ref(null);

  let activeAbortController = null;
  let elapsedTimer = null;

  const activeChat = computed(
    () => conversations.value.find((c) => c.id === activeChatId.value) || conversations.value[0],
  );
  const messages = computed(() => activeChat.value?.messages || []);
  const steps = computed(() => activeChat.value?.steps || createInitialSteps());
  const sessionSummary = computed(() => activeChat.value?.sessionSummary || null);

  let snapshotVersion = 0;
  const recoveryAvailable = ref(false);
  function writeRecoverySnapshot(changes, removed) {
    const previous = loadCachedVaultHydration();
    if (removed && previous) {
      previous[removed.group] = (previous[removed.group] || []).filter(row => row.id !== removed.id);
    }
    const snapshot = mergeRecoverySnapshot(previous, {
      schema: 'suanmin_v2_backup', exported_at: new Date().toISOString(), ...changes,
    });
    if (!writeSetting(STORAGE_KEY_VAULT, JSON.stringify(snapshot))) storageNotice.value = noSpace;
  }

  function removeFromRecoverySnapshot(group, id) {
    if (deviceMode) return;
    ++snapshotVersion; // A response started before deletion must not restore the deleted row.
    writeRecoverySnapshot({}, {group, id});
  }

  async function persistVaultSnapshot() {
    if (deviceMode) return persistDevice();
    const version = ++snapshotVersion;
    try {
      const data = await apiJson('/api/app/backup/export');
      if (version === snapshotVersion && data.schema === 'suanmin_v2_backup') writeRecoverySnapshot(data);
    } catch {
      if (version === snapshotVersion) storageNotice.value = '本机备份未更新，请在个人中心重新导出。';
    }
  }

  function restoreDeviceProfile() {
    const current = appProfiles.value.find(p => p.id === selectedId.value) ||
      appProfiles.value.find(p => p.is_primary) || appProfiles.value[0];
    if (current && activeChat.value) {
      activeChat.value.sessionSummary = profileSummary(current);
      selectedId.value = current.id;
    }
  }

  function applyRemoteConversations(remote = []) {
    if (!remote.length) return;
    const keep = c => c.messages.length > 0 || (activeView.value === 'chat' && c.id === activeChatId.value);
    const existingIds = new Set(conversations.value.filter(keep).map(c => c.id));
    const merged = conversations.value.filter(keep);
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
            conversational: Boolean(m.conversational),
            adviceTopics: Array.isArray(m.adviceTopics) ? m.adviceTopics : [],
            local: Boolean(m.local),
            blocked: Boolean(m.blocked),
            boundary: m.boundary || null,
            bookmarked: Boolean(m.bookmarked),
            citations: m.citations || [],
            richCards: m.richCards || [],
            findings: m.findings || [],
            steps: m.steps || createInitialSteps(),
            pendingActions: m.pendingActions || [],
            executedActions: m.executedActions || [],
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

  function init() {
    if (!bootPromise) bootPromise = bootstrap().finally(() => { bootPromise = null; });
    return bootPromise;
  }

  async function loadBootstrap() {
    // A sleeping service can take longer than the first request. Only retry
    // a transient failure of this read, never a save or a client error.
    const timeouts = [12000, 30000];
    for (const [attempt, timeout] of timeouts.entries()) {
      try {
        const response = await fetch('/api/bootstrap', {signal: AbortSignal.timeout(timeout), cache:'no-store'});
        if (response.ok) {
          const data = await response.json();
          return data?.health?.ok ? data : null;
        }
        if (![502,503,504].includes(response.status)) return null;
      } catch (error) {
        if (error instanceof SyntaxError) return null;
      }
      if (!navigator.onLine || attempt + 1 === timeouts.length) break;
      await new Promise(resolve => setTimeout(resolve, 750));
    }
    return null;
  }

  async function bootstrap() {
    const originalChat = activeChatId.value;
    if (deviceMode) {
      restoreDeviceProfile();
      return;
    }
    let warmTimer = null;
    if (typeof window !== 'undefined' && !isDirectAiActive.value) {
      warmTimer = setTimeout(() => {
        if (!backendReady.value) backendWarming.value = true;
      }, 2500);
    }

    const data = await loadBootstrap();
    clearTimeout(warmTimer);
    backendWarming.value = false;
    connectionFailed.value = !data;
    backendReady.value = Boolean(data);
    if (!data) return;
    health.value = data.health;
    if (data.solar_term) solarTerm.value = data.solar_term;
    if (Array.isArray(data.providers)) {
      providers.value = data.providers;
      if (!activeProviderId.value) activeProviderId.value = data.defaultProviderId || 'env-default';
    }
    if (data.mock_db) mockDb.value = data.mock_db;
    if (Array.isArray(data.moods)) moods.value = data.moods;
    if (typeof data.kb_total_docs === 'number' && data.kb_total_docs > 0) kbDocCount.value = data.kb_total_docs;
    if (Array.isArray(data.profiles)) appProfiles.value = data.profiles;
    if (Array.isArray(data.reports)) savedReports.value = data.reports;
    if (Array.isArray(data.bookmarks)) bookmarks.value = data.bookmarks;
    if (Array.isArray(data.conversations)) applyRemoteConversations(data.conversations);
    // Bootstrap sends the most recent 30 conversations. Use a full snapshot
    // before treating an older conversation as missing from the service.
    const groups = ['profiles', 'reports', 'moods'];
    if (data.conversations?.length < 30) groups.push('conversations');
    const cached = loadCachedVaultHydration();
    recoveryAvailable.value = missingSnapshotRecords(cached, data, groups);
    if (data.profiles?.length) writeRecoverySnapshot({profiles: data.profiles});
    if (!cached || recoveryAvailable.value) void persistVaultSnapshot();

    if (activeChatId.value !== originalChat && activeView.value === 'chat') return;
    if (appProfiles.value.length > 0) {
      const rememberedId = readSetting(STORAGE_KEY_PROFILE);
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
        const rememberedId = readSetting(STORAGE_KEY_PROFILE);
        const target = savedProfiles.find((p) => p.id === rememberedId) || savedProfiles[0];
        if (target) {
          await activateProfile(target.id, false).catch(() => {});
        }
      }
    }
  }

  async function refreshSolarTerm() {
    if (deviceMode) return;
    try {
      const r = await fetch('/api/tools/solar-term');
      if (r.ok) solarTerm.value = await r.json();
    } catch {
      /* ignore */
    }
  }

  async function refreshAppData() {
    if (deviceMode) return;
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
    if (deviceMode) return;
    const data = await apiJson('/api/app/conversations');
    const remoteIds = new Set(data.conversations.map(c => c.id));
    if (!remoteIds.size) return;
    conversations.value = conversations.value.filter(c => !remoteIds.has(c.id));
    applyRemoteConversations(data.conversations);
  }

  async function syncConversationToBackend(chat) {
    if (!chat || !chat.messages?.length || !conversations.value.includes(chat)) return;
    if (deviceMode) {
      try { persistDevice(); } catch { /* persistent banner */ }
      return;
    }
    try {
      const saved = await fetch('/api/app/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: chat.id,
          title: chat.title,
          updatedAt: chat.updatedAt,
          sessionSummary: chat.sessionSummary,
          messages: chat.messages.map((m) => ({
            id: m.id,
            role: m.role,
            text: m.text || '',
            conversational: Boolean(m.conversational),
            adviceTopics: m.adviceTopics || [],
            local: Boolean(m.local),
            blocked: Boolean(m.blocked),
            boundary: m.boundary || null,
            bookmarked: Boolean(m.bookmarked),
            citations: m.citations || [],
            richCards: m.richCards || [],
            findings: m.findings || [],
            durationMs: m.durationMs || 0,
          })),
        }),
      });
      if (!saved.ok) throw new Error();
      writeRecoverySnapshot({conversations: safeChats([chat])});
      persistVaultSnapshot();
    } catch {
      storageNotice.value = '对话尚未同步，已尝试保留本机副本。请检查服务后重试。';
    }
  }

  async function saveAppProfile(payload) {
    if (deviceMode) {
      if (payload.use_true_solar_time || payload.dst_adjust) throw new Error('时间校正需要连接完整服务。');
      const chart = calcLocalBaziQuick(payload);
      const prev = appProfiles.value.find(p => p.id === payload.id);
      const now = new Date().toISOString();
      const profile = { ...payload, id: prev?.id || 'p-' + randomId(),
        created_at: prev?.created_at || now, updated_at: now,
        is_primary: !appProfiles.value.length || Boolean(payload.is_primary || prev?.is_primary),
        bazi_summary: Object.values(chart.bazi).map(p => p || '未知').join(' ') };
      const profiles = [profile, ...appProfiles.value.filter(p => p.id !== profile.id)
        .map(p => profile.is_primary ? { ...p, is_primary: false } : p)];
      persistDevice({ profiles });
      appProfiles.value = profiles;
      if (selectedId.value === profile.id) restoreDeviceProfile();
      countEvent('save');
      return profile;
    }
    const data = await apiJson('/api/app/profiles', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    appProfiles.value = data.profiles || [];
    writeRecoverySnapshot({profiles: appProfiles.value});
    try {
      localStorage.setItem(STORAGE_KEY_ONBOARD, '1');
    } catch {
      /* ignore */
    }
    showOnboarding.value = false;
    countEvent('save');
    persistVaultSnapshot();
    return data.profile;
  }

  async function setPrimaryAppProfile(profileId) {
    // Optimistic UI: 0ms switch primary flag immediately, rollback on server error
    const prev = appProfiles.value.map((p) => ({ ...p }));
    appProfiles.value = appProfiles.value.map((p) => ({ ...p, is_primary: p.id === profileId }));
    try {
      if (deviceMode) {
        persistDevice();
        return appProfiles.value.find(p => p.id === profileId);
      }
      const data = await apiJson(`/api/app/profiles/${encodeURIComponent(profileId)}/primary`, {
        method: 'POST',
      });
      appProfiles.value = data.profiles || appProfiles.value;
      persistVaultSnapshot();
      return data.profile;
    } catch (err) {
      appProfiles.value = prev;
      throw err;
    }
  }

  async function activateAppProfile(profileId) {
    const chat = activeChat.value;
    const profile = appProfiles.value.find(p => p.id === profileId);
    if (deviceMode && !profile) throw new Error('找不到该档案。');
    const data = deviceMode ? { session_summary: profileSummary(profile) } : await apiJson(
      `/api/app/profiles/${encodeURIComponent(profileId)}/activate?session_id=${encodeURIComponent(chat.id)}`,
      { method: 'POST' },
    );
    if (data.session_summary) chat.sessionSummary = data.session_summary;
    if (unlinkedChat.value === chat.id) unlinkedChat.value = null;
    selectedId.value = profileId;
    try {
      localStorage.setItem(STORAGE_KEY_PROFILE, profileId);
    } catch {
      /* ignore */
    }
    return data;
  }

  async function deleteAppProfile(profileId) {
    if (!window.confirm('删除这份档案？已保存的报告、历史排盘与对话需单独删除。')) return;
    const profiles = deviceMode ? appProfiles.value.filter(p => p.id !== profileId).map(p => ({ ...p })) :
      (await apiJson('/api/app/profiles/' + encodeURIComponent(profileId), {method:'DELETE'})).profiles;
    if (deviceMode) {
      if (profiles.length && !profiles.some(p => p.is_primary)) profiles[0].is_primary = true;
      persistDevice({ profiles });
    }
    appProfiles.value = profiles;
    removeFromRecoverySnapshot('profiles', profileId);
    if (selectedId.value === profileId) {
      writeSetting(STORAGE_KEY_PROFILE, null);
      selectedId.value = '';
      activeChat.value.sessionSummary = null;
      if (profiles.length) await activateAppProfile((profiles.find(p => p.is_primary) || profiles[0]).id);
    }
    await persistVaultSnapshot();
  }

  async function toggleBookmark(msgId, nextState) {
    // Optimistic UI: flip bookmark icon at 0ms immediately
    const prevStates = [];
    for (const c of conversations.value) {
      const m = c.messages?.find((x) => x.id === msgId);
      if (m) {
        prevStates.push([m, Boolean(m.bookmarked)]);
        m.bookmarked = Boolean(nextState);
      }
    }
    try {
      if (deviceMode) {
        persistDevice();
        bookmarks.value = listBookmarks(conversations.value);
        return;
      }
      if (activeChat.value?.messages?.some((m) => m.id === msgId)) {
        await syncConversationToBackend(activeChat.value);
      }
      const data = await apiJson(`/api/app/messages/${encodeURIComponent(msgId)}/bookmark`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bookmarked: Boolean(nextState) }),
      });
      bookmarks.value = data.bookmarks || [];
      persistVaultSnapshot();
    } catch (err) {
      for (const [m, prevVal] of prevStates) m.bookmarked = prevVal;
      throw err;
    }
  }

  async function generateReportDirect(payload) {
    if (deviceMode) {
      const report = localReport(payload);
      const reports = [report, ...savedReports.value];
      persistDevice({ reports });
      savedReports.value = reports;
      countEvent('report');
      return report;
    }
    const data = await apiJson('/api/tools/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    savedReports.value = data.reports || [];
    if (data.report?.id) writeRecoverySnapshot({reports: [data.report]});
    persistVaultSnapshot();
    countEvent('report');
    return data.report;
  }

  async function loadAppReport(reportId) {
    if (deviceMode) {
      const saved = savedReports.value.find(r => r.id === reportId);
      if (!saved) throw new Error('未找到报告，请检查备份。');
      return saved;
    }
    const data = await apiJson(`/api/app/reports/${encodeURIComponent(reportId)}`);
    return data.report;
  }

  async function deleteAppReport(reportId) {
    if (!window.confirm('删除这份报告？此操作无法撤销。')) return;
    if (deviceMode) {
      const reports = savedReports.value.filter(r => r.id !== reportId);
      persistDevice({ reports });
      savedReports.value = reports;
      return;
    }
    const data = await apiJson(`/api/app/reports/${encodeURIComponent(reportId)}`, {
      method: 'DELETE',
    });
    savedReports.value = data.reports || [];
    removeFromRecoverySnapshot('reports', reportId);
    await persistVaultSnapshot();
  }

  async function exportAppBackup() {
    if (deviceMode) return { schema: 'suanmin_v2_backup', exported_at: new Date().toISOString(),
      profiles: appProfiles.value, reports: savedReports.value, conversations: safeChats(conversations.value), moods: moods.value };
    return await apiJson('/api/app/backup/export');
  }

  async function importAppBackup(jsonObj) {
    validateBackup(jsonObj);
    if (deviceMode) {
      const merged = (list, incoming) => [...new Map([...list, ...incoming].map(r => [r.id, r])).values()];
      const profiles = merged(appProfiles.value, jsonObj.profiles);
      const primary = jsonObj.profiles.find(p => p.is_primary) || profiles.find(p => p.is_primary) || profiles[0];
      const changes = {
        profiles: profiles.map(p => ({ ...p, is_primary: p.id === primary?.id })),
        reports: merged(savedReports.value, jsonObj.reports),
        conversations: merged(safeChats(conversations.value), safeChats(jsonObj.conversations)),
        moods: merged(moods.value, Array.isArray(jsonObj.moods) ? jsonObj.moods : []),
      };
      persistDevice(changes);
      appProfiles.value = changes.profiles;
      savedReports.value = changes.reports;
      moods.value = changes.moods;
      if (changes.conversations.length) {
        conversations.value = changes.conversations.map(c => ({ ...c, steps: createInitialSteps() }));
        activeChatId.value = conversations.value[0].id;
      }
      restoreDeviceProfile();
      return { imported: { profiles: jsonObj.profiles.length, reports: jsonObj.reports.length, conversations: jsonObj.conversations.length } };
    }
    const data = await apiJson('/api/app/backup/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(jsonObj),
    });
    appProfiles.value = data.profiles || [];
    savedReports.value = data.reports || [];
    await loadAppConversations();
    await Promise.all([refreshAppData(),refreshMoods()]);
    await persistVaultSnapshot();
    recoveryAvailable.value = missingSnapshotRecords(loadCachedVaultHydration(), {
      profiles: appProfiles.value, reports: savedReports.value, moods: moods.value,
    });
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
    if (deviceMode) return;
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
    if (deviceMode) return;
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
    // Optimistic UI: insert immediately at 0ms
    const prev = [...moods.value];
    const optimisticItem = {
      id: `opt-${Date.now()}`,
      target_date: payload.target_date,
      mood: payload.mood,
      note: payload.note || '',
      ten_god: payload.ten_god || '',
      profile_label: payload.profile_label || '',
      created_at: new Date().toISOString(),
    };
    moods.value = [optimisticItem, ...moods.value.filter((x) => x.target_date !== payload.target_date)];
    try {
      if (deviceMode) { persistDevice(); return optimisticItem; }
      const data = await apiJson('/api/moods', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      moods.value = data.moods || moods.value;
      writeRecoverySnapshot({moods: moods.value});
      persistVaultSnapshot();
      return data.item || optimisticItem;
    } catch (err) {
      moods.value = prev;
      throw err;
    }
  }

  async function deleteDailyMood(recordId) {
    const prev = [...moods.value];
    moods.value = moods.value.filter((m) => m.id !== recordId);
    try {
      if (deviceMode) { persistDevice(); return; }
      const data = await apiJson(`/api/moods/${encodeURIComponent(recordId)}`, { method: 'DELETE' });
      moods.value = data.moods || moods.value;
      removeFromRecoverySnapshot('moods', recordId);
      persistVaultSnapshot();
    } catch (err) {
      moods.value = prev;
      throw err;
    }
  }

  async function refreshKbCount() {
    if (deviceMode) return;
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
    if (deviceMode) return;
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
    // Scan the next 30 days in the browser.
    try {
      const baziPillars = payload?.use_session_bazi ? activeChat.value?.sessionSummary?.bazi_summary?.pillars || null : null;
      return scanLocalAlmanac30Days({
        start_date: payload.start_date,
        days: payload.days || 30,
        activity: payload.activity || '签约',
        bazi_pillars: baziPillars,
      });
    } catch {
      return await apiJson('/api/tools/almanac-scan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: activeChat.value?.id || null,
          ...payload,
        }),
      });
    }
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
    // Local-First <1ms lookup from 668-chunk static KB index
    const localHit = await getChunkLocal(chunkId);
    if (localHit) {
      citationCache.set(chunkId, localHit);
      return localHit;
    }
    try {
      const data = await apiJson(`/api/knowledge/chunk/${encodeURIComponent(chunkId)}`);
      citationCache.set(chunkId, data);
      return data;
    } catch {
      return null;
    }
  }

  async function refreshMockDb() {
    if (deviceMode) return;
    try {
      const r = await fetch('/api/mock-db');
      if (r.ok) mockDb.value = await r.json();
    } catch {
      /* ignore */
    }
  }

  async function refreshProviders() {
    if (deviceMode) return;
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

  function createNewChat({ reuseProfile = true } = {}) {
    if (busy.value) stopGeneration();
    if (reuseProfile) unlinkedChat.value = null;
    const selected = reuseProfile && (appProfiles.value.find(p => p.id === selectedId.value) || appProfiles.value.find(p => p.is_primary));
    const existingEmpty = conversations.value.find((c) => c.messages.length === 0 && (reuseProfile || !c.sessionSummary));
    if (existingEmpty) {
      activeChatId.value = existingEmpty.id;
      if (!reuseProfile) unlinkedChat.value = existingEmpty.id;
      if (selected) activateAppProfile(selected.id).catch(() => { storageNotice.value = '请重新选择档案。'; });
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
    if (!reuseProfile) unlinkedChat.value = id;
    if (selected) activateAppProfile(selected.id).catch(() => { storageNotice.value = '请重新选择档案。'; });
    activeView.value = 'chat';
  }

  function selectChat(id) {
    if (busy.value) stopGeneration();
    activeChatId.value = id;
    activeView.value = 'chat';
  }

  async function removeChat(id) {
    if (!window.confirm('删除此对话及其中的收藏？无法撤销。')) return;
    if (activeChatId.value === id && busy.value) stopGeneration();
    if (!deviceMode) await apiJson('/api/app/conversations/' + encodeURIComponent(id), {method: 'DELETE'});
    conversations.value = conversations.value.filter((c) => c.id !== id);
    removeFromRecoverySnapshot('conversations', id);
    persistVaultSnapshot();
    bookmarks.value = bookmarks.value.filter(b => b.conversation_id !== id);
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

  async function sendMessage(text, reading = null) {
    const cleaned = messageBody(String(text || '').trim());
    if (!cleaned || busy.value) return;
    activeView.value = 'chat';

    const chat = activeChat.value;
    if (!chat) return;

    const history = chat.messages.slice(-8);
    const safety = sensitiveTopic(cleaned);
    const topics = safety ? [] : adviceTopics(reading?.question || cleaned, history);
    const boundary = !topics.length && !safety && !reading && boundaryFollowUp(cleaned, history);
    const simple = !topics.length && !reading && quickDialogue(cleaned, history, deviceMode);
    const plain = !reading && (topics.length || (!isEverydayStyleQuestion(cleaned) && isConversation(cleaned, history)));
    if (chat.messages.length === 0) {
      chat.title = cleaned.slice(0, 18) + (cleaned.length > 18 ? '…' : '');
    }
    chat.updatedAt = Date.now();
    chat.steps = createInitialSteps();
    chat.steps[0].status = 'running';
    chat.steps[0].summary = '正在核对问题与基础信息…';

    chat.messages.push({
      id: 'u-' + randomId(),
      role: 'user',
      text: cleaned,
    });

    const startedAt = Date.now();
    const assistantMsg = ref({
      id: 'a-' + randomId(),
      role: 'assistant',
      text: '',
      streaming: true,
      interrupted: false,
      blocked: false,
      conversational: Boolean(plain || safety || boundary || simple),
      adviceTopics: topics,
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
    countEvent('question');
    const controller = new AbortController();
    activeAbortController = controller;
    let timeout = false;
    const arm = () => setTimeout(() => { timeout = true; controller.abort(); },
      reading && isDirectAiActive.value ? 25000 : 95000);
    let deadline = arm();
    function progress() { clearTimeout(deadline); deadline = arm(); }
    elapsedTimer = setInterval(() => {
      assistantMsg.value.elapsedSec = (Date.now() - startedAt) / 1000;
    }, 100);

    try {
      if (safety || boundary || simple || (deviceMode && !isDirectAiActive.value)) {
        const msg = assistantMsg.value;
        msg.local = true;
        msg.workflowExpanded = false;
        msg.steps = [];
        chat.steps = createInitialSteps();
        if (safety) {
          msg.text = safety;
          msg.blocked = true;
          msg.boundary = boundaryCategory(cleaned);
          return;
        }
        if (boundary) {
          msg.text = boundary.reply;
          msg.boundary = boundary.boundary;
          msg.blocked = boundary.blocked;
          return;
        }
        if (simple) { msg.text = simple; return; }
        if (topics.length) {
          msg.text = adviceAnswer(offlineAdvice(cleaned, topics, history, reading), topics);
          return;
        }
        if (reading) {
          const { localReading } = await import('../engine/divinationReading.js');
          msg.text = localReading(reading);
          return;
        }
        if (isEverydayStyleQuestion(cleaned)) {
          msg.text = offlineStyleAdvice();
          msg.insufficientEvidence = false;
          return;
        }
        if (plain) {
          msg.text = localDialogue(cleaned, history);
          return;
        }
        const res = await searchLocalKb({ system: routeKbSystem(cleaned), query: cleaned, top_k: 3 });
        if (controller.signal.aborted) return;
        const pillars = chat.sessionSummary?.bazi_summary?.pillars;
        const intro = pillars ? '当前四柱为 ' + Object.values(pillars).filter(Boolean).join(' · ') + '。\n\n' : '';
        msg.citations = res?.insufficient_evidence ? [] : res?.chunks || [];
        msg.text = intro + (msg.citations.length ?
          '以下是本机资料中的相关段落，点击来源可读上下文。\n\n' + msg.citations.map(c =>
            '**' + c.book + '** [' + c.chunk_id + ']\n\n' + c.excerpt.replace(/[#*|>]/g,' ').replace(/\s+/g,' ').slice(0,155) + '…').join('\n\n') :
          '暂时没找到匹配资料。可以换一个词，如“十神”或“塔罗牌阵”。');
        msg.insufficientEvidence = !msg.citations.length;
        return;
      }
      // Direct requests use the provider selected in this browser.
      if (isDirectLlmReady(directLlmConfig.value)) {
        await runDirectBrowserChat({
          config: directLlmConfig.value,
          message: cleaned,
          reading,
          history,
          sessionSummary: chat.sessionSummary,
          persona: persona.value,
          signal: controller.signal,
          onEvent: (ev) => {
            if (controller.signal.aborted) return;
            progress();
            assistantMsg.value.direct = true;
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
                id: `df-${msg.findings.length}`,
                label: ev.label,
                finding: ev.finding || '已完成',
                isError: false,
              });
            } else if (ev.type === 'citations_ready' && Array.isArray(ev.citations)) {
              msg.citations = ev.citations;
            } else if (ev.type === 'assistant_delta' && typeof ev.text === 'string') {
              msg.text += ev.text;
            } else if (ev.type === 'turn_complete' && ev.response) {
              const data = ev.response;
              msg.id = data.turn_id || msg.id;
              msg.text = data.reply || msg.text;
              msg.local = Boolean(data.local);
              msg.conversational = Boolean(data.conversational);
              msg.adviceTopics = data.advice_topics || [];
              msg.boundary = data.boundary || null;
              msg.blocked = Boolean(data.blocked);
              msg.citations = data.citations || msg.citations;
              msg.verification = data.verification || null;
              msg.durationMs = data.duration_ms || Date.now() - startedAt;
              msg.elapsedSec = msg.durationMs / 1000;
              if (Array.isArray(data.steps) && data.steps.length) {
                chat.steps = data.steps;
                msg.steps = data.steps;
              }
              msg.streaming = false;
              msg.workflowExpanded = false;
              msg.followUps = reading ? [] : deriveFollowUps(chat.sessionSummary, msg);
            }
          },
        });
        return;
      }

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
        signal: controller.signal,
      });

      if (!response.ok || !response.body) {
        throw new Error(`服务响应异常 (${response.status})`);
      }

      const reader = response.body.getReader();
      let completed = false;
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      const handleEvent = (ev) => {
        if (controller.signal.aborted) return;
        progress();
        if (ev?.type === 'turn_complete') completed = true;
        if (!ev || typeof ev !== 'object') return;
        const msg = assistantMsg.value;

        if (ev.type === 'conversation_start') {
          msg.conversational = true;
        } else if (ev.type === 'step_update' && ev.step) {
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
          if (reading && data.timed_out) {
            timeout = true;
            msg.failed = true;
            msg.text = '';
            return;
          }
          msg.id = data.turn_id || msg.id;
          msg.text = data.reply || msg.text;
          msg.blocked = Boolean(data.blocked);
          msg.boundary = data.block_reason || null;
          msg.conversational = Boolean(data.conversational || data.blocked);
          if (data.chat_fallback) {
            msg.local = true;
            msg.unanswered = !data.has_local_answer;
            msg.retryable = data.chat_fallback !== 'offline';
            if (data.has_local_answer) msg.error = ({
              offline:'离线参考', timeout:'模型超时 · 离线参考', empty:'模型没有返回正文 · 离线参考',
              unavailable:'模型暂不可用 · 离线参考', invalid:'模型回复未通过核对 · 离线参考',
            })[data.chat_fallback];
          }
          if (data.timed_out) msg.retryable = true;
          msg.adviceTopics = data.advice_topics || [];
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
          msg.followUps = reading ? [] : deriveFollowUps(chat.sessionSummary, msg);
        } else if (ev.type === 'error') {
          msg.failed = true;
          msg.streaming = false;
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        buffer += done ? decoder.decode() + '\n' : decoder.decode(value, { stream: true });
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
        if (done || completed || assistantMsg.value.failed) break;
      }
      if (!completed || assistantMsg.value.failed) throw new Error('Incomplete response');
    } catch (error) {
      const msg = assistantMsg.value;
      if (topics.length && !msg.interrupted && !msg.blocked && !msg.text) {
        msg.local = true;
        msg.failed = false;
        msg.text = adviceAnswer(offlineAdvice(cleaned, topics, history, reading), topics);
        msg.citations = [];
        msg.verification = null;
        msg.steps = [];
        chat.steps = createInitialSteps();
      } else if (reading && !msg.interrupted && !msg.blocked && !msg.text) {
        const { localReading } = await import('../engine/divinationReading.js');
        msg.local = true;
        msg.failed = false;
        msg.text = (timeout ? '等待超时' : '连接中断') + '，以下为本机解读。\n\n' + localReading(reading);
        msg.citations = [];
        msg.verification = null;
        msg.steps = [];
        chat.steps = createInitialSteps();
      } else if (!msg.interrupted) {
        const status = Number(String(error?.message || '').match(/\((\d{3})\)/)?.[1]);
        msg.error = timeout ? '等待时间过长，已停止请求。' : status === 429 ? '请求较多，请稍后重试。' :
          status >= 500 ? '服务暂时不可用，请稍后重试。' : '未收到完整回答，请检查连接后重试。';
        msg.retryable = Boolean(status === 429 || status >= 500 || timeout || !status);
        const offline = !msg.text && meetingAdvice(cleaned, recentDialogue(history, cleaned));
        msg.failed = !offline;
        msg.unanswered = !offline;
        if (offline) {
          msg.text = offline;
          msg.local = true;
          msg.error = (timeout ? '等待超时' : '连接中断') + ' · 离线参考';
        } else if (!msg.text) msg.text = msg.error;
        countEvent('failure');
      }
    } finally {
      clearTimeout(deadline);
      assistantMsg.value.streaming = false;
      assistantMsg.value.workflowExpanded = false;
      if (activeAbortController === controller) {
        clearInterval(elapsedTimer);
        elapsedTimer = null;
        activeAbortController = null;
        busy.value = false;
      }
      if (!controller.signal.aborted || !busy.value) {
        await Promise.all([refreshMockDb(), syncConversationToBackend(chat)]);
      }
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
    if (!confirm('删除此记录？无法撤销。')) return;
    const r = await fetch(`/api/mock-db/${encodeURIComponent(table)}/${encodeURIComponent(recordId)}`, {
      method: 'DELETE',
    });
    if (r.ok) {
      const data = await r.json();
      if (data.mock_db) mockDb.value = data.mock_db;
    }
  }

  async function resetMockDb() {
    if (!confirm('清空当前浏览器关联的全部推演与提醒记录？此操作无法撤销。')) return;
    const r = await fetch('/api/mock-db/reset', { method: 'POST' });
    if (r.ok) {
      const data = await r.json();
      if (data.mock_db) mockDb.value = data.mock_db;
    }
  }

  async function inspectCitation(chunkId) {
    countEvent('source');
    // Local-First <1ms lookup first so citation drawer opens instantaneously!
    const localHit = await getChunkLocal(chunkId);
    if (localHit) {
      inspectedCitation.value = localHit;
      return;
    }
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
    if (deviceMode) throw new Error('此功能需要连接完整服务，请在设置中切换。');
    const r = await fetch(url, {signal: AbortSignal.timeout(45000), ...options});
    const data = await r.json().catch(() => ({}));
    if (!r.ok || !r.headers.get('content-type')?.includes('json')) {
      throw new Error(r.status === 429 ? '请求较多，请稍后重试。' :
        r.status === 422 ? '请检查日期、时间及必填信息。' :
        r.status === 404 ? '未找到记录，请刷新或从备份恢复。' : '服务暂不可用，请稍后重试。');
    }
    return data;
  }

  // --- Direct Interactive Studio APIs ---
  let lastNatalRequest = 0;
  async function calcNatalDirect(payload) {
    const request = ++lastNatalRequest;
    if (deviceMode) {
      if (payload.use_true_solar_time || payload.dst_adjust) throw new Error('请关闭时间校正，或连接完整服务。');
      const chart = calcLocalBaziQuick(payload);
      const session_summary = profileSummary(payload);
      activeChat.value.sessionSummary = session_summary;
      const pillars = Object.fromEntries(Object.keys(chart.bazi).map(k => [k, chart.bazi[k] ?
        { shishen_gan: chart.ten_gods[k], hide_gan: chart.hidden[k], nayin: chart.nayin[k] } : null]));
      countEvent('calculate');
      return { session_summary, bazi: { ...chart, pillars, local: true, wangshuai_inputs: {
        month_zhi: chart.bazi.month[1], wuxing_strength: chart.wuxing_counts } } };
    }
    const chat = activeChat.value;
    const data = await apiJson('/api/tools/natal', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: chat.id,
        ...payload,
      }),
    });
    if (request === lastNatalRequest && data.session_summary) chat.sessionSummary = data.session_summary;
    countEvent('calculate');
    return data;
  }

  async function calcFortuneDirect(payload) {
    const chat = activeChat.value;
    // Local-First <5ms 4-tier Bazi Fortune engine when Western Astrology transits aren't requested!
    const prof = chat?.sessionSummary?.profile;
    const pillars = chat?.sessionSummary?.bazi_summary?.pillars;
    if (payload?.include_astro === false && prof?.birth_date) {
      try {
        return calcLocalFortune({
          birth_date: prof.birth_date,
          calendar: prof.calendar || 'solar',
          is_leap_month: Boolean(prof.is_leap_month),
          birth_time: prof.birth_time || '',
          gender: prof.gender || 'male',
          target_year: payload.target_year,
          target_date: payload.target_date,
          bazi_pillars: pillars || null,
          late_zi_mode: prof.late_zi_mode,
          calculation_basis: chat?.sessionSummary?.bazi_summary?.calculation_basis,
        });
      } catch {
        /* fallback to backend */
      }
    }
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
    // Local-First <1ms Traditional Huangli engine (fallback to backend only when Meihua cast is requested)
    if (!payload?.want_cast_meihua && payload?.target_date) {
      try {
        const pillars = payload.use_session_bazi ? chat?.sessionSummary?.bazi_summary?.pillars || null : null;
        return calcLocalAlmanac({
          target_date: payload.target_date,
          target_time: payload.target_time || null,
          activity: payload.activity || '签约',
          bazi_pillars: pillars,
        });
      } catch {
        /* fallback to backend */
      }
    }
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
    if (deviceMode) return calcLocalDailyFate({ target_date: targetDate || localDate(),
      profile: sessionSummary.value?.profile, bazi_pillars: sessionSummary.value?.bazi_summary?.pillars });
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
    if (deviceMode) return weeklyReport(startDate || localDate(), sessionSummary.value);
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

  // --- Knowledge Base CRUD & Live Hybrid Search APIs (Local-First <4ms Search!) ---
  async function listKbDocs(system = null) {
    try {
      const qs = system ? `?system=${encodeURIComponent(system)}` : '';
      const data = await apiJson(`/api/knowledge/docs${qs}`);
      if (!system) kbDocCount.value = data.total_docs || 0;
      return data;
    } catch {
      const localDocs = await listLocalKbDocs(system);
      if (localDocs) return localDocs;
      throw new Error('无法加载典籍列表');
    }
  }

  async function readKbDoc(system, filename) {
    if (deviceMode) {
      const doc = await readLocalKbDoc(system, filename);
      if (!doc) throw new Error('此文档暂不可用，请联网更新资料。');
      return doc;
    }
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
    // Local-First <4ms offline BM25 search over all 668 deduplicated classic chunks!
    const localRes = await searchLocalKb(payload);
    if (localRes) return localRes;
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
    unlinkedChat, pendingDraft, initialized, deviceMode, storageNotice, changeStorageMode, selectedId,
    cachedBackup: loadCachedVaultHydration, syncConversationToBackend, recoveryAvailable,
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
    directLlmConfig,
    isDirectAiActive,
    updateDirectLlmConfig,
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
    connectionFailed,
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
