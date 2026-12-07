<script setup>
import { ref, computed, onMounted, watch } from 'vue';
import { storeToRefs } from 'pinia';
import NumberFlow from '@number-flow/vue';
import { Motion, LayoutGroup } from 'motion-v';
import { vAutoAnimate } from '@formkit/auto-animate/vue';
import { useAgentStore } from '../../stores/agent.js';
import { charStyle, charWuxing, splitPillar } from '../../utils/wuxing.js';
import {
  MORNING_INTENTIONS,
  buildDailyCbtStance,
  getDayRitualState,
  patchDayRitualState,
  getYesterdayIntentionCallback,
  loadRitualStore,
} from '../../utils/psychology.js';
import ShareCardModal from '../visuals/ShareCardModal.vue';
import SpotlightCard from '../vfx/SpotlightCard.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import ArmillarySphere3D from '../vfx/ArmillarySphere3D.vue';
import DailySealRitual from '../vfx/DailySealRitual.vue';
import GoldFoilScratchCard from '../vfx/GoldFoilScratchCard.vue';
import ConstellationMiniStrip from '../vfx/ConstellationMiniStrip.vue';
import BlurText from '../vfx/BlurText.vue';
import MagneticActionBtn from '../vfx/MagneticActionBtn.vue';
import MagicBentoGroup from '../vfx/MagicBentoGroup.vue';
import { burstGoldDust, hapticTap } from '../../utils/vfx/celebrate.js';
import { playBronzeBell, playGuqinPluck } from '../../utils/vfx/soundscape.js';
import { startSiteSpotlightTour } from '../../utils/vfx/siteTour.js';

const emit = defineEmits(['open-chat', 'open-natal', 'open-almanac', 'open-report', 'navigate']);
const store = useAgentStore();
const { sessionSummary, mockDb, appProfiles, solarTerm, moods, homeGuideCollapsed, skipDailySeal, theme, motionLevel } = storeToRefs(store);

const todayIso = new Date().toISOString().slice(0, 10);
const selectedDate = ref(todayIso);
const activeSystemTab = ref('bazi'); // 'bazi' | 'astro' | 'almanac' | 'weekly'
const loading = ref(false);
const moodBtnState = ref('idle');
const switchingDate = ref(false);
const daily = ref(null);
const weekly = ref(null);
const dailyCache = new Map();
const DAILY_SWR_KEY = 'suanmin_daily_swr_v1';
let fetchSeq = 0;
const isPreviewFallback = ref(false);

function loadSwrDaily(dateStr) {
  try {
    const raw = localStorage.getItem(DAILY_SWR_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed && parsed.date === dateStr && parsed.score) return parsed;
  } catch {
    /* ignore */
  }
  return null;
}

function saveSwrDaily(data) {
  if (!data || !data.date || data._isPreview) return;
  try {
    localStorage.setItem(DAILY_SWR_KEY, JSON.stringify(data));
  } catch {
    /* ignore */
  }
}

function buildInstantDailyPreview(dateStr) {
  const wk = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  const dt = new Date(`${dateStr}T12:00:00`);
  const weekday = Number.isNaN(dt.getTime()) ? '今日' : wk[dt.getDay()];
  return {
    _isPreview: true,
    date: dateStr,
    weekday,
    lunar_label: '历法同步中',
    day_ganzhi: '乙卯',
    ten_god: '正印',
    day_title: '沉淀蓄力日',
    tagline: '稳住节拍 · 温和推进',
    score: 78,
    prev_score: 75,
    score_factors: ['云端星象引擎正在同步你的实时流日数据'],
    summary: '正在与云端历法引擎同步今日精准干支与行运相位，先从下方一件 3 分钟微行动开启今日节拍。',
    suggest: ['梳理今日最重要的 1–2 件核心事项', '留出 15 分钟安静思考或散步空间'],
    avoid: ['避免在信息不完整时仓促拍板'],
    active_profile: {
      is_demo: true,
      label: '体验命盘 · 预览中',
      bazi: { year: '戊寅', month: '丁巳', day: '己未', time: '戊辰' },
      astro_summary: { sun_sign: '金牛座', moon_sign: '天蝎座' },
    },
    lucky: {
      wuxing: '水',
      color_hex: '#2f6b8f',
      color_name: '靛青 · 黛蓝',
      color_tip: '清润定神，有助梳理思绪与保持专注',
      directions: '喜神西北 · 财神东北',
      fu_direction: '正北',
      auspicious_hours: '辰时 / 午时 / 未时',
    },
    astro_daily: {
      sun_sign: '射手座',
      moon_sign: '行运宫',
      lunar_phase: { name: '月相同步中', note: '云端实时星历即将载入' },
      energy_bars: [
        { label: '行动推进', score: 78 },
        { label: '沟通灵感', score: 80 },
        { label: '情绪稳定', score: 76 },
        { label: '专注深度', score: 82 },
      ],
      top_aspects: [],
    },
    almanac_brief: {
      zhixing: '平日',
      tianshen: { name: '玉堂', type: '黄道', luck: '吉' },
      chong: { desc: '鸡', sha: '西' },
      yi: ['规划', '学习', '会友'],
      ji: ['冲动签约'],
      pengzu: { gan: '温和守正', zhi: '循序渐进' },
    },
    ribbon: [],
  };
}
const showScoreDetail = ref(false);
const showProfileMenu = ref(false);

// Behavioral Psychology & Ritual State
const ritualDay = ref(getDayRitualState(todayIso));
const litDates = ref(loadRitualStore().litDates);
const yesterdayCallback = ref(getYesterdayIntentionCallback(todayIso));
const ritualToast = ref('');

const cbtStance = computed(() => buildDailyCbtStance(daily.value));
const dayMasterWx = computed(
  () => charWuxing(String(daily.value?.active_profile?.bazi?.day || '')[0]) || cbtStance.value?.dominantWx || '木',
);
const showSealRitual = computed(
  () => Boolean(daily.value && daily.value.date === todayIso && !ritualDay.value.unsealed && !skipDailySeal.value),
);
const todayLit = computed(() => litDates.value.includes(selectedDate.value));
const selectedIntentionObj = computed(
  () => MORNING_INTENTIONS.find((m) => m.key === ritualDay.value.intentionKey) || null,
);

function flashRitualToast(msg) {
  ritualToast.value = msg;
  setTimeout(() => {
    if (ritualToast.value === msg) ritualToast.value = '';
  }, 3200);
}

function onUnsealDaily() {
  const res = patchDayRitualState(selectedDate.value, {
    unsealed: true,
    dayGanzhi: daily.value?.day_ganzhi || '',
  });
  ritualDay.value = res.day;
  litDates.value = res.litDates;
}

function onSkipSealForever() {
  if (!skipDailySeal.value) store.toggleSkipDailySeal();
  onUnsealDaily();
}

function onReplaySeal() {
  ritualDay.value = { ...ritualDay.value, unsealed: false };
}

function onScratchRevealed() {
  const res = patchDayRitualState(selectedDate.value, { scratched: true });
  ritualDay.value = res.day;
  litDates.value = res.litDates;
}

function onToggleMicroAction() {
  const nextVal = !ritualDay.value.microActionDone;
  const res = patchDayRitualState(
    selectedDate.value,
    { microActionDone: nextVal, dayGanzhi: daily.value?.day_ganzhi || '' },
    { lightStar: nextVal },
  );
  ritualDay.value = res.day;
  litDates.value = res.litDates;
  if (nextVal) {
    playGuqinPluck(4);
    hapticTap(14);
    burstGoldDust({ motionLevel: motionLevel.value, intensity: 'soft', origin: { x: 0.65, y: 0.45 } });
    flashRitualToast('微行动已达成 · 已为你点亮今日星宿');
  }
}

function onPickIntention(intentObj) {
  const res = patchDayRitualState(
    selectedDate.value,
    { intentionKey: intentObj.key, dayGanzhi: daily.value?.day_ganzhi || '' },
    { lightStar: true },
  );
  ritualDay.value = res.day;
  litDates.value = res.litDates;
  playGuqinPluck(2);
  hapticTap(12);
  burstGoldDust({ motionLevel: motionLevel.value, intensity: 'soft', origin: { x: 0.62, y: 0.56 } });
  flashRitualToast(`已封存今日守护一念「${intentObj.label}」· 点亮星宿`);
}

function onVerifyYesterday(verdictLabel) {
  if (!yesterdayCallback.value) return;
  const res = patchDayRitualState(
    yesterdayCallback.value.date,
    { intentionVerified: verdictLabel },
    { lightStar: true },
  );
  litDates.value = res.litDates;
  yesterdayCallback.value = null;
  playBronzeBell();
  flashRitualToast(`已记录昨日应验（${verdictLabel}）· 星轨已同步`);
}

// Mood Check-in state
const selectedMood = ref('great'); // 'great' | 'steady' | 'tense'
const moodNote = ref('');
const moodSavedTip = ref('');
const showMoodHistory = ref(false);

// Share card & lucky wallpaper state
const showShare = ref(false);
const shareData = ref(null);
const showColorWallpaper = ref(false);
const lastCelebratedDate = ref('');

const moodInsight = computed(() => {
  const list = moods.value || [];
  if (list.length < 2) return null;
  const greatCnt = list.filter((m) => m.mood === 'great').length;
  const pct = Math.round((greatCnt / list.length) * 100);
  const tgMap = {};
  for (const m of list) {
    if (m.ten_god) tgMap[m.ten_god] = (tgMap[m.ten_god] || 0) + 1;
  }
  const topTg = Object.entries(tgMap).sort((a, b) => b[1] - a[1])[0];
  return {
    total: list.length,
    greatPct: pct,
    topTenGod: topTg ? topTg[0] : '',
  };
});

const scoreDelta = computed(() => {
  if (!daily.value?.date) return null;
  const dt = new Date(`${daily.value.date}T12:00:00`);
  if (Number.isNaN(dt.getTime())) return null;
  dt.setDate(dt.getDate() - 1);
  const prevStr = dt.toISOString().slice(0, 10);
  const prev = dailyCache.get(`${currentProfileCacheKey()}:${prevStr}`);
  if (!prev || typeof prev.score !== 'number') return null;
  return daily.value.score - prev.score;
});

function launchTour() {
  startSiteSpotlightTour();
}

const MOOD_OPTIONS = [
  { key: 'great', label: '顺畅' },
  { key: 'steady', label: '平稳' },
  { key: 'tense', label: '紧绷' },
];

const pillarCols = computed(() => {
  const bz = daily.value?.active_profile?.bazi;
  if (!bz) return [];
  return [
    { label: '年', ...splitPillar(bz.year) },
    { label: '月', ...splitPillar(bz.month) },
    { label: '日', ...splitPillar(bz.day), isDay: true },
    { label: '时', ...splitPillar(bz.time) },
  ];
});

const ringCircumference = 2 * Math.PI * 44;
const ringOffset = computed(() => {
  const sc = daily.value?.score ?? 0;
  return ringCircumference * (1 - sc / 100);
});

const themeClass = computed(() => `theme-${activeSystemTab.value}`);

const weeklyChartPts = computed(() => {
  const days = weekly.value?.days || [];
  if (!days.length) return { points: [], path: '', area: '' };
  const W = 620;
  const H = 150;
  const padX = 44;
  const padTop = 22;
  const padBot = 28;
  const stepX = days.length > 1 ? (W - padX * 2) / (days.length - 1) : 0;
  const pts = days.map((d, idx) => {
    const x = padX + idx * stepX;
    const norm = Math.max(0, Math.min(1, (d.score - 30) / 70));
    const y = padTop + (1 - norm) * (H - padTop - padBot);
    return { ...d, x, y };
  });
  let path = `M ${pts[0].x} ${pts[0].y}`;
  for (let i = 1; i < pts.length; i++) {
    const prev = pts[i - 1];
    const curr = pts[i];
    const mx = (prev.x + curr.x) / 2;
    path += ` C ${mx} ${prev.y}, ${mx} ${curr.y}, ${curr.x} ${curr.y}`;
  }
  const area = `${path} L ${pts[pts.length - 1].x} ${H - padBot} L ${pts[0].x} ${H - padBot} Z`;
  return { points: pts, path, area };
});

function currentProfileCacheKey() {
  const p = sessionSummary.value?.bazi_summary?.pillars;
  return p ? `${p.year}-${p.month}-${p.day}-${p.time || 'u'}` : 'demo';
}

function prefetchRibbonDays(ribbonList) {
  const pKey = currentProfileCacheKey();
  const pendingDates = (ribbonList || [])
    .map((item) => item.date)
    .filter((dStr) => dStr && !dailyCache.has(`${pKey}:${dStr}`));
  if (!pendingDates.length) return;
  // Stagger quietly in background so switching any day in the 7-day ribbon is 0ms instant
  Promise.allSettled(
    pendingDates.map(async (dStr) => {
      const data = await store.fetchDailyDirect(dStr);
      if (data && currentProfileCacheKey() === pKey) {
        dailyCache.set(`${pKey}:${dStr}`, data);
      }
    }),
  );
}

async function loadDaily(dateStr = selectedDate.value, forceRefresh = false) {
  selectedDate.value = dateStr;
  const pKey = currentProfileCacheKey();
  const cKey = `${pKey}:${dateStr}`;
  if (!forceRefresh && dailyCache.has(cKey)) {
    daily.value = dailyCache.get(cKey);
    isPreviewFallback.value = false;
    switchingDate.value = false;
    loading.value = false;
    return;
  }

  // Zero-Wait Instant Hydration: show cached SWR snapshot immediately, or instant preview after 320ms on Render cold start
  if (!daily.value) {
    const swr = loadSwrDaily(dateStr);
    if (swr) {
      daily.value = swr;
    }
  }

  const seq = ++fetchSeq;
  if (daily.value) switchingDate.value = true;
  else loading.value = true;

  let previewTimer = null;
  if (!daily.value && typeof window !== 'undefined') {
    previewTimer = setTimeout(() => {
      if (seq === fetchSeq && !daily.value) {
        daily.value = buildInstantDailyPreview(dateStr);
        isPreviewFallback.value = true;
        loading.value = false;
        switchingDate.value = true;
      }
    }, 320);
  }

  try {
    const data = await store.fetchDailyDirect(dateStr);
    if (seq !== fetchSeq) return;
    daily.value = data;
    isPreviewFallback.value = false;
    dailyCache.set(cKey, data);
    if (dateStr === todayIso) saveSwrDaily(data);
    if (data?.ribbon?.length) {
      prefetchRibbonDays(data.ribbon);
    }
  } catch {
    if (seq === fetchSeq && !daily.value) {
      daily.value = buildInstantDailyPreview(dateStr);
      isPreviewFallback.value = true;
    }
  } finally {
    if (previewTimer) clearTimeout(previewTimer);
    if (seq === fetchSeq) {
      loading.value = false;
      switchingDate.value = false;
    }
  }
}

async function loadWeekly() {
  activeSystemTab.value = 'weekly';
  loading.value = true;
  try {
    weekly.value = await store.fetchWeeklyDirect(selectedDate.value);
  } finally {
    loading.value = false;
  }
}

async function selectRibbonDate(dStr) {
  if (activeSystemTab.value === 'weekly') {
    activeSystemTab.value = 'bazi';
  }
  await loadDaily(dStr);
}

async function onSwitchAppProfile(profileId) {
  showProfileMenu.value = false;
  dailyCache.clear();
  await store.activateAppProfile(profileId);
  await loadDaily(selectedDate.value, true);
  if (activeSystemTab.value === 'weekly') {
    await loadWeekly();
  }
}

async function onSwitchProfile(profileId = null, useDemo = false) {
  showProfileMenu.value = false;
  dailyCache.clear();
  await store.activateProfile(profileId, useDemo);
  await loadDaily(selectedDate.value, true);
  if (activeSystemTab.value === 'weekly') {
    await loadWeekly();
  }
}

async function onSaveMood() {
  const note = moodNote.value.trim();
  if (!note || moodBtnState.value === 'loading') return;
  moodBtnState.value = 'loading';
  try {
    await store.saveDailyMood({
      target_date: daily.value?.date || selectedDate.value,
      mood: selectedMood.value,
      note,
      ten_god: daily.value?.ten_god || '',
      profile_label: daily.value?.active_profile?.label || '',
    });
    const res = patchDayRitualState(selectedDate.value, { dayGanzhi: daily.value?.day_ganzhi || '' }, { lightStar: true });
    litDates.value = res.litDates;
    moodNote.value = '';
    moodSavedTip.value = '已记录觉察并点亮星宿';
    moodBtnState.value = 'success';
    playGuqinPluck(4);
    burstGoldDust({ motionLevel: motionLevel.value, intensity: 'soft', origin: { x: 0.72, y: 0.42 } });
    setTimeout(() => {
      moodBtnState.value = 'idle';
      moodSavedTip.value = '';
    }, 2200);
  } catch {
    moodBtnState.value = 'error';
    setTimeout(() => {
      moodBtnState.value = 'idle';
    }, 1800);
  }
}

function askAiToday() {
  if (!daily.value) return;
  const p = daily.value.active_profile;
  const prefix = p && !p.is_demo ? '结合当前会话已核验命盘，' : '';
  emit(
    'open-chat',
    `${prefix}请结合今日（${daily.value.date}，流日干支${daily.value.day_ganzhi}，${daily.value.ten_god}·${daily.value.day_title}）的黄历宜忌与典籍调候脉络，帮我做一份温和务实的今日指引与反思建议。`,
  );
}

function openDailyShare() {
  if (!daily.value) return;
  const bz = daily.value.active_profile?.bazi;
  shareData.value = {
    filename: `daily-fortune-${daily.value.date}`,
    dateLabel: `${daily.value.date} · ${daily.value.lunar_label}`,
    headline: `今日是你的「${daily.value.day_title}」`,
    subtitle: `${daily.value.ten_god}当值 · ${daily.value.tagline} · 流日 ${daily.value.day_ganzhi}`,
    score: daily.value.score,
    pillars: bz
      ? [
          { label: '年柱', value: bz.year },
          { label: '月柱', value: bz.month },
          { label: '日主', value: bz.day },
          { label: '时柱', value: bz.time || '未知' },
        ]
      : [],
    body: daily.value.summary,
    bulletsTitle: '今日宜行与幸运线索',
    bullets: [
      ...(daily.value.suggest || []).slice(0, 2),
      `幸运色：${daily.value.lucky?.color_name} · ${daily.value.lucky?.directions}`,
    ],
  };
  showShare.value = true;
}

watch(selectedDate, (d) => {
  ritualDay.value = getDayRitualState(d);
});

watch(
  () => daily.value?.score,
  (val) => {
    if (typeof val === 'number') {
      const dKey = daily.value?.date || '';
      if (val >= 85 && dKey && lastCelebratedDate.value !== dKey && !showSealRitual.value) {
        lastCelebratedDate.value = dKey;
        playBronzeBell();
        burstGoldDust({ motionLevel: motionLevel.value, intensity: 'soft', origin: { x: 0.6, y: 0.45 } });
      }
    }
  },
);

watch(
  () => sessionSummary.value?.bazi_summary?.pillars?.day,
  () => {
    dailyCache.clear();
    loadDaily(selectedDate.value, true);
  },
);

onMounted(() => {
  loadDaily(selectedDate.value);
  store.refreshMoods();
  if (!solarTerm.value) store.refreshSolarTerm();
});
</script>

<template>
  <div class="daily-page" :class="themeClass">
    <div class="daily-inner">
      <!-- Act 0: Calm Single-Line Context Bar (Zero Clutter + Clear New-User Step 1 CTA!) -->
      <div class="sanctuary-topbar">
        <div class="stb-left">
          <div v-if="solarTerm" class="solar-pill" :title="`下个节气：${solarTerm.next_term}（${solarTerm.next_term_date?.slice(5)}）`">
            <span class="sp-seal">{{ solarTerm.current_term }}</span>
          </div>

          <div v-if="daily" class="stb-profile-wrap">
            <button
              type="button"
              class="stb-profile-btn"
              data-tour="profile-card"
              @click="showProfileMenu = !showProfileMenu"
            >
              <span class="stbp-dot" />
              <strong>{{ daily.active_profile?.label || '体验命盘' }}</strong>
              <span v-if="daily.active_profile?.is_demo" class="demo-chip">示例</span>
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M6 9l6 6 6-6" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>

            <!-- Profile Switcher Popover -->
            <div v-if="showProfileMenu" class="profile-popover stb-popover">
              <div class="pop-title">切换生效命盘</div>
              <button
                v-for="ap in appProfiles"
                :key="'app-' + ap.id"
                type="button"
                class="pop-item"
                @click="onSwitchAppProfile(ap.id)"
              >
                <span>{{ ap.name }} · {{ ap.relation_tag }}{{ ap.is_primary ? '（主）' : '' }}</span>
                <span class="pop-sub">{{ ap.bazi_summary || ap.birth_date }}</span>
              </button>
              <button
                v-for="p in mockDb.profiles"
                :key="p.id"
                type="button"
                class="pop-item"
                @click="onSwitchProfile(p.id, false)"
              >
                <span>{{ p.label }}</span>
                <span class="pop-sub">{{ p.bazi_summary || p.birth_date }}</span>
              </button>
              <button type="button" class="pop-item" @click="onSwitchProfile(null, true)">
                <span>内置体验命盘（1998-05-12 广州）</span>
                <span class="pop-sub">戊寅 丁巳 己未 戊辰</span>
              </button>
              <button type="button" class="pop-item create" @click="showProfileMenu = false; emit('open-natal')">
                + 去三盘对照台录入新命盘
              </button>
            </div>
          </div>

          <!-- Clear Step-1 Onboarding CTA for New Visitors on Demo Chart -->
          <button
            v-if="daily?.active_profile?.is_demo"
            type="button"
            class="new-user-cta"
            @click="emit('open-natal')"
          >
            ✦ 录入我的生辰，解锁专属排盘 →
          </button>
          <span v-if="isPreviewFallback" class="sync-hint-chip">实时星历同步中…</span>
        </div>

        <div class="stb-right">
          <button type="button" class="stb-mini-btn" @click="store.toggleHomeGuide()">
            {{ homeGuideCollapsed ? '新手地图 ▾' : '收起地图 ▴' }}
          </button>
        </div>
      </div>

      <!-- On-Demand Collapsible 3-Step Feature Map (Collapsed by Default!) -->
      <section v-if="!homeGuideCollapsed" class="home-guide">
        <div class="hg-bar">
          <div class="hg-title-row">
            <span class="hg-badge">新手导览</span>
            <strong>三步上手「国学命理」· 全站功能地图</strong>
          </div>
            <div class="hg-actions">
              <button
                v-if="daily && daily.date === todayIso && !showSealRitual"
                type="button"
                class="hg-link"
                @click="onReplaySeal"
              >
                重温玉印解封
              </button>
              <button type="button" class="hg-link" @click="launchTour">聚光灯导览</button>
              <button type="button" class="hg-link" @click="store.openGuideModal()">完整教程</button>
              <button type="button" class="hg-toggle" @click="store.toggleHomeGuide()">收起 ▴</button>
            </div>
        </div>
        <div class="hg-body">
          <div class="hg-steps">
            <button type="button" class="hg-step" @click="emit('navigate', 'profile')">
              <span class="hgs-n">1</span>
              <div>
                <strong>存一次主命盘 · 全站同步</strong>
                <p>输入生辰自动排定八字、星盘与紫微，浏览器防丢保险箱自动同步保存。</p>
              </div>
            </button>
            <button type="button" class="hg-step" @click="emit('navigate', 'fortune')">
              <span class="hgs-n">2</span>
              <div>
                <strong>七大工作台 · 即点即推演</strong>
                <p>大运流年流月流日、黄历择日、双人合盘、全景报告与国学百签/78张塔罗。</p>
              </div>
            </button>
            <button type="button" class="hg-step" @click="emit('navigate', 'chat')">
              <span class="hgs-n">3</span>
              <div>
                <strong>AI 典籍深读 · 出处可核验</strong>
                <p>结合 50 篇古典原典以大白话拆解困惑，点击 [1] 脚标直达典籍原文。</p>
              </div>
            </button>
          </div>
          <div class="hg-pills">
            <span class="hgp-lbl">直达模块：</span>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'natal')">三盘对照</button>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'fortune')">大运·流年·流月·流日</button>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'report')">全景年度报告</button>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'divination')">国学百签 / 塔罗 / 梅花</button>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'almanac')">黄历择日</button>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'synastry')">双人合盘</button>
            <button type="button" class="hgp-btn" @click="emit('navigate', 'knowledge')">50 篇典籍库</button>
          </div>
        </div>
      </section>

      <!-- Yesterday's Intention Verification Callback Capsule (Peak-End Reflection Loop) -->
      <div v-if="yesterdayCallback" class="yesterday-capsule">
        <div class="yc-text">
          <span class="yc-badge">昨日应验回响</span>
          <span>
            昨日{{ yesterdayCallback.dayGanzhi ? `（${yesterdayCallback.dayGanzhi}日）` : '' }}你选择守护「<strong>{{ yesterdayCallback.intention.label }}</strong>」，回看一天实际感受如何？
          </span>
        </div>
        <div class="yc-btns">
          <button type="button" class="yc-btn" @click="onVerifyYesterday('很契合')">很契合</button>
          <button type="button" class="yc-btn" @click="onVerifyYesterday('部分顺遂')">部分顺遂</button>
          <button type="button" class="yc-btn" @click="onVerifyYesterday('有所起伏')">有所起伏</button>
        </div>
      </div>

      <div v-if="ritualToast" class="ritual-toast">{{ ritualToast }}</div>

      <!-- Shimmer Loading Skeleton -->
      <div v-if="loading && !daily" class="daily-skeleton">
        <div class="dsk-row">
          <div class="dsk-circle" />
          <div class="dsk-lines">
            <span class="dsk-bar w-40" />
            <span class="dsk-bar h-lg w-65" />
            <span class="dsk-bar w-80" />
          </div>
        </div>
        <div class="dsk-grid2">
          <div class="dsk-box" />
          <div class="dsk-box" />
        </div>
      </div>

      <!-- ===================================================================
           TIER 1: ABOVE-THE-FOLD EASTERN CELESTIAL SANCTUARY HERO
           Left: Interactive Three.js 3D Armillary Sphere (360° Drag & Click)
           Right: Daily Imperial Seal Crack Ritual -> CBT Tactical Stance + NumberFlow + Micro-Action + Intention
           =================================================================== -->
      <section v-if="daily" class="sanctuary-hero hero-panel-vfx" :class="{ 'is-switching': switchingDate }" data-tour="daily-hero">
        <BorderBeam :active="motionLevel !== 'minimal'" :duration="6.5" />

        <!-- Subtle Rotating 12-Branch Celestial Astrolabe Watermark -->
        <svg
          v-if="motionLevel !== 'minimal'"
          class="hero-astrolabe-watermark"
          viewBox="0 0 320 320"
          aria-hidden="true"
        >
          <g class="astro-ring-outer">
            <circle cx="160" cy="160" r="146" fill="none" stroke="rgba(207,169,98,0.28)" stroke-width="1" stroke-dasharray="4 6" />
            <circle cx="160" cy="160" r="122" fill="none" stroke="rgba(40,134,124,0.24)" stroke-width="1" />
            <text
              v-for="(br, bi) in ['子','丑','寅','卯','辰','巳','午','未','申','酉','戌','亥']"
              :key="br"
              :x="160 + 134 * Math.cos(((bi * 30 - 90) * Math.PI) / 180)"
              :y="160 + 134 * Math.sin(((bi * 30 - 90) * Math.PI) / 180) + 4"
              text-anchor="middle"
              class="ast-glyph"
            >{{ br }}</text>
          </g>
          <g class="astro-ring-inner">
            <circle cx="160" cy="160" r="94" fill="none" stroke="rgba(207,169,98,0.24)" stroke-width="1" stroke-dasharray="2 5" />
            <text
              v-for="(tg, ti) in ['☰','☱','☲','☳','☴','☵','☶','☷']"
              :key="tg"
              :x="160 + 106 * Math.cos(((ti * 45 - 90) * Math.PI) / 180)"
              :y="160 + 106 * Math.sin(((ti * 45 - 90) * Math.PI) / 180) + 4"
              text-anchor="middle"
              class="ast-tri"
            >{{ tg }}</text>
          </g>
        </svg>

        <div class="sanctuary-grid">
          <!-- Left Stage: Three.js 3D Interactive Armillary Sphere -->
          <div class="sanctuary-orb-col">
            <ArmillarySphere3D
              :height="304"
              :dominant-element="cbtStance?.dominantWx || '木'"
              :day-master-element="dayMasterWx"
              :day-ganzhi="daily.day_ganzhi"
              :theme="theme"
              :motion-level="motionLevel"
            />
          </div>

          <!-- Right Stage: Daily Imperial Seal Ritual OR Unsealed CBT Sanctuary -->
          <div class="sanctuary-ritual-col">
            <DailySealRitual
              v-if="showSealRitual"
              :day-ganzhi="daily.day_ganzhi"
              :date-label="`${daily.date} ${daily.weekday}`"
              :lunar-label="daily.lunar_label"
              :motion-level="motionLevel"
              @unseal="onUnsealDaily"
              @skip-forever="onSkipSealForever"
            />

            <div v-else class="sanctuary-unsealed focus-hero">
              <div class="hero-head-row">
                <div class="hero-kicker-group">
                  <span class="hero-kicker">{{ daily.date }} {{ daily.weekday }} · {{ daily.lunar_label }} · 流日 {{ daily.day_ganzhi }}</span>
                  <span v-if="scoreDelta !== null" class="delta-pill" :class="{ up: scoreDelta > 0, down: scoreDelta < 0 }">
                    {{ scoreDelta > 0 ? `较昨日 +${scoreDelta}` : scoreDelta < 0 ? `较昨日 ${scoreDelta}` : '与昨日持平' }}
                  </span>
                </div>
              </div>

              <!-- Editorial Stance Headline + Vertical Cinnabar Seal + Clickable Score Ring -->
              <div class="sanctuary-title-row">
                <div class="st-title-block">
                  <div class="st-eyebrow">
                    <span class="arch-pill">{{ daily.ten_god }}当值 · {{ daily.day_title }}</span>
                  </div>
                  <div class="st-headline-flex">
                    <h2 class="sanctuary-headline">{{ cbtStance?.stanceTitle || daily.day_title }}</h2>
                    <span v-if="cbtStance?.sealGlyph" class="cinnabar-vert-seal" aria-hidden="true">{{ cbtStance.sealGlyph }}</span>
                  </div>
                  <p class="sanctuary-mantra">
                    「<BlurText
                      :key="`${daily.date}-${cbtStance?.mantra || ''}`"
                      :text="cbtStance?.mantra || ''"
                      :disabled="motionLevel === 'minimal'"
                      :delay-ms="70"
                      :step-ms="30"
                    />」
                  </p>
                </div>

                <!-- Clickable Energy Ring (Click to peek score factors — zero extra button clutter!) -->
                <button
                  type="button"
                  class="orbital-gauge compact-gauge gauge-btn"
                  :title="showScoreDetail ? '收起评分依据' : '点击查看今日能量分依据'"
                  @click="showScoreDetail = !showScoreDetail"
                >
                  <svg viewBox="0 0 120 120" width="102" height="102">
                    <circle
                      cx="60"
                      cy="60"
                      r="54"
                      fill="none"
                      stroke="rgba(207, 169, 98, 0.48)"
                      stroke-width="1"
                      stroke-dasharray="3 5"
                      class="orbit-ring"
                    />
                    <circle cx="60" cy="60" r="44" fill="none" stroke="var(--border-hairline)" stroke-width="7.5" />
                    <circle
                      cx="60"
                      cy="60"
                      r="44"
                      fill="none"
                      stroke="var(--jade-700)"
                      stroke-width="7.5"
                      stroke-linecap="round"
                      :stroke-dasharray="ringCircumference"
                      :stroke-dashoffset="ringOffset"
                      transform="rotate(-90 60 60)"
                      class="progress-arc"
                    />
                  </svg>
                  <div class="gauge-center">
                    <strong class="gauge-num">
                      <NumberFlow :value="daily.score" />
                    </strong>
                    <span class="gauge-unit">能量分</span>
                  </div>
                </button>
              </div>

              <div v-if="showScoreDetail && daily.score_factors?.length" class="factors-bar">
                <span v-for="f in daily.score_factors" :key="f" class="factor-chip">{{ f }}</span>
              </div>

              <!-- ONE Highlighted Daily Micro-Action -->
              <button
                v-if="cbtStance?.microAction"
                type="button"
                class="micro-action-card"
                :class="{ done: ritualDay.microActionDone }"
                @click="onToggleMicroAction"
              >
                <span class="ma-check" aria-hidden="true">
                  <svg v-if="ritualDay.microActionDone" viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5">
                    <path d="M4.5 10.5l3.5 3.5 7.5-8" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                </span>
                <div class="ma-copy">
                  <div class="ma-head">
                    <span class="ma-tag">今日 3 分钟微行动</span>
                    <span class="ma-status">{{ ritualDay.microActionDone ? '已达成 ✦' : '轻点打卡点亮星宿' }}</span>
                  </div>
                  <strong>{{ cbtStance.microAction.title }}</strong>
                  <p>{{ cbtStance.microAction.detail }}</p>
                </div>
              </button>

              <!-- Primary Sanctuary Actions (Clear Visual Priority: 1 Gold Hero + 2 Calm Secondary) -->
              <div class="hero-actions">
                <MagneticActionBtn
                  variant="gold"
                  :magnetic="motionLevel !== 'minimal'"
                  @click="askAiToday"
                >
                  AI 深度典籍解读今日
                </MagneticActionBtn>
                <button type="button" class="btn-outline" @click="emit('open-report')">全景报告</button>
                <button type="button" class="btn-outline" @click="openDailyShare">分享日签</button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ===================================================================
           ACT 2: INTERACTIVE RITUAL & AWARENESS BENTO
           =================================================================== -->
      <div v-if="daily" class="section-divider-head">
        <span class="sdh-kicker">每日互动仪式</span>
        <span class="sdh-sub">刮开天机盲盒 · 守护今日一念 · 点亮二十八宿星轨</span>
      </div>
      <div v-if="daily" class="discovery-grid">
        <div class="disc-col">
          <GoldFoilScratchCard
            v-if="cbtStance?.blindBox"
            :revealed="ritualDay.scratched"
            :blind-box="cbtStance.blindBox"
            :date-key="daily.date"
            :motion-level="motionLevel"
            @revealed="onScratchRevealed"
            @open-wallpaper="showColorWallpaper = true"
          />

          <section class="companion-card profile-card compact-pillars-card">
            <div class="cc-head">
              <div class="profile-title-row">
                <strong>本命四柱 · {{ daily.active_profile?.label || '体验命盘' }}</strong>
                <span v-if="daily.active_profile?.astro_summary?.sun_sign" class="sun-mini-tag">
                  太阳{{ daily.active_profile.astro_summary.sun_sign }}
                </span>
              </div>
              <button type="button" class="text-link-btn" @click="emit('open-natal')">
                {{ daily.active_profile?.is_demo ? '填入我的生辰' : '三盘对照 →' }}
              </button>
            </div>
            <div class="vertical-pillars">
              <div v-for="col in pillarCols" :key="col.label" class="vp-col" :class="{ isDay: col.isDay }">
                <span class="vp-lbl">{{ col.label }}</span>
                <span class="vp-char" :style="charStyle(col.gan)">{{ col.gan }}</span>
                <span class="vp-char" :style="charStyle(col.zhi)">{{ col.zhi }}</span>
              </div>
            </div>
          </section>
        </div>

        <div class="disc-col">
          <!-- Morning Intention Selector (Moved cleanly from Hero into Act 2 Ritual Column!) -->
          <section class="companion-card intention-card">
            <div class="intention-strip">
              <div class="int-head">
                <span>今日守护一念</span>
                <span v-if="selectedIntentionObj" class="int-affirm">{{ selectedIntentionObj.affirmation }}</span>
                <span v-else class="int-hint">选一枚心念印记，明日温柔回访</span>
              </div>
              <div class="int-pills">
                <button
                  v-for="item in MORNING_INTENTIONS"
                  :key="item.key"
                  type="button"
                  class="int-pill"
                  :class="{ active: ritualDay.intentionKey === item.key }"
                  :title="item.tone"
                  @click="onPickIntention(item)"
                >
                  <i class="int-glyph">{{ item.glyph }}</i>
                  <span>{{ item.label }}</span>
                </button>
              </div>
            </div>
          </section>

          <ConstellationMiniStrip :lit-count="litDates.length" :today-lit="todayLit" />

          <!-- Daily Mood & Verification Journal -->
          <section class="companion-card mood-card">
            <div class="cc-head">
              <div class="profile-title-row">
                <strong>心情与应验随记</strong>
                <span v-if="moodSavedTip" class="saved-tip">{{ moodSavedTip }}</span>
              </div>
              <button type="button" class="text-link-btn" @click="showMoodHistory = !showMoodHistory">
                {{ showMoodHistory ? '收起记录' : `历史 (${moods.length})` }}
              </button>
            </div>

            <div class="mood-faces">
              <button
                v-for="m in MOOD_OPTIONS"
                :key="m.key"
                type="button"
                class="mood-btn"
                :class="{ active: selectedMood === m.key }"
                @click="selectedMood = m.key"
              >
                <svg v-if="m.key === 'great'" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">
                  <circle cx="12" cy="12" r="9" />
                  <circle cx="9" cy="10" r="1" fill="currentColor" stroke="none" />
                  <circle cx="15" cy="10" r="1" fill="currentColor" stroke="none" />
                  <path d="M8.5 14.5c1 1.6 2.2 2.2 3.5 2.2s2.5-.6 3.5-2.2" stroke-linecap="round" />
                </svg>
                <svg v-else-if="m.key === 'steady'" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">
                  <circle cx="12" cy="12" r="9" />
                  <circle cx="9" cy="10" r="1" fill="currentColor" stroke="none" />
                  <circle cx="15" cy="10" r="1" fill="currentColor" stroke="none" />
                  <path d="M9 15h6" stroke-linecap="round" />
                </svg>
                <svg v-else viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">
                  <circle cx="12" cy="12" r="9" />
                  <circle cx="9" cy="10" r="1" fill="currentColor" stroke="none" />
                  <circle cx="15" cy="10" r="1" fill="currentColor" stroke="none" />
                  <path d="M9 16c1-1.2 2-1.7 3-1.7s2 .5 3 1.7" stroke-linecap="round" />
                </svg>
                <span>{{ m.label }}</span>
              </button>
            </div>

            <form class="mood-input-row" @submit.prevent="onSaveMood">
              <input
                v-model="moodNote"
                type="text"
                class="mood-input"
                placeholder="记下一句今日觉察，或干支应验…"
              />
              <MagneticActionBtn
                type="submit"
                size="sm"
                variant="solid"
                :state="moodBtnState"
                loading-text="记录中"
                success-text="已点亮"
                :disabled="!moodNote.trim() && moodBtnState === 'idle'"
                :magnetic="motionLevel !== 'minimal'"
              >
                记一笔
              </MagneticActionBtn>
            </form>

            <div v-if="moodInsight" class="mood-insight-strip">
              <span>累计打卡 <strong>{{ moodInsight.total }}</strong> 天 · 顺畅占比 <strong>{{ moodInsight.greatPct }}%</strong></span>
              <span v-if="moodInsight.topTenGod"> · 高频值日十神：<strong>{{ moodInsight.topTenGod }}</strong></span>
            </div>

            <div v-if="showMoodHistory" v-auto-animate class="mood-history">
              <div v-if="!moods.length" class="mh-empty">暂无心情应验记录。</div>
              <div v-for="item in moods.slice(0, 5)" :key="item.id" class="mh-row">
                <span class="mh-date">{{ item.target_date }}</span>
                <span class="mh-tag">{{ MOOD_OPTIONS.find((x) => x.key === item.mood)?.label || item.mood }}</span>
                <span class="mh-note">{{ item.note }}</span>
                <button type="button" class="mh-del" title="删除" @click="store.deleteDailyMood(item.id)">×</button>
              </div>
            </div>
          </section>
        </div>
      </div>

      <!-- ===================================================================
           ACT 3: 7-DAY RHYTHM BAR + DEEP MULTI-SYSTEM EVIDENCE TABS
           =================================================================== -->
      <div v-if="daily" class="section-divider-head">
        <span class="sdh-kicker">深度命理依据与七日走势</span>
        <span class="sdh-sub">切换查看八字宜忌、占星天象与传统老黄历</span>
      </div>
      <div class="ribbon-bar">
        <div class="ribbon-days">
          <button
            v-for="item in daily?.ribbon || []"
            :key="item.date"
            type="button"
            class="ribbon-pill"
            :class="{
              active: activeSystemTab !== 'weekly' && item.date === selectedDate,
              today: item.is_today,
            }"
            @click="selectRibbonDate(item.date)"
          >
            <span class="rb-wk">{{ item.weekday }}</span>
            <span class="rb-md">{{ item.short_md }}</span>
          </button>
        </div>
        <button
          type="button"
          class="weekly-pill"
          :class="{ active: activeSystemTab === 'weekly' }"
          @click="loadWeekly"
        >
          <span>七日周运</span>
        </button>
      </div>

      <!-- Motion-V Spring Segmented Switcher -->
      <LayoutGroup id="daily-sys-tabs">
        <div class="sys-switcher spring-switcher">
          <button
            v-for="tab in [
              { key: 'bazi', label: '八字日签与建议' },
              { key: 'astro', label: '占星天象行运' },
              { key: 'almanac', label: '传统黄历宜忌' },
            ]"
            :key="tab.key"
            type="button"
            class="sys-tab spring-tab"
            :class="{ active: activeSystemTab === tab.key }"
            @click="activeSystemTab = tab.key"
          >
            <Motion
              v-if="activeSystemTab === tab.key"
              as="span"
              layout-id="daily-sys-pill"
              class="sys-spring-bg"
              :transition="{ type: 'spring', stiffness: 460, damping: 34 }"
            />
            <span class="sys-tab-lbl">{{ tab.label }}</span>
          </button>
        </div>
      </LayoutGroup>

      <!-- Subtle top shimmer indicator when fetching an uncached date -->
      <div class="switch-progress-track" :class="{ active: switchingDate }" aria-hidden="true">
        <div class="switch-progress-bar" />
      </div>

      <!-- VIEW A: Weekly 7-Day Trend View -->
      <section v-if="activeSystemTab === 'weekly' && weekly" class="hero-panel">
        <div class="hero-top-row">
          <div>
            <h2 class="hero-title">未来七日能量走势</h2>
            <p class="hero-sub">{{ weekly.start_date }} 至 {{ weekly.end_date }} · 均值 {{ weekly.avg_score }} 分</p>
          </div>
          <div class="weekly-highlights">
            <span class="hl-pill good">高光日 · {{ weekly.best_day.short_md }} {{ weekly.best_day.day_title }}</span>
            <span class="hl-pill caution">宜慎日 · {{ weekly.caution_day.short_md }} {{ weekly.caution_day.day_title }}</span>
          </div>
        </div>

        <p class="hero-summary">{{ weekly.weekly_summary }}</p>

        <!-- Smooth SVG Spline Curve -->
        <div class="spline-wrap">
          <svg viewBox="0 0 620 156" class="spline-svg">
            <defs>
              <linearGradient id="wkGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#1b635c" stop-opacity="0.22" />
                <stop offset="100%" stop-color="#1b635c" stop-opacity="0.01" />
              </linearGradient>
            </defs>
            <path v-if="weeklyChartPts.area" :d="weeklyChartPts.area" fill="url(#wkGrad)" />
            <path v-if="weeklyChartPts.path" :d="weeklyChartPts.path" fill="none" stroke="#1b635c" stroke-width="2.5" stroke-linecap="round" />
            <g
              v-for="pt in weeklyChartPts.points"
              :key="pt.date"
              class="spline-node"
              @click="selectRibbonDate(pt.date)"
            >
              <circle :cx="pt.x" :cy="pt.y" r="5" fill="var(--bg-surface)" stroke="var(--jade-700)" stroke-width="2.2" />
              <text :x="pt.x" :y="pt.y - 11" text-anchor="middle" class="sp-score">{{ pt.score }}</text>
              <text :x="pt.x" :y="144" text-anchor="middle" class="sp-day">{{ pt.short_md }} {{ pt.day_title }}</text>
            </g>
          </svg>
        </div>

        <div class="week-grid">
          <button
            v-for="d in weekly.days"
            :key="d.date"
            type="button"
            class="wk-day-card"
            @click="selectRibbonDate(d.date)"
          >
            <div class="wk-d-top">
              <span>{{ d.weekday }} {{ d.short_md }}</span>
              <strong>{{ d.score }}分</strong>
            </div>
            <div class="wk-d-mid">{{ d.day_title }} · {{ d.ten_god }}</div>
            <div class="wk-d-bot">{{ d.day_ganzhi }} · {{ d.zhixing }}日</div>
          </button>
        </div>
      </section>

      <!-- VIEW B: Bazi Deep Daily Guidance & Advice -->
      <Transition name="day-fade" mode="out-in">
      <div v-if="daily && activeSystemTab === 'bazi'" :key="'bazi-' + daily.date" class="day-view-wrap">
        <section class="hero-panel" :class="{ 'is-switching': switchingDate }">
          <div class="hero-head-row">
            <span class="hero-kicker">八字流日详批 · {{ daily.day_ganzhi }}（{{ daily.ten_god }}当值）</span>
            <span class="cbt-reframe-chip">正向认知重构</span>
          </div>

          <p class="hero-summary">{{ daily.summary }}</p>
          <p v-if="cbtStance?.reframeNote" class="cbt-note-line">{{ cbtStance.reframeNote }}</p>

          <!-- 2-Column Concrete Daily Advice vs Avoid -->
          <div class="advice-grid">
            <div class="advice-box good">
              <div class="adv-head">
                <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.1">
                  <circle cx="10" cy="10" r="8" />
                  <path d="M6.5 10.3l2.3 2.3 4.8-5.1" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                <span>今日宜行</span>
              </div>
              <ul>
                <li v-for="(s, idx) in daily.suggest" :key="idx">{{ s }}</li>
              </ul>
            </div>

            <div class="advice-box avoid">
              <div class="adv-head">
                <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.1">
                  <circle cx="10" cy="10" r="8" />
                  <path d="M7.2 7.2l5.6 5.6M12.8 7.2l-5.6 5.6" stroke-linecap="round" />
                </svg>
                <span>今日留意</span>
              </div>
              <ul>
                <li v-for="(a, idx) in daily.avoid" :key="idx">{{ a }}</li>
              </ul>
            </div>
          </div>
        </section>

        <!-- 3-Column Lucky Energy Spotlight Bento Strip (Shared MagicBento Proximity Lighting) -->
        <MagicBentoGroup class="lucky-grid" :disabled="motionLevel === 'minimal'">
          <SpotlightCard
            tone="gold"
            :disabled="motionLevel === 'minimal'"
            class="lucky-card clickable-lucky"
            title="点击全屏预览今日开运壁纸色卡"
            @click="showColorWallpaper = true"
          >
            <span class="lk-swatch" :style="{ background: daily.lucky.color_hex }" />
            <div class="lk-lbl">幸运五行色（补{{ daily.lucky.wuxing }}）· 点看色卡</div>
            <strong class="lk-val">{{ daily.lucky.color_name }}</strong>
            <span class="lk-tip">{{ daily.lucky.color_tip }}</span>
          </SpotlightCard>

          <SpotlightCard tone="jade" :disabled="motionLevel === 'minimal'" class="lucky-card">
            <span class="lk-icon">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
                <circle cx="12" cy="12" r="8.5" />
                <polygon points="15.5,8.5 13.3,13.3 8.5,15.5 10.7,10.7" fill="currentColor" opacity="0.2" />
                <polygon points="15.5,8.5 13.3,13.3 8.5,15.5 10.7,10.7" />
              </svg>
            </span>
            <div class="lk-lbl">传统喜财方位</div>
            <strong class="lk-val">{{ daily.lucky.directions }}</strong>
            <span class="lk-tip">福神位：{{ daily.lucky.fu_direction }}</span>
          </SpotlightCard>

          <SpotlightCard tone="jade" :disabled="motionLevel === 'minimal'" class="lucky-card">
            <span class="lk-icon">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
                <circle cx="12" cy="12" r="8.5" />
                <path d="M12 7.5v4.8l3.2 1.8" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
            <div class="lk-lbl">今日黄道吉时</div>
            <strong class="lk-val sm">{{ daily.lucky.auspicious_hours }}</strong>
            <span class="lk-tip">适合安排关键会议或签约</span>
          </SpotlightCard>
        </MagicBentoGroup>
      </div>

      <!-- VIEW C: Astrology Daily Sky & Transits -->
      <section v-else-if="daily && activeSystemTab === 'astro'" :key="'astro-' + daily.date" class="hero-panel" :class="{ 'is-switching': switchingDate }">
        <div class="astro-sky-head">
          <div>
            <span class="hero-kicker">今日占星天象 · {{ daily.date }}</span>
            <h2 class="arch-title" style="margin-top: 4px">
              {{ daily.astro_daily.lunar_phase.name }} · 月亮落{{ daily.astro_daily.moon_sign || '行运宫' }}
            </h2>
            <p class="hero-summary" style="margin-top: 6px">
              太阳运行于{{ daily.astro_daily.sun_sign }}，当前月相处于「{{ daily.astro_daily.lunar_phase.name }}」阶段：{{ daily.astro_daily.lunar_phase.note }}。
            </p>
          </div>
        </div>

        <div class="energy-bars-box">
          <div class="sub-sec-title">今日四维能量指数</div>
          <div class="eb-grid">
            <div v-for="bar in daily.astro_daily.energy_bars" :key="bar.label" class="eb-row">
              <div class="eb-meta">
                <span>{{ bar.label }}</span>
                <strong>{{ bar.score }}%</strong>
              </div>
              <div class="eb-track">
                <div class="eb-fill" :style="{ width: `${bar.score}%` }" />
              </div>
            </div>
          </div>
        </div>

        <div v-if="daily.astro_daily.top_aspects?.length" class="transit-box">
          <div class="sub-sec-title">今日主要行运相位（对照当前本命盘）</div>
          <div class="tr-list">
            <div v-for="(h, i) in daily.astro_daily.top_aspects" :key="i" class="tr-row">
              <span class="tr-w" :class="{ heavy: h.weight === '重' }">{{ h.weight }}</span>
              <strong>行运{{ h.a_cn }} {{ h.aspect }} 本命{{ h.b_cn }}</strong>
              <span class="tr-orb">容许度 {{ Number(h.orb).toFixed(2) }}°</span>
            </div>
          </div>
        </div>

        <div class="hero-actions">
          <button type="button" class="btn-solid" @click="askAiToday">AI 结合占星行运深度解读</button>
        </div>
      </section>

      <!-- VIEW D: Almanac Brief Snapshot -->
      <section v-else-if="daily && activeSystemTab === 'almanac'" :key="'almanac-' + daily.date" class="hero-panel" :class="{ 'is-switching': switchingDate }">
        <div class="hero-head-row">
          <span class="hero-kicker">传统老黄历速览 · {{ daily.date }}</span>
          <button type="button" class="btn-outline sm" @click="emit('open-almanac')">进入完整黄历择日台 →</button>
        </div>

        <div class="alm-banner">
          <div class="alm-big">{{ daily.lunar_label }}</div>
          <div class="alm-facts">
            <span>建除：<strong>{{ daily.almanac_brief.zhixing }}日</strong></span>
            <span>值神：<strong>{{ daily.almanac_brief.tianshen.name }}</strong>（{{ daily.almanac_brief.tianshen.type }}·{{ daily.almanac_brief.tianshen.luck }}）</span>
            <span>冲煞：<strong>冲{{ daily.almanac_brief.chong.desc }}</strong> · 煞{{ daily.almanac_brief.chong.sha }}</span>
          </div>
        </div>

        <div class="yiji-pair">
          <div class="yj-col">
            <div class="yj-title yi">当日所宜</div>
            <div class="yj-tags">
              <span v-for="t in daily.almanac_brief.yi" :key="t" class="yj-pill yi">{{ t }}</span>
            </div>
          </div>
          <div class="yj-col">
            <div class="yj-title ji">当日所忌</div>
            <div class="yj-tags">
              <span v-for="t in daily.almanac_brief.ji" :key="t" class="yj-pill ji">{{ t }}</span>
            </div>
          </div>
        </div>

        <div class="pengzu-line">
          彭祖百忌：{{ daily.almanac_brief.pengzu.gan }} · {{ daily.almanac_brief.pengzu.zhi }}
        </div>
      </section>
      </Transition>

      <footer class="sanctuary-footnote">
        民俗文化学习与自我反思 · 非科学预测
      </footer>
    </div>

    <!-- Fullscreen Lucky Color Wallpaper Card Overlay -->
    <div
      v-if="showColorWallpaper && daily?.lucky"
      class="wallpaper-scrim"
      :style="{ background: `radial-gradient(circle at 30% 25%, ${daily.lucky.color_hex} 0%, #101918 115%)` }"
      @click="showColorWallpaper = false"
    >
      <div class="wp-card" @click.stop>
        <div class="wp-top">{{ daily.date }} · 今日补{{ daily.lucky.wuxing }}色卡</div>
        <h3 class="wp-title">{{ daily.lucky.color_name }}</h3>
        <div class="wp-hex">{{ daily.lucky.color_hex }}</div>
        <p class="wp-desc">{{ daily.lucky.color_tip }}</p>
        <button type="button" class="wp-close" @click="showColorWallpaper = false">轻点收起色卡</button>
      </div>
    </div>

    <ShareCardModal :open="showShare" :card-data="shareData" @close="showShare = false" />
  </div>
</template>

<style scoped>
.daily-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 26px 46px;
}

/* ==========================================================================
   Phase A: Celestial Sanctuary Topbar, Hero Stage & Behavioral Psychology UI
   ========================================================================== */
.sanctuary-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.stb-left,
.stb-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.solar-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 4px 12px 4px 6px;
  border-radius: 999px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  backdrop-filter: blur(12px);
  font-size: 12px;
  color: var(--ink-700);
}

.sp-seal {
  background: var(--jade-900);
  color: #f6e7c1;
  font-family: var(--font-serif);
  font-size: 11.5px;
  font-weight: 700;
  padding: 1px 8px;
  border-radius: 999px;
}

.sp-poetry {
  max-width: 240px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stb-profile-wrap {
  position: relative;
}

.stb-profile-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-950);
  font-size: 12.5px;
  cursor: pointer;
  backdrop-filter: blur(12px);
  transition: border-color 0.16s ease, transform 0.16s ease;
}

.stb-profile-btn:hover {
  border-color: #cfa962;
  transform: translateY(-1px);
}

.stbp-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #3bb0a4;
  box-shadow: 0 0 8px rgba(59, 176, 164, 0.75);
}

.stb-popover {
  top: calc(100% + 6px);
  left: 0;
  min-width: 260px;
  z-index: 45;
}

.stb-mini-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 4px 11px;
  font-size: 12px;
  cursor: pointer;
  backdrop-filter: blur(10px);
  transition: border-color 0.16s ease, color 0.16s ease;
}

.stb-mini-btn:hover {
  border-color: var(--jade-700);
  color: var(--jade-950);
}

.yesterday-capsule {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border-radius: 14px;
  background: var(--tint-bazi-bg);
  border: 1px solid var(--tint-bazi-border);
  font-size: 12.5px;
  color: var(--ink-700);
}

.yc-text {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.yc-badge {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.24);
  color: var(--amber-700);
}

.yc-btns {
  display: inline-flex;
  gap: 6px;
}

.yc-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-950);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11.5px;
  cursor: pointer;
}

.yc-btn:hover {
  border-color: #cfa962;
  background: var(--jade-50);
}

.ritual-toast {
  padding: 8px 14px;
  border-radius: 12px;
  background: var(--jade-100);
  border: 1px solid var(--jade-700);
  color: var(--jade-950);
  font-size: 12.5px;
  font-weight: 600;
  text-align: center;
  animation: fade-rise 0.2s var(--ease-spring);
}

/* Above-the-Fold Celestial Sanctuary Stage */
.sanctuary-hero {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 22px;
  padding: 20px 22px;
  box-shadow: var(--shadow-float), inset 0 1px 0 rgba(255, 248, 224, 0.14);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
}

.sanctuary-grid {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 0.92fr) minmax(0, 1.18fr);
  gap: 22px;
  align-items: center;
}

.sanctuary-orb-col {
  min-width: 0;
}

.sanctuary-ritual-col {
  min-width: 0;
}

.sanctuary-unsealed {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.sanctuary-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.st-title-block {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.st-eyebrow {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.st-headline-flex {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.sanctuary-headline {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 34px;
  line-height: 1.16;
  letter-spacing: 0.04em;
  color: var(--jade-950);
}

.cinnabar-vert-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 3px 6px;
  border-radius: 6px;
  border: 1.5px solid rgba(196, 73, 51, 0.72);
  color: #d95d46;
  background: rgba(196, 73, 51, 0.1);
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.sanctuary-mantra {
  margin: 0;
  font-size: 14px;
  line-height: 1.62;
  color: var(--ink-700);
}

.compact-gauge {
  flex-shrink: 0;
}

.compact-gauge .gauge-center {
  flex-direction: column;
  gap: 1px;
}

.compact-gauge .gauge-num {
  font-size: 28px;
  line-height: 1.05;
}

.compact-gauge .gauge-unit {
  font-size: 10.5px;
  margin-top: 0;
}

/* 3-Min CBT Micro-Action Interactive Card */
.micro-action-card {
  width: 100%;
  text-align: left;
  border: 1px solid var(--border-strong);
  background: var(--bg-subtle);
  border-radius: 14px;
  padding: 11px 13px;
  display: flex;
  align-items: flex-start;
  gap: 11px;
  cursor: pointer;
  transition: border-color 0.18s ease, background 0.18s ease, transform 0.16s var(--ease-spring);
}

.micro-action-card:hover {
  border-color: #cfa962;
  transform: translateY(-1px);
}

.micro-action-card.done {
  border-color: rgba(59, 176, 164, 0.65);
  background: var(--jade-50);
}

.ma-check {
  width: 22px;
  height: 22px;
  border-radius: 7px;
  border: 1.8px solid var(--jade-700);
  background: var(--bg-surface);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
  transition: background 0.16s ease, border-color 0.16s ease;
}

.micro-action-card.done .ma-check {
  background: var(--jade-700);
  border-color: var(--jade-700);
}

.ma-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.ma-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ma-tag {
  font-size: 10.5px;
  font-weight: 700;
  color: var(--amber-700);
  background: rgba(207, 169, 98, 0.2);
  padding: 1px 7px;
  border-radius: 999px;
}

.ma-status {
  font-size: 11px;
  color: var(--jade-700);
  font-weight: 600;
}

.ma-copy strong {
  font-size: 13.5px;
  color: var(--jade-950);
}

.micro-action-card.done .ma-copy strong {
  text-decoration: line-through;
  opacity: 0.8;
}

.ma-copy p {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-500);
}

/* Morning Intention Selector */
.intention-strip {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.int-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-700);
}

.int-hint {
  font-weight: 400;
  font-size: 11.5px;
  color: var(--ink-400);
}

.int-affirm {
  font-weight: 500;
  font-size: 11.5px;
  color: var(--amber-700);
}

.int-pills {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 7px;
}

.int-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 7px 8px;
  border-radius: 11px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-700);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.16s var(--ease-spring), border-color 0.16s ease, background 0.16s ease;
}

.int-pill:hover {
  border-color: #cfa962;
  transform: translateY(-1px);
}

.int-pill.active {
  border-color: #cfa962;
  background: linear-gradient(135deg, rgba(207, 169, 98, 0.22), rgba(59, 176, 164, 0.16));
  color: var(--jade-950);
  box-shadow: 0 0 14px rgba(207, 169, 98, 0.24);
}

.int-glyph {
  font-style: normal;
  font-family: var(--font-serif);
  width: 19px;
  height: 19px;
  border-radius: 6px;
  background: rgba(207, 169, 98, 0.2);
  color: var(--amber-700);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
}

/* Tier 2 Discovery Grid */
.discovery-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
}

.disc-col {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.sun-mini-tag {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--ink-500);
}

.cbt-reframe-chip {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-700);
}

.cbt-note-line {
  margin: -4px 0 0;
  font-size: 12.5px;
  color: var(--ink-500);
  padding: 8px 12px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border-left: 3px solid #cfa962;
}

/* Motion-V Spring Segmented Tabs */
.spring-switcher {
  display: inline-flex;
  align-self: center;
  padding: 4px;
  border-radius: 999px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  backdrop-filter: blur(12px);
  gap: 2px;
}

.spring-tab {
  position: relative;
  border: none !important;
  border-bottom: none !important;
  background: transparent;
  padding: 7px 18px !important;
  border-radius: 999px;
  color: var(--ink-500);
  font-size: 13px;
  cursor: pointer;
}

.spring-tab.active {
  color: var(--jade-950);
  font-weight: 700;
}

.sys-spring-bg {
  position: absolute;
  inset: 0;
  border-radius: 999px;
  background: var(--jade-100);
  border: 1px solid rgba(59, 176, 164, 0.35);
  z-index: 0;
}

.sys-tab-lbl {
  position: relative;
  z-index: 1;
}

@media (max-width: 960px) {
  .sanctuary-grid {
    grid-template-columns: 1fr;
  }
  .discovery-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .sanctuary-hero {
    padding: 15px 14px;
    border-radius: 18px;
  }
  .sanctuary-title-row {
    flex-direction: column-reverse;
    align-items: flex-start;
  }
  .sanctuary-headline {
    font-size: 26px;
  }
  .int-pills {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .sp-poetry {
    display: none;
  }
}

.solar-term-banner {
  position: relative;
  overflow: hidden;
}

.st-fg {
  position: relative;
  z-index: 1;
}

.hero-panel-vfx {
  position: relative;
  overflow: hidden;
}

.hero-astrolabe-watermark {
  position: absolute;
  right: -52px;
  top: -38px;
  width: 310px;
  height: 310px;
  pointer-events: none;
  z-index: 0;
  opacity: 0.85;
}

.astro-ring-outer {
  transform-origin: 160px 160px;
  animation: spin-slow 72s linear infinite;
}

.astro-ring-inner {
  transform-origin: 160px 160px;
  animation: spin-slow 46s linear infinite reverse;
}

.ast-glyph {
  font-family: var(--font-serif);
  font-size: 10px;
  fill: rgba(207, 169, 98, 0.52);
  font-weight: 700;
}

.ast-tri {
  font-size: 11px;
  fill: rgba(40, 134, 124, 0.48);
}

.vp-col {
  transition: transform 0.22s var(--ease-spring), box-shadow 0.22s ease, border-color 0.2s ease;
}

.vp-col:hover {
  transform: translateY(-4px) scale(1.03);
  border-color: rgba(207, 169, 98, 0.65);
  box-shadow: 0 10px 22px rgba(20, 73, 68, 0.14), 0 0 12px rgba(207, 169, 98, 0.18);
}

.hero-kicker-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.delta-pill {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--ink-500);
}

.delta-pill.up {
  background: var(--jade-100);
  color: var(--jade-900);
}

.delta-pill.down {
  background: var(--amber-100);
  color: var(--amber-700);
}

.hero-atropos-wrap {
  border-radius: 14px;
}

.clickable-lucky {
  cursor: pointer;
}

.mood-insight-strip {
  font-size: 11.8px;
  color: var(--ink-500);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 6px 10px;
}

.mood-insight-strip strong {
  color: var(--jade-900);
}

.wallpaper-scrim {
  position: fixed;
  inset: 0;
  z-index: 95;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  animation: fade-rise 0.25s var(--ease-spring);
}

.wp-card {
  background: rgba(15, 24, 22, 0.52);
  backdrop-filter: blur(18px);
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 22px;
  padding: 32px 28px;
  max-width: 360px;
  width: 100%;
  text-align: center;
  color: #f4f2ec;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.42);
}

.wp-top {
  font-size: 12px;
  opacity: 0.78;
  letter-spacing: 0.08em;
}

.wp-title {
  margin: 12px 0 6px;
  font-family: var(--font-serif);
  font-size: 32px;
  font-weight: 700;
}

.wp-hex {
  font-family: ui-monospace, monospace;
  font-size: 12.5px;
  opacity: 0.8;
  letter-spacing: 0.1em;
}

.wp-desc {
  margin: 14px 0 22px;
  font-size: 13.5px;
  line-height: 1.7;
  opacity: 0.9;
}

.wp-close {
  border: 1px solid rgba(255, 255, 255, 0.35);
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  border-radius: 999px;
  padding: 8px 20px;
  font-size: 13px;
  cursor: pointer;
}

.daily-inner {
  max-width: 880px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 7-Day Date Ribbon */
.ribbon-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  justify-content: space-between;
}

.ribbon-days {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 6px;
  flex: 1;
}

.ribbon-pill {
  border: 1px solid transparent;
  background: transparent;
  border-radius: 12px;
  padding: 8px 6px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  cursor: pointer;
  color: var(--ink-500);
  transition: background 0.16s var(--ease-spring), border-color 0.16s ease, transform 0.16s var(--ease-spring);
}

.ribbon-pill:hover {
  background: var(--bg-surface);
  color: var(--ink-900);
}

.ribbon-pill.active {
  background: var(--bg-surface);
  border-color: var(--border-strong);
  color: var(--jade-950);
  box-shadow: 0 3px 12px rgba(20, 73, 68, 0.06);
  transform: translateY(-1px);
}

.rb-wk {
  font-size: 12px;
  font-weight: 600;
}

.rb-md {
  font-size: 11px;
  opacity: 0.78;
  font-variant-numeric: tabular-nums;
}

.weekly-pill {
  flex-shrink: 0;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-900);
  border-radius: 12px;
  padding: 10px 14px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.weekly-pill.active,
.weekly-pill:hover {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
}

/* System Tabs */
.sys-switcher {
  display: flex;
  justify-content: center;
  gap: 28px;
  border-bottom: 1px solid var(--border-hairline);
}

.sys-tab {
  position: relative;
  border: none;
  background: transparent;
  padding: 8px 6px 10px;
  font-size: 14.5px;
  font-weight: 500;
  color: var(--ink-500);
  cursor: pointer;
  transition: color 0.15s ease;
}

.sys-tab:hover {
  color: var(--ink-900);
}

.sys-tab.active {
  color: var(--jade-950);
  font-weight: 700;
}

.sys-tab.active::after {
  content: '';
  position: absolute;
  left: 4px;
  right: 4px;
  bottom: -1px;
  height: 2.5px;
  border-radius: 999px;
  background: var(--jade-700);
}

/* Companion Top Grid */
.companion-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.companion-card {
  position: relative;
  border-radius: 16px;
  padding: 16px 18px;
  border: 1px solid var(--tint-bazi-border);
  background: var(--tint-bazi-bg);
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: background 0.25s ease, border-color 0.25s ease;
}

.theme-astro .companion-card {
  background: var(--tint-astro-bg);
  border-color: var(--tint-astro-border);
}

.theme-almanac .companion-card,
.theme-weekly .companion-card {
  background: var(--tint-almanac-bg);
  border-color: var(--tint-almanac-border);
}

.cc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.profile-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: var(--ink-900);
}

.demo-chip {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(20, 73, 68, 0.1);
  color: var(--jade-900);
  font-weight: 600;
}

.switch-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-900);
  border-radius: 999px;
  padding: 2px 9px;
  font-size: 11.5px;
  cursor: pointer;
}

.switch-btn:hover {
  background: var(--bg-subtle);
  border-color: var(--jade-700);
}

.text-link-btn {
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  padding: 2px 4px;
}

.text-link-btn:hover {
  text-decoration: underline;
}

.profile-popover {
  position: absolute;
  top: 46px;
  left: 14px;
  right: 14px;
  z-index: 25;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  box-shadow: var(--shadow-modal);
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  animation: fade-rise 0.16s var(--ease-spring);
}

.pop-title {
  font-size: 11.5px;
  color: var(--ink-400);
  padding: 4px 8px;
}

.pop-item {
  border: none;
  background: transparent;
  padding: 8px 10px;
  border-radius: 8px;
  text-align: left;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
  color: var(--ink-900);
}

.pop-item:hover {
  background: var(--jade-50);
}

.pop-item.create {
  color: var(--jade-700);
  font-weight: 600;
  border-top: 1px solid var(--border-hairline);
  border-radius: 0 0 8px 8px;
  padding-top: 10px;
}

.pop-sub {
  font-size: 11.5px;
  color: var(--ink-400);
}

/* Vertical Wu Xing Pillars */
.vertical-pillars {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.vp-col {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 7px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.vp-col.isDay {
  border-color: rgba(27, 99, 92, 0.45);
  box-shadow: 0 2px 8px rgba(20, 73, 68, 0.07);
}

.vp-lbl {
  font-size: 11px;
  color: var(--ink-400);
}

.vp-char {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 700;
}

.profile-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--ink-500);
}

/* Mood Check-in */
.saved-tip {
  font-size: 11.5px;
  color: var(--jade-700);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  padding: 1px 8px;
  border-radius: 999px;
}

.mood-faces {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.mood-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  border-radius: 11px;
  padding: 7px 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--ink-500);
  font-size: 12.5px;
  cursor: pointer;
  transition: transform 0.15s var(--ease-spring), border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.mood-btn:hover {
  background: var(--bg-subtle);
  color: var(--ink-900);
}

.mood-btn.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  color: var(--jade-950);
  font-weight: 600;
  transform: translateY(-1px);
}

.mood-input-row {
  display: flex;
  gap: 6px;
}

.mood-input {
  flex: 1;
  min-width: 0;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  border-radius: 10px;
  padding: 7px 11px;
  font-size: 12.5px;
  color: var(--ink-900);
}

.mood-save-btn {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 10px;
  padding: 7px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  flex-shrink: 0;
}

.mood-save-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.mood-history {
  border-top: 1px solid var(--border-hairline);
  padding-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.mh-empty {
  font-size: 12px;
  color: var(--ink-400);
}

.mh-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-700);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  padding: 5px 8px;
  border-radius: 8px;
}

.mh-date {
  color: var(--ink-400);
  flex-shrink: 0;
}

.mh-tag {
  font-size: 11px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
  flex-shrink: 0;
}

.mh-note {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mh-del {
  border: none;
  background: transparent;
  color: var(--ink-400);
  cursor: pointer;
}

/* Main Hero Panel */
.hero-panel {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 20px;
  padding: 22px 24px 24px;
  box-shadow: 0 6px 24px rgba(18, 42, 38, 0.04);
  display: flex;
  flex-direction: column;
  gap: 16px;
  animation: fade-rise 0.24s var(--ease-spring);
}

.hero-head-row,
.hero-top-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.hero-kicker {
  font-size: 13px;
  font-weight: 600;
  color: var(--jade-900);
}

.factor-toggle {
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  color: var(--ink-500);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 12px;
  cursor: pointer;
}

.factor-toggle:hover {
  color: var(--jade-900);
  border-color: var(--jade-700);
}

/* Orbital Gauge Hero */
.orbital-hero {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 28px;
  padding: 14px 16px;
  border-radius: 16px;
  background: var(--tint-bazi-bg);
  border: 1px solid var(--tint-bazi-border);
  flex-wrap: wrap;
}

.orbital-gauge {
  position: relative;
  width: 118px;
  height: 118px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.orbit-ring {
  transform-origin: 60px 60px;
  animation: orbit-spin 28s linear infinite;
}

.progress-arc {
  transition: stroke-dashoffset 0.7s var(--ease-spring);
}

.gauge-center {
  position: absolute;
  display: flex;
  align-items: baseline;
  gap: 2px;
}

.gauge-num {
  font-size: 30px;
  font-weight: 700;
  color: var(--jade-950);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.gauge-unit {
  font-size: 12.5px;
  color: var(--ink-500);
}

.archetype-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.arch-pre {
  font-size: 13px;
  color: var(--ink-500);
}

.arch-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 28px;
  font-weight: 700;
  color: var(--jade-950);
  letter-spacing: 0.03em;
}

.arch-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 4px;
}

.arch-pill {
  font-size: 12px;
  font-weight: 600;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.arch-pill.soft {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  color: var(--ink-700);
  font-weight: 500;
}

.factors-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.factor-chip {
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  color: var(--ink-700);
}

.hero-summary {
  margin: 0;
  font-size: 14.5px;
  line-height: 1.75;
  color: var(--ink-700);
}

/* Advice vs Avoid 2-Column */
.advice-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.advice-box {
  border-radius: 14px;
  padding: 15px 17px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
}

.adv-head {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 10px;
}

.advice-box.good .adv-head {
  color: var(--jade-700);
}

.advice-box.avoid .adv-head {
  color: var(--red-700);
}

.advice-box ul {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 7px;
  font-size: 13.5px;
  color: var(--ink-700);
  line-height: 1.55;
}

.hero-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

/* 3-Column Lucky Strip */
.lucky-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.lucky-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 16px 14px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 5px;
  transition: transform 0.18s var(--ease-spring), border-color 0.18s ease;
}

.lucky-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-strong);
}

.lk-swatch {
  width: 34px;
  height: 34px;
  border-radius: 999px;
  box-shadow: inset 0 0 0 3px rgba(255, 255, 255, 0.72), 0 3px 10px rgba(0, 0, 0, 0.1);
}

.lk-icon {
  width: 34px;
  height: 34px;
  border-radius: 999px;
  background: var(--jade-50);
  color: var(--jade-700);
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.lk-lbl {
  font-size: 12px;
  color: var(--ink-400);
}

.lk-val {
  font-size: 14.5px;
  color: var(--ink-900);
}

.lk-val.sm {
  font-size: 13px;
}

.lk-tip {
  font-size: 11.5px;
  color: var(--ink-500);
}

/* Weekly Spline & Cards */
.hero-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--jade-950);
}

.hero-sub {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: var(--ink-500);
}

.weekly-highlights {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.hl-pill {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 999px;
}

.hl-pill.good {
  background: var(--jade-100);
  color: var(--jade-900);
}

.hl-pill.caution {
  background: var(--amber-100);
  color: var(--amber-700);
}

.spline-wrap {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 12px 10px 6px;
}

.spline-svg {
  width: 100%;
  height: auto;
  display: block;
}

.spline-node {
  cursor: pointer;
}

.sp-score {
  font-size: 11px;
  font-weight: 700;
  fill: var(--jade-950);
}

.sp-day {
  font-size: 10.5px;
  fill: var(--ink-500);
}

.week-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
}

.wk-day-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 11px;
  padding: 10px 8px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 4px;
  transition: border-color 0.14s ease, transform 0.15s var(--ease-spring);
}

.wk-day-card:hover {
  border-color: var(--jade-700);
  transform: translateY(-2px);
}

.wk-d-top {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--ink-500);
}

.wk-d-top strong {
  color: var(--jade-900);
}

.wk-d-mid {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-900);
}

.wk-d-bot {
  font-size: 11px;
  color: var(--ink-400);
}

/* Astro Daily */
.sub-sec-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-900);
  margin-bottom: 10px;
}

.eb-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 20px;
}

.eb-meta {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  margin-bottom: 5px;
}

.eb-track {
  height: 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.eb-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2b678f 0%, #1b635c 100%);
  transition: width 0.5s var(--ease-spring);
}

.tr-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.tr-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 10px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  font-size: 13px;
}

.tr-w {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--bg-hover);
  color: var(--ink-700);
}

.tr-w.heavy {
  background: var(--amber-100);
  color: var(--amber-700);
  font-weight: 600;
}

.tr-orb {
  margin-left: auto;
  font-size: 12px;
  color: var(--ink-400);
}

/* Almanac Snapshot */
.alm-banner {
  padding: 14px 16px;
  border-radius: 14px;
  background: var(--tint-almanac-bg);
  border: 1px solid var(--tint-almanac-border);
}

.alm-big {
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 700;
  color: var(--jade-950);
}

.alm-facts {
  margin-top: 6px;
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--ink-700);
}

.yiji-pair {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.yj-col {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 13px 14px;
}

.yj-title {
  font-size: 13.5px;
  font-weight: 600;
  margin-bottom: 8px;
}

.yj-title.yi {
  color: var(--jade-700);
}

.yj-title.ji {
  color: var(--red-700);
}

.yj-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.yj-pill {
  font-size: 12.5px;
  padding: 3px 9px;
  border-radius: 8px;
}

.yj-pill.yi {
  background: var(--jade-50);
  color: var(--jade-900);
}

.yj-pill.ji {
  background: var(--red-100);
  color: var(--red-700);
}

.pengzu-line {
  font-size: 12.5px;
  color: var(--ink-500);
}

.btn-solid {
  background: var(--jade-900);
  color: #fff;
  border: none;
  border-radius: 10px;
  padding: 9px 18px;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s var(--ease-spring);
}

.btn-solid:hover {
  background: var(--jade-700);
  transform: translateY(-1px);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 9px 16px;
  font-size: 13.5px;
  cursor: pointer;
}

.btn-outline.sm {
  padding: 5px 11px;
  font-size: 12.5px;
}

.loading-box {
  padding: 48px 20px;
  text-align: center;
  color: var(--ink-400);
}

.solar-term-banner {
  border-radius: 14px;
  padding: 11px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  border: 1px solid var(--border-hairline);
}

.solar-term-banner.season-spring {
  background: linear-gradient(110deg, #eff8f3 0%, #f8faf3 100%);
  border-color: #cde3d7;
}

.solar-term-banner.season-summer {
  background: linear-gradient(110deg, #fdf4ed 0%, #faf8ef 100%);
  border-color: #ecd8c5;
}

.solar-term-banner.season-autumn {
  background: linear-gradient(110deg, #fbf6ec 0%, #f7f4ec 100%);
  border-color: #e6d7bd;
}

.solar-term-banner.season-winter {
  background: linear-gradient(110deg, #eef5f8 0%, #f5f7f6 100%);
  border-color: #cfdce3;
}

.st-left {
  display: flex;
  align-items: center;
  gap: 11px;
}

.st-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 4px 10px;
  border-radius: 8px;
  background: var(--jade-900);
  color: #fff;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.st-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.st-copy strong {
  font-family: var(--font-serif);
  font-size: 14.5px;
  color: var(--jade-950);
}

.st-copy span {
  font-size: 11.5px;
  color: var(--ink-500);
}

.st-right {
  font-size: 12px;
  color: var(--ink-700);
}

/* Homepage Quick-Start Guide Strip */
.home-guide {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.home-guide.collapsed {
  padding: 9px 15px;
}

.hg-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.hg-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--ink-900);
}

.hg-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.hg-mini-hint {
  font-size: 12px;
  color: var(--ink-500);
}

.hg-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.hg-link {
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  padding: 2px 4px;
}

.hg-link:hover {
  text-decoration: underline;
}

.hg-toggle {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-500);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11.5px;
  cursor: pointer;
}

.hg-toggle:hover {
  border-color: var(--jade-700);
  color: var(--ink-900);
}

.hg-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.hg-steps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 9px;
}

.hg-step {
  text-align: left;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 10px 12px;
  display: flex;
  align-items: flex-start;
  gap: 9px;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.14s var(--ease-spring);
}

.hg-step:hover {
  border-color: var(--jade-700);
  transform: translateY(-1px);
}

.hgs-n {
  width: 22px;
  height: 22px;
  border-radius: 999px;
  background: var(--jade-900);
  color: #fff;
  font-size: 11.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.hg-step strong {
  display: block;
  font-size: 12.8px;
  color: var(--jade-950);
  margin-bottom: 2px;
}

.hg-step p {
  margin: 0;
  font-size: 11.8px;
  line-height: 1.5;
  color: var(--ink-500);
}

.hg-pills {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.hgp-lbl {
  font-size: 11.5px;
  color: var(--ink-400);
}

.hgp-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11.5px;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background 0.15s;
}

.hgp-btn:hover {
  border-color: var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
}

@media (max-width: 820px) {
  .hg-steps {
    grid-template-columns: 1fr;
  }
}

.daily-skeleton {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 18px;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.dsk-row {
  display: flex;
  align-items: center;
  gap: 18px;
}

.dsk-circle {
  width: 96px;
  height: 96px;
  border-radius: 50%;
  flex-shrink: 0;
  background: linear-gradient(90deg, #eeece5 25%, #f7f5ef 50%, #eeece5 75%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.5s infinite linear;
}

.dsk-lines {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.dsk-bar {
  display: block;
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(90deg, #eeece5 25%, #f7f5ef 50%, #eeece5 75%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.5s infinite linear;
}

.dsk-bar.h-lg {
  height: 22px;
}
.dsk-bar.w-40 {
  width: 40%;
}
.dsk-bar.w-65 {
  width: 65%;
}
.dsk-bar.w-80 {
  width: 80%;
}

.dsk-grid2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.dsk-box {
  height: 92px;
  border-radius: 12px;
  background: linear-gradient(90deg, #eeece5 25%, #f7f5ef 50%, #eeece5 75%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.5s infinite linear;
}

.switch-progress-track {
  height: 2px;
  border-radius: 999px;
  overflow: hidden;
  background: transparent;
  opacity: 0;
  transition: opacity 0.16s ease;
  margin: -8px 0 -10px;
}

.switch-progress-track.active {
  opacity: 1;
  background: var(--border-hairline);
}

.switch-progress-bar {
  height: 100%;
  width: 45%;
  border-radius: 999px;
  background: linear-gradient(90deg, transparent, var(--jade-700), transparent);
  animation: shimmer-slide 1s infinite linear;
  background-size: 200% 100%;
}

.day-view-wrap {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-panel.is-switching {
  opacity: 0.72;
  transition: opacity 0.15s ease;
}

.day-fade-enter-active,
.day-fade-leave-active {
  transition: opacity 0.18s var(--ease-spring), transform 0.2s var(--ease-spring);
}

.day-fade-enter-from {
  opacity: 0;
  transform: translateY(5px);
}

.day-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 820px) {
  .companion-grid,
  .advice-grid,
  .lucky-grid,
  .eb-grid,
  .yiji-pair {
    grid-template-columns: 1fr;
  }
  .week-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .daily-page {
    padding: 12px 12px 88px;
  }
  .daily-inner {
    gap: 12px;
  }
  .solar-term-banner {
    flex-direction: column;
    align-items: flex-start;
    gap: 6px;
    padding: 10px 12px;
  }
  .home-guide {
    padding: 12px 13px;
  }
  .hg-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .hg-acts {
    width: 100%;
    justify-content: space-between;
  }
  .ribbon-bar {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
  }
  .ribbon-days {
    gap: 3px;
  }
  .ribbon-pill {
    padding: 7px 2px;
    border-radius: 10px;
  }
  .rb-wk {
    font-size: 11px;
  }
  .rb-md {
    font-size: 10px;
  }
  .weekly-pill {
    padding: 8px 12px;
    text-align: center;
  }
  .sys-switcher {
    gap: 18px;
  }
  .sys-tab {
    font-size: 13.5px;
    padding: 7px 4px 9px;
  }
  .companion-card {
    padding: 13px 12px;
  }
  .vertical-pillars {
    gap: 5px;
  }
  .hero-panel {
    padding: 16px 14px;
    border-radius: 16px;
  }
  .orbital-hero {
    flex-direction: column;
    text-align: center;
    gap: 12px;
  }
  .arch-tags {
    justify-content: center;
  }
  .hero-actions {
    flex-direction: column;
    align-items: stretch;
  }
  .hero-actions button {
    width: 100%;
    justify-content: center;
  }
  .spline-wrap {
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }
}

/* Focus-First Sanctuary Enhancements */
.new-user-cta {
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid rgba(207, 169, 98, 0.58);
  background: linear-gradient(135deg, rgba(207, 169, 98, 0.22), rgba(27, 99, 92, 0.16));
  color: var(--jade-950);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.new-user-cta:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 14px rgba(207, 169, 98, 0.24);
}

.sync-hint-chip {
  font-size: 11px;
  color: var(--gold-500);
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.12);
}

.gauge-btn {
  border: none;
  background: transparent;
  padding: 0;
  cursor: pointer;
  transition: transform 0.16s ease;
}

.gauge-btn:hover {
  transform: scale(1.04);
}

.focus-hero {
  justify-content: center;
  gap: 16px;
}

.intention-card {
  padding: 14px 16px;
}

.section-divider-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
  padding: 6px 4px 0;
}

.sdh-kicker {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 700;
  color: var(--jade-950);
}

.sdh-sub {
  font-size: 12px;
  color: var(--ink-500);
}

.sanctuary-footnote {
  text-align: center;
  padding: 8px 0 4px;
  font-size: 11.5px;
  color: var(--ink-500);
  opacity: 0.78;
}
</style>
