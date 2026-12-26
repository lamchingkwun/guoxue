<script setup>
import { chartFacts } from '../../engine/chartComparison.js';
import HourRange from './HourRange.vue';
import { workspaceKey } from '../../utils/api.js';
import { ref, computed, nextTick, onMounted, onBeforeUnmount, watch, onActivated } from 'vue';
import { storeToRefs } from 'pinia';
import CelestialMotion from '../vfx/CelestialMotion.vue';
import gsap from 'gsap';
import { useAgentStore } from '../../stores/agent.js';
import { charStyle } from '../../utils/wuxing.js';
import AstroWheelSvg from '../visuals/AstroWheelSvg.vue';
import ZiweiGridChart from '../visuals/ZiweiGridChart.vue';
import WuxingRadarChart from '../visuals/WuxingRadarChart.vue';
import CityPicker from '../common/CityPicker.vue';
import ChineseBirthPicker from '../common/ChineseBirthPicker.vue';
import FluidToggle from '../vfx/FluidToggle.vue';
import MagneticActionBtn from '../vfx/MagneticActionBtn.vue';
import VernierScrubber from '../vfx/VernierScrubber.vue';
import { playBronzeBell } from '../../utils/vfx/soundscape.js';
import { calcLocalBaziQuick } from '../../engine/localBaziEngine.js';

const emit = defineEmits(['open-chat', 'open-fortune', 'open-report']);
const store = useAgentStore();
const { theme, motionLevel, appProfiles, mockDb, sessionSummary } = storeToRefs(store);
const resultStackEl = ref(null);

const NATAL_HISTORY_KEY = workspaceKey('suanmin_natal_history_v1');

function loadNatalHistory() {
  try {
    const raw = localStorage.getItem(NATAL_HISTORY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveNatalHistory(list) {
  try {
    localStorage.setItem(NATAL_HISTORY_KEY, JSON.stringify(list.slice(0, 10)));
  } catch {
    /* ignore */
  }
}

const natalHistory = ref(loadNatalHistory());
const activeRecordKey = ref('');

function normalizeGender(g) {
  if (g === 'female' || g === '女') return 'female';
  return g === 'male' || g === '男' ? 'male' : null;
}

const savedRecords = computed(() => {
  const list = [];
  const seenSig = new Set();

  for (const ap of appProfiles.value || []) {
    const sig = `${ap.calendar || 'solar'}|${ap.birth_date}|${ap.birth_time || ''}|${normalizeGender(ap.gender)}|${ap.birth_place || ''}`;
    seenSig.add(sig);
    list.push({
      key: `app-${ap.id}`,
      sig,
      kind: ap.is_primary ? '主档案' : '档案',
      source: 'app',
      rawId: ap.id,
      name: ap.name,
      calendar: ap.calendar || 'solar',
      birth_date: ap.birth_date || '',
      is_leap_month: Boolean(ap.is_leap_month),
      birth_time: ap.birth_time || '',
      gender: normalizeGender(ap.gender),
      birth_place: ap.birth_place || '',
      use_true_solar_time: Boolean(ap.use_true_solar_time),
      late_zi_mode: ap.late_zi_mode || 'same_day',
      dst_adjust: Boolean(ap.dst_adjust),
      bazi_summary: ap.bazi_summary || '',
    });
  }

  for (const mp of mockDb.value?.profiles || []) {
    const sig = `${mp.calendar || 'solar'}|${mp.birth_date}|${mp.birth_time || ''}|${normalizeGender(mp.gender)}|${mp.birth_place || ''}`;
    if (seenSig.has(sig)) continue;
    seenSig.add(sig);
    list.push({
      key: `mock-${mp.id}`,
      sig,
      kind: '模拟档案',
      source: 'mock',
      rawId: mp.id,
      name: mp.label || `${mp.birth_date} 命盘`,
      calendar: mp.calendar || 'solar',
      birth_date: mp.birth_date || '',
      is_leap_month: false,
      birth_time: mp.birth_time || '',
      gender: normalizeGender(mp.gender),
      birth_place: mp.birth_place || '',
      use_true_solar_time: false,
      late_zi_mode: 'same_day',
      dst_adjust: false,
      bazi_summary: mp.bazi_summary || '',
    });
  }

  for (const h of natalHistory.value || []) {
    if (seenSig.has(h.sig)) continue;
    seenSig.add(h.sig);
    list.push({
      ...h,
      kind: '近期排盘',
      source: 'history',
    });
  }

  return list;
});

function recordNatalHistoryEntry(data) {
  const bz = data?.bazi;
  const baziSummary = bz?.bazi
    ? [bz.bazi.year, bz.bazi.month, bz.bazi.day, bz.bazi.time || '未知'].join(' ')
    : '';
  const sig = `${calendar.value}|${birthDate.value}|${timeUnknown.value ? '' : birthTime.value || ''}|${gender.value}|${birthPlace.value.trim()}`;
  const entry = {
    key: `hist-${Date.now()}`,
    sig,
    name: `${birthPlace.value.trim() || '排盘记录'} (${birthDate.value})`,
    calendar: calendar.value,
    birth_date: birthDate.value,
    is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
    birth_time: timeUnknown.value ? '' : birthTime.value || '',
    gender: gender.value,
    birth_place: birthPlace.value.trim(),
    use_true_solar_time: useTrueSolarTime.value,
    late_zi_mode: lateZiNextDay.value ? 'next_day' : 'same_day',
    dst_adjust: dstAdjust.value,
    bazi_summary: baziSummary,
  };
  const next = [entry, ...natalHistory.value.filter((x) => x.sig !== sig)].slice(0, 10);
  natalHistory.value = next;
  saveNatalHistory(next);
}

function removeHistoryRecord(sig) {
  if (!confirm("删除这条历史记录？")) return;
  const next = natalHistory.value.filter((x) => x.sig !== sig);
  natalHistory.value = next;
  saveNatalHistory(next);
}

async function applySavedRecord(rec, opts = {}) {
  if (!rec || !rec.birth_date) return;
  activeRecordKey.value = rec.key;
  calendar.value = rec.calendar === 'lunar' ? 'lunar' : 'solar';
  birthDate.value = rec.birth_date;
  isLeapMonth.value = Boolean(rec.is_leap_month);
  if (rec.birth_time) {
    timeUnknown.value = false;
    birthTime.value = rec.birth_time;
  } else {
    timeUnknown.value = true;
  }
  gender.value = normalizeGender(rec.gender);
  birthPlace.value = rec.birth_place || '';
  useTrueSolarTime.value = Boolean(rec.use_true_solar_time);
  lateZiNextDay.value = rec.late_zi_mode === 'next_day';
  dstAdjust.value = Boolean(rec.dst_adjust);
  await runCalculate({ silentAnim: Boolean(opts.silentAnim), skipHistory: rec.source !== 'history' });
}

const calendar = ref('solar');
const birthDate = ref('1998-05-12');
const isLeapMonth = ref(false);
const birthTime = ref('08:30');
const timeUnknown = ref(false);
const gender = ref('male');
const birthPlace = ref('广州');
const includeBazi = ref(true);
const includeAstro = ref(!store.deviceMode);
const includeZiwei = ref(!store.deviceMode);

const showAdvanced = ref(false);
const useTrueSolarTime = ref(false);
const lateZiNextDay = ref(false);
const dstAdjust = ref(false);

const loading = ref(false);
const recalibrating = ref(false);
const errorText = ref('');
const result = ref(null);
const pendingSave = ref(null);
const permSavedMsg = ref('');
const savingPerm = ref(false);
let sequence = 0;
let shichenTimer = null;

// 12 Traditional Chinese Shichen for real-time What-If birth-hour Vernier calibration
const SHICHEN_STOPS = [
  { label: '子时', sub: '23:00–00:59', shortSub: '00时', badge: '夜半', sampleTime: '00:00' },
  { label: '丑时', sub: '01:00–02:59', shortSub: '02时', badge: '鸡鸣', sampleTime: '02:00' },
  { label: '寅时', sub: '03:00–04:59', shortSub: '04时', badge: '平旦', sampleTime: '04:00' },
  { label: '卯时', sub: '05:00–06:59', shortSub: '06时', badge: '日出', sampleTime: '06:00' },
  { label: '辰时', sub: '07:00–08:59', shortSub: '08时', badge: '食时', sampleTime: '08:00' },
  { label: '巳时', sub: '09:00–10:59', shortSub: '10时', badge: '隅中', sampleTime: '10:00' },
  { label: '午时', sub: '11:00–12:59', shortSub: '12时', badge: '日中', sampleTime: '12:00' },
  { label: '未时', sub: '13:00–14:59', shortSub: '14时', badge: '日昳', sampleTime: '14:00' },
  { label: '申时', sub: '15:00–16:59', shortSub: '16时', badge: '哺时', sampleTime: '16:00' },
  { label: '酉时', sub: '17:00–18:59', shortSub: '18时', badge: '日入', sampleTime: '18:00' },
  { label: '戌时', sub: '19:00–20:59', shortSub: '20时', badge: '黄昏', sampleTime: '20:00' },
  { label: '亥时', sub: '21:00–22:59', shortSub: '22时', badge: '人定', sampleTime: '22:00' },
];

const activeShichenIdx = computed(() => {
  const raw = String(birthTime.value || '08:00');
  const hour = Number.parseInt(raw.split(':')[0], 10);
  if (Number.isNaN(hour)) return 4;
  return Math.floor(((hour + 1) % 24) / 2);
});

function onScrubShichen(idx) {
  const stop = SHICHEN_STOPS[idx];
  if (!stop) return;
  timeUnknown.value = false;
  birthTime.value = stop.sampleTime;

  // 60FPS Instant Local-First Bazi Patch (<1ms): update pillars, nayin & ten-gods on every scrub tick!
  if (!store.deviceMode && result.value?.bazi && birthDate.value) {
    try {
      const quick = calcLocalBaziQuick({
        calendar: calendar.value,
        birth_date: birthDate.value,
        is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
        birth_time: stop.sampleTime,
        gender: gender.value,
        late_zi_mode: lateZiNextDay.value ? 'next_day' : 'same_day',
      });
      result.value = {
        ...result.value,
        bazi: {
          ...result.value.bazi,
          bazi: quick.bazi,
          nayin: quick.nayin,
          ten_gods: quick.ten_gods,
          has_time: true,
        },
      };
    } catch {
      /* fallback to debounced backend calc */
    }
  }

  if (shichenTimer) clearTimeout(shichenTimer);
  if (store.deviceMode) { runCalculate({ silentAnim:true }); return; }
  shichenTimer = setTimeout(() => {
    runCalculate({ silentAnim: true });
  }, 260);
}

onMounted(async () => {
  if (!savedRecords.value.length) {
    await store.refreshAppData().catch(() => {});
  }
  if (result.value) return;
  // Auto-load the active session chart or primary saved profile so users see their real record right away
  if (recalibrating.value || loading.value) return;
  const sessProf = sessionSummary.value?.has_profile ? sessionSummary.value.profile : null;
  if (sessProf?.birth_date) {
    const matched = savedRecords.value.find(
      (r) => r.rawId === store.selectedId && r.birth_date === (sessProf.input_date || sessProf.birth_date) && (r.birth_time || null) === (sessProf.birth_time || null),
    );
    if (matched) {
      await applySavedRecord(matched, { silentAnim: true });
      return;
    }
    await applySavedRecord(
      {
        key: 'session-active',
        source: 'session',
        calendar: sessProf.input_calendar || sessProf.calendar || 'solar',
        is_leap_month: Boolean(sessProf.input_is_leap_month || sessProf.is_leap_month),
        birth_date: sessProf.input_date || sessProf.birth_date,
        birth_time: sessProf.birth_time || '',
        gender: sessProf.gender || null,
        birth_place: sessProf.birth_place || '',
      },
      { silentAnim: true },
    );
    return;
  }
  if (savedRecords.value.length > 0) {
    await applySavedRecord(savedRecords.value[0], { silentAnim: true });
  }
});

watch(() => store.selectedId, (id) => {
  const target = appProfiles.value.find(p => p.id === id);
  if (target && !savingPerm.value && store.activeView === 'natal') applySavedRecord({ ...target,source:'app',key:'app-' + target.id }, { silentAnim:true });
  else if (!savingPerm.value) result.value = null;
});

onActivated(() => {
  const p = appProfiles.value.find(row => row.id === store.selectedId);
  if (p && !result.value && !loading.value && !recalibrating.value) {
    applySavedRecord({ ...p, source:'app', key:'app-' + p.id }, {silentAnim:true});
  }
});

onBeforeUnmount(() => {
  if (shichenTimer) clearTimeout(shichenTimer);
});

// Birth-Hour Calibration Modal State
const showCalibrate = ref(false);
const calPeriod = ref('morning');
const calLoading = ref(false);
const calResult = ref(null);
const calError = ref('');

// Life-Event Reverse Birth-Hour Calibration Wizard State
const showEventWizard = ref(false);
const eventCalLoading = ref(false);
const eventCalError = ref('');
const eventCalResult = ref(null);
const EVENT_CATS = [
  { key: 'career', label: '事业 / 升学突破' },
  { key: 'wealth', label: '财运 / 重要资源' },
  { key: 'relationship', label: '情感 / 婚姻里程碑' },
  { key: 'relocation', label: '迁徙 / 跨城变动' },
  { key: 'challenge', label: '压力 / 转型考验' },
];
const lifeEvents = ref([
  { year: 2020, category: 'career', note: '' },
  { year: 2023, category: 'relocation', note: '' },
]);

function addLifeEvent() {
  if (lifeEvents.value.length >= 4) return;
  lifeEvents.value.push({ year: 2024, category: 'relationship', note: '' });
}

function removeLifeEvent(idx) {
  if (lifeEvents.value.length <= 1) return;
  lifeEvents.value.splice(idx, 1);
}

async function runEventCalibration() {
  eventCalError.value = '';
  const valid = lifeEvents.value.filter((e) => Number(e.year) >= 1920 && Number(e.year) <= 2100);
  if (!valid.length) {
    eventCalError.value = '请至少填写 1 个有效年份（1920–2100）。';
    return;
  }
  eventCalLoading.value = true;
  try {
    eventCalResult.value = await store.calibrateEventsDirect({
      calendar: calendar.value,
      birth_date: birthDate.value,
      is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
      gender: gender.value,
      birth_place: birthPlace.value.trim() || null,
      events: valid.map((e) => ({
        year: Number(e.year),
        category: e.category,
        note: e.note || '',
      })),
    });
    playBronzeBell();
  } catch (err) {
    eventCalError.value = err.message || '大事反推时辰失败。';
  } finally {
    eventCalLoading.value = false;
  }
}

async function applyEventCandidate(cand) {
  timeUnknown.value = false;
  birthTime.value = cand.sample_time;
  await runCalculate({ silentAnim: true });
}

const PERIOD_OPTS = [
  { key: 'dawn', label: '凌晨', sub: '23:00–04:59' },
  { key: 'morning', label: '上午', sub: '05:00–10:59' },
  { key: 'afternoon', label: '下午', sub: '11:00–16:59' },
  { key: 'evening', label: '晚间', sub: '17:00–22:59' },
];

const WUXING_META = [
  { key: '木', color: '#2d7a5e' },
  { key: '火', color: '#c4513f' },
  { key: '土', color: '#a87d39' },
  { key: '金', color: '#7a8288' },
  { key: '水', color: '#2f6b8f' },
];

const PLANET_CN = {
  Sun: '太阳', Moon: '月亮', Mercury: '水星', Venus: '金星', Mars: '火星',
  Jupiter: '木星', Saturn: '土星', Uranus: '天王星', Neptune: '海王星', Pluto: '冥王星',
};

const maxWuxing = computed(() => {
  const dist = result.value?.bazi?.wangshuai_inputs?.wuxing_strength;
  if (!dist) return 1;
  return Math.max(1, ...Object.values(dist));
});

const astroPlanetRows = computed(() => {
  const planets = result.value?.astro?.planets;
  if (!planets) return [];
  return Object.entries(planets)
    .filter(([k]) => PLANET_CN[k])
    .map(([k, v]) => ({
      key: k,
      name: PLANET_CN[k],
      sign: v.sign_cn || v.sign,
      formatted: v.formatted,
      house: v.house ? `第 ${v.house} 宫` : '—',
      retro: v.retrograde ? '逆行' : v.stationary ? '留' : '顺行',
    }));
});

async function runCalculate(opts = {}) {
  const silentAnim = Boolean(opts && opts.silentAnim);
  errorText.value = '';
  pendingSave.value = null;
  permSavedMsg.value = '';
  if (!birthDate.value) {
    errorText.value = '请填写出生日期。';
    return;
  }
  if (silentAnim) {
    recalibrating.value = true;
  } else {
    loading.value = true;
  }
  const request = ++sequence;
  try {
    const data = await store.calcNatalDirect({
      calendar: calendar.value,
      birth_date: birthDate.value,
      is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
      birth_time: timeUnknown.value ? null : birthTime.value || null,
      gender: gender.value,
      birth_place: birthPlace.value.trim() || null,
      include_bazi: includeBazi.value,
      include_astro: includeAstro.value,
      include_ziwei: includeZiwei.value,
      use_true_solar_time: useTrueSolarTime.value,
      late_zi_mode: lateZiNextDay.value ? 'next_day' : 'same_day',
      dst_adjust: dstAdjust.value,
    });
    if (request !== sequence) return;
    result.value = data;
    if (!opts.skipHistory) {
      recordNatalHistoryEntry(data);
    }
    if (!silentAnim) {
      playBronzeBell();
      if (motionLevel.value !== 'minimal') {
        await nextTick();
        const panels = resultStackEl.value?.querySelectorAll('.panel-card');
        if (panels?.length) {
          gsap.fromTo(
            panels,
            { opacity: 0, y: 18 },
            { opacity: 1, y: 0, duration: 0.5, stagger: 0.08, ease: 'power3.out', clearProps: 'transform' },
          );
        }
      }
    }
  } catch (err) {
    if (request === sequence) errorText.value = err.message || '排盘失败，请核对出生信息。';
  } finally {
    if (request === sequence) { loading.value = false; recalibrating.value = false; }
  }
}

async function openCalibrator() {
  showCalibrate.value = true;
  await runCalibrate(calPeriod.value);
}

async function runCalibrate(periodKey) {
  calPeriod.value = periodKey;
  calError.value = '';
  calLoading.value = true;
  try {
    calResult.value = await store.calibrateHourDirect({
      calendar: calendar.value,
      birth_date: birthDate.value,
      is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
      gender: gender.value,
      period: periodKey,
    });
  } catch (err) {
    calError.value = err.message || '时辰校准失败。';
  } finally {
    calLoading.value = false;
  }
}

async function applyCalibratedCandidate(cand) {
  timeUnknown.value = false;
  birthTime.value = cand.sample_time;
  showCalibrate.value = false;
  await runCalculate();
}

async function saveToPermanentProfile() {
  if (!result.value) return;
  savingPerm.value = true;
  permSavedMsg.value = '';
  try {
    const bz = result.value.bazi;
    const saved = await store.saveAppProfile({
      name: `${birthPlace.value.trim() || '我的'}命盘 (${bz?.solar || birthDate.value})`,
      relation_tag: '自己',
      is_primary: store.appProfiles.length === 0,
      calendar: calendar.value,
      birth_date: birthDate.value,
      is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
      birth_time: timeUnknown.value ? null : birthTime.value,
      gender: gender.value,
      birth_place: birthPlace.value.trim() || null,
      use_true_solar_time: useTrueSolarTime.value,
      late_zi_mode: lateZiNextDay.value ? 'next_day' : 'same_day',
      dst_adjust: dstAdjust.value,
    });
    if (saved?.id) {
      await store.activateAppProfile(saved.id);
    }
    permSavedMsg.value = `已保存「${saved.name}」至个人中心。`;
  } catch (err) {
    permSavedMsg.value = err.message || '保存失败';
  } finally {
    savingPerm.value = false;
  }
}

async function proposeSaveProfile() {
  if (!result.value) return;
  const bz = result.value.bazi;
  const ast = result.value.astro;
  const baziSummary = bz ? [bz.bazi.year, bz.bazi.month, bz.bazi.day, bz.bazi.time || '未知'].join(' ') : '';
  const astroSummary = ast?.summary ? `太阳${ast.summary.sun_sign} 月亮${ast.summary.moon_sign}` : '';
  pendingSave.value = await store.proposeWriteDirect('mock_save_profile', {
    label: `${bz?.solar || birthDate.value} 命盘`,
    calendar: calendar.value,
    birth_date: bz?.solar || birthDate.value,
    birth_time: timeUnknown.value ? null : birthTime.value,
    gender: gender.value === 'male' ? '男' : gender.value === 'female' ? '女' : gender.value,
    birth_place: birthPlace.value.trim() || null,
    bazi_summary: baziSummary,
    astro_summary: astroSummary,
  });
}

async function confirmSave() {
  if (!pendingSave.value) return;
  const res = await store.confirmDirectAction(pendingSave.value);
  if (res) {
    pendingSave.value = { ...pendingSave.value, status: 'confirmed', receipt: res.receipt };
  }
}

async function cancelSave() {
  if (!pendingSave.value) return;
  await store.cancelDirectAction(pendingSave.value);
  pendingSave.value = { ...pendingSave.value, status: 'cancelled' };
}

function openPanoramicReport() {
  emit('open-report', {
    name: `${birthPlace.value.trim() || '我的'}命盘`,
    calendar: calendar.value,
    birth_date: birthDate.value,
    is_leap_month: calendar.value === 'lunar' ? isLeapMonth.value : false,
    birth_time: timeUnknown.value ? null : birthTime.value,
    gender: gender.value,
    birth_place: birthPlace.value.trim() || null,
    use_true_solar_time: useTrueSolarTime.value,
    late_zi_mode: lateZiNextDay.value ? 'next_day' : 'same_day',
    dst_adjust: dstAdjust.value,
  });
}

const topic=ref('事业');
const inquiry=ref('');
const deep=ref(false);
const topics={'事业':'官禄宫','关系':'夫妻宫','财务':'财帛宫','性格':'命宫'};
const axes=computed(()=>chartFacts(result.value||{},topics[topic.value]));
function askAiDeepReading() {
  const facts=store.deviceMode ? axes.value.slice(0,1) : axes.value;
  const question=inquiry.value.trim() || '从'+topic.value+'看，哪些倾向值得留意？';
  emit('open-chat',question,{title:(store.deviceMode?'四柱':'三盘参照')+' · '+topic.value,
    facts,keyword:store.deviceMode?'日主':'十神',deep:deep.value && !store.deviceMode && facts.every(f=>!f.includes('未排')),
    task:'只用已排出的部分讨论同一问题。分别说明各体系依据，再写共同倾向、分歧与实际建议。未排的体系不要推断，不能给出概率。'});
}
</script>

<template>
  <div class="studio-page">
    <div class="studio-head">
      <div>
        <h2>{{ store.deviceMode ? '四柱排盘' : '八字、紫微与占星对照' }}</h2>
        <p v-if="store.deviceMode">北京时间 · 紫微、占星与校时需连接应用服务</p>
      </div>
      <button v-if="!store.deviceMode" type="button" class="btn-outline sm" @click="openCalibrator">
        校准时辰
      </button>
    </div>

    <!-- Saved Profiles & Recent Calculation History Recall Strip -->
    <section v-if="savedRecords.length" class="saved-records-strip" aria-label="已存命盘与历史排盘记录">
      <div class="srs-head">
        <span class="srs-title">近期命盘（{{ savedRecords.length }}）</span>
      </div>
      <div class="srs-chips">
        <div
          v-for="rec in savedRecords"
          :key="rec.key"
          class="srs-chip"
          :class="{ active: activeRecordKey === rec.key || (birthDate === rec.birth_date && (!rec.birth_time || birthTime === rec.birth_time)) }"
        >
          <button type="button" class="srs-chip-btn" @click="applySavedRecord(rec)">
            <span class="srs-kind" :class="rec.source">{{ rec.kind }}</span>
            <strong>{{ rec.name }}</strong>
            <span class="srs-meta">
              {{ rec.birth_date }}{{ rec.birth_time ? ` ${rec.birth_time}` : '' }}
              <template v-if="rec.birth_place"> · {{ rec.birth_place }}</template>
            </span>
            <span v-if="rec.bazi_summary" class="srs-bz">{{ rec.bazi_summary }}</span>
          </button>
          <button
            v-if="rec.source === 'history'"
            type="button"
            class="srs-del"
            title="移除此条历史记录"
            @click.stop="removeHistoryRecord(rec.sig)"
          >
            ×
          </button>
        </div>
      </div>
    </section>

    <!-- Structured Input Form with Custom ChineseBirthPicker -->
    <form class="studio-form" @submit.prevent="runCalculate">
      <ChineseBirthPicker
        v-model:calendar="calendar"
        v-model:birth-date="birthDate"
        v-model:is-leap-month="isLeapMonth"
        v-model:birth-time="birthTime"
        v-model:time-unknown="timeUnknown"
      />

      <div class="form-row-bottom">
        <div class="field">
          <label>性别</label>
          <div class="seg-group">
            <button type="button" :aria-pressed="gender === 'male'" :class="{ active: gender === 'male' }" @click="gender = 'male'">男 · 乾造</button>
            <button type="button" :aria-pressed="gender === 'female'" :class="{ active: gender === 'female' }" @click="gender = 'female'">女 · 坤造</button>
          </div>
        </div>

        <div class="field">
          <label>出生城市</label>
          <CityPicker v-model="birthPlace" placeholder="搜索或下拉选择出生城市" />
        </div>

        <div class="field action-field">
          <label v-if="!store.deviceMode">排盘体系</label>
          <div class="inline-row">
            <label v-if="!store.deviceMode" class="check-inline"><input v-model="includeBazi" type="checkbox" /><span>八字</span></label>
            <label v-if="!store.deviceMode" class="check-inline"><input v-model="includeZiwei" type="checkbox" /><span>紫微</span></label>
            <label v-if="!store.deviceMode" class="check-inline"><input v-model="includeAstro" type="checkbox" /><span>占星</span></label>
            <MagneticActionBtn
              type="submit"
              variant="gold"
              :state="loading ? 'loading' : 'idle'"
              loading-text="排盘中…"
              :disabled="loading || (!includeBazi && !includeAstro && !includeZiwei)"
              :magnetic="motionLevel !== 'minimal'"
            >
              立即排盘
            </MagneticActionBtn>
          </div>
        </div>
      </div>

      <HourRange :input="{birth_date:birthDate,calendar,is_leap_month:isLeapMonth,late_zi_mode:lateZiNextDay?'next_day':'same_day',use_true_solar_time:useTrueSolarTime,dst_adjust:dstAdjust}"/>
      <!-- Collapsible Advanced Settings -->
      <div class="adv-wrap" v-if="!store.deviceMode || useTrueSolarTime || dstAdjust">
        <button type="button" class="adv-toggle" @click="showAdvanced = !showAdvanced">
          <span>高级排盘设置（真太阳时 / 晚子时 / 夏令时）</span>
          <svg
            viewBox="0 0 20 20"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            :style="{ transform: showAdvanced ? 'rotate(180deg)' : 'none', transition: 'transform 0.16s ease' }"
          >
            <path d="M5 7.5l5 5 5-5" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <div v-if="showAdvanced" class="adv-panel">
          <div class="adv-check">
            <FluidToggle
              v-model="useTrueSolarTime"
              label="开启经度真太阳时"
              desc="按出生城市经度相对东经 120° 自动修正分钟差"
            />
          </div>
          <div class="adv-check">
            <FluidToggle
              v-model="lateZiNextDay"
              label="晚子时（23:00–23:59）日柱算次日"
              desc="关闭时采用早晚子时法（日柱不换、时干按次日五鼠遁）"
            />
          </div>
          <div class="adv-check">
            <FluidToggle
              v-model="dstAdjust"
              label="夏令时校正（-1 小时）"
              desc="适用于 1986–1991 年中国夏令时期间或海外夏令时出生"
            />
          </div>
        </div>
      </div>

      <div v-if="errorText" class="err-banner">{{ errorText }}</div>
    </form>

    <section class="empty-chart" v-if="!loading && !result && !recalibrating">
      <CelestialMotion v-if="motionLevel==='rich'" />
      <h3>从出生那天开始</h3>
      <p>年、月、日、时各有一组干支。时间拿不准时，可以选「未知」，先读前三柱。</p>
    </section>

    <!-- Celestial Compass Calibration Overlay while Calculating -->
    <div v-if="loading" class="compass-loading">
      <div class="compass-ring" aria-hidden="true">
        <svg viewBox="0 0 120 120" width="84" height="84" fill="none">
          <circle cx="60" cy="60" r="52" stroke="var(--jade-700)" stroke-width="1.4" stroke-dasharray="4 6" class="spin-cw" />
          <circle cx="60" cy="60" r="38" stroke="#cfa962" stroke-width="1.2" stroke-dasharray="8 4" class="spin-ccw" />
          <circle cx="60" cy="60" r="22" stroke="var(--jade-700)" stroke-width="1.5" opacity="0.55" />
          <path d="M60 18v84M18 60h84" stroke="var(--border-strong)" stroke-width="1" />
          <circle cx="60" cy="60" r="5" fill="#cfa962" />
        </svg>
      </div>
      <strong>正在校准真太阳时 · 同步推演八字、占星与紫微十二宫…</strong>
    </div>

    <!-- Results Stack -->
    <div v-if="result" ref="resultStackEl" class="result-stack">
      <section class="compare" aria-label="同题对照">
        <div class="scope"><h3>{{store.deviceMode?'四柱解读':'三盘参照'}}</h3>
          <button v-for="(_,t) in topics" type="button" :key="t" :aria-pressed="topic===t" @click="topic=t">{{t}}</button>
        </div>
        <div class="axes"><p v-for="(f,i) in axes" :key="i" v-show="!store.deviceMode || i===0">
          <b>{{['八字','紫微斗数','西洋占星'][i]}}</b>{{f}}</p>
        </div>
        <form class="scope" @submit.prevent="askAiDeepReading">
          <input class="ctrl-input" aria-label="对照问题" v-model="inquiry" maxlength="400" :placeholder="'从'+topic+'看，哪些倾向值得留意？'"/>
          <button class="btn-solid" :disabled="loading || recalibrating">{{store.deviceMode?'解读四柱':'对照解读'}}</button>
        </form>
        <label v-if="!store.deviceMode && axes.every(f=>!f.includes('未排'))"><input v-model="deep" type="checkbox"/> 分盘独立解读后再综合，最多 8 次模型调用（含纠错）</label>
      </section>
      <!-- Action Strip -->
      <div class="result-toolbar">

        <button class="btn-outline" @click="openPanoramicReport">生成报告</button>
        <button class="btn-outline" @click="emit('open-fortune')">继续推演大运与行运</button>
        <button class="btn-outline" :disabled="savingPerm" @click="saveToPermanentProfile">
          {{ savingPerm ? '保存中…' : '保存到个人中心' }}
        </button>

      </div>

      <div v-if="permSavedMsg" class="perm-ok-banner">{{ permSavedMsg }}</div>

      <!-- Two-Step Confirmation Card -->
      <div v-if="pendingSave" class="confirm-banner" :class="pendingSave.status">
        <div class="confirm-info">
          <strong>{{ pendingSave.label }}</strong>
          <span>{{ pendingSave.summary }}</span>
        </div>
        <div v-if="pendingSave.status === 'pending'" class="confirm-btns">
          <button class="btn-solid sm" @click="confirmSave">确认保存</button>
          <button class="btn-outline sm" @click="cancelSave">暂不保存</button>
        </div>
        <div v-else-if="pendingSave.status === 'confirmed'" class="ok-text">
          {{ pendingSave.receipt?.message }}
        </div>
        <div v-else class="muted-text">已取消保存</div>
      </div>

      <!-- Real-Time 12-Shichen Birth-Hour Calibration Sandbox (What-If Vernier) -->
      <section class="shichen-sandbox-card" :class="{ syncing: recalibrating }">
        <div class="ssb-top">
          <div class="ssb-pills">
            <span class="ssb-pill">时柱：<strong>{{ result.bazi?.bazi?.time || '未知' }}</strong></span>
            <span v-if="result.ziwei" class="ssb-pill">紫微命宫：<strong>{{ result.ziwei.ming_summary }}</strong></span>
            <span v-if="result.astro?.summary?.asc_sign" class="ssb-pill">西洋上升：<strong>{{ result.astro.summary.asc_sign }}</strong></span>
            <span v-if="recalibrating" class="ssb-sync-tag">同步定盘中…</span>
          </div>
          <button
            type="button"
            v-if="!store.deviceMode" class="ev-wizard-toggle"
            :class="{ active: showEventWizard }"
            @click="showEventWizard = !showEventWizard"
          >
            {{ showEventWizard ? '收起大事反推时辰 ▴' : '✦ 不确定时辰？用人生大事反推 ▾' }}
          </button>
        </div>

        <!-- Life-Event Reverse Calibration Wizard -->
        <div v-if="showEventWizard" class="ev-wizard-box">
          <div class="evw-head">
            <div>
              <h4>按经历比较候选时辰</h4>
              <p>填入 1–4 件已发生的关键里程碑年份，系统自动按时柱引动与紫微十二宫三方四正计算 12 时辰历史吻合度。</p>
            </div>
            <button
              v-if="lifeEvents.length < 4"
              type="button"
              class="btn-outline sm"
              @click="addLifeEvent"
            >
              + 添加大事年份
            </button>
          </div>

          <div class="evw-rows">
            <div v-for="(ev, eIdx) in lifeEvents" :key="eIdx" class="evw-row">
              <input
                v-model.number="ev.year"
                type="number"
                min="1920"
                max="2100"
                class="evw-year"
                placeholder="年份"
              />
              <select v-model="ev.category" class="evw-select">
                <option v-for="c in EVENT_CATS" :key="c.key" :value="c.key">{{ c.label }}</option>
              </select>
              <input
                v-model="ev.note"
                type="text"
                class="evw-note"
                placeholder="备注（可选，如：考上大学 / 换城市）"
              />
              <button
                v-if="lifeEvents.length > 1"
                type="button"
                class="evw-del"
                title="移除"
                @click="removeLifeEvent(eIdx)"
              >
                ×
              </button>
            </div>
          </div>

          <div class="evw-actions">
            <MagneticActionBtn
              size="sm"
              variant="gold"
              :state="eventCalLoading ? 'loading' : 'idle'"
              loading-text="推演 12 时辰中…"
              :disabled="eventCalLoading"
              :magnetic="motionLevel !== 'minimal'"
              @click="runEventCalibration"
            >
              推演 12 时辰吻合度
            </MagneticActionBtn>
            <span v-if="eventCalError" class="evw-err">{{ eventCalError }}</span>
          </div>

          <div v-if="eventCalResult?.top_candidates?.length" class="evw-results">
            <article
              v-for="(cand, cIdx) in eventCalResult.top_candidates"
              :key="cand.shichen"
              class="evw-cand"
              :class="{ top1: cIdx === 0 }"
            >
              <div class="evc-top">
                <div class="evc-title">
                  <span class="evc-rank">#{{ cIdx + 1 }}</span>
                  <strong>{{ cand.shichen }}（{{ cand.range }}）</strong>
                  <span class="evc-meta">时柱 {{ cand.time_pillar }} · 紫微命宫 {{ cand.ming_summary }}</span>
                </div>
                <div class="evc-right">
                  <span class="evc-score">吻合度 {{ cand.confidence_score }}%</span>
                  <button type="button" class="btn-solid sm" @click="applyEventCandidate(cand)">采纳定盘</button>
                </div>
              </div>
              <div class="evc-bar">
                <div class="evc-fill" :style="{ width: `${cand.confidence_score}%` }" />
              </div>
              <ul class="evc-reasons">
                <li v-for="(rs, rIdx) in cand.match_reasons" :key="rIdx">{{ rs }}</li>
              </ul>
            </article>
            <p class="evw-disc">{{ eventCalResult.disclaimer }}</p>
          </div>
        </div>

        <VernierScrubber
          :items="SHICHEN_STOPS"
          :model-value="activeShichenIdx"
          title="十二时辰精密定盘游标"
          hint="拖动切换相邻时辰，实时对照时柱、紫微命宫与西洋上升变化"
          :motion-level="motionLevel"
          @update:model-value="onScrubShichen"
        />
      </section>

      <!-- 1. Bazi & Astro Side-by-Side Grid -->
      <div class="dual-grid" v-if="result.bazi || result.astro" :class="{paired:result.bazi && result.astro}">
        <!-- Bazi Panel -->
        <section v-if="result.bazi" class="panel-card bazi-panel">
          <div class="card-head">
            <h3>四柱八字命盘</h3>
            <span v-if="result.bazi.local" class="meta-pill">农历 {{ result.bazi.lunar }} · 属{{ result.bazi.zodiac }}</span>
            <span v-else class="meta-pill">
              农历 {{ result.bazi.lunar.year_ganzhi }}年 {{ result.bazi.lunar.month_chinese }}{{ result.bazi.lunar.day_chinese }} · 属{{ result.bazi.zodiac }}
            </span>
          </div>

          <div class="pillar-table-wrap">
            <table class="pillar-table">
              <thead>
                <tr>
                  <th>项</th>
                  <th>年柱</th>
                  <th>月柱</th>
                  <th class="dm-col">日柱（日主）</th>
                  <th>时柱</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td class="row-lbl">干支</td>
                  <td v-for="colKey in ['year', 'month', 'day', 'time']" :key="colKey" class="gz-cell" :class="{ 'dm-col': colKey === 'day' }">
                    <div v-if="result.bazi.bazi[colKey]" class="wx-gz-pair">
                      <span class="wx-ch" :style="charStyle(result.bazi.bazi[colKey][0])">{{ result.bazi.bazi[colKey][0] }}</span>
                      <span class="wx-ch" :style="charStyle(result.bazi.bazi[colKey][1])">{{ result.bazi.bazi[colKey][1] }}</span>
                    </div>
                    <span v-else class="muted-text">未知</span>
                  </td>
                </tr>
                <tr>
                  <td class="row-lbl">十神</td>
                  <td>{{ result.bazi.pillars.year.shishen_gan }}</td>
                  <td>{{ result.bazi.pillars.month.shishen_gan }}</td>
                  <td class="dm-col">日主({{ result.bazi.day_master.yinyang }}{{ result.bazi.day_master.wuxing }})</td>
                  <td>{{ result.bazi.pillars.time?.shishen_gan || '—' }}</td>
                </tr>
                <tr>
                  <td class="row-lbl">藏干</td>
                  <td>{{ result.bazi.pillars.year.hide_gan.join(' · ') }}</td>
                  <td>{{ result.bazi.pillars.month.hide_gan.join(' · ') }}</td>
                  <td class="dm-col">{{ result.bazi.pillars.day.hide_gan.join(' · ') }}</td>
                  <td>{{ result.bazi.pillars.time ? result.bazi.pillars.time.hide_gan.join(' · ') : '—' }}</td>
                </tr>
                <tr>
                  <td class="row-lbl">纳音</td>
                  <td>{{ result.bazi.pillars.year.nayin }}</td>
                  <td>{{ result.bazi.pillars.month.nayin }}</td>
                  <td class="dm-col">{{ result.bazi.pillars.day.nayin }}</td>
                  <td>{{ result.bazi.pillars.time?.nayin || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Five Elements Interactive Radar + Bars -->
          <div class="sub-block wx-summary">
            <div class="sub-title">
              <span>{{ result.bazi.local ? '五行计数（可见干支）' : '五行力量分布（加权）' }}</span>
              <span v-if="result.bazi.local" class="sub-note">旬空 {{ result.bazi.xun_kong }}</span>
              <span v-else class="sub-note">
                月令 {{ result.bazi.wangshuai_inputs.month_zhi }}月（{{ result.bazi.wangshuai_inputs.de_ling ? '日主得令' : '日主不得令' }}）· 旬空 {{ result.bazi.xun_kong }}
              </span>
            </div>
            <WuxingRadarChart :strength="result.bazi.wangshuai_inputs.wuxing_strength" :theme="theme" />
            <div class="wx-bars">
              <div v-for="wx in WUXING_META" :key="wx.key" class="wx-row">
                <span class="wx-name">{{ wx.key }}</span>
                <div class="wx-track">
                  <div
                    class="wx-fill"
                    :style="{
                      width: `${Math.min(100, ((result.bazi.wangshuai_inputs.wuxing_strength[wx.key] || 0) / maxWuxing) * 100)}%`,
                      background: wx.color,
                    }"
                  />
                </div>
                <span class="wx-val">{{ result.bazi.wangshuai_inputs.wuxing_strength[wx.key] }}</span>
              </div>
            </div>
          </div>

          <div class="tag-strip" v-if="result.bazi.shensha">
            <span class="info-chip">驿马：{{ result.bazi.shensha.yima.zhi }}（{{ result.bazi.shensha.yima.present ? '命中见' : '未见' }}）</span>
            <span class="info-chip">天乙贵人：{{ result.bazi.shensha.tianyi.zhi.join('/') }}（{{ result.bazi.shensha.tianyi.present.join('、') || '未见' }}）</span>
            <span class="info-chip">桃花：{{ result.bazi.shensha.taohua.zhi }}</span>
            <span class="info-chip">文昌：{{ result.bazi.shensha.wenchang.zhi }}</span>
          </div>

          <div v-if="result.bazi.warnings?.length" class="warn-list">
            <div v-for="w in result.bazi.warnings" :key="w" class="warn-item">{{ w }}</div>
          </div>
        </section>

        <!-- Astrology Panel -->
        <section v-if="result.astro" class="panel-card astro-panel">
          <div class="card-head">
            <h3>西洋占星本命盘</h3>
            <span class="meta-pill">
              {{ result.astro.summary.has_houses ? (result.astro.summary.house_system === 'whole_sign' ? '整宫制' : 'Placidus 分宫制') : '仅行星落座（宫位缺失）' }}
            </span>
          </div>

          <div class="triad-grid">
            <div class="triad-box">
              <span class="triad-lbl">太阳星座</span>
              <strong class="triad-val">{{ result.astro.summary.sun_sign }}</strong>
            </div>
            <div class="triad-box">
              <span class="triad-lbl">月亮星座</span>
              <strong class="triad-val">{{ result.astro.summary.moon_sign }}</strong>
            </div>
            <div class="triad-box">
              <span class="triad-lbl">上升星座</span>
              <strong class="triad-val">{{ result.astro.summary.asc_sign || '缺失' }}</strong>
            </div>
          </div>

          <div class="wheel-section">
            <AstroWheelSvg :astro="result.astro" :size="392" />
          </div>
        </section>
        <section v-if="result.astro" class="panel-card astro-details">
          <div class="planet-list">
            <h3>行星位置</h3>
            <div class="pillar-table-wrap">
              <table class="pillar-table compact">
                <thead>
                  <tr>
                    <th>行星</th>
                    <th>黄道落座</th>
                    <th>后天宫位</th>
                    <th>运行状态</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="p in astroPlanetRows" :key="p.key">
                    <td class="row-lbl">{{ p.name }}</td>
                    <td>{{ p.formatted }}</td>
                    <td>{{ p.house }}</td>
                    <td>{{ p.retro }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          <div v-if="result.astro.summary.top_aspects?.length" class="aspect-list">
            <h3>主要本命相位</h3>
            <div class="aspect-rows">
              <div v-for="(a, i) in result.astro.summary.top_aspects.slice(0, 6)" :key="i" class="aspect-row">
                <span>{{ a.a_cn }}</span><span class="aspect-type">{{ a.aspect }}</span>
                <span>{{ a.b_cn }}</span><span class="aspect-orb">{{ a.orb }}°</span>
              </div>
            </div>
            <div v-if="result.astro.warnings?.length" class="warn-list">
              <div v-for="w in result.astro.warnings" :key="w" class="warn-item">{{ w }}</div>
            </div>
          </div>
          <div v-else-if="result.astro.warnings?.length" class="warn-list">
            <div v-for="w in result.astro.warnings" :key="w" class="warn-item">{{ w }}</div>
          </div>
        </section>
      </div>

      <!-- 2. Full-Width Interactive Ziwei Doushu 12-Palace Chart -->
      <section v-if="result.ziwei" class="panel-card">
        <div class="card-head">
          <h3>紫微斗数十二宫命盘</h3>
          <span class="meta-pill">
            {{ result.ziwei.bureau }} · 命宫主星：{{ result.ziwei.ming_summary }}
          </span>
        </div>

        <ZiweiGridChart :ziwei="result.ziwei" />

        <div v-if="result.ziwei.warnings?.length" class="warn-list">
          <div v-for="w in result.ziwei.warnings" :key="w" class="warn-item">{{ w }}</div>
        </div>
      </section>
    </div>

    <!-- Birth-Hour Calibration Modal (时辰校准向导) -->
    <div v-if="showCalibrate" class="cal-scrim" @click.self="showCalibrate = false">
      <div class="cal-modal">
        <div class="cal-head">
          <div>
            <h3>出生时辰辅助校准</h3>
            <p>选择你大概出生的时间段，对照紫微命宫主星性格侧写，快速定位最贴近自己的时辰。</p>
          </div>
          <button type="button" class="close-x" @click="showCalibrate = false">×</button>
        </div>

        <div class="cal-periods">
          <button
            v-for="p in PERIOD_OPTS"
            :key="p.key"
            type="button"
            class="cal-p-btn"
            :class="{ active: calPeriod === p.key }"
            @click="runCalibrate(p.key)"
          >
            <strong>{{ p.label }}</strong>
            <span>{{ p.sub }}</span>
          </button>
        </div>

        <div v-if="calLoading" class="cal-loading">正在推演候选时辰命宫特征…</div>
        <div v-else-if="calError" class="err-banner">{{ calError }}</div>
        <div v-else-if="calResult" class="cal-cards">
          <article v-for="cand in calResult.candidates" :key="cand.shichen" class="cal-cand-card">
            <div class="cc-top">
              <div>
                <strong>{{ cand.shichen }}（{{ cand.range }}）</strong>
                <span class="cc-sub">{{ cand.bureau }} · 命宫落{{ cand.ming_branch }} · 身宫{{ cand.shen_palace }}</span>
              </div>
              <button type="button" class="btn-solid sm" @click="applyCalibratedCandidate(cand)">
                采用此时辰排盘
              </button>
            </div>
            <div class="cc-ming">命宫主星：{{ cand.ming_summary }}</div>
            <ul class="cc-traits">
              <li v-for="(tr, i) in cand.traits" :key="i">{{ tr }}</li>
            </ul>
          </article>
          <p class="cal-disclaimer">{{ calResult.disclaimer }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.studio-page {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 48px;
  max-width: 1360px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.compass-loading {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 28px 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  color: var(--jade-950);
  font-size: 13.5px;
}

.spin-cw {
  transform-origin: 60px 60px;
  animation: spin-slow 9s linear infinite;
}

.spin-ccw {
  transform-origin: 60px 60px;
  animation: spin-slow 6s linear infinite reverse;
}

.studio-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}

.studio-head h2 {
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 22px;
  color: var(--jade-950);
}

.studio-head p {
  margin: 0;
  color: var(--ink-500);
  font-size: 13.5px;
}

.studio-form {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-row-bottom {
  display: grid;
  grid-template-columns: 0.85fr 1fr 1.25fr;
  gap: 14px;
  align-items: end;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field > label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-500);
}

.inline-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.seg-group {
  display: flex;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  padding: 2px;
}

.seg-group button {
  flex: 1;
  border: none;
  background: transparent;
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 13px;
  color: var(--ink-700);
  cursor: pointer;
}

.seg-group button.active {
  background: var(--selected-bg);
  color: var(--selected-ink);
  font-weight: 600;
}

.check-inline {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  color: var(--ink-700);
  white-space: nowrap;
  cursor: pointer;
}

.err-banner {
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

.perm-ok-banner {
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--jade-50);
  border: 1px solid #9dc5bf;
  color: var(--jade-900);
  font-size: 13px;
  font-weight: 500;
}

.result-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.confirm-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg-surface);
  border: 1px solid var(--jade-700);
  border-radius: var(--radius-md);
}

.confirm-banner.confirmed {
  background: var(--jade-50);
  border-color: #9dc5bf;
}

.confirm-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 13px;
}

.confirm-btns {
  display: flex;
  gap: 8px;
}

.ok-text {
  color: var(--jade-900);
  font-weight: 600;
  font-size: 13px;
}

.muted-text {
  color: var(--ink-500);
  font-size: 13px;
}

.result-stack {container-type:inline-size;min-width:0}
.dual-grid {display:grid;gap:16px;grid-template-columns:minmax(0,1fr)}
.dual-grid > section{min-width:0}
.dual-grid .astro-details{grid-column:1/-1;display:grid;grid-template-columns:minmax(0,1fr);gap:20px}
.astro-details h3{margin:0 0 12px;font:600 16px/1.45 var(--font-serif)}
.planet-list,.aspect-list{min-width:0}
.aspect-rows{display:grid;gap:0}
.aspect-row{display:grid;grid-template-columns:1fr 1.1fr 1fr auto;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--border-hairline);color:var(--ink-700);font-size:14px}
.aspect-type{text-align:center;font-size:13px;color:var(--jade-700);padding:3px;background:var(--jade-50);border-radius:6px}
.aspect-orb{color:var(--ink-500);font-variant-numeric:tabular-nums;min-width:48px;text-align:right}
.aspect-list .warn-list{margin-top:10px;border-top:0}
.astro-panel .wheel-section{flex:1;display:grid;align-items:center}
.bazi-panel .wx-summary{flex:1;justify-content:space-evenly}
@container(min-width:880px){
  .dual-grid.paired,.dual-grid .astro-details:has(.aspect-list){grid-template-columns:repeat(2,minmax(0,1fr))}
  .dual-grid:not(.paired) .wx-summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-items:center}
  .dual-grid:not(.paired) .wx-summary .sub-title{grid-column:1/-1}
  .dual-grid:not(.paired) .astro-panel{display:grid;grid-template-columns:1fr 1.5fr;align-content:center}
  .dual-grid:not(.paired) .astro-panel .triad-grid{grid-template-columns:1fr}
  .dual-grid:not(.paired) .astro-panel .wheel-section{grid-column:2;grid-row:1/3}
}

.panel-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.card-head h3 {
  margin: 0;
  font-size: 16px;
  color: var(--jade-950);
}

.meta-pill {
  font-size: 12px;
  color: var(--ink-500);
  background: var(--bg-subtle);
  padding: 3px 10px;
  border-radius: 999px;
}

.pillar-table-wrap {
  overflow-x: auto;
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
}

.pillar-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.pillar-table th,
.pillar-table td {
  padding: 8px 6px;
  border-bottom: 1px solid var(--border-hairline);
}

.pillar-table tr:last-child td {
  border-bottom: none;
}

.pillar-table th {
  background: var(--bg-subtle);
  color: var(--ink-700);
  font-weight: 600;
}

.pillar-table.compact td,
.pillar-table.compact th {
  padding: 6px 8px;
  text-align: left;
}

.row-lbl {
  font-weight: 600;
  color: var(--ink-500);
}

.gz-cell {
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-900);
}

.dm-col {
  background: var(--jade-50);
  color: var(--jade-950);
}

.sub-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sub-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-700);
  flex-wrap: wrap;
  gap: 6px;
}

.sub-note {
  font-weight: 400;
  color: var(--ink-500);
}

.wx-bars {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.wx-row {
  display: grid;
  grid-template-columns: 24px 1fr 38px;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
}

.wx-name {
  font-weight: 600;
  color: var(--ink-700);
}

.wx-track {
  height: 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.wx-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.35s ease;
}

.wx-val {
  text-align: right;
  color: var(--ink-500);
  font-variant-numeric: tabular-nums;
}

.triad-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.triad-box {
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 10px 8px;
  text-align: center;
}

.triad-lbl {
  display: block;
  font-size: 11.5px;
  color: var(--ink-500);
  margin-bottom: 3px;
}

.triad-val {
  font-size: 15px;
  color: var(--jade-950);
}

.tag-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.info-chip {
  font-size: 12px;
  background: var(--bg-subtle);
  color: var(--ink-700);
  padding: 3px 9px;
  border-radius: 6px;
}

.warn-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 8px;
  border-top: 1px solid var(--border-hairline);
}

.warn-item {
  font-size: 12px;
  color: var(--amber-700);
}

.btn-solid {
  background: var(--jade-700);
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 8px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-solid:hover:not(:disabled) {
  background: var(--jade-900);
}

.btn-solid:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.btn-solid.sm,
.btn-outline.sm {
  padding: 5px 12px;
  font-size: 12.5px;
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-outline:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
}

.adv-wrap {
  border-top: 1px solid var(--border-hairline);
  padding-top: 10px;
}

.adv-toggle {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 12.5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 0;
}

.adv-toggle:hover {
  color: var(--jade-900);
}

.adv-panel {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}

.adv-check {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  cursor: pointer;
}

.adv-check span {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.adv-check strong {
  font-size: 12.5px;
  color: var(--ink-900);
}

.adv-check em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--ink-500);
  line-height: 1.4;
}

.wx-gz-pair {
  display: inline-flex;
  gap: 4px;
  justify-content: center;
}

.wx-ch {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 700;
}

.wheel-section {
  padding: 6px 0 4px;
}

/* Calibration Modal */
.cal-scrim {
  position: fixed;
  inset: 0;
  background: rgba(15, 35, 32, 0.42);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  z-index: 95;
}

.cal-modal {
  width: 100%;
  max-width: 640px;
  max-height: 86vh;
  overflow-y: auto;
  background: var(--bg-surface);
  border-radius: 18px;
  border: 1px solid var(--border-hairline);
  box-shadow: var(--shadow-modal);
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.cal-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.cal-head h3 {
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 19px;
  color: var(--jade-950);
}

.cal-head p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-500);
}

.close-x {
  border: none;
  background: transparent;
  font-size: 22px;
  color: var(--ink-500);
  cursor: pointer;
}

.cal-periods {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.cal-p-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 8px 6px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  cursor: pointer;
}

.cal-p-btn strong {
  font-size: 13.5px;
  color: var(--ink-900);
}

.cal-p-btn span {
  font-size: 11px;
  color: var(--ink-500);
}

.cal-p-btn.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
}

.cal-p-btn.active strong,
.cal-p-btn.active span {
  color: #fff;
}

.cal-loading {
  text-align: center;
  padding: 24px;
  font-size: 13px;
  color: var(--ink-500);
}

.cal-cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cal-cand-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 12px;
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.cc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.cc-top strong {
  font-size: 14.5px;
  color: var(--jade-950);
  margin-right: 8px;
}

.cc-sub {
  font-size: 12px;
  color: var(--ink-500);
}

.cc-ming {
  font-size: 13px;
  font-weight: 600;
  color: var(--jade-900);
}

.cc-traits {
  margin: 0;
  padding-left: 18px;
  font-size: 12.5px;
  color: var(--ink-700);
  line-height: 1.55;
}

.cal-disclaimer {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: var(--ink-400);
}

@media (max-width: 960px) {
  .form-row-bottom,
  .adv-panel {
    grid-template-columns: 1fr;
  }
  .cal-periods {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 768px) {
  .studio-page {
    padding: 12px 12px 88px;
    gap: 12px;
  }
  .studio-head h2 {
    font-size: 19px;
  }
  .panel-card,
  .form-card {
    padding: 14px 12px;
  }
  .triad-grid {
    gap: 6px;
  }
  .pillar-table {
    font-size: 12px;
  }
  .gz-cell {
    font-size: 16px;
  }
}

.shichen-sandbox-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
  transition: opacity 0.2s ease;
}

.shichen-sandbox-card.syncing {
  opacity: 0.88;
}

.ssb-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.ssb-pills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.ssb-pill {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  color: var(--ink-600);
}

.ssb-pill strong {
  color: var(--jade-900);
  font-family: var(--font-serif);
}

.ssb-sync-tag {
  font-size: 11.5px;
  color: var(--gold-500);
  font-weight: 600;
}

/* Life-Event Reverse Birth-Hour Calibration Wizard */
.ev-wizard-toggle {
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid rgba(207, 169, 98, 0.52);
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.12), rgba(207, 169, 98, 0.14));
  color: var(--jade-950);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.ev-wizard-toggle.active,
.ev-wizard-toggle:hover {
  border-color: var(--gold-500);
}

.ev-wizard-box {
  padding: 14px 16px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid rgba(207, 169, 98, 0.42);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.evw-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}

.evw-head h4 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 15px;
  color: var(--jade-950);
}

.evw-head p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--ink-500);
}

.evw-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.evw-row {
  display: grid;
  grid-template-columns: 92px 170px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
}

.evw-year,
.evw-select,
.evw-note {
  padding: 7px 10px;
  border-radius: 9px;
  border: 1px solid var(--border-strong);
  background: var(--bg-subtle);
  color: var(--ink-900);
  font-size: 12.5px;
}

.evw-del {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 17px;
  cursor: pointer;
  padding: 0 4px;
}

.evw-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.evw-err {
  font-size: 12px;
  color: var(--cinnabar-600);
}

.evw-results {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding-top: 8px;
  border-top: 1px dashed var(--border-hairline);
}

.evw-cand {
  padding: 11px 13px;
  border-radius: 12px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.evw-cand.top1 {
  border-color: rgba(207, 169, 98, 0.56);
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.1), rgba(207, 169, 98, 0.08));
}

.evc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.evc-title,
.evc-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.evc-rank {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--jade-900);
  color: #f3e0ae;
}

.evc-meta {
  font-size: 12px;
  color: var(--ink-600);
}

.evc-score {
  font-family: var(--font-mono);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--gold-500);
}

.evc-bar {
  height: 5px;
  border-radius: 999px;
  background: var(--border-hairline);
  overflow: hidden;
}

.evc-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--jade-700), var(--gold-500));
}

.evc-reasons {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  color: var(--ink-700);
}

.evw-disc {
  margin: 2px 0 0;
  font-size: 11px;
  color: var(--ink-500);
}

@media (max-width: 700px) {
  .evw-row {
    grid-template-columns: 84px minmax(0, 1fr) auto;
  }
  .evw-note {
    grid-column: 1 / -1;
  }
}

/* Saved Profiles & Recent History Recall Strip */
.saved-records-strip {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  flex-shrink: 0;
}

.srs-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.srs-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--jade-950);
}

.srs-hint {
  font-size: 11.5px;
  color: var(--ink-500);
}

.srs-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.srs-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 11px;
  border: 1px solid var(--border-strong);
  background: var(--bg-subtle);
  transition: border-color 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
}

.srs-chip.active {
  border-color: rgba(207, 169, 98, 0.72);
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.14), rgba(207, 169, 98, 0.12));
  box-shadow: 0 2px 10px rgba(207, 169, 98, 0.14);
}

.srs-chip-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  padding: 6px 11px;
  border: none;
  background: transparent;
  color: var(--ink-900);
  cursor: pointer;
  text-align: left;
  font-size: 12.5px;
}

.srs-chip-btn strong {
  font-weight: 600;
  color: var(--jade-950);
}

.srs-kind {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.srs-kind.app {
  background: var(--jade-900);
  color: #f3e0ae;
}

.srs-meta {
  font-size: 11.5px;
  color: var(--ink-500);
}

.srs-bz {
  font-family: var(--font-serif);
  font-size: 11.5px;
  color: var(--gold-500);
}

.srs-del {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 14px;
  padding: 0 8px 0 0;
  cursor: pointer;
}

.srs-del:hover {
  color: var(--cinnabar-600);
}
.compare{background:var(--bg-surface);border-block:1px solid var(--border-strong);padding:20px;color:var(--ink-700)}
.compare label{display:block;font-size:13px;margin-top:12px;line-height:1.8}
.scope,.axes{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.scope h3{margin:0 auto 0 0;font:600 21px var(--font-serif)}
.scope input{flex:1;min-width:min(220px,100%);padding:11px 14px;background:var(--bg-canvas);color:var(--ink-900);font-size:16px;border:1px solid var(--border-strong);border-radius:10px}
.compare>label{display:flex;align-items:baseline;gap:6px;margin-top:12px;line-height:1.6;color:var(--ink-500);font-size:13px}
.compare>label input{accent-color:var(--jade-700)}
.compare .btn-solid{background:var(--selected-bg);color:var(--selected-ink);border-radius:10px;padding:11px 18px;min-height:44px;cursor:pointer;border:none}
@media(max-width:540px){.compare{padding:15px}.scope h3{flex-basis:100%}.scope button[aria-pressed]{flex:1}.scope .btn-solid{width:100%}}
.scope button[aria-pressed]{padding:8px 10px;border:0;background:none;color:inherit;cursor:pointer;border-bottom:2px solid transparent}
.scope button[aria-pressed=true]{color:var(--jade-700);border-color:currentColor;font-weight:bold}
.axes{align-items:stretch;margin:20px 0;gap:18px}
.axes p{margin:0;flex:1 1 175px;border-left:2px solid var(--wx-wood-fg);line-height:1.8;padding-left:14px;font-size:14px}
.axes p:nth-child(2){border-color:var(--wx-earth-fg)}.axes p:last-child{border-color:var(--wx-water-fg)}
.axes b{display:block;color:var(--ink-900);font-family:var(--font-serif);font-size:17px}
</style>
