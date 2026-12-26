<script setup>
import { ref, computed, defineAsyncComponent, onMounted, onBeforeUnmount, nextTick, watch } from 'vue';
import { storeToRefs } from 'pinia';
import { Motion, LayoutGroup } from 'motion-v';
import { useAgentStore } from './stores/agent.js';
import ReadingDrawer from './components/common/ReadingDrawer.vue';
import { openReading } from './composables/useReading.js';
import { profileQuestion } from './engine/dialogue.js';
import { openedId } from './engine/notebook.js';
import { renderMarkdown } from './composables/useMarkdown.js';
import { charColor } from './utils/wuxing.js';
import { getApiBase, setApiBase, isStaticPagesWithoutBackend } from './utils/api.js';
import { validEndpoint } from './utils/api.js';
import SealMark from './components/common/SealMark.vue';
import { changeAppearance } from './utils/appearance.js';
import { glossary } from './utils/reading.js';
import { installLanguage, translateUI } from './utils/language.js';
let cleanupLanguage;
const DailyFateStudio = defineAsyncComponent(() => import('./components/studios/DailyFateStudio.vue'));
import SpotlightCard from './components/vfx/SpotlightCard.vue';
import BorderBeam from './components/vfx/BorderBeam.vue';
import FluidToggle from './components/vfx/FluidToggle.vue';
import CelestialMotion from './components/vfx/CelestialMotion.vue';
import GlobalClickSpark from './components/vfx/GlobalClickSpark.vue';
import './styles/workbench.css';
import { startSiteSpotlightTour } from './utils/vfx/siteTour.js';
import { playBambooClick } from './utils/vfx/soundscape.js';
import { AI_EMOTION_SHUTTERS } from './utils/psychology.js';
import ChatRichCard from './components/chat/ChatRichCard.vue';
import SessionRightPanel from './components/layout/SessionRightPanel.vue';
import CitationDrawer from './components/modals/CitationDrawer.vue';
import { prefetchLocalKb } from './engine/localKbEngine.js';

// Route-level async code-splitting + hover speculative prefetch table for 0ms studio switches
const STUDIO_LOADERS = {
  natal: () => import('./components/studios/NatalCompareStudio.vue'),
  fortune: () => import('./components/studios/FortuneStudio.vue'),
  synastry: () => import('./components/studios/SynastryStudio.vue'),
  almanac: () => import('./components/studios/AlmanacStudio.vue'),
  divination: () => import('./components/studios/DivinationHubStudio.vue'),
  report: () => import('./components/studios/ReportStudio.vue'),
  profile: () => import('./components/studios/ProfileCenterStudio.vue'),
  knowledge: () => import('./components/studios/KnowledgeStudio.vue'),
  admin: () => import('./components/admin/AdminDashboardStudio.vue'),
};
const _prefetched = new Set();
function prefetchStudio(viewKey) {
  if (viewKey === 'knowledge') prefetchLocalKb();
  if (_prefetched.has(viewKey) || !STUDIO_LOADERS[viewKey]) return;
  _prefetched.add(viewKey);
  STUDIO_LOADERS[viewKey]().catch(() => _prefetched.delete(viewKey));
}

const NatalCompareStudio = defineAsyncComponent(STUDIO_LOADERS.natal);
const FortuneStudio = defineAsyncComponent(STUDIO_LOADERS.fortune);
const SynastryStudio = defineAsyncComponent(STUDIO_LOADERS.synastry);
const AlmanacStudio = defineAsyncComponent(STUDIO_LOADERS.almanac);
const DivinationHubStudio = defineAsyncComponent(STUDIO_LOADERS.divination);
const ReportStudio = defineAsyncComponent(STUDIO_LOADERS.report);
const ProfileCenterStudio = defineAsyncComponent(STUDIO_LOADERS.profile);
const KnowledgeStudio = defineAsyncComponent(STUDIO_LOADERS.knowledge);
const AdminDashboardStudio = defineAsyncComponent(STUDIO_LOADERS.admin);
const OnboardingWizard = defineAsyncComponent(() => import('./components/modals/OnboardingWizard.vue'));
const SiteGuideModal = defineAsyncComponent(() => import('./components/modals/SiteGuideModal.vue'));
const CommandPaletteModal = defineAsyncComponent(() => import('./components/modals/CommandPaletteModal.vue'));
const SettingsModal = defineAsyncComponent(() => import('./components/modals/SettingsModal.vue'));

const store = useAgentStore();
const {
  conversations,
  activeChatId,
  activeChat,
  activeView,
  busy,
  showRightPanel,
  sidebarCollapsed,
  theme,
  motionLevel,
  soundEnabled,
  skipDailySeal,
  cursorVfxEnabled,
  persona,
  appProfiles,
  savedReports,
  showOnboarding,
  showGuideModal,
  messages,
  steps,
  sessionSummary,
  mockDb,
  providers,
  activeProviderId,
  isDirectAiActive,
  backendWarming,
  inspectedCitation,
  activeDbDrawer,
  showSettingsModal,
  kbDocCount,
} = storeToRefs(store);

const terms = ref(null);
function goHome() {
  if (busy.value) store.stopGeneration();
  location.hash = 'start';
}
const retrying = ref(false);
const connectionDismissed = ref(false);
const showConnectionError = computed(() => store.connectionFailed && !connectionDismissed.value);
watch(() => store.connectionFailed, () => { connectionDismissed.value = false; });
async function retrySync() {
  if (retrying.value || store.deviceMode) return;
  retrying.value = true;
  try {
    if (store.connectionFailed || !store.backendReady) await store.init();
    else {
      store.storageNotice = '';
      await store.syncConversationToBackend(activeChat.value);
    }
  } finally { retrying.value = false; }
}
function reconnect() {
  if (store.connectionFailed) retrySync();
}
function dismissNotice() {
  if (showConnectionError.value) connectionDismissed.value = true;
  else store.storageNotice = '';
}
const draftInput = ref(store.pendingDraft || '');
store.pendingDraft = '';
const activeEmotionKey = ref('');

watch(activeView, (v) => {
  if (location.hash.slice(1) !== v) location.hash = v;
});

async function onEmotionShutter(shutter) {
  activeEmotionKey.value = shutter.key;
  const prof = welcomeContextProfile.value;
  if (prof && prof.source === 'app' && prof.id) {
    await store.activateAppProfile(prof.id);
  }
  activeView.value = 'chat';
  draftInput.value = shutter.prompt;
  await nextTick();
  composerInputEl.value?.focus();
}
const composerInputEl = ref(null);
const chatScrollEl = ref(null);
const copiedId = ref(null);
const mobileDrawerOpen = ref(false);
const showCmdPalette = ref(false);
const reportPendingTarget = ref(null);

// Desktop Citation Hover Preview Popover State
const hoverCite = ref(null); // { chunkId, book, chapter, text, x, y, loading }
let hoverHideTimer = null;

// Chat @Profile Quick Mention Picker State
const mentionOpen = ref(false);
const mentionQuery = ref('');
const mentionActiveIdx = ref(0);
const attachedMentions = ref([]); // [{ id, name, birth_date, birth_time, gender, birth_place, bazi_summary, source }]

const allMentionableProfiles = computed(() => {
  const list = [];
  for (const ap of appProfiles.value || []) {
    list.push({
      id: `app-${ap.id}`,
      rawId: ap.id,
      source: 'app',
      name: ap.name,
      tag: ap.relation_tag || '档案',
      birth_date: ap.birth_date || '',
      birth_time: ap.birth_time || '时辰未知',
      gender: ap.gender === 'female' ? '女' : ap.gender === 'male' ? '男' : '',
      birth_place: ap.birth_place || '',
      bazi_summary: ap.bazi_summary || '',
    });
  }
  for (const mp of mockDb.value?.profiles || []) {
    if (list.some((x) => x.name === mp.label)) continue;
    list.push({
      id: `mock-${mp.id}`,
      rawId: mp.id,
      source: 'mock',
      name: mp.label,
      tag: '会话档案',
      birth_date: mp.birth_date || '',
      birth_time: mp.birth_time || '时辰未知',
      gender: mp.gender || '',
      birth_place: mp.birth_place || '',
      bazi_summary: mp.bazi_summary || '',
    });
  }
  return list;
});

const filteredMentionProfiles = computed(() => {
  const kw = mentionQuery.value.trim().toLowerCase();
  if (!kw) return allMentionableProfiles.value;
  return allMentionableProfiles.value.filter((p) =>
    `${p.name} ${p.tag} ${p.birth_place} ${p.birth_date}`.toLowerCase().includes(kw),
  );
});

function onComposerInput() {
  const el = composerInputEl.value;
  const cursorPos = el?.selectionStart ?? draftInput.value.length;
  const before = draftInput.value.slice(0, cursorPos);
  const m = before.match(/@([^\s@]{0,18})$/);
  if (m && allMentionableProfiles.value.length > 0) {
    mentionQuery.value = m[1] || '';
    mentionActiveIdx.value = 0;
    mentionOpen.value = true;
  } else {
    mentionOpen.value = false;
  }
}

function openMentionButton() {
  if (!allMentionableProfiles.value.length) {
    activeView.value = 'natal';
    return;
  }
  mentionQuery.value = '';
  mentionActiveIdx.value = 0;
  mentionOpen.value = !mentionOpen.value;
  nextTick(() => composerInputEl.value?.focus());
}

function selectMentionProfile(prof) {
  if (!prof) return;
  if (!attachedMentions.value.some((x) => x.id === prof.id)) {
    attachedMentions.value.push(prof);
  }
  const el = composerInputEl.value;
  const cursorPos = el?.selectionStart ?? draftInput.value.length;
  const before = draftInput.value.slice(0, cursorPos);
  const after = draftInput.value.slice(cursorPos);
  if (/@[^\s@]{0,18}$/.test(before)) {
    draftInput.value = `${before.replace(/@[^\s@]{0,18}$/, `@${prof.name} `)}${after}`;
  } else {
    draftInput.value = `${draftInput.value}${draftInput.value && !draftInput.value.endsWith(' ') ? ' ' : ''}@${prof.name} `;
  }
  mentionOpen.value = false;
  nextTick(() => composerInputEl.value?.focus());
}

function removeAttachedMention(id) {
  attachedMentions.value = attachedMentions.value.filter((x) => x.id !== id);
}
const apiBaseInput = ref(getApiBase());
const needsBackendBanner = ref(isStaticPagesWithoutBackend());
const showAdvancedConn = ref(isStaticPagesWithoutBackend());
const providerStatus = ref('');

function onSaveApiBase() {
  const base = apiBaseInput.value.trim();
  if (base && !validEndpoint(base)) {
    providerStatus.value = '请输入 HTTPS 或本机服务地址，不含密码、参数或片段。';
    return;
  }
  if (base && base !== getApiBase() && !window.confirm('连接至 ' + new URL(base).origin + '？使用服务模式时，新建档案和对话会保存在该服务。')) return;
  setApiBase(base);
  needsBackendBanner.value = isStaticPagesWithoutBackend();
  providerStatus.value = apiBaseInput.value.trim()
    ? '已保存后端服务地址，正在重新连接…'
    : '已恢复同源默认地址，正在刷新…';
  setTimeout(() => window.location.reload(), 450);
}

const PERSONA_OPTIONS = [
  { key: 'companion', label: '通俗', tip: '日常用语' },
  { key: 'scholar', label: '考据', tip: '详列出处' },
  { key: 'advisor', label: '简明', tip: '只讲要点' },
].map(item=>({...item,label:translateUI(item.label),tip:translateUI(item.tip)}));

const CORE_STUDIO_ITEMS = [
  { key: 'daily', title: '今日运势' },
  { key: 'natal', title: store.deviceMode ? '四柱排盘' : '八字与三盘对照' },
  { key: 'report', title: store.deviceMode ? '流年笔记' : '全景报告' },
].map(item => ({ ...item, title: translateUI(item.title) }));

const ADV_STUDIO_ITEMS = [
  { key: 'fortune', title: '大运流年' },
  { key: 'synastry', title: '双人合盘' },
  { key: 'almanac', title: '黄历择日' },
  { key: 'divination', title: '灵感占卜' },
].map(item => ({ ...item, title: translateUI(item.title) }));

const VIEW_TITLES = {
  daily: '今日日签',
  natal: '排盘',
  report: '报告',
  fortune: '运程',
  synastry: '合盘',
  almanac: '黄历',
  divination: '占卜',
  profile: '个人中心',
  knowledge: '典籍知识库',
  admin: '管理后台',
};

const FULL_WIDTH_VIEWS = new Set(['knowledge', 'daily', 'synastry', 'report', 'profile', 'admin']);

const mobileIndex = computed(()=>['daily','natal','report','chat','profile'].indexOf(activeView.value));

const topbarTitle = computed(() => {
  if (store.deviceMode && activeView.value === 'natal') return translateUI('四柱排盘');
  if (store.deviceMode && activeView.value === 'report') return translateUI('四柱与流年笔记');
  if (activeView.value !== 'chat') {
    return translateUI(VIEW_TITLES[activeView.value] || '天枢阁');
  }
  const t = activeChat.value?.title;
  return !t || t === '新对话' ? translateUI('问答') : t;
});

const rightPanelVisible = computed(() => showRightPanel.value && !FULL_WIDTH_VIEWS.has(activeView.value)
  && (activeView.value === 'chat' || appProfiles.value.length || sessionSummary.value?.has_profile || mockDb.value.profiles?.length));

const primarySavedProfile = computed(() => {
  const list = appProfiles.value || [];
  return list.find((p) => p.is_primary) || list[0] || null;
});

const welcomeContextProfile = computed(() => {
  if (sessionSummary.value?.has_profile) {
    const sp = sessionSummary.value.profile || {};
    const matched = (appProfiles.value || []).find(
      (p) => p.id === store.selectedId && p.birth_date === (sp.input_date || sp.birth_date) && (p.birth_time || null) === (sp.birth_time || null),
    );
    return {
      source: 'session',
      id: matched?.id || null,
      name: matched?.name || (sp.birth_place ? `${sp.birth_place}命盘` : '当前会话命盘'),
      birth_date: sp.birth_date,
      birth_time: sp.birth_time || '',
      birth_place: sp.birth_place || '',
    };
  }
  if (store.unlinkedChat === activeChatId.value) return null;
  const ap = primarySavedProfile.value;
  if (ap) {
    return {
      source: 'app',
      id: ap.id,
      name: ap.name || '我的主档案',
      birth_date: ap.birth_date,
      birth_time: ap.birth_time || '',
      birth_place: ap.birth_place || '',
    };
  }
  return null;
});

function formatTodayIso() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

const welcomePrompts = computed(() => {
  if (store.deviceMode && !isDirectAiActive.value) {
    return [
      {title:'日主与五行', text:'日主与五行有什么关系？',desc:'从日柱的天干读起'},
      {title:'黄历与建除', text:'黄历建除十二神',desc:'查十二种值日标记'},
      {title:'节气与月令', text:'八字的月令与节气',desc:'了解为什么按节气分月'},
      {title:'塔罗牌阵', text:'塔罗牌阵位置',desc:'比较不同位置的牌义'},
    ];
  }
  const prof = welcomeContextProfile.value;
  const nowYear = new Date().getFullYear();
  const todayStr = formatTodayIso();

  return [
    prof
      ? {title:'四柱与星盘',desc:'对照两种体系里的性格解读',action:'send_with_profile',text:'四柱与星盘分别怎样描述性格？请列出各自的依据和不同之处。'}
      : {title:'日主与十神',desc:'了解十神的排法',action:'prefill',text:'日主和十神有什么关系？请举一个例子。'},
    {title:nowYear+' 年流年',desc:'查看年干支和节气分界',action:prof?'send_with_profile':'prefill',
      text:'请解释 '+nowYear+' 年的干支和立春分界。'+(prof?'与我的日柱有什么关系？':'')},
    {title:'今日黄历',desc:'查宜忌、值神和时辰',action:'prefill',text:'请查 '+todayStr+' 的黄历，解释宜忌和建除。'},
    {title:'塔罗牌阵',desc:'选牌阵，查看每张牌的含义',action:'tarot'},
  ];
});

const activeDbRows = computed(() => {
  if (!activeDbDrawer.value) return [];
  return mockDb.value[activeDbDrawer.value] || [];
});

const activeDbTitle = computed(
  () =>
    ({
      profiles: '已存命盘',
      divination_records: '占卜记录',
      almanac_reminders: '择日提醒',
    }[activeDbDrawer.value] || ''),
);

const lastMsgTextLen = computed(() => {
  const last = messages.value[messages.value.length - 1];
  return last ? (last.text?.length || 0) + (last.findings?.length || 0) : 0;
});

function openAdminConsole() {
  showSettingsModal.value = false;
  mobileDrawerOpen.value = false;
  activeView.value = 'admin';
}

function onGlobalAdminKey(e) {
  if (e.ctrlKey && e.shiftKey && (e.key === 'A' || e.key === 'a')) {
    e.preventDefault();
    openAdminConsole();
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    showCmdPalette.value = !showCmdPalette.value;
  }
}

function onViewportResize() {
  if (window.innerWidth <= 900 && showRightPanel.value) {
    showRightPanel.value = false;
  }
  if (window.innerWidth <= 768 && mobileDrawerOpen.value) {
    mobileDrawerOpen.value = false;
  }
}

onMounted(() => {
  document.documentElement.dataset.theme = theme.value;
  cleanupLanguage = installLanguage(document.body);
  try {
    const sp = new URLSearchParams(window.location.search);
    if (sp.get('admin') === '1' || window.location.hash === '#admin') {
      activeView.value = 'admin';
    }
  } catch {
    /* ignore */
  }
  window.addEventListener('keydown', onGlobalAdminKey);
  window.addEventListener('online', reconnect);
  if (navigator.onLine) reconnect();
  window.addEventListener('resize', onViewportResize, { passive: true });
});

onBeforeUnmount(() => {
  cleanupLanguage?.();
  window.removeEventListener('keydown', onGlobalAdminKey);
  window.removeEventListener('online', reconnect);
  window.removeEventListener('resize', onViewportResize);
});

watch(
  [() => messages.value.length, lastMsgTextLen],
  async () => {
    await nextTick();
    const el = chatScrollEl.value;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 180;
    if (nearBottom || messages.value.at(-1)?.role === 'user') {
      el.scrollTop = el.scrollHeight;
    }
  },
);

function onStudioNavClick(viewKey) {
  playBambooClick(2);
  activeView.value = viewKey;
  mobileDrawerOpen.value = false;
  if (typeof window !== 'undefined' && window.innerWidth <= 900) {
    showRightPanel.value = false;
  }
}

function openReportWithTarget(target = null) {
  reportPendingTarget.value = target ? { ...target, _ts: Date.now() } : null;
  activeView.value = 'report';
  mobileDrawerOpen.value = false;
}

function onOnboardingComplete() {
  showOnboarding.value = false;
  activeView.value = 'daily';
}

function launchSpotlightTour() {
  showSettingsModal.value = false;
  mobileDrawerOpen.value = false;
  startSiteSpotlightTour({
    onSwitchView: (v) => {
      activeView.value = v;
    },
  });
}

function toggleSidebarOrMobile() {
  if (window.innerWidth <= 768) {
    mobileDrawerOpen.value = !mobileDrawerOpen.value;
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value;
  }
}

function onStudioOpenChat(prompt, data = {}) {
  return openReading(activeView.value, prompt, data);
}

watch(activeView, () => { openedId.value = ''; });

async function onPromptCard(card) {
  if (card.action === 'tarot') {
    activeView.value = 'divination';
    return;
  }
  if (card.action === 'prefill') {
    draftInput.value = card.text || '';
    await nextTick();
    composerInputEl.value?.focus();
    return;
  }
  if (card.action === 'send_with_profile') {
    const prof = welcomeContextProfile.value;
    if (prof && prof.source === 'app' && prof.id) {
      await store.activateAppProfile(prof.id);
    }
  }
  activeView.value = 'chat';
  draftInput.value = card.text;
  await nextTick();
  composerInputEl.value?.focus();
}

async function onImportChartToSession(e) {
  const val = e.target?.value || '';
  if (!val) return;
  if (val.startsWith('app:')) {
    await store.activateAppProfile(val.slice(4));
  } else if (val.startsWith('mock:')) {
    await store.activateProfile(val.slice(5), false);
  }
  e.target.value = '';
}

async function quickImportAppProfile(profileId) {
  await store.activateAppProfile(profileId);
}

async function onActivateProfileFromDrawer(profileId) {
  await store.activateProfile(profileId, false);
  activeDbDrawer.value = null;
}

async function onSend() {
  const txt = draftInput.value.trim();
  if (!txt || busy.value) return;
  const {body, useProfile} = profileQuestion(txt, attachedMentions.value);
  if (!body) return;
  let finalText = body;
  if (attachedMentions.value.length && useProfile) {
    const first = attachedMentions.value[0];
    if (first.source === 'app' && first.rawId) {
      await store.activateAppProfile(first.rawId).catch(() => {});
    }
    const metaLines = attachedMentions.value
      .map(
        (p) =>
          `@${p.name}（${p.birth_date} ${p.birth_time}，${p.gender}${p.birth_place ? `，${p.birth_place}` : ''}${p.bazi_summary ? `，四柱 ${p.bazi_summary}` : ''}）`,
      )
      .join('；');
    finalText = `【引用命盘档案：${metaLines}】\n${body}`;
  }
  attachedMentions.value = [];
  mentionOpen.value = false;
  draftInput.value = '';
  activeView.value = 'chat';
  await store.sendMessage(finalText);
}

function onKeydown(e) {
  if (mentionOpen.value && filteredMentionProfiles.value.length > 0) {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      mentionActiveIdx.value = (mentionActiveIdx.value + 1) % filteredMentionProfiles.value.length;
      return;
    }
    if (e.key === 'ArrowUp') {
      e.preventDefault();
      mentionActiveIdx.value =
        (mentionActiveIdx.value - 1 + filteredMentionProfiles.value.length) % filteredMentionProfiles.value.length;
      return;
    }
    if (e.key === 'Enter' || e.key === 'Tab') {
      e.preventDefault();
      selectMentionProfile(filteredMentionProfiles.value[mentionActiveIdx.value]);
      return;
    }
    if (e.key === 'Escape') {
      e.preventDefault();
      mentionOpen.value = false;
      return;
    }
  }
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    onSend();
  }
}

async function copyReply(msg) {
  try {
    await navigator.clipboard.writeText(msg.text || '');
    copiedId.value = msg.id;
    setTimeout(() => {
      if (copiedId.value === msg.id) copiedId.value = null;
    }, 1800);
  } catch {
    /* ignore */
  }
}

function displayStep(step) {
  if (step.status === 'warn' || step.status === 'error' || /降级|Traceback|Exception|Error:|\{\s*"/.test(step.summary)) {
    return '部分资料暂不可用，已保留可确认的内容。';
  }
  return step.summary;
}
function currentPhaseLabel(msg) {
  const running = (msg.steps || []).find((s) => s.status === 'running');
  if (!running) return '正在准备回答…';
  if (running.step_no === 5) return msg.direct ? '正在等待模型回复…' : '正在整理和核对解读…';
  return running.title + '…';
}

function completedWorkflowLabel(msg) {
  const citCount = msg.citations?.length || 0;
  if (msg.failed) return '回答未完成';
  if (msg.interrupted) return '已停止';
  const sec = (msg.elapsedSec || (msg.durationMs || 0) / 1000).toFixed(1);
  if (msg.blocked) return `已完成安全与边界核查 · 用时 ${sec}s`;
  if (citCount > 0) return `解读完成 · 参考 ${citCount} 处典籍 · 用时 ${sec}s`;
  return `解读完成 · 用时 ${sec}s`;
}

function buildTheaterNodes(msg) {
  const stepMap = new Map((msg.steps || []).map((s) => [s.step_no, s.status]));
  const done = (n) => stepMap.get(n) === 'done';
  const running = (n) => stepMap.get(n) === 'running';
  const warn = (n) => stepMap.get(n) === 'warn' || stepMap.get(n) === 'blocked';
  const finished = !msg.streaming && !msg.failed && !msg.interrupted && !msg.blocked && Boolean(msg.text);

  const n1 = finished || done(2) || done(3) ? 'done' : running(1) || running(2) ? 'running' : done(1) ? 'running' : 'pending';
  const n2 = finished || done(3) ? 'done' : running(3) ? 'running' : warn(3) ? 'warn' : 'pending';
  const n3 = finished || done(4) ? 'done' : running(4) ? 'running' : warn(4) ? 'warn' : 'pending';
  const n4 = finished ? 'done' : running(5) || running(6) || Boolean(msg.text) ? 'running' : 'pending';

  return [
    { key: 'calendar', num: '一', label: '核对问题', state: n1 },
    { key: 'wuxing', num: '二', label: '规则计算', state: n2 },
    { key: 'classics', num: '三', label: '典籍溯源', state: n3 },
    { key: 'compose', num: '四', label: '生成回答', state: n4 },
  ];
}

function theaterProgressPct(msg) {
  const nodes = buildTheaterNodes(msg);
  let score = 0;
  nodes.forEach((n, idx) => {
    if (n.state === 'done') score = Math.max(score, idx + 1);
    else if (n.state === 'running') score = Math.max(score, idx + 0.55);
  });
  return Math.min(100, Math.round((score / 4) * 100));
}

function deriveStudioBridges(msg) {
  if (!msg || msg.streaming || msg.blocked || msg.conversational || msg.insufficientEvidence || !msg.text) return [];
  const corpus = `${msg.text} ${(msg.findings || []).map((f) => `${f.label} ${f.finding}`).join(' ')}`;
  const bridges = [];
  const pushUnique = (view, label, tag) => {
    if (!bridges.some((b) => b.view === view)) {
      bridges.push({ view, label, tag });
    }
  };
  if (/黄历|择日|搬家|签约|嫁娶|吉日|冲煞|建除/.test(corpus)) {
    pushUnique('almanac', '去黄历择日台核查吉时', '择日');
  }
  if (/大运|流年|流月|运势走势|行运/.test(corpus)) {
    pushUnique('fortune', '用大运行运游标尺推演八十年', '行运');
  }
  if (/塔罗|占卜|抽签|求签|梅花易数|卦象/.test(corpus)) {
    pushUnique('divination', '前往灵感占卜馆亲自起卦', '占卜');
  }
  if (/合盘|伴侣|感情|双人|依恋|关系/.test(corpus)) {
    pushUnique('synastry', '开启双人合盘与沟通解码', '合盘');
  }
  if (/紫微|占星|本命|四柱|八字|时辰|排盘/.test(corpus)) {
    pushUnique('natal', '去三盘对照台微调十二时辰', '定盘');
  }
  if (bridges.length < 2 && sessionSummary.value?.has_profile) {
    pushUnique('report', '生成三盘全景年度报告', '报告');
  }
  return bridges.slice(0, 3);
}

function uniqueSources(citations) {
  const seen = new Set();
  const out = [];
  for (const c of citations || []) {
    const shortBook = String(c.book || '').replace(/·.*汇编》$/, '》');
    const shortChap = String(c.chapter || '').split('/').pop().trim().slice(0, 14);
    const key = `${shortBook}|${shortChap}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({
      ...c,
      displayLabel: shortChap && !shortBook.includes(shortChap) ? `${shortBook} · ${shortChap}` : shortBook,
    });
    if (out.length >= 4) break;
  }
  return out;
}

function onProseClick(e) {
  const btn = e.target?.closest?.('.inline-cite-btn');
  if (btn) {
    const cid = btn.getAttribute('data-chunk-id');
    hoverCite.value = null;
    if (cid) store.inspectCitation(cid);
    return;
  }
  const link = e.target?.closest?.('a');
  if (link) {
    const href = (link.getAttribute('href') || '').trim();
    if (href && !/^https?:\/\//i.test(href)) {
      e.preventDefault();
      const [filePart, hashPart = ''] = href.split('#');
      if (filePart) {
        store.openKbDocument('', decodeURIComponent(filePart), decodeURIComponent(hashPart));
      }
    }
  }
}

function clearCiteHideTimer() {
  if (hoverHideTimer) {
    clearTimeout(hoverHideTimer);
    hoverHideTimer = null;
  }
}

function scheduleHideCitePopover() {
  clearCiteHideTimer();
  hoverHideTimer = setTimeout(() => {
    hoverCite.value = null;
  }, 220);
}

async function showCitePreviewAt(chunkId, anchorEl, seedMeta = null) {
  if (!chunkId || !anchorEl || typeof window === 'undefined' || window.innerWidth < 768) return;
  clearCiteHideTimer();
  const rect = anchorEl.getBoundingClientRect();
  const popW = 320;
  const x = Math.max(14, Math.min(window.innerWidth - popW - 14, rect.left + rect.width / 2 - popW / 2));
  const preferAbove = rect.top > 210;
  const y = preferAbove ? rect.top - 10 : rect.bottom + 10;

  const cleanCiteText = (raw) =>
    String(raw || '')
      .replace(/[*#`>_~]+/g, '')
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 140);

  hoverCite.value = {
    chunkId,
    book: seedMeta?.book || '典籍引文',
    chapter: seedMeta?.chapter || '',
    text: cleanCiteText(seedMeta?.excerpt || seedMeta?.text || ''),
    x,
    y,
    above: preferAbove,
    loading: !(seedMeta?.excerpt || seedMeta?.text),
  };

  const full = await store.fetchCitationSnippet(chunkId);
  if (full && hoverCite.value?.chunkId === chunkId) {
    hoverCite.value = {
      ...hoverCite.value,
      book: full.book || hoverCite.value.book,
      chapter: full.chapter || hoverCite.value.chapter,
      text: cleanCiteText(full.text || full.content || full.excerpt || ''),
      loading: false,
    };
  } else if (hoverCite.value?.chunkId === chunkId) {
    hoverCite.value = { ...hoverCite.value, loading: false };
  }
}

function onProseMouseOver(e, msg) {
  const btn = e.target?.closest?.('.inline-cite-btn');
  if (!btn) return;
  const cid = btn.getAttribute('data-chunk-id');
  if (!cid) return;
  const seed = (msg?.citations || []).find((c) => c.chunk_id === cid) || null;
  showCitePreviewAt(cid, btn, seed);
}

function onProseMouseOut(e) {
  const btn = e.target?.closest?.('.inline-cite-btn');
  if (btn) scheduleHideCitePopover();
}

function onDrawerLinkClick(e) {
  const link = e.target?.closest?.('a');
  if (!link) return;
  const href = (link.getAttribute('href') || '').trim();
  if (!href || /^https?:\/\//i.test(href)) return;
  e.preventDefault();
  const [filePart, hashPart = ''] = href.split('#');
  const sys = inspectedCitation.value?.system || '';
  const targetFile = filePart ? decodeURIComponent(filePart) : inspectedCitation.value?.source_file || '';
  store.openKbDocument(sys, targetFile, decodeURIComponent(hashPart));
}
</script>

<template>
  <GlobalClickSpark v-if="cursorVfxEnabled && motionLevel !== 'minimal'" :motion-level="motionLevel" :theme="theme" :enabled="cursorVfxEnabled" />

  <div class="app-shell">
    <dialog ref="terms" class="term-list" aria-label="术语解释">
      <button class="btn-outline" @click="terms.close()">关闭</button>
      <h2>术语解释</h2>
      <details v-for="(text, name) in glossary" :key="name">
        <summary>{{ translateUI(name) }}</summary><p>{{ translateUI(text) }}</p>
      </details>
    </dialog>
    <!-- Mobile Drawer Scrim -->
    <div v-if="mobileDrawerOpen" class="mobile-scrim" @click="mobileDrawerOpen = false" />

    <!-- Left Navigation & Conversation Sidebar (Icon Mini-Rail when Collapsed / Drawer on Mobile) -->
    <aside class="sidebar" :class="{ collapsed: sidebarCollapsed, 'mobile-open': mobileDrawerOpen }">
      <CelestialMotion v-if="motionLevel==='rich' && !sidebarCollapsed" class="sidebar-sky" compact />
      <div class="sidebar-top">
        <div class="brand-header-row">
          <div class="brand" role="link" tabindex="0" aria-label="返回首页" @click="goHome" @keydown.enter="goHome">
            <span class="brand-mark" aria-hidden="true"><SealMark /></span>
            <span class="brand-name">天枢阁</span>
          </div>
          <button
            type="button"
            class="sidebar-rail-toggle"
            :title="sidebarCollapsed ? '展开侧边栏' : '收起为图标栏'"
            :aria-label="sidebarCollapsed ? '展开侧边栏' : '收起为图标栏'"
            @click="toggleSidebarOrMobile"
          >
            <svg
              viewBox="0 0 24 24"
              width="14"
              height="14"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              :style="{ transform: sidebarCollapsed ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s ease' }"
            >
              <path d="M15 6l-6 6 6 6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </button>
        </div>
        <button class="new-chat-btn" title="开启新对话" @click="store.createNewChat()">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M12 5v14M5 12h14" stroke-linecap="round" />
          </svg>
          <span>开启新对话</span>
        </button>
      </div>

      <div class="sidebar-scroll">
        <!-- Interactive Domain Studios (Grouped into Core vs Advanced for New-User Clarity) -->
        <LayoutGroup id="sidebar-studios">
        <nav class="side-group" aria-label="核心推演" data-tour="sidebar-studios">
          <div class="group-title">核心推演</div>
          <button
            v-for="item in CORE_STUDIO_ITEMS"
            :key="item.key"
            class="side-btn"
            :class="{ active: activeView === item.key }"
            :title="item.title"
            :aria-label="item.title"
            @mouseenter="prefetchStudio(item.key)"
            @focus="prefetchStudio(item.key)"
            @click="onStudioNavClick(item.key)"
          >
            <Motion
              v-if="activeView === item.key"
              as="span"
              layout-id="sidebar-active-pill"
              class="nav-spring-pill"
              :transition="{ type: 'spring', stiffness: 460, damping: 35 }"
            />
            <svg v-if="item.key === 'daily'" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <circle cx="12" cy="12" r="4.2" />
              <path d="M12 3v2.2M12 18.8V21M3 12h2.2M18.8 12H21M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6M18.4 5.6l-1.6 1.6M7.2 16.8l-1.6 1.6" stroke-linecap="round" />
            </svg>
            <svg v-else-if="item.key === 'natal'" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <circle cx="12" cy="12" r="8.5" />
              <path d="M12 3.5v17M3.5 12h17" />
            </svg>
            <svg v-else viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <path d="M6 3.5h9l4 4V20a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1z" />
              <path d="M14.5 3.5V8H19M8.5 12.5h7M8.5 16h5" stroke-linecap="round" />
            </svg>
            <span>{{ item.title }}</span>
            <span v-if="item.key === 'report' && savedReports.length > 0" class="badge-num">{{ savedReports.length }}</span>
          </button>
        </nav>

        <nav class="side-group" aria-label="进阶工具">
          <div class="group-title">进阶工具</div>
          <button
            v-for="item in ADV_STUDIO_ITEMS"
            :key="item.key"
            class="side-btn"
            :class="{ active: activeView === item.key }"
            :title="item.title"
            :aria-label="item.title"
            @mouseenter="prefetchStudio(item.key)"
            @focus="prefetchStudio(item.key)"
            @click="onStudioNavClick(item.key)"
          >
            <Motion
              v-if="activeView === item.key"
              as="span"
              layout-id="sidebar-active-pill"
              class="nav-spring-pill"
              :transition="{ type: 'spring', stiffness: 460, damping: 35 }"
            />
            <svg v-if="item.key === 'fortune'" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <path d="M4 16l5-5 4 4 7-7" stroke-linecap="round" stroke-linejoin="round" />
              <path d="M15 8h5v5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <svg v-else-if="item.key === 'synastry'" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <circle cx="9.2" cy="12" r="5.5" />
              <circle cx="14.8" cy="12" r="5.5" />
            </svg>
            <svg v-else-if="item.key === 'almanac'" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" />
              <path d="M8 3v4M16 3v4M3.5 10h17" stroke-linecap="round" />
            </svg>
            <svg v-else viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <rect x="6" y="3.5" width="12" height="17" rx="2" />
              <path d="M12 8.5l1.4 2.8 2.8.7-2.1 2 .5 2.9-2.6-1.4-2.6 1.4.5-2.9-2.1-2 2.8-.7z" stroke-linejoin="round" />
            </svg>
            <span>{{ item.title }}</span>
          </button>
        </nav>

        <!-- Personal Center & Knowledge Base -->
        <div class="side-group">
          <div class="group-title">个人与典籍</div>
          <button
            class="side-btn"
            :class="{ active: activeView === 'profile' }"
            title="个人中心"
            aria-label="个人中心"
            @mouseenter="prefetchStudio('profile')"
            @focus="prefetchStudio('profile')"
            @click="onStudioNavClick('profile')"
          >
            <Motion
              v-if="activeView === 'profile'"
              as="span"
              layout-id="sidebar-active-pill"
              class="nav-spring-pill"
              :transition="{ type: 'spring', stiffness: 460, damping: 35 }"
            />
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <circle cx="12" cy="8.5" r="3.5" />
              <path d="M5.5 19.5c1.2-3.2 3.8-4.8 6.5-4.8s5.3 1.6 6.5 4.8" stroke-linecap="round" />
            </svg>
            <span>个人中心</span>
            <span v-if="appProfiles.length > 0" class="badge-num">{{ appProfiles.length }}</span>
          </button>
          <button
            class="side-btn"
            :class="{ active: activeView === 'knowledge' }"
            title="典籍知识库"
            aria-label="典籍知识库"
            @mouseenter="prefetchStudio('knowledge')"
            @focus="prefetchStudio('knowledge')"
            @click="onStudioNavClick('knowledge')"
          >
            <Motion
              v-if="activeView === 'knowledge'"
              as="span"
              layout-id="sidebar-active-pill"
              class="nav-spring-pill"
              :transition="{ type: 'spring', stiffness: 460, damping: 35 }"
            />
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
              <path d="M5 4.5h11a2.5 2.5 0 0 1 2.5 2.5v12.5H7.5A2.5 2.5 0 0 0 5 22V4.5z" />
              <path d="M5 19.5A2.5 2.5 0 0 1 7.5 17H18.5" />
            </svg>
            <span>典籍知识库</span>
            <span v-if="kbDocCount > 0" class="badge-num">{{ kbDocCount }}</span>
          </button>
        </div>
        </LayoutGroup>

        <!-- Recent Conversations (Hidden cleanly in Icon Mini-Rail mode) -->
        <div v-if="conversations.length" class="side-group chat-history-group">
          <div class="group-title">最近对话</div>
          <div
            v-for="chat in conversations"
            :key="chat.id"
            class="chat-history-item"
            :class="{ active: activeView === 'chat' && chat.id === activeChatId }"
            @click="store.selectChat(chat.id)"
          >
            <span class="chat-history-title">{{ chat.title }}</span>
            <button
              v-if="conversations.length > 1 || chat.messages.length > 0"
              class="chat-del-btn"
              title="删除对话"
              @click.stop="store.removeChat(chat.id)"
            >
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8">
                <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <div class="sidebar-bottom">
        <button
          class="side-btn"
          :title="theme === 'dark' ? '切换日间模式' : '切换玄夜模式'"
          @click="changeAppearance($event,store.toggleTheme)"
        >
          <svg v-if="theme === 'dark'" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7">
            <circle cx="12" cy="12" r="4.2" />
            <path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.5 1.5M16.9 16.9l1.5 1.5M18.4 5.6l-1.5 1.5M7.1 16.9l-1.5 1.5" stroke-linecap="round" />
          </svg>
          <svg v-else viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7">
            <path d="M20.5 14.2A8.5 8.5 0 1 1 9.8 3.5a7 7 0 0 0 10.7 10.7z" stroke-linejoin="round" />
          </svg>
          <span>{{ theme === 'dark' ? '切换日间模式' : '切换玄夜模式' }}</span>
        </button>
        <button
          class="side-btn"
          title="偏好与模型"
          @click="showSettingsModal = true; mobileDrawerOpen = false"
        >
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
          </svg>
          <span>偏好与模型</span>
        </button>
      </div>
    </aside>

    <!-- Main Center Workspace -->
    <div class="main-column">
      <header class="topbar">
        <div class="topbar-left">
          <button
            type="button"
            class="mobile-menu-btn"
            title="打开菜单"
            aria-label="打开菜单"
            @click="mobileDrawerOpen = !mobileDrawerOpen"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 7h16M4 12h16M4 17h16" stroke-linecap="round" />
            </svg>
          </button>
          <a class="home-link" href="#start" @click.prevent="goHome">首页</a>
          <h1 class="topbar-title">{{ topbarTitle }}</h1>
        </div>
        <div class="topbar-right" data-tour="topbar-controls">
          <button class="term-link" @click="terms.showModal()">术语</button>
          <button
            v-if="isDirectAiActive"
            type="button"
            class="theme-toggle-btn sound-on"
            title="配置自己的模型"
            @click="showSettingsModal = true"
          >
            <span>自选模型</span>
          </button>
          <span v-else-if="backendWarming && !showConnectionError" class="warming-pill" role="status">
            <span class="wp-dot" />
            <span>连接中…</span>
          </span>
          <button
            type="button"
            class="cmd-trigger-pill"
            title="打开全局天枢指令面板（Ctrl+K）"
            @click="showCmdPalette = true"
          >
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-3.6-3.6" stroke-linecap="round" />
            </svg>
            <span>快搜</span>
            <kbd>⌘K</kbd>
          </button>
          <button
            type="button"
            class="theme-toggle-btn"
            :class="{ 'sound-on': soundEnabled }"
            :title="soundEnabled ? '关闭东方禅意声景（古琴/清风/磬音）' : '开启东方禅意声景（古琴/清风/磬音）'"
            @click="store.toggleSound()"
          >
            <svg v-if="soundEnabled" class="sound-eq-svg" viewBox="0 0 16 14" width="15" height="14" aria-hidden="true">
              <rect class="eq-bar eq-b1" x="1.5" y="4" width="2.8" height="9" rx="1.4" />
              <rect class="eq-bar eq-b2" x="6.6" y="1" width="2.8" height="12" rx="1.4" />
              <rect class="eq-bar eq-b3" x="11.7" y="3" width="2.8" height="10" rx="1.4" />
            </svg>
            <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M11 5L6 9H3v6h3l5 4V5z" stroke-linejoin="round" />
              <path d="M22 9l-6 6M16 9l6 6" stroke-linecap="round" />
            </svg>
            <span>{{ soundEnabled ? '声景开' : '声景' }}</span>
          </button>
          <button
            type="button"
            class="theme-toggle-btn icon-only-btn"
            title="使用指南与三步上手"
            aria-label="使用指南"
            @click="store.openGuideModal()"
          >
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
              <circle cx="12" cy="12" r="9" />
              <path d="M9.6 9.3a2.6 2.6 0 0 1 4.8 1.3c0 1.7-2.4 2.1-2.4 3.4" stroke-linecap="round" />
              <circle cx="12" cy="17.2" r="0.8" fill="currentColor" stroke="none" />
            </svg>
          </button>
          <button
            type="button"
            class="theme-toggle-btn"
            :title="theme === 'dark' ? '切换为日间宣纸模式' : '切换为玄夜墨玉暗黑模式'"
            :aria-label="theme === 'dark' ? '切换为日间宣纸模式' : '切换为玄夜墨玉暗黑模式'"
            @click="changeAppearance($event,store.toggleTheme)"
          >
            <svg v-if="theme === 'dark'" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
              <circle cx="12" cy="12" r="4.2" />
              <path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.5 1.5M16.9 16.9l1.5 1.5M18.4 5.6l-1.5 1.5M7.1 16.9l-1.5 1.5" stroke-linecap="round" />
            </svg>
            <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M20.5 14.2A8.5 8.5 0 1 1 9.8 3.5a7 7 0 0 0 10.7 10.7z" stroke-linejoin="round" />
            </svg>
            <span>{{ theme === 'dark' ? '日间' : '玄夜' }}</span>
          </button>
          <button
            v-if="!FULL_WIDTH_VIEWS.has(activeView) && (activeView === 'chat' || appProfiles.length || sessionSummary?.has_profile || mockDb.profiles?.length)"
            class="panel-toggle-btn"
            :class="{ active: showRightPanel }"
            title="展开或收起命盘与推演面板"
            @click="showRightPanel = !showRightPanel"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7">
              <rect x="3" y="4" width="18" height="16" rx="2.5" />
              <path d="M15 4v16" />
            </svg>
            <span>命盘面板</span>
          </button>
        </div>
      </header>

      <div v-if="showConnectionError || store.storageNotice" class="pages-backend-banner">
        <span class="service-status" role="status">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true">
            <path v-if="showConnectionError" d="M3 3l18 18M2 8q1.5-1.3 3.3-2M10 5a16 16 0 0 1 12 3M5.5 12a10 10 0 0 1 4-1.8M15 10.4q2 .5 3.5 1.6M9 16q3-2 6 0M12 20h.01"/>
            <path v-else d="M12 7v6m0 4h.01M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z"/>
          </svg>
          <span v-if="showConnectionError">{{ retrying ? '正在重新连接…' : '服务暂未连接' }}</span>
          <span v-else>{{ store.storageNotice }}</span>
        </span>
        <div class="notice-actions">
          <button v-if="!store.deviceMode" type="button" :disabled="retrying" @click="retrySync">重试</button>
          <button type="button" @click="showSettingsModal=true">设置</button>
          <button type="button" class="notice-close" aria-label="关闭" @click="dismissNotice">
            <svg width="16" height="16" viewBox="0 0 20 20" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="m5 5 10 10m0-10L5 15"/></svg>
          </button>
        </div>
      </div>

      <div class="content-split" :class="{ 'has-right': rightPanelVisible }">
        <!-- Center Stage: 0ms KeepAlive Studio Cache + Smooth View Switching -->
        <main class="chat-stage" :data-view="activeView">
          <KeepAlive :max="8" :exclude="['AdminDashboardStudio']">
            <DailyFateStudio
              v-if="activeView === 'daily'"
              key="daily"
              @open-chat="onStudioOpenChat"
              @open-natal="activeView = 'natal'"
              @open-almanac="activeView = 'almanac'"
              @open-report="openReportWithTarget()"
              @navigate="(v) => (v === 'report' ? openReportWithTarget() : onStudioNavClick(v))"
            />

            <NatalCompareStudio
              v-else-if="activeView === 'natal'"
              key="natal"
              @open-chat="onStudioOpenChat"
              @open-fortune="activeView = 'fortune'"
              @open-report="openReportWithTarget"
            />

            <ReportStudio
              v-else-if="activeView === 'report'"
              key="report"
              :pending-target="reportPendingTarget"
              @open-chat="onStudioOpenChat"
            />

            <ProfileCenterStudio
              v-else-if="activeView === 'profile'"
              key="profile"
              @open-report="openReportWithTarget"
              @open-daily="activeView = 'daily'"
            />

            <FortuneStudio
              v-else-if="activeView === 'fortune'"
              key="fortune"
              @open-chat="onStudioOpenChat"
              @open-natal="activeView = 'natal'"
            />

            <SynastryStudio
              v-else-if="activeView === 'synastry'"
              key="synastry"
              @open-chat="onStudioOpenChat"
            />

            <AlmanacStudio
              v-else-if="activeView === 'almanac'"
              key="almanac"
              @open-chat="onStudioOpenChat"
            />

            <DivinationHubStudio
              v-else-if="activeView === 'divination'"
              key="divination"
            />

            <KnowledgeStudio v-else-if="activeView === 'knowledge'" key="knowledge" @open-chat="onStudioOpenChat" />

            <AdminDashboardStudio
              v-else-if="activeView === 'admin'"
              key="admin"
              @exit-admin="activeView = 'daily'"
              @open-knowledge="activeView = 'knowledge'"
            />
          </KeepAlive>

          <div v-if="activeView === 'chat'" key="chat" class="chat-view-col">
            <div class="chat-mode" role="status">
              <span>{{ isDirectAiActive ? '使用自己的模型' : store.deviceMode ? '本机资料检索 · 未连接模型' : '对话会保存至应用服务' }}</span>
              <button type="button" @click="showSettingsModal=true">模型设置</button>
            </div>
            <div ref="chatScrollEl" class="chat-feed">
              <!-- Contextual suggestions adapt to the selected data mode. -->
              <div v-if="messages.length === 0" class="welcome-stage">
                <div class="ink-banner">
                  <CelestialMotion v-if="motionLevel==='rich'" />
                  <h2 class="welcome-heading">{{ store.deviceMode && !isDirectAiActive ? '从一个词读起' : '今天想问什么？' }}</h2>
                  <p v-if="store.deviceMode && !isDirectAiActive">输入术语或书名，查阅本机资料中的相关段落。</p>
                  <button v-if="!welcomeContextProfile && (!store.deviceMode || isDirectAiActive)" type="button" class="banner-cta" @click="activeView = 'natal'">先去排盘 <span aria-hidden="true">↗</span></button>
                </div>

                <div v-if="welcomeContextProfile" class="welcome-profile-bar">
                  <span class="wpb-dot" />
                  <span>
                    当前档案 <strong>{{ welcomeContextProfile.name }}</strong>
                    （{{ welcomeContextProfile.birth_date }}<template v-if="welcomeContextProfile.birth_place"> · {{ welcomeContextProfile.birth_place }}</template>）
                  </span>
                  <button type="button" class="wpb-link" @click="activeView = 'profile'">切换档案</button>
                </div>

                <!-- Emotion-First Quick Shutters (Triggers Ambient WebGL Mood Sync!) -->
                <div v-if="!store.deviceMode || isDirectAiActive" class="emotion-shutter-bar">

                  <button
                    v-for="sh in AI_EMOTION_SHUTTERS"
                    :key="sh.key"
                    type="button"
                    class="es-chip"
                    :class="{ active: activeEmotionKey === sh.key }"
                    @click="onEmotionShutter(sh)"
                  >
                    <strong>{{ sh.label }}</strong>
                    <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 13 13 3M4 3h9v9" fill="none" stroke="currentColor" stroke-width="1.4" /></svg>
                  </button>
                </div>

                <div class="prompt-grid">
                  <SpotlightCard
                    v-for="card in welcomePrompts"
                    :key="card.title"
                    tag="button"
                    tone="jade"
                    :disabled="motionLevel === 'minimal'"
                    class="prompt-card"
                    @click="onPromptCard(card)"
                  >
                    <div class="prompt-card-head">
                      <span class="prompt-card-title">{{ card.title }}</span>
                      <span class="prompt-card-link" aria-hidden="true">↗</span>
                    </div>
                    <div class="prompt-card-desc">{{ card.desc }}</div>
                  </SpotlightCard>
                </div>
              </div>

              <!-- Message Thread -->
              <div v-else class="thread-wrap">
                <div v-for="(msg, mIdx) in messages" :key="msg.id" class="turn-block" :class="msg.role">
                  <!-- User Bubble -->
                  <div v-if="msg.role === 'user'" class="user-msg">
                    <div class="user-bubble">{{ msg.text }}</div>
                  </div>

                  <!-- Assistant Response Block -->
                  <div v-else class="assistant-msg">
                    <div class="ai-avatar" aria-hidden="true">
                      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75">
                        <circle cx="12" cy="12" r="8.5" />
                        <path d="M12 3.5a4.25 4.25 0 0 1 0 8.5 4.25 4.25 0 0 0 0 8.5" />
                      </svg>
                    </div>

                    <div class="ai-body">
                      <!-- Dynamic Inline Workflow Accordion -->
                      <div v-if="!msg.local && !msg.conversational" class="workflow-box" :class="{ running: msg.streaming, expanded: msg.workflowExpanded }">
                        <BorderBeam :active="msg.streaming && motionLevel !== 'minimal'" :duration="4.5" />
                        <button
                          class="workflow-header"
                          type="button"
                          @click="msg.workflowExpanded = !msg.workflowExpanded"
                        >
                          <span class="wf-status-icon" :class="{ spinning: msg.streaming }">
                            <svg v-if="msg.streaming" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
                              <path d="M12 3a9 9 0 0 1 9 9" stroke-linecap="round" />
                              <circle cx="12" cy="12" r="9" opacity="0.2" />
                            </svg>
                            <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.1">
                              <path d="M5 13l4 4L19 7" stroke-linecap="round" stroke-linejoin="round" />
                            </svg>
                          </span>

                          <span class="wf-header-text">
                            {{ msg.streaming ? currentPhaseLabel(msg) : completedWorkflowLabel(msg) }}
                          </span>

                          <span v-if="msg.streaming" class="wf-timer">
                            {{ (msg.elapsedSec || 0).toFixed(1) }}s
                          </span>

                          <svg
                            class="wf-chevron"
                            :class="{ open: msg.workflowExpanded }"
                            viewBox="0 0 24 24"
                            width="15"
                            height="15"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="1.8"
                          >
                            <path d="M6 9l6 6 6-6" stroke-linecap="round" stroke-linejoin="round" />
                          </svg>
                        </button>

                        <!-- 4-Node Horizontal Celestial Deduction Theater -->
                        <div class="theater-rail" :class="{ running: msg.streaming }" aria-label="推演四幕剧场">
                          <div class="theater-track-bg" aria-hidden="true">
                            <div class="theater-track-fill" :style="{ width: `${theaterProgressPct(msg)}%` }" />
                          </div>
                          <div class="theater-nodes">
                            <div
                              v-for="node in buildTheaterNodes(msg)"
                              :key="node.key"
                              class="theater-node"
                              :class="node.state"
                            >
                              <span class="tn-orb">
                                <span v-if="node.state === 'running'" class="tn-pulse" />
                                <svg v-else-if="node.state === 'done'" viewBox="0 0 16 16" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2.4">
                                  <path d="M3.5 8.5l3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
                                </svg>
                                <span v-else class="tn-num">{{ node.num }}</span>
                              </span>
                              <span class="tn-lbl">{{ node.label }}</span>
                            </div>
                          </div>
                        </div>

                        <!-- Live Micro-Evidence Strip (visible immediately without expanding!) -->
                        <div v-if="!msg.workflowExpanded && msg.findings?.length" class="theater-findings-strip">
                          <span
                            v-for="f in msg.findings.slice(0, 3)"
                            :key="f.id"
                            class="tf-chip"
                            :class="{ warn: f.isError }"
                          >
                            <strong>{{ f.label }}</strong>
                            <span>{{ f.finding }}</span>
                          </span>
                        </div>

                        <!-- Animated shimmer bar while waiting for first token -->
                        <div v-if="msg.streaming && !msg.text" class="wf-shimmer-track">
                          <div class="wf-shimmer-bar" />
                        </div>

                        <div v-if="msg.workflowExpanded" class="workflow-details">
                          <ol class="wf-step-list">
                            <li
                              v-for="st in msg.steps"
                              :key="st.step_no"
                              class="wf-step-row"
                              :class="st.status"
                            >
                              <span class="wf-node">
                                <span v-if="st.status === 'running'" class="wf-pulse" />
                                <svg v-else-if="st.status === 'done'" viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.2">
                                  <path d="M3.5 8.5l3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
                                </svg>
                                <span v-else-if="st.status === 'warn'" class="wf-mark">!</span>
                                <span v-else-if="st.status === 'blocked'" class="wf-mark">×</span>
                                <span v-else class="wf-idle" />
                              </span>
                              <div class="wf-step-content">
                                <div class="wf-step-head">
                                  <span class="wf-step-name">{{ st.title }}</span>
                                </div>
                                <div v-if="st.summary" class="wf-step-desc">{{ displayStep(st) }}</div>
                              </div>
                            </li>
                          </ol>

                          <div v-if="msg.findings?.length" class="wf-findings">
                            <div v-for="f in msg.findings" :key="f.id" class="finding-pill" :class="{ warn: f.isError }">
                              <span class="finding-label">{{ f.label }}</span>
                              <span class="finding-sep">·</span>
                              <span class="finding-val">{{ f.finding }}</span>
                            </div>
                          </div>
                        </div>
                      </div>

                      <!-- Generative UI Inline Rich Cards (Bazi / Huangli / Tarot / Fortune / Synastry / Meihua) -->
                      <ChatRichCard
                        v-if="msg.richCards?.length"
                        :cards="msg.richCards"
                        @jump-studio="(v) => (v === 'report' ? openReportWithTarget() : onStudioNavClick(v))"
                      />

                      <!-- Streaming / Rendered Markdown Content -->
                      <div
                        v-if="msg.text"
                        class="answer-prose"
                        :class="{ 'is-streaming': msg.streaming }"
                        @click="onProseClick"
                        @mouseover="onProseMouseOver($event, msg)"
                        @mouseout="onProseMouseOut"
                      >
                        <div class="md-body" v-html="renderMarkdown(msg.text, msg.citations)" />
                        <span v-if="msg.streaming" class="stream-cursor" aria-hidden="true" />
                      </div>
                      <div v-else-if="msg.streaming" class="waiting-skeleton">
                        <span class="skeleton-line w-85" />
                        <span class="skeleton-line w-65" />
                      </div>

                      <!-- Verifiable Classic Sources -->
                      <div v-if="!msg.streaming && msg.citations?.length" class="sources-row">
                        <span class="sources-label">参考典籍</span>
                        <button
                          v-for="c in uniqueSources(msg.citations)"
                          :key="c.chunk_id"
                          class="source-chip"
                          @mouseenter="showCitePreviewAt(c.chunk_id, $event.currentTarget, c)"
                          @mouseleave="scheduleHideCitePopover"
                          @click="hoverCite = null; store.inspectCitation(c.chunk_id)"
                        >
                          <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8">
                            <path d="M5 4.5h11a2.5 2.5 0 0 1 2.5 2.5v12.5H7.5A2.5 2.5 0 0 0 5 22V4.5z" />
                            <path d="M5 19.5A2.5 2.5 0 0 1 7.5 17H18.5" />
                          </svg>
                          <span>{{ c.displayLabel }}</span>
                        </button>
                      </div>

                      <!-- Two-Step Confirmation Card -->
                      <div
                        v-for="act in msg.pendingActions || []"
                        :key="act.action_id"
                        class="confirm-box"
                        :class="act.status"
                      >
                        <div class="confirm-head">
                          <span class="confirm-title">{{ act.label }}</span>
                          <span class="mock-tag">本地模拟存储</span>
                        </div>
                        <div class="confirm-desc">{{ act.summary }}</div>
                        <div v-if="act.status === 'pending'" class="confirm-btns">
                          <button class="btn-solid" @click="store.confirmAction(msg.id, act)">确认保存</button>
                          <button class="btn-outline" @click="store.cancelAction(msg.id, act)">暂不保存</button>
                        </div>
                        <div v-else-if="act.status === 'confirmed'" class="confirm-done">
                          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M4.5 10.5l3.5 3.5 7.5-8" stroke-linecap="round" stroke-linejoin="round" />
                          </svg>
                          <span>{{ act.receipt?.message || '已保存到本地模拟档案' }}</span>
                        </div>
                        <div v-else class="confirm-cancel">已取消保存</div>
                      </div>

                      <!-- Subtle Action Toolbar -->
                      <div v-if="!msg.streaming && msg.text" class="msg-actions">
                        <button class="ghost-action" @click="copyReply(msg)">
                          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.7">
                            <rect x="9" y="9" width="11" height="11" rx="2" />
                            <path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1" />
                          </svg>
                          <span>{{ copiedId === msg.id ? '已复制' : '复制' }}</span>
                        </button>
                        <button
                          class="ghost-action"
                          :class="{ bookmarked: msg.bookmarked }"
                          @click="store.toggleBookmark(msg.id, !msg.bookmarked)"
                        >
                          <svg
                            viewBox="0 0 24 24"
                            width="14"
                            height="14"
                            :fill="msg.bookmarked ? 'currentColor' : 'none'"
                            stroke="currentColor"
                            stroke-width="1.7"
                          >
                            <path d="M6 4h12a1 1 0 0 1 1 1v15.5l-7-4.2-7 4.2V5a1 1 0 0 1 1-1z" stroke-linejoin="round" />
                          </svg>
                          <span>{{ msg.bookmarked ? '已收藏' : '收藏' }}</span>
                        </button>
                        <button v-if="(msg.failed || msg.interrupted || msg.retryable) && messages[mIdx-1]?.role === 'user'" class="ghost-action" :disabled="busy" @click="store.sendMessage(messages[mIdx-1].text)">重试</button>
                        <span role="status" v-if="msg.error && msg.error !== msg.text">{{ msg.error }}</span>
                        <span v-if="msg.interrupted" class="interrupted-tag">已手动停止</span>
                      </div>

                      <!-- Contextual Follow-up Suggestions (only on latest completed assistant message) -->
                      <div
                        v-if="!msg.streaming && mIdx === messages.length - 1 && msg.followUps?.length"
                        class="followup-row"
                      >
                        <button
                          v-for="fu in msg.followUps"
                          :key="fu"
                          class="followup-chip"
                          @click="store.sendMessage(fu)"
                        >
                          <span>{{ fu }}</span>
                          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7">
                            <path d="M7 5l5 5-5 5" stroke-linecap="round" stroke-linejoin="round" />
                          </svg>
                        </button>
                      </div>

                      <!-- Cross-Studio Actionable Bridges (Deep-Link from AI Insight into Interactive Studios) -->
                      <div
                        v-if="!msg.streaming && mIdx === messages.length - 1 && deriveStudioBridges(msg).length"
                        class="studio-bridges-row"
                      >
                        <span class="sb-kicker">交互工作台联动</span>
                        <button
                          v-for="br in deriveStudioBridges(msg)"
                          :key="br.view"
                          type="button"
                          class="studio-bridge-btn"
                          @click="br.view === 'report' ? openReportWithTarget() : onStudioNavClick(br.view)"
                        >
                          <span class="sbb-tag">{{ br.tag }}</span>
                          <span>{{ br.label }}</span>
                          <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.9">
                            <path d="M6 10h8M11 6l4 4-4 4" stroke-linecap="round" stroke-linejoin="round" />
                          </svg>
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Floating Bottom Composer -->
            <div class="composer-area">
              <div class="composer-shell">
                <!-- @Profile Mention Popover -->
                <div v-if="mentionOpen && filteredMentionProfiles.length" class="mention-popover" role="listbox">
                  <div class="mp-head">选择要挂载对比的命盘档案（支持多选）</div>
                  <button
                    v-for="(prof, pIdx) in filteredMentionProfiles"
                    :key="prof.id"
                    type="button"
                    class="mp-item"
                    :class="{ active: pIdx === mentionActiveIdx }"
                    @mousedown.prevent="selectMentionProfile(prof)"
                  >
                    <div class="mp-main">
                      <strong>@{{ prof.name }}</strong>
                      <span class="mp-tag">{{ prof.tag }}</span>
                    </div>
                    <span class="mp-sub">{{ prof.birth_date }} {{ prof.birth_place }} {{ prof.bazi_summary }}</span>
                  </button>
                </div>

                <!-- Attached Mention Chips -->
                <div v-if="attachedMentions.length" class="attached-mentions-bar">
                  <span v-for="am in attachedMentions" :key="am.id" class="am-chip">
                    <strong>@{{ am.name }}</strong>
                    <span>{{ am.birth_date }}</span>
                    <button type="button" class="am-del" @click="removeAttachedMention(am.id)">×</button>
                  </span>
                </div>

                <textarea
                  ref="composerInputEl" aria-label="问题"
                  v-model="draftInput"
                  rows="2"
                  placeholder="输入问题，按 @ 选择档案"
                  :disabled="busy"
                  @input="onComposerInput"
                  @keydown="onKeydown"
                />
                <div class="composer-actions">
                  <div class="composer-left-tools">
                    <button
                      class="tarot-shortcut"
                      type="button"
                      title="引用已存命盘档案（也可直接输入 @）"
                      :disabled="busy"
                      @click="openMentionButton"
                    >
                      <span>@档案</span>
                    </button>
                    <button
                      class="tarot-shortcut"
                      type="button"
                      title="打开灵感占卜台"
                      :disabled="busy"
                      @click="activeView = 'divination'"
                    >
                      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7">
                        <rect x="6" y="3.5" width="12" height="17" rx="2" />
                        <path d="M12 8.5l1.3 2.7 2.7.7-2 1.9.5 2.7-2.5-1.3-2.5 1.3.5-2.7-2-1.9 2.7-.7z" />
                      </svg>
                      <span>占卜</span>
                    </button>

                    <div class="persona-seg" role="group" aria-label="AI 导师人设">
                      <button
                        v-for="po in PERSONA_OPTIONS"
                        :key="po.key"
                        type="button"
                        class="persona-pill"
                        :class="{ active: persona === po.key }"
                        :title="po.tip"
                        @click="persona = po.key"
                      >
                        {{ po.label }}
                      </button>
                    </div>
                  </div>

                  <button v-if="busy" class="stop-btn" type="button" @click="store.stopGeneration()">
                    <span class="stop-square" />
                    <span>停止</span>
                  </button>
                  <button v-else class="send-btn" type="button" :disabled="!draftInput.trim()" @click="onSend">
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M12 19V5M6 11l6-6 6 6" stroke-linecap="round" stroke-linejoin="round" />
                    </svg>
                  </button>
                </div>
              </div>
            </div>
            </div>
        </main>

        <!-- Extracted Modular Right Chart & Live Workflow Panel -->
        <SessionRightPanel
          :visible="rightPanelVisible"
          @close="showRightPanel = false"
          @import-chart="onImportChartToSession"
          @quick-import="quickImportAppProfile"
          @open-natal="activeView = 'natal'"
        />
      </div>
    </div>

    <!-- Extracted Modular Slide-over Drawers (Citation + Local Mock Archive) -->
    <CitationDrawer v-if="inspectedCitation || activeDbDrawer"
      :active-db-title="activeDbTitle"
      :active-db-rows="activeDbRows"
      @activate-profile="onActivateProfileFromDrawer"
      @drawer-link-click="onDrawerLinkClick"
    />

    <!-- Extracted Modular Settings Modal (Includes Direct Browser BYOK / Local Ollama AI!) -->
    <ReadingDrawer />
    <SettingsModal v-if="showSettingsModal"
      :open="showSettingsModal"
      :persona-options="PERSONA_OPTIONS"
      :api-base-input="apiBaseInput"
      :provider-status="providerStatus"
      :initial-show-advanced="showAdvancedConn"
      @update:api-base-input="(v) => (apiBaseInput = v)"
      @close="showSettingsModal = false"
      @save-api-base="onSaveApiBase"
      @launch-tour="launchSpotlightTour"
      @open-cmd-palette="showCmdPalette = true"
      @open-admin="openAdminConsole"
    />

    <!-- First-Visit 3-Step Onboarding Wizard -->
    <OnboardingWizard v-if="showOnboarding"
      :open="showOnboarding"
      @close="showOnboarding = false"
      @completed="onOnboardingComplete"
    />

    <!-- Persistent Interactive Site Guide & Feature Walkthrough Modal -->
    <SiteGuideModal v-if="showGuideModal"
      :open="showGuideModal"
      :has-profile="appProfiles.length > 0"
      @close="showGuideModal = false"
      @navigate="(v) => (v === 'report' ? openReportWithTarget() : onStudioNavClick(v))"
    />

    <!-- Global ⌘K / Ctrl+K Celestial Command Palette -->
    <CommandPaletteModal
      :open="showCmdPalette"
      @close="showCmdPalette = false"
      @start-tour="launchSpotlightTour"
    />

    <!-- Desktop Hover Citation Preview Popover -->
    <Teleport to="body">
      <div
        v-if="hoverCite"
        class="cite-hover-popover"
        :class="{ above: hoverCite.above }"
        :style="{ left: `${hoverCite.x}px`, top: `${hoverCite.y}px` }"
        @mouseenter="clearCiteHideTimer"
        @mouseleave="scheduleHideCitePopover"
      >
        <div class="chp-head">
          <strong>{{ hoverCite.book }}</strong>
          <span v-if="hoverCite.chapter">{{ hoverCite.chapter }}</span>
        </div>
        <p class="chp-body">
          {{ hoverCite.loading ? '正在提取典籍原文…' : hoverCite.text || '点击展开完整典籍原文与注疏' }}
        </p>
        <button
          type="button"
          class="chp-link"
          @click="const cid = hoverCite.chunkId; hoverCite = null; store.inspectCitation(cid)"
        >
          展开完整典籍原文 →
        </button>
      </div>
    </Teleport>

    <!-- Mobile Native Bottom Tab Bar (< 768px) -->
    <nav class="mobile-bottom-bar" aria-label="移动端底部导航">
      <span class="nav-track" aria-hidden="true" :style="{'--position':Math.max(0,mobileIndex),opacity:mobileIndex<0?0:1}" />
      <button type="button" class="mb-tab" :class="{ active: activeView === 'daily' }" :aria-current="activeView === 'daily' ? 'page':undefined" @click="onStudioNavClick('daily')">
        <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.75">
          <circle cx="12" cy="12" r="4.2" />
          <path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.5 1.5M16.9 16.9l1.5 1.5M18.4 5.6l-1.5 1.5M7.1 16.9l-1.5 1.5" stroke-linecap="round" />
        </svg>
        <span>今日</span>
      </button>
      <button type="button" class="mb-tab" :class="{ active: activeView === 'natal' }" :aria-current="activeView === 'natal' ? 'page':undefined" @click="onStudioNavClick('natal')">
        <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.75">
          <circle cx="12" cy="12" r="8.5" />
          <path d="M12 3.5v17M3.5 12h17" />
        </svg>
        <span>排盘</span>
      </button>
      <button type="button" class="mb-tab" :class="{ active: activeView === 'report' }" :aria-current="activeView === 'report' ? 'page':undefined" @click="onStudioNavClick('report')">
        <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.75">
          <path d="M6 3.5h9l4 4V20a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1z" />
          <path d="M14.5 3.5V8H19M8.5 12.5h7M8.5 16h5" stroke-linecap="round" />
        </svg>
        <span>报告</span>
      </button>
      <button type="button" class="mb-tab" :class="{ active: activeView === 'chat' }" :aria-current="activeView === 'chat' ? 'page':undefined" @click="onStudioNavClick('chat')">
        <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.75">
          <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1.1-4.8A8 8 0 1 1 21 12z" stroke-linejoin="round" />
        </svg>
        <span>问答</span>
      </button>
      <button type="button" class="mb-tab" :class="{ active: activeView === 'profile' }" :aria-current="activeView === 'profile' ? 'page':undefined" @click="onStudioNavClick('profile')">
        <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.75">
          <circle cx="12" cy="8.5" r="3.5" />
          <path d="M5.5 19.5c1.2-3.2 3.8-4.8 6.5-4.8s5.3 1.6 6.5 4.8" stroke-linecap="round" />
        </svg>
        <span>我的</span>
      </button>
    </nav>
  </div>
</template>

<style scoped>
.home-link,.term-link {color:var(--jade-700);padding:0 7px;display:inline-flex;align-items:center;min-height:44px;white-space:nowrap;cursor:pointer;font-size:14px;background:none;border:0;text-decoration:none}
.term-list {width:min(430px,90vw);border:1px solid var(--border-strong);border-radius:16px;background:var(--surface);color:var(--ink-900);max-height:78dvh;padding:24px}
.term-list::backdrop{background:#10272299}
.term-list button{float:right}
.term-list summary{line-height:44px;cursor:pointer;border-top:1px solid var(--border-hairline)}
.chat-mode {font-size:13px;padding:6px 14px;display:flex;align-items:center;justify-content:center;gap:14px;background:var(--bg-surface);color:var(--ink-700)}
.chat-mode button {color:var(--jade-700);cursor:pointer;white-space:nowrap;background:none;border:0}
.brand {cursor:pointer}

.app-shell {
  position: relative;
  z-index: 1;
  display: flex;
  height: 100dvh;
  background: transparent;
  overflow: hidden;
}

/* Left Sidebar (Frosted Glass) */
.sidebar {
  width: 248px;
  flex-shrink: 0;
  background: var(--bg-sidebar);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  border-right: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  padding: 14px 12px;
  transition: width 0.24s var(--ease-spring), padding 0.24s var(--ease-spring), opacity 0.18s ease;
  overflow: hidden;
}

/* Icon-Only Mini-Rail when Collapsed on Desktop (68px sleek icon column!) */
.sidebar.collapsed {
  width: 68px;
  padding: 14px 10px;
  opacity: 1;
  pointer-events: auto;
}

.brand-header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.sidebar.collapsed .brand-header-row {
  flex-direction: column;
  gap: 8px;
}

.sidebar.collapsed .brand {
  padding: 0;
  justify-content: center;
  cursor: pointer;
}

.sidebar.collapsed .brand-name,
.sidebar.collapsed .group-title,
.sidebar.collapsed .badge-num,
.sidebar.collapsed .new-chat-btn > span,
.sidebar.collapsed .side-btn > span:not(.nav-spring-pill),
.sidebar.collapsed .chat-history-group {
  display: none;
}

.sidebar.collapsed .new-chat-btn {
  width: 44px;
  height: 38px;
  margin: 0 auto;
  padding: 0;
}

.sidebar.collapsed .sidebar-scroll {
  gap: 10px;
  align-items: center;
}

.sidebar.collapsed .side-group {
  width: 100%;
  align-items: center;
  gap: 4px;
}

.sidebar.collapsed .side-group + .side-group {
  padding-top: 8px;
  border-top: 1px solid var(--border-hairline);
}

.sidebar.collapsed .side-btn {
  width: 44px;
  height: 38px;
  padding: 0;
  justify-content: center;
}

.sidebar.collapsed .sidebar-bottom {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.sidebar-rail-toggle {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-600);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.sidebar-rail-toggle:hover {
  border-color: var(--jade-700);
  color: var(--jade-950);
  background: var(--jade-50);
}

.mobile-menu-btn {
  display: none;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
}

.icon-only-btn {
  padding: 6px;
  width: 32px;
  height: 32px;
  justify-content: center;
}

/* Live Soundscape Equalizer Bars (SVG for crisp cross-viewport visibility) */
.sound-eq-svg {
  display: inline-block;
  flex-shrink: 0;
  overflow: visible;
}

.eq-bar {
  fill: var(--gold-500);
  transform-box: fill-box;
  transform-origin: center bottom;
  animation: eqBounce 0.9s ease-in-out infinite;
}

.eq-b1 {
  animation-delay: 0s;
}

.eq-b2 {
  animation-delay: 0.22s;
}

.eq-b3 {
  animation-delay: 0.44s;
}

@keyframes eqBounce {
  0%, 100% { transform: scaleY(0.42); }
  50% { transform: scaleY(1); }
}

.chat-view-col {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.composer-left-tools {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.persona-seg {
  display: inline-flex;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
  padding: 2px;
  gap: 2px;
}

.persona-pill {
  border: none;
  background: transparent;
  color: var(--ink-500);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.14s ease, color 0.14s ease;
}

.persona-pill:hover {
  color: var(--jade-900);
}

.persona-pill.active {
  background: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.ghost-action.bookmarked {
  color: var(--jade-900);
  background: var(--jade-50);
}

.theme-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 5px 11px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.theme-toggle-btn:hover {
  border-color: var(--jade-700);
  color: var(--jade-950);
  background: var(--jade-50);
}

.panel-heading-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.panel-import-select {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--jade-950);
  border-radius: 7px;
  padding: 3px 7px;
  font-size: 11.5px;
  max-width: 118px;
  cursor: pointer;
}

.empty-chart-box {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.quick-import-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.quick-import-btn {
  width: 100%;
  border: 1px solid var(--border-hairline);
  background: var(--jade-50);
  color: var(--jade-950);
  border-radius: 9px;
  padding: 7px 10px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.14s ease, background 0.14s ease;
}

.quick-import-btn em {
  font-style: normal;
  font-weight: 400;
  font-size: 11px;
  color: var(--ink-500);
}

.quick-import-btn:hover {
  border-color: var(--jade-700);
}

.sidebar-top {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-bottom: 14px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 2px 6px;
}

.brand-mark {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--jade-900);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.brand-name {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  color: var(--jade-950);
  letter-spacing: 0.04em;
}

.new-chat-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-900);
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.new-chat-btn:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
  background: var(--jade-50);
}

.sidebar-scroll {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 4px 0;
}

.side-group {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.group-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px 4px;
}

.group-title {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-500);
  padding: 0 8px 4px;
}

.group-title-row .group-title {
  padding: 0;
}

.mock-tag {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--jade-900);
  background: var(--jade-100);
  padding: 1px 6px;
  border-radius: 999px;
}

.side-btn {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  border: none;
  background: transparent;
  color: var(--ink-700);
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 13.5px;
  cursor: pointer;
  text-align: left;
  transition: background 0.15s, color 0.15s;
}

.side-btn > svg,
.side-btn > span {
  position: relative;
  z-index: 1;
}

.nav-spring-pill {
  position: absolute;
  inset: 0;
  border-radius: 10px;
  background: var(--jade-100);
  border: 1px solid rgba(59, 176, 164, 0.34);
  box-shadow: 0 2px 10px rgba(20, 73, 68, 0.12);
  z-index: 0;
  pointer-events: none;
}

.side-btn:hover {
  background: var(--bg-hover);
  color: var(--ink-900);
}

.side-btn.active {
  background: transparent;
  color: var(--jade-950);
  font-weight: 600;
}

.badge-num {
  margin-left: auto;
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--ink-500);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
  padding: 0 7px;
  line-height: 18px;
}

.chat-history-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 10px;
  border-radius: 9px;
  cursor: pointer;
  color: var(--ink-700);
  font-size: 13px;
  transition: background 0.15s;
}

.chat-history-item:hover {
  background: var(--bg-hover);
}

.chat-history-item.active {
  background: var(--bg-surface);
  color: var(--ink-900);
  font-weight: 600;
  border: 1px solid var(--border-hairline);
}

.chat-history-title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-del-btn {
  border: none;
  background: transparent;
  color: var(--ink-400);
  padding: 2px;
  border-radius: 5px;
  cursor: pointer;
  opacity: 0;
  display: inline-flex;
  transition: opacity 0.15s, color 0.15s;
}

.chat-history-item:hover .chat-del-btn {
  opacity: 1;
}

.chat-del-btn:hover {
  color: var(--red-700);
}

.sidebar-bottom {
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}

/* Main Column */
.main-column {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  height: 54px;
  padding: 0 22px;
  background: var(--topbar-bg);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-shrink: 0;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.topbar-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-900);
}

.back-chat-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;
}

.back-chat-pill:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
  background: var(--jade-50);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.notice-pill {
  font-size: 12px;
  color: var(--ink-500);
  background: var(--bg-sidebar);
  padding: 4px 12px;
  border-radius: 999px;
}

.panel-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 8px;
  padding: 5px 10px;
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}

.panel-toggle-btn.active,
.panel-toggle-btn:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
}

.content-split {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
}

.content-split.has-right {
  grid-template-columns: minmax(0, 1fr) 296px;
}

/* Center Chat Stage */
.chat-stage {
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
}

.tarot-container {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.chat-feed {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 16px;
}

/* Welcome View */
.welcome-stage {
  max-width: 720px;
  margin: 6vh auto 0;
  padding: 18px 16px 36px;
  border-radius: 24px;
  text-align: center;
  background: radial-gradient(ellipse at 50% 30%, rgba(12, 27, 26, 0.24), transparent 72%);
  animation: fade-rise 0.35s cubic-bezier(0.16, 1, 0.3, 1);
}

.welcome-orb-stage {
  display: flex;
  justify-content: center;
  margin-bottom: 10px;
}

.orb-ring-cw {
  transform-origin: 40px 40px;
  animation: spin-slow 24s linear infinite;
}

.welcome-emblem {
  width: 56px;
  height: 56px;
  margin: 0 auto 18px;
  border-radius: 16px;
  background: var(--jade-100);
  color: var(--jade-900);
  display: flex;
  align-items: center;
  justify-content: center;
}

.welcome-heading {
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--jade-950);
}

.welcome-copy {
  margin: 0 auto 18px;
  max-width: 540px;
  color: var(--ink-500);
  font-size: 14.5px;
}

.emotion-shutter-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  flex-wrap: wrap;
  max-width: 680px;
  margin: 0 auto 14px;
}

.es-lbl {
  font-size: 12px;
  color: var(--ink-500);
  font-weight: 600;
}

.es-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-950);
  font-size: 12px;
  cursor: pointer;
  backdrop-filter: blur(10px);
  transition: transform 0.16s var(--ease-spring), border-color 0.16s ease, box-shadow 0.16s ease;
}

.es-chip span {
  color: var(--ink-500);
  font-weight: 400;
}

.es-chip:hover,
.es-chip.active {
  border-color: #cfa962;
  transform: translateY(-1.5px);
  box-shadow: 0 4px 14px rgba(207, 169, 98, 0.24);
}

.welcome-profile-bar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0 auto 20px;
  padding: 6px 14px;
  border-radius: 999px;
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.22);
  font-size: 12.5px;
  color: var(--ink-700);
}

.welcome-profile-bar.empty {
  background: var(--bg-surface);
  border-color: var(--border-hairline);
}

.welcome-profile-bar strong {
  color: var(--jade-950);
}

.wpb-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--jade-700);
  flex-shrink: 0;
}

.wpb-link {
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  padding: 0 2px;
}

.wpb-link:hover {
  text-decoration: underline;
}

.prompt-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  text-align: left;
}

.prompt-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 15px 17px;
  cursor: pointer;
  transition: border-color 0.18s, background 0.18s, transform 0.18s;
}

.prompt-card:hover {
  border-color: var(--jade-700);
  background: var(--jade-50);
  transform: translateY(-1px);
}

.prompt-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 5px;
}

.prompt-card-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-900);
}

.prompt-card-tag {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--jade-900);
  white-space: nowrap;
  flex-shrink: 0;
}

.prompt-card-desc {
  font-size: 12.5px;
  color: var(--ink-500);
  line-height: 1.55;
}

/* Conversation Thread */
.thread-wrap {
  max-width: 780px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.user-msg {
  display: flex;
  justify-content: flex-end;
}

.user-bubble {
  max-width: 78%;
  background: var(--bg-hover);
  color: var(--ink-900);
  border-radius: 16px 16px 4px 16px;
  padding: 11px 16px;
  white-space: pre-wrap;
  line-height: 1.6;
}

.assistant-msg {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.ai-avatar {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--jade-900);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
}

.ai-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* Dynamic Inline Workflow Box */
.workflow-box {
  position: relative;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  overflow: hidden;
  transition: border-color 0.2s;
}

.workflow-box.running {
  border-color: rgba(27, 99, 92, 0.42);
}

.workflow-header {
  width: 100%;
  border: none;
  background: transparent;
  padding: 10px 14px;
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  color: var(--ink-700);
  font-size: 13px;
  text-align: left;
}

.workflow-header:hover {
  background: var(--bg-subtle);
}

.wf-status-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--jade-700);
  flex-shrink: 0;
}

.wf-status-icon.spinning svg {
  animation: spin-slow 1.1s linear infinite;
}

.wf-header-text {
  flex: 1;
  font-weight: 500;
  color: var(--ink-900);
}

.wf-timer {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--jade-700);
  font-weight: 600;
}

.wf-chevron {
  color: var(--ink-400);
  transition: transform 0.18s;
}

.wf-chevron.open {
  transform: rotate(180deg);
}

.wf-shimmer-track {
  height: 2px;
  width: 100%;
  background: var(--jade-100);
  overflow: hidden;
}

.wf-shimmer-bar {
  height: 100%;
  width: 100%;
  background: linear-gradient(90deg, transparent 0%, var(--jade-700) 50%, transparent 100%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.6s ease-in-out infinite;
}

.workflow-details {
  padding: 6px 14px 12px;
  border-top: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
}

.wf-step-list {
  list-style: none;
  margin: 4px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.wf-step-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  font-size: 12.5px;
}

.wf-node {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
  background: var(--bg-sidebar);
  color: var(--ink-400);
}

.wf-step-row.done .wf-node {
  background: var(--jade-100);
  color: var(--jade-700);
}

.wf-step-row.running .wf-node {
  background: var(--jade-100);
}

.wf-step-row.warn .wf-node {
  background: var(--amber-100);
  color: var(--amber-700);
}

.wf-step-row.blocked .wf-node {
  background: var(--red-100);
  color: var(--red-700);
}

.wf-pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--jade-700);
  animation: pulse-jade 1.1s ease-in-out infinite;
}

.wf-idle {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--border-strong);
}

.wf-mark {
  font-size: 11px;
  font-weight: 700;
}

.wf-step-content {
  flex: 1;
  min-width: 0;
}

.wf-step-head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.wf-step-name {
  font-weight: 600;
  color: var(--ink-900);
}

.wf-step-row.pending .wf-step-name,
.wf-step-row.skipped .wf-step-name {
  color: var(--ink-400);
  font-weight: 400;
}

.wf-step-time {
  font-size: 11px;
  color: var(--ink-400);
  font-variant-numeric: tabular-nums;
}

.wf-step-desc {
  font-size: 12px;
  color: var(--ink-500);
  margin-top: 1px;
}

.wf-findings {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--border-hairline);
}

.finding-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 7px;
  background: var(--jade-50);
  color: var(--jade-900);
}

.finding-pill.warn {
  background: var(--amber-100);
  color: var(--amber-700);
}

.finding-label {
  font-weight: 600;
}

.finding-sep {
  opacity: 0.45;
}

/* Streaming Answer Prose */
.answer-prose {
  position: relative;
  padding: 2px 2px 0;
}

.stream-cursor {
  display: inline-block;
  width: 2px;
  height: 15px;
  background: var(--jade-700);
  vertical-align: text-bottom;
  margin-left: 2px;
  animation: blink-caret 0.9s steps(1) infinite;
}

.waiting-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px 0;
}

.skeleton-line {
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(90deg, var(--bg-sidebar) 25%, #e5e2d8 50%, var(--bg-sidebar) 75%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.5s linear infinite;
}

.skeleton-line.w-85 {
  width: 85%;
}

.skeleton-line.w-65 {
  width: 62%;
}

/* Sources Row */
.sources-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding-top: 4px;
}

.sources-label {
  font-size: 12px;
  color: var(--ink-500);
  margin-right: 2px;
}

.source-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--jade-900);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.source-chip:hover {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

/* Two-Step Confirmation Card */
.confirm-box {
  max-width: 480px;
  background: var(--bg-surface);
  border: 1px solid var(--jade-700);
  border-radius: var(--radius-md);
  padding: 14px 16px;
}

.confirm-box.confirmed {
  border-color: #9dc5bf;
  background: var(--jade-50);
}

.confirm-box.cancelled {
  border-color: var(--border-hairline);
  background: var(--bg-subtle);
}

.confirm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.confirm-title {
  font-weight: 600;
  color: var(--ink-900);
}

.confirm-desc {
  font-size: 13.5px;
  color: var(--ink-700);
  margin-bottom: 12px;
}

.confirm-btns {
  display: flex;
  gap: 8px;
}

.btn-solid {
  background: var(--jade-700);
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 7px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}

.btn-solid:hover {
  background: var(--jade-900);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 7px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-outline.sm {
  padding: 4px 10px;
  font-size: 12px;
}

.btn-outline:hover {
  border-color: var(--ink-700);
  color: var(--ink-900);
}

.confirm-done {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--jade-900);
  font-size: 13px;
  font-weight: 600;
}

.confirm-cancel {
  font-size: 13px;
  color: var(--ink-500);
}

/* Message Footer Actions & Followups */
.msg-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ghost-action {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12px;
  padding: 3px 6px;
  border-radius: 6px;
  cursor: pointer;
}

.ghost-action:hover {
  background: var(--bg-hover);
  color: var(--ink-900);
}

.interrupted-tag {
  font-size: 12px;
  color: var(--amber-700);
}

.followup-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}

.followup-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 6px 13px;
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background 0.15s;
}

.followup-chip:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
  background: var(--jade-50);
}

/* Bottom Floating Composer */
.composer-area {
  padding: 12px 28px 20px;
}

.composer-shell {
  max-width: 780px;
  margin: 0 auto;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-lg);
  padding: 10px 12px 10px 16px;
  box-shadow: var(--shadow-float);
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.15s;
}

.composer-shell:focus-within {
  border-color: var(--jade-700);
}

.composer-shell textarea {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-size: 14.5px;
  line-height: 1.55;
  color: var(--ink-900);
}

.composer-shell textarea::placeholder {
  color: var(--ink-400);
}

.composer-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tarot-shortcut {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: none;
  background: var(--bg-subtle);
  color: var(--ink-700);
  border-radius: 8px;
  padding: 5px 10px;
  font-size: 12.5px;
  cursor: pointer;
}

.tarot-shortcut:hover:not(:disabled) {
  background: var(--jade-100);
  color: var(--jade-900);
}

.send-btn {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: none;
  background: var(--jade-700);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background 0.15s, opacity 0.15s;
}

.send-btn:hover:not(:disabled) {
  background: var(--jade-900);
}

.send-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.stop-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-900);
  border-radius: 9px;
  padding: 6px 12px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.stop-btn:hover {
  border-color: var(--red-700);
  color: var(--red-700);
}

.stop-square {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  background: currentColor;
}

/* Right Chart & Workflow Panel */
.right-panel {
  background: var(--bg-subtle);
  border-left: 1px solid var(--border-hairline);
  padding: 18px 16px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.panel-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.panel-heading {
  margin: 0;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--jade-950);
}

.profile-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-500);
  font-variant-numeric: tabular-nums;
}

.bazi-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
}

.pillar-col {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 8px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.pillar-col.primary {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.pillar-lbl {
  font-size: 10.5px;
  color: var(--ink-500);
}

.pillar-val {
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-900);
}

.pillar-col.primary .pillar-val {
  color: var(--jade-900);
}

.astro-strip {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}

.astro-item {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 7px 6px;
  text-align: center;
}

.astro-lbl {
  display: block;
  font-size: 10.5px;
  color: var(--ink-500);
}

.astro-val {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-900);
}

.empty-hint {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-400);
  line-height: 1.55;
}

.tarot-strip {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 12px;
}

.tarot-strip-head {
  display: flex;
  justify-content: space-between;
  font-weight: 600;
  color: var(--jade-900);
  margin-bottom: 6px;
}

.tarot-seed {
  color: var(--ink-400);
  font-weight: 400;
}

.tarot-strip-row {
  display: flex;
  justify-content: space-between;
  padding: 2px 0;
}

.t-pos {
  color: var(--ink-500);
}

.t-card {
  color: var(--ink-900);
  font-weight: 500;
}

.side-trace {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.side-trace-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
}

.side-dot {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--bg-sidebar);
  color: var(--ink-400);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
  font-size: 11px;
  font-weight: 700;
}

.side-trace-row.done .side-dot {
  background: var(--jade-100);
  color: var(--jade-700);
}

.side-trace-row.running .side-dot {
  background: var(--jade-100);
}

.side-trace-row.warn .side-dot {
  background: var(--amber-100);
  color: var(--amber-700);
}

.side-trace-row.blocked .side-dot {
  background: var(--red-100);
  color: var(--red-700);
}

.side-trace-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-900);
}

.side-trace-row.pending .side-trace-name,
.side-trace-row.skipped .side-trace-name {
  color: var(--ink-400);
  font-weight: 400;
}

.side-trace-desc {
  font-size: 11.5px;
  color: var(--ink-500);
  margin-top: 1px;
  line-height: 1.45;
}

/* Slide-over Drawers & Modals */
.drawer-scrim,
.modal-scrim {
  position: fixed;
  inset: 0;
  background: rgba(18, 30, 27, 0.36);
  display: flex;
  z-index: 120;
}

.drawer-scrim {
  justify-content: flex-end;
}

.modal-scrim {
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.drawer-panel {
  width: 100%;
  max-width: 480px;
  height: 100%;
  background: var(--bg-surface);
  padding: 22px 24px;
  overflow-y: auto;
  box-shadow: var(--shadow-modal);
}

.drawer-panel.wide {
  max-width: 560px;
}

.modal-box {
  width: 100%;
  max-width: 480px;
  background: var(--bg-surface);
  border-radius: var(--radius-lg);
  padding: 22px 24px;
  box-shadow: var(--shadow-modal);
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.drawer-head h3 {
  margin: 0;
  font-size: 16.5px;
  color: var(--jade-950);
}

.close-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  padding: 4px;
  border-radius: 7px;
  cursor: pointer;
  display: inline-flex;
}

.close-btn:hover {
  background: var(--bg-hover);
  color: var(--ink-900);
}

.drawer-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  color: var(--ink-500);
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 14px;
}

.source-id-tag,
.receipt-code {
  font-size: 11px;
  color: var(--ink-400);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

.drawer-excerpt {
  white-space: pre-wrap;
  line-height: 1.8;
  font-size: 14px;
  color: var(--ink-900);
}

.drawer-sub {
  margin: 0 0 14px;
  font-size: 12.5px;
  color: var(--ink-500);
}

.empty-drawer {
  padding: 32px 0;
  text-align: center;
  color: var(--ink-400);
  font-size: 13.5px;
}

.archive-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.archive-row {
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.archive-title {
  font-weight: 600;
  color: var(--ink-900);
  margin-bottom: 4px;
}

.archive-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--ink-500);
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
}

.field-group label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-700);
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.field-input {
  border: 1px solid var(--border-strong);
  border-radius: 9px;
  padding: 8px 11px;
  font-size: 13.5px;
  color: var(--ink-900);
  background: var(--bg-surface);
}

.divider-line {
  height: 1px;
  background: var(--border-hairline);
  margin: 14px 0;
}

.status-note {
  font-size: 12.5px;
  color: var(--jade-900);
  background: var(--jade-50);
  padding: 8px 10px;
  border-radius: 8px;
}

.pages-backend-banner {
  align-self: center;
  width: fit-content;
  max-width: min(680px, calc(100% - 24px));
  margin: 10px 0 0;
  padding: 2px 4px 2px 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 13px;
  color: var(--ink-700);
  box-shadow: 0 3px 12px #071c260a;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
}
.service-status,.notice-actions,.notice-actions button { display:flex;align-items:center; }
.service-status { min-width:0;gap:8px;line-height:1.5;overflow-wrap:anywhere; }
.service-status svg { flex:none;color:var(--amber-700); }
.notice-actions { flex:none;gap:2px; }
.notice-actions button {
  min-width:36px;min-height:36px;padding:0 10px;justify-content:center;
  background:none;border:none;border-radius:9px;font:inherit;cursor:pointer;color:var(--ink-700);
}
.notice-actions button:first-child { color:var(--jade-700);font-weight:600;background:var(--bg-subtle); }
.notice-actions button:hover:not(:disabled) { background:var(--bg-hover);color:var(--ink-900); }
.notice-actions button:focus-visible { outline:2px solid var(--jade-700);outline-offset:-2px; }
.notice-actions button:disabled { opacity:.6;cursor:wait; }
.notice-actions .notice-close { color:var(--ink-500);padding:0; }
@media(max-width:600px) {
  .pages-backend-banner { gap:6px;font-size:13px;padding-left:10px; }
  .notice-actions button { min-width:44px;min-height:44px;padding:0 7px; }
  .service-status { gap:5px; }
  .warming-pill span:last-child { display:none; }
}

.right-panel-scrim,
.rp-mobile-head {
  display: none;
}

.mobile-scrim {
  display: none;
}

.mobile-bottom-bar {
  display: none;
}

@media (max-width: 1100px) {
  .content-split.has-right {
    grid-template-columns: minmax(0, 1fr);
  }
  .right-panel-scrim {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(15, 35, 32, 0.34);
    z-index: 66;
  }
  .right-panel {
    position: fixed;
    top: 52px;
    right: 0;
    bottom: 0;
    width: min(320px, 88vw);
    z-index: 68;
    background: var(--bg-surface);
    border-left: 1px solid var(--border-hairline);
    box-shadow: var(--shadow-modal);
    animation: fade-rise 0.16s var(--ease-spring);
  }
  .rp-mobile-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 0 10px;
    margin-bottom: 10px;
    border-bottom: 1px solid var(--border-hairline);
    font-size: 13.5px;
    font-weight: 700;
    color: var(--jade-950);
  }
  .rp-mobile-close {
    border: 1px solid var(--border-hairline);
    background: var(--bg-canvas);
    color: var(--ink-600);
    width: 28px;
    height: 28px;
    border-radius: 8px;
    font-size: 18px;
    line-height: 1;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
}

@media (max-width: 768px) {
  .app-shell {
    overflow-x: hidden;
  }
  .topbar {
    height: 52px;
    padding: 0 10px;
    gap: 6px;
  }
  .topbar-left {
    flex: 1;
    min-width: 0;
    gap: 7px;
  }
  .topbar-title {
    font-size: 14px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .back-chat-pill {
    display: none;
  }
  .topbar-right {
    gap: 5px;
    flex-shrink: 0;
  }
  .theme-toggle-btn,
  .panel-toggle-btn {
    padding: 6px 8px;
    min-height: 32px;
    min-width: 32px;
    justify-content: center;
  }
  .theme-toggle-btn span,
  .panel-toggle-btn span {
    display: none;
  }
  .right-panel {
    bottom: 60px;
  }
  .mobile-scrim {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(15, 35, 32, 0.36);
    z-index: 65;
  }
  .mobile-menu-btn {
    display: inline-flex;
  }
  .sidebar-rail-toggle {
    display: none;
  }
  .sidebar {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    width: min(276px, 84vw);
    z-index: 70;
    transform: translateX(-105%);
    transition: transform 0.24s var(--ease-spring);
    box-shadow: var(--shadow-modal);
  }
  .sidebar.collapsed {
    width: min(276px, 84vw);
    padding: 14px 12px;
    opacity: 1;
    pointer-events: auto;
  }
  .sidebar.collapsed .brand-header-row {
    flex-direction: row;
  }
  .sidebar.collapsed .brand-name,
  .sidebar.collapsed .group-title,
  .sidebar.collapsed .badge-num,
  .sidebar.collapsed .new-chat-btn > span,
  .sidebar.collapsed .side-btn > span:not(.nav-spring-pill),
  .sidebar.collapsed .chat-history-group {
    display: revert;
  }
  .sidebar.collapsed .new-chat-btn,
  .sidebar.collapsed .side-btn {
    width: 100%;
    height: auto;
    padding: 8px 10px;
    justify-content: flex-start;
  }
  .sidebar.mobile-open {
    transform: translateX(0);
  }
  .chat-del-btn {
    opacity: 0.72;
  }
  .notice-pill {
    display: none;
  }
  .chat-feed {
    padding: 14px 12px 12px;
  }
  .welcome-stage {
    margin-top: 14px;
  }
  .welcome-heading {
    font-size: 22px;
  }
  .welcome-copy {
    font-size: 13.5px;
    margin-bottom: 18px;
  }
  .prompt-grid {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  .prompt-card {
    padding: 13px 14px;
  }
  .user-bubble {
    max-width: 88%;
    padding: 10px 13px;
    font-size: 14px;
  }
  .assistant-msg {
    gap: 8px;
  }
  .ai-avatar {
    width: 26px;
    height: 26px;
  }
  .composer-area {
    padding: 8px 10px 10px;
  }
  .composer-shell {
    padding: 8px 10px 8px 12px;
    border-radius: 14px;
  }
  .composer-actions {
    flex-wrap: wrap;
    gap: 6px;
  }
  .composer-left-tools {
    flex: 1;
    min-width: 0;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }
  .chat-stage {
    padding-bottom: 78px;
  }
  .modal-scrim {
    padding: 10px;
  }
  .modal-card {
    max-width: 100%;
    max-height: 88dvh;
    overflow-y: auto;
    border-radius: 16px;
  }
  .field-row {
    grid-template-columns: 1fr;
  }
  .citation-drawer {
    width: 100vw;
    max-width: 100vw;
  }
  .mobile-bottom-bar {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: calc(10px + env(safe-area-inset-bottom, 0px));
    height: 58px;
    padding: 4px 6px;
    border-radius: 999px;
    background: var(--topbar-bg);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid var(--border-strong);
    box-shadow: 0 10px 30px rgba(8, 18, 16, 0.34), inset 0 1px 0 rgba(255, 248, 224, 0.16);
    z-index: 60;
  }
  .mb-tab {
    border: none;
    background: transparent;
    border-radius: 999px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    color: var(--ink-500);
    font-size: 10.5px;
    cursor: pointer;
    padding: 4px 0;
    transition: background 0.16s ease, color 0.16s ease;
  }
  .mb-tab.active {
    background: var(--jade-100);
    color: var(--jade-950);
    font-weight: 700;
  }
}

/* User-Facing Preferences Modal */
.pref-modal {
  max-width: 500px;
}

.pref-option-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pref-option-card {
  text-align: left;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 11px;
  padding: 10px 13px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition: border-color 0.15s, background 0.15s;
}

.pref-option-card:hover {
  border-color: var(--jade-700);
}

.pref-option-card.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.poc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13.5px;
  color: var(--ink-900);
}

.poc-check {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.poc-sub {
  font-size: 11.5px;
  color: var(--ink-500);
}

.pref-persona-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.pref-persona-btn {
  text-align: left;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 9px 10px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.pref-persona-btn strong {
  font-size: 12.5px;
  color: var(--ink-900);
}

.pref-persona-btn span {
  font-size: 11px;
  line-height: 1.4;
  color: var(--ink-500);
}

.pref-persona-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.pref-theme-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.pref-theme-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 10px;
  padding: 9px 12px;
  font-size: 13px;
  cursor: pointer;
}

.pref-theme-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
  font-weight: 600;
}

.pref-motion-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.pref-motion-btn {
  text-align: left;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 9px 10px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition: border-color 0.15s, background 0.15s;
}

.pref-motion-btn strong {
  font-size: 12.5px;
  color: var(--ink-900);
}

.pref-motion-btn span {
  font-size: 10.8px;
  line-height: 1.4;
  color: var(--ink-500);
}

.pref-motion-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.pref-motion-btn.active strong {
  color: var(--jade-950);
}

.theme-toggle-btn.sound-on {
  border-color: var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-900);
}

.adv-conn-wrap {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-hairline);
}

.adv-toggle {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12px;
  cursor: pointer;
  padding: 0;
}

.adv-toggle:hover {
  color: var(--jade-700);
}

.pref-footer {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.admin-secret-link {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12px;
  cursor: pointer;
  padding: 0;
}

.admin-secret-link:hover {
  color: var(--jade-700);
  text-decoration: underline;
}

/* Global Command Palette Trigger Pill */
.cmd-trigger-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
}

.cmd-trigger-pill:hover {
  border-color: rgba(207, 169, 98, 0.58);
  color: var(--jade-950);
  box-shadow: 0 2px 10px rgba(27, 99, 92, 0.12);
}

.cmd-trigger-pill kbd {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  color: var(--ink-500);
}

/* 4-Node Horizontal Celestial Deduction Theater */
.theater-rail {
  position: relative;
  padding: 10px 14px 12px;
  border-top: 1px solid var(--border-hairline);
}

.theater-track-bg {
  position: absolute;
  left: 38px;
  right: 38px;
  top: 22px;
  height: 2px;
  background: var(--border-hairline);
  border-radius: 999px;
  overflow: hidden;
}

.theater-track-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--jade-700), var(--gold-500));
  transition: width 0.36s cubic-bezier(0.22, 1, 0.36, 1);
}

.theater-nodes {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
}

.theater-node {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  text-align: center;
}

.tn-orb {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-surface);
  border: 1.5px solid var(--border-strong);
  color: var(--ink-500);
  font-size: 10.5px;
  font-family: var(--font-serif);
  transition: border-color 0.2s ease, background 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.theater-node.done .tn-orb {
  background: var(--jade-900);
  border-color: rgba(232, 208, 148, 0.58);
  color: #f3e0ae;
}

.theater-node.running .tn-orb {
  border-color: var(--gold-500);
  box-shadow: 0 0 0 4px rgba(207, 169, 98, 0.18);
}

.tn-pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--gold-500);
  animation: tnPulse 1.1s ease-in-out infinite;
}

@keyframes tnPulse {
  0%, 100% { transform: scale(0.85); opacity: 0.7; }
  50% { transform: scale(1.25); opacity: 1; }
}

.tn-lbl {
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-500);
}

.theater-node.done .tn-lbl,
.theater-node.running .tn-lbl {
  color: var(--ink-900);
  font-weight: 600;
}

.theater-findings-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 0 14px 10px;
}

.tf-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  color: var(--ink-600);
  max-width: 100%;
}

.tf-chip strong {
  color: var(--jade-800);
  font-weight: 600;
  flex-shrink: 0;
}

.tf-chip span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 190px;
}

.tf-chip.warn {
  border-color: rgba(196, 81, 63, 0.35);
  color: var(--cinnabar-600);
}

/* Cross-Studio Actionable Bridges */
.studio-bridges-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-hairline);
}

.sb-kicker {
  font-size: 11px;
  font-weight: 700;
  color: var(--ink-500);
  letter-spacing: 0.04em;
}

.studio-bridge-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 11px;
  border-radius: 999px;
  border: 1px solid rgba(207, 169, 98, 0.42);
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.1), rgba(207, 169, 98, 0.1));
  color: var(--jade-950);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
}

.studio-bridge-btn:hover {
  transform: translateY(-1px);
  border-color: var(--gold-500);
  box-shadow: 0 4px 12px rgba(207, 169, 98, 0.18);
}

.sbb-tag {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--jade-900);
  color: #f3e0ae;
  font-weight: 600;
}

.pref-fluid-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pref-fluid-row {
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
}

@media (max-width: 640px) {
  .cmd-trigger-pill span,
  .cmd-trigger-pill kbd {
    display: none;
  }
  .theater-track-bg {
    left: 24px;
    right: 24px;
  }
  .welcome-stage {
    margin-top: 2vh;
    padding: 12px 10px 116px;
  }
}

/* Service startup status */
.warming-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.14);
  border: 1px solid rgba(207, 169, 98, 0.42);
  color: var(--gold-500);
  font-size: 11.5px;
  font-weight: 600;
}

.wp-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--gold-500);
  animation: tnPulse 1.1s ease-in-out infinite;
}

/* Chat @Profile Quick Mention Popover & Chips */
.composer-shell {
  position: relative;
}

.mention-popover {
  position: absolute;
  left: 0;
  right: 0;
  bottom: calc(100% + 8px);
  z-index: 40;
  max-height: 230px;
  overflow-y: auto;
  padding: 6px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid rgba(207, 169, 98, 0.45);
  box-shadow: 0 14px 36px rgba(6, 18, 16, 0.34);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.mp-head {
  font-size: 11px;
  font-weight: 700;
  color: var(--ink-500);
  padding: 4px 10px;
}

.mp-item {
  width: 100%;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 9px;
  padding: 7px 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  text-align: left;
  cursor: pointer;
  color: var(--ink-900);
}

.mp-item.active,
.mp-item:hover {
  background: var(--jade-100);
  border-color: rgba(59, 176, 164, 0.3);
}

.mp-main {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.mp-main strong {
  font-size: 13px;
  color: var(--jade-950);
}

.mp-tag {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.16);
  color: var(--gold-500);
}

.mp-sub {
  font-size: 11.5px;
  color: var(--ink-500);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.attached-mentions-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 8px 12px 0;
}

.am-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--jade-100);
  border: 1px solid rgba(59, 176, 164, 0.34);
  font-size: 11.5px;
  color: var(--jade-950);
}

.am-chip span {
  font-size: 10.5px;
  color: var(--ink-500);
}

.am-del {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 13px;
  line-height: 1;
  cursor: pointer;
  padding: 0 2px;
}

/* Desktop Hover Citation Preview Popover */
.cite-hover-popover {
  position: fixed;
  z-index: 2200;
  width: 320px;
  padding: 12px 14px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid rgba(207, 169, 98, 0.45);
  box-shadow: 0 18px 42px rgba(4, 15, 13, 0.38);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.cite-hover-popover.above {
  transform: translateY(-100%);
}

.chp-head {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.chp-head strong {
  font-family: var(--font-serif);
  font-size: 13px;
  color: var(--jade-950);
}

.chp-head span {
  font-size: 11px;
  color: var(--gold-500);
}

.chp-body {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-700);
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.chp-link {
  align-self: flex-end;
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  padding: 2px 0 0;
}

.chp-link:hover {
  text-decoration: underline;
}

@media print {
  .sidebar,
  .topbar,
  .right-panel,
  .mobile-bottom-bar,
  .mobile-scrim {
    display: none !important;
  }
  .app-shell,
  .main-column,
  .content-split,
  .chat-stage {
    display: block !important;
    height: auto !important;
    overflow: visible !important;
  }
}
</style>
