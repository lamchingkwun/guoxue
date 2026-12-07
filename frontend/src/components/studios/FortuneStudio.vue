<script setup>
import { ref, computed, onMounted } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { charColor } from '../../utils/wuxing.js';
import DayunMountainChart from '../visuals/DayunMountainChart.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import VernierScrubber from '../vfx/VernierScrubber.vue';
import { playGuqinPluck } from '../../utils/vfx/soundscape.js';

const emit = defineEmits(['open-chat', 'open-natal']);
const store = useAgentStore();
const { sessionSummary, appProfiles, theme, motionLevel } = storeToRefs(store);

const todayObj = new Date();
const todayIso = `${todayObj.getFullYear()}-${String(todayObj.getMonth() + 1).padStart(2, '0')}-${String(todayObj.getDate()).padStart(2, '0')}`;
const currentYearNum = todayObj.getFullYear();

const targetYear = ref(currentYearNum);
const targetDate = ref(todayIso);
const includeSolarArc = ref(false);
const selectedProfileId = ref('');

const loading = ref(false);
const switching = ref(false);
const errorText = ref('');
const result = ref(null);
const showDayunDetail = ref(true);

const fortuneCache = new Map();
let activeReqSeq = 0;

const hasChart = computed(() => Boolean(sessionSummary.value?.has_profile));
const bz = computed(() => result.value?.bazi_fortune || null);
const ast = computed(() => result.value?.astro_fortune || null);

const activeDayun = computed(() => bz.value?.active_dayun || bz.value?.dayun_list?.[0] || null);
const activeDayunIdx = computed(() => {
  const list = bz.value?.dayun_list || [];
  const idx = list.findIndex((d) => d.index === activeDayun.value?.index);
  return idx >= 0 ? idx : 0;
});

const dayunVernierItems = computed(() =>
  (bz.value?.dayun_list || []).map((dy) => ({
    label: dy.ganzhi,
    sub: `${dy.start_age}–${dy.end_age}岁 (${dy.start_year}–${dy.end_year})`,
    shortSub: `${dy.start_age}岁`,
    badge: dy.ten_god,
  })),
);

function onMountainSelect(idx) {
  const dy = bz.value?.dayun_list?.[idx];
  if (dy) {
    playGuqinPluck(idx % 6);
    selectDayunCard(dy);
  }
}
const selectedLiuyue = computed(() => bz.value?.selected_liuyue || null);
const selectedLiuri = computed(() => bz.value?.selected_liuri || null);

// Calendar leading blank slots (Monday = 0 .. Sunday = 6)
const calendarLeadingBlanks = computed(() => {
  const list = bz.value?.liuri_list || [];
  if (!list.length) return 0;
  return list[0].weekday_idx || 0;
});

function profileCacheKey() {
  const p = sessionSummary.value?.bazi_summary?.pillars;
  return p ? `${p.year}-${p.month}-${p.day}-${p.time || 'u'}` : 'none';
}

function clampDateToYear(y, monthNum, dayNum) {
  const m = Math.max(1, Math.min(12, monthNum));
  const maxD = new Date(y, m, 0).getDate();
  const d = Math.max(1, Math.min(maxD, dayNum));
  return `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
}

async function runFortune({ silent = false } = {}) {
  if (!hasChart.value) return;
  const yr = Number(targetYear.value);
  const dt = targetDate.value;
  const sa = includeSolarArc.value;
  const cKey = `${profileCacheKey()}|${yr}|${dt}|${sa ? 1 : 0}`;

  if (fortuneCache.has(cKey)) {
    result.value = fortuneCache.get(cKey);
    errorText.value = '';
    return;
  }

  const reqSeq = ++activeReqSeq;
  errorText.value = '';
  if (!result.value && !silent) {
    loading.value = true;
  } else {
    switching.value = true;
  }

  try {
    const data = await store.calcFortuneDirect({
      target_year: yr,
      target_date: dt,
      include_solar_arc: sa,
    });
    if (reqSeq !== activeReqSeq) return;
    fortuneCache.set(cKey, data);
    result.value = data;
    if (data?.bazi_fortune?.target_date) {
      targetDate.value = data.bazi_fortune.target_date;
    }
  } catch (err) {
    if (reqSeq !== activeReqSeq) return;
    errorText.value = err.message || '推演失败，请确认本命盘已排完（大运需填写性别）。';
  } finally {
    if (reqSeq === activeReqSeq) {
      loading.value = false;
      switching.value = false;
    }
  }
}

async function onSwitchSavedProfile() {
  if (!selectedProfileId.value) return;
  fortuneCache.clear();
  await store.activateAppProfile(selectedProfileId.value);
  await runFortune();
}

function selectDayunCard(dy) {
  showDayunDetail.value = true;
  let nextYear = targetYear.value;
  if (nextYear < dy.start_year || nextYear > dy.end_year) {
    // Prefer current year if inside this decade, else start_year
    nextYear = currentYearNum >= dy.start_year && currentYearNum <= dy.end_year ? currentYearNum : dy.start_year;
  }
  const [, curM, curD] = targetDate.value.split('-').map(Number);
  targetYear.value = nextYear;
  targetDate.value = clampDateToYear(nextYear, curM || 1, curD || 15);
  runFortune();
}

function selectYearPill(yr) {
  const [, curM, curD] = targetDate.value.split('-').map(Number);
  targetYear.value = yr;
  targetDate.value = clampDateToYear(yr, curM || 1, curD || 15);
  runFortune();
}

function selectMonthCard(mNum) {
  const [, , curD] = targetDate.value.split('-').map(Number);
  targetDate.value = clampDateToYear(targetYear.value, mNum, curD || 15);
  runFortune();
}

function selectDayCell(dayItem) {
  targetDate.value = dayItem.date;
  runFortune();
}

function jumpToToday() {
  targetYear.value = currentYearNum;
  targetDate.value = todayIso;
  runFortune();
}

function jumpToYear(yr) {
  const [, curM, curD] = targetDate.value.split('-').map(Number);
  targetYear.value = yr;
  targetDate.value = clampDateToYear(yr, curM || 1, curD || 15);
  runFortune();
}

function toggleSolarArc() {
  includeSolarArc.value = !includeSolarArc.value;
  runFortune();
}

function askAiFortune() {
  const sa = includeSolarArc.value ? '及太阳弧推运' : '';
  const dyText = activeDayun.value ? `${activeDayun.value.ganzhi}大运` : '';
  const mText = selectedLiuyue.value ? `${selectedLiuyue.value.label}（${selectedLiuyue.value.ganzhi}）` : '';
  const dText = selectedLiuri.value ? `${selectedLiuri.value.date}（${selectedLiuri.value.ganzhi}日）` : targetDate.value;
  emit(
    'open-chat',
    `结合当前会话已核验的本命盘，请帮我用通俗易懂的话深度串联解读 ${dyText}、${targetYear.value} 流年、${mText} 流月与 ${dText} 流日及西洋行运${sa}走势，并标明典籍出处与可执行建议。`,
  );
}

onMounted(() => {
  if (hasChart.value && !result.value) {
    runFortune();
  }
});
</script>

<template>
  <div class="studio-page">
    <div class="studio-head">
      <div>
        <h2>大运与四维行运推演台</h2>
        <p>大运 → 流年 → 流月 → 流日四级联动点选，同步融合西洋占星行运相位，页内即刻呈现白话解读。</p>
      </div>
    </div>

    <!-- Precondition Guard when no natal chart exists -->
    <div v-if="!hasChart" class="empty-card">
      <h3>尚未载入本命盘</h3>
      <p>推算八字大运流年流月流日与西洋行运前，请先从已存档案导入或前往三盘对照台排盘。</p>
      <div class="empty-acts">
        <select
          v-if="appProfiles.length"
          v-model="selectedProfileId"
          class="ctrl-select"
          @change="onSwitchSavedProfile"
        >
          <option value="">直接导入已保存命盘…</option>
          <option v-for="p in appProfiles" :key="p.id" :value="p.id">
            {{ p.name }} · {{ p.relation_tag }}（{{ p.birth_date }}）
          </option>
        </select>
        <button class="btn-solid" @click="emit('open-natal')">前往三盘对照台</button>
      </div>
    </div>

    <template v-else>
      <!-- Sleek Zero-Form Unified Control Header -->
      <section class="command-bar">
        <div class="cb-top">
          <div class="natal-info">
            <span class="badge-tag">当前命盘</span>
            <strong>
              {{ sessionSummary.profile.birth_date }} {{ sessionSummary.profile.birth_time || '时辰未知' }}
              <span v-if="sessionSummary.profile.gender">· {{ sessionSummary.profile.gender }}</span>
              <span v-if="sessionSummary.profile.birth_place">· {{ sessionSummary.profile.birth_place }}</span>
            </strong>
            <span v-if="sessionSummary.bazi_summary" class="pillars-inline">
              {{ sessionSummary.bazi_summary.pillars.year }} {{ sessionSummary.bazi_summary.pillars.month }} {{ sessionSummary.bazi_summary.pillars.day }} {{ sessionSummary.bazi_summary.pillars.time || '未知' }}
            </span>
          </div>
          <div class="cb-actions">
            <select
              v-if="appProfiles.length"
              v-model="selectedProfileId"
              class="ctrl-select"
              @change="onSwitchSavedProfile"
            >
              <option value="">切换已存档案…</option>
              <option v-for="p in appProfiles" :key="p.id" :value="p.id">
                {{ p.name }}（{{ p.relation_tag }}）
              </option>
            </select>
            <button type="button" class="btn-outline sm" @click="emit('open-natal')">重新排盘</button>
          </div>
        </div>

        <div class="cb-nav">
          <!-- Live 4-Tier Coordinate Breadcrumb -->
          <div class="coord-pills">
            <span v-if="activeDayun" class="coord-chip jade">{{ activeDayun.ganzhi }}大运</span>
            <span class="coord-sep" aria-hidden="true">›</span>
            <span class="coord-chip">{{ targetYear }} {{ bz?.liunian?.ganzhi || '' }}年</span>
            <span class="coord-sep" aria-hidden="true">›</span>
            <span v-if="selectedLiuyue" class="coord-chip">{{ selectedLiuyue.label }} {{ selectedLiuyue.ganzhi }}</span>
            <span class="coord-sep" aria-hidden="true">›</span>
            <span v-if="selectedLiuri" class="coord-chip accent">{{ selectedLiuri.day }}日 {{ selectedLiuri.ganzhi }}</span>
          </div>

          <!-- Quick Jump Pills + Modern Toggle Switch -->
          <div class="quick-controls">
            <div class="seg-group" role="group" aria-label="快捷时间定位">
              <button
                type="button"
                class="seg-btn"
                :class="{ active: targetDate === todayIso }"
                @click="jumpToToday"
              >
                回到今日
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: targetYear === currentYearNum && targetDate !== todayIso }"
                @click="jumpToYear(currentYearNum)"
              >
                今年 {{ currentYearNum }}
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: targetYear === currentYearNum + 1 }"
                @click="jumpToYear(currentYearNum + 1)"
              >
                明年 {{ currentYearNum + 1 }}
              </button>
            </div>

            <button
              type="button"
              class="arc-switch"
              :class="{ on: includeSolarArc }"
              role="switch"
              :aria-checked="includeSolarArc"
              @click="toggleSolarArc"
            >
              <span class="switch-track"><span class="switch-thumb" /></span>
              <span>太阳弧推运</span>
            </button>
          </div>
        </div>

        <!-- Subtle Hairline Shimmer Progress Bar -->
        <div class="sync-track" :class="{ active: switching || loading }" aria-hidden="true">
          <div class="sync-bar" />
        </div>
        <div v-if="errorText" class="err-banner">{{ errorText }}</div>
      </section>

      <div v-if="loading && !result" class="loading-card">正在推演大运、流年、流月、流日与西洋行运…</div>

      <div v-else-if="result" class="result-stack" :class="{ 'is-syncing': switching }">
        <!-- Executive Synthesis Hero -->
        <section v-if="bz?.interpretation" class="hero-summary-card">
          <div class="hsc-top">
            <div>
              <span class="hsc-kicker">{{ bz.target_year }} 年度运势白话总览</span>
              <h3>
                流年 {{ bz.liunian.ganzhi }}（{{ bz.liunian.ten_god }}） · {{ bz.liunian.theme }}
              </h3>
            </div>
            <button class="btn-outline sm" @click="askAiFortune">向 AI 串联深读 →</button>
          </div>
          <p class="hsc-overview">{{ bz.interpretation.overview }}</p>
          <p class="hsc-sub">{{ bz.interpretation.liunian_plain }}</p>
        </section>

        <!-- 4-TIER CASCADE DESTINY TIMELINE -->
        <section v-if="bz" class="panel-card cascade-card">
          <!-- TIER 1: 10-Year Dayun -->
          <div class="tier-block">
            <div class="tier-head">
              <div class="tier-title-wrap">
                <span class="tier-num">一</span>
                <h3>十年大运</h3>
                <span class="tier-sub">点击任意一步大运，自动展开其所辖十年流年</span>
              </div>
              <span class="meta-pill">{{ bz.direction }} · {{ bz.start_age_detail }}</span>
            </div>

            <VernierScrubber
              v-if="dayunVernierItems.length > 1"
              :items="dayunVernierItems"
              :model-value="activeDayunIdx"
              title="八十年大运游标尺"
              hint="左右拖动刻度或按 ← → 键精密巡航各十年大运"
              :motion-level="motionLevel"
              @update:model-value="onMountainSelect"
            />

            <DayunMountainChart
              v-if="bz.dayun_list?.length"
              :dayun-list="bz.dayun_list"
              :active-index="activeDayunIdx"
              :theme="theme"
              @select="onMountainSelect"
            />

            <div class="dayun-strip">
              <button
                v-for="dy in bz.dayun_list"
                :key="dy.index"
                type="button"
                class="dayun-card"
                :class="{ active: activeDayun?.index === dy.index }"
                @click="selectDayunCard(dy)"
              >
                <BorderBeam :active="activeDayun?.index === dy.index && motionLevel !== 'minimal'" :duration="6.5" />
                <span class="dy-age">{{ dy.start_age }}–{{ dy.end_age }}岁</span>
                <strong class="dy-gz">
                  <span :style="{ color: charColor(dy.ganzhi[0]) }">{{ dy.ganzhi[0] }}</span>
                  <span :style="{ color: charColor(dy.ganzhi[1]) }">{{ dy.ganzhi[1] }}</span>
                </strong>
                <span class="dy-wx">{{ dy.ten_god }} · {{ dy.gan_wuxing }}{{ dy.zhi_wuxing }}</span>
                <span class="dy-yr">{{ dy.start_year }}–{{ dy.end_year }}</span>
              </button>
            </div>

            <!-- Selected Decade Inspector (collapsible) -->
            <div v-if="activeDayun" class="decade-detail-card">
              <div class="ddc-head">
                <div>
                  <strong>{{ activeDayun.ganzhi }} 大运 · {{ activeDayun.theme }}</strong>
                  <span class="ddc-meta">
                    {{ activeDayun.start_age }}–{{ activeDayun.end_age }} 岁（{{ activeDayun.start_year }}–{{ activeDayun.end_year }}）· 十神：{{ activeDayun.ten_god }}
                  </span>
                </div>
                <button type="button" class="mini-toggle" @click="showDayunDetail = !showDayunDetail">
                  {{ showDayunDetail ? '收起十年详情' : '展开十年详情' }}
                </button>
              </div>
              <p class="ddc-desc">{{ activeDayun.plain_desc }}</p>
              <p class="ddc-bal">{{ activeDayun.balance_note }}</p>
              <div v-if="showDayunDetail" class="ddc-dims">
                <div class="ddc-dim"><span>事业学业</span><p>{{ activeDayun.dimensions.career }}</p></div>
                <div class="ddc-dim"><span>财务资源</span><p>{{ activeDayun.dimensions.wealth }}</p></div>
                <div class="ddc-dim"><span>情感人际</span><p>{{ activeDayun.dimensions.relationship }}</p></div>
                <div class="ddc-dim"><span>身心节奏</span><p>{{ activeDayun.dimensions.wellness }}</p></div>
              </div>
            </div>
          </div>

          <hr class="tier-divider" />

          <!-- TIER 2: 10 Annual Liunian Years inside Selected Decade -->
          <div class="tier-block">
            <div class="tier-head">
              <div class="tier-title-wrap">
                <span class="tier-num">二</span>
                <h3>流年精选（{{ activeDayun ? `${activeDayun.ganzhi}大运所辖十年` : `${targetYear}年前后` }}）</h3>
              </div>
              <span class="meta-pill">当前选中：{{ targetYear }} {{ bz.liunian.ganzhi }}年</span>
            </div>

            <div class="year-strip">
              <button
                v-for="yr in bz.active_decade_years"
                :key="yr.year"
                type="button"
                class="year-pill"
                :class="{
                  active: yr.year === targetYear,
                  isNow: yr.year === currentYearNum,
                }"
                @click="selectYearPill(yr.year)"
              >
                <div class="yp-top">
                  <span class="yp-yr">{{ yr.year }}</span>
                  <span class="yp-age">{{ yr.age }}岁</span>
                </div>
                <strong class="yp-gz">
                  <span :style="{ color: charColor(yr.ganzhi[0]) }">{{ yr.ganzhi[0] }}</span>
                  <span :style="{ color: charColor(yr.ganzhi[1]) }">{{ yr.ganzhi[1] }}</span>
                </strong>
                <div class="yp-foot">
                  <span>{{ yr.ten_god }}</span>
                  <em class="yp-tag" :class="{ warn: yr.has_clash || yr.is_fuyin, good: yr.tag === '助力' }">
                    {{ yr.tag }}
                  </em>
                </div>
              </button>
            </div>

            <!-- Annual Natal Interactions + 4-Dimension Advice -->
            <div class="annual-detail-box">
              <div class="inter-plain-list">
                <div v-for="(line, idx) in bz.interpretation.interaction_plain" :key="idx" class="inter-row">
                  <span class="inter-dot" :class="{ warn: bz.liunian.interactions_with_natal.length }" />
                  <span>{{ line }}</span>
                </div>
              </div>
              <div class="dim-grid-4">
                <article v-for="dim in bz.interpretation.dimensions" :key="dim.key" class="dim-card">
                  <h4>{{ dim.title }}</h4>
                  <p>{{ dim.text }}</p>
                </article>
              </div>
            </div>
          </div>

          <hr class="tier-divider" />

          <!-- TIER 3: 12 Solar-Term Liuyue Months -->
          <div class="tier-block">
            <div class="tier-head">
              <div class="tier-title-wrap">
                <span class="tier-num">三</span>
                <h3>{{ targetYear }} 年十二节气流月</h3>
                <span class="tier-sub">按二十四节气交令划分，点击任意月份查看该月详解与逐日流日</span>
              </div>
              <span v-if="selectedLiuyue" class="meta-pill">
                {{ selectedLiuyue.label }} · {{ selectedLiuyue.ganzhi }}（{{ selectedLiuyue.jieqi_name }} {{ selectedLiuyue.jieqi_date }} 交令）
              </span>
            </div>

            <div class="month-grid">
              <button
                v-for="m in bz.liuyue_list"
                :key="m.month"
                type="button"
                class="month-tile"
                :class="[
                  `lvl-${m.level}`,
                  { active: selectedLiuyue?.month === m.month },
                ]"
                @click="selectMonthCard(m.month)"
              >
                <div class="mt-top">
                  <span class="mt-m">{{ m.label }}</span>
                  <span class="mt-jq">{{ m.jieqi_name }}</span>
                </div>
                <strong class="mt-gz">
                  <span :style="{ color: charColor(m.ganzhi[0]) }">{{ m.ganzhi[0] }}</span>
                  <span :style="{ color: charColor(m.ganzhi[1]) }">{{ m.ganzhi[1] }}</span>
                </strong>
                <div class="mt-bot">
                  <span>{{ m.ten_god }}</span>
                  <span class="mt-dot" :class="`dot-${m.level}`">{{ m.level_label }}</span>
                </div>
              </button>
            </div>

            <!-- Selected Month Plain-Language Breakdown -->
            <div v-if="selectedLiuyue" class="month-detail-card">
              <div class="mdc-head">
                <div>
                  <strong>
                    {{ targetYear }} 年 {{ selectedLiuyue.label }} · {{ selectedLiuyue.ganzhi }}月（{{ selectedLiuyue.ten_god }}）
                  </strong>
                  <span class="mdc-meta">
                    {{ selectedLiuyue.jieqi_name }}（{{ selectedLiuyue.jieqi_date }}）起交令 · {{ selectedLiuyue.theme }}
                  </span>
                </div>
                <span class="lvl-badge" :class="`lvl-${selectedLiuyue.level}`">{{ selectedLiuyue.level_label }}</span>
              </div>
              <p class="mdc-desc">{{ selectedLiuyue.plain_advice }}</p>
              <div class="mdc-notes">
                <div v-for="(n, ni) in selectedLiuyue.clash_notes" :key="ni" class="mdc-note">· {{ n }}</div>
              </div>
              <div class="mdc-tips">
                <div class="mdc-tip"><span>本月工作侧重</span><p>{{ selectedLiuyue.career_tip }}</p></div>
                <div class="mdc-tip"><span>本月身心提醒</span><p>{{ selectedLiuyue.wellness_tip }}</p></div>
              </div>
            </div>
          </div>

          <hr class="tier-divider" />

          <!-- TIER 4: Daily Liuri Calendar + Daily Plain Breakdown -->
          <div class="tier-block">
            <div class="tier-head">
              <div class="tier-title-wrap">
                <span class="tier-num">四</span>
                <h3>{{ targetYear }} 年 {{ selectedLiuyue?.label }} 逐日流日历</h3>
                <span class="tier-sub">点击任意一天，同步查看该日流日干支宜忌与西洋当日行运</span>
              </div>
              <div class="cal-legend">
                <span class="lg-item"><i class="lg-dot harmony" />日支六合</span>
                <span class="lg-item"><i class="lg-dot clash" />冲原局</span>
              </div>
            </div>

            <div class="liuri-layout">
              <!-- Left: 7-Column Interactive Month Calendar -->
              <div class="cal-wrap">
                <div class="cal-weekdays">
                  <span v-for="wd in ['一', '二', '三', '四', '五', '六', '日']" :key="wd">{{ wd }}</span>
                </div>
                <div class="cal-grid">
                  <div v-for="blank in calendarLeadingBlanks" :key="'b-' + blank" class="cal-blank" />
                  <button
                    v-for="dItem in bz.liuri_list"
                    :key="dItem.date"
                    type="button"
                    class="cal-cell"
                    :class="{
                      active: selectedLiuri?.date === dItem.date,
                      isToday: dItem.date === todayIso,
                      harmony: dItem.relation === 'harmony',
                      clash: dItem.relation === 'clash',
                    }"
                    @click="selectDayCell(dItem)"
                  >
                    <div class="cc-top">
                      <span class="cc-day">{{ dItem.day }}</span>
                      <span v-if="dItem.relation !== 'neutral'" class="cc-rel" :class="dItem.relation">
                        {{ dItem.relation_label }}
                      </span>
                    </div>
                    <div class="cc-gz">
                      <span :style="{ color: charColor(dItem.ganzhi[0]) }">{{ dItem.ganzhi[0] }}</span>
                      <span :style="{ color: charColor(dItem.ganzhi[1]) }">{{ dItem.ganzhi[1] }}</span>
                    </div>
                    <div class="cc-sub" :class="{ jq: !!dItem.jieqi }">
                      {{ dItem.jieqi || dItem.lunar_day }}
                    </div>
                  </button>
                </div>
              </div>

              <!-- Right: Selected Day Deep Card -->
              <div v-if="selectedLiuri" class="day-detail-card">
                <div class="day-d-head">
                  <div>
                    <span class="day-d-kicker">
                      {{ selectedLiuri.date }} {{ selectedLiuri.weekday }} · 农历{{ selectedLiuri.lunar_day }}
                      <template v-if="selectedLiuri.jieqi"> · {{ selectedLiuri.jieqi }}</template>
                    </span>
                    <h4>
                      流日
                      <span :style="{ color: charColor(selectedLiuri.ganzhi[0]) }">{{ selectedLiuri.ganzhi[0] }}</span>
                      <span :style="{ color: charColor(selectedLiuri.ganzhi[1]) }">{{ selectedLiuri.ganzhi[1] }}</span>
                      · {{ selectedLiuri.day_title }}（{{ selectedLiuri.ten_god }}）
                    </h4>
                  </div>
                  <span class="rel-badge" :class="selectedLiuri.relation">{{ selectedLiuri.relation_label }}</span>
                </div>

                <p class="day-d-tip">{{ selectedLiuri.plain_tip }}</p>
                <p class="day-d-rel">{{ selectedLiuri.relation_note }}</p>

                <div class="day-yj-box">
                  <div class="yj-line">
                    <span class="yj-lbl yi">宜</span>
                    <div class="yj-tags">
                      <span v-for="it in selectedLiuri.yi_top" :key="it" class="yj-t">{{ it }}</span>
                    </div>
                  </div>
                  <div class="yj-line">
                    <span class="yj-lbl ji">忌</span>
                    <div class="yj-tags">
                      <span v-for="it in selectedLiuri.ji_top" :key="it" class="yj-t">{{ it }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- TIER 5: Western Astrology Daily Transits Synced with Selected Day -->
        <section v-if="ast" class="panel-card">
          <div class="card-head">
            <div class="tier-title-wrap">
              <span class="tier-num">五</span>
              <h3>西洋占星当日行运（{{ ast.target_date }}）</h3>
            </div>
            <span class="meta-pill">共 {{ ast.top_aspects.length }} 组紧密相位</span>
          </div>

          <p v-if="ast.interpretation?.summary" class="astro-summary-box">
            {{ ast.interpretation.summary }}
          </p>

          <div v-if="ast.top_aspects.length" class="aspect-cards">
            <article v-for="(h, idx) in ast.top_aspects" :key="idx" class="aspect-card">
              <div class="ac-top">
                <strong>行运 {{ h.a_cn }} {{ h.aspect }} 本命 {{ h.b_cn }}</strong>
                <div class="ac-badges">
                  <span class="orb-badge">容许度 {{ h.orb }}°</span>
                  <span class="wt-badge" :class="{ heavy: h.weight === '重' }">
                    {{ h.weight === '重' ? '重点长行运' : '短期节奏' }}
                  </span>
                </div>
              </div>
              <p class="ac-meaning">{{ h.plain_meaning }}</p>
              <p class="ac-advice">行动提示：{{ h.advice }}</p>
            </article>
          </div>
          <div v-else class="empty-inline">该日期无紧密行运相位（星象清朗平稳）。</div>

          <div v-if="ast.solar_arc?.hits?.length" class="solar-arc-box">
            <h4>太阳弧推运命中相位（容许度 ≤ 1°）</h4>
            <div class="aspect-cards">
              <article v-for="(s, idx) in ast.solar_arc.hits.slice(0, 6)" :key="idx" class="aspect-card">
                <div class="ac-top">
                  <strong>太阳弧 {{ s.arc_planet }} {{ s.aspect }} 本命 {{ s.natal_point }}</strong>
                  <span class="orb-badge">容许度 {{ s.orb }}°</span>
                </div>
              </article>
            </div>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.studio-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 22px 26px 46px;
  max-width: 1120px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.studio-head {
  flex-shrink: 0;
}

.studio-head h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: var(--jade-950);
  font-family: var(--font-serif);
}

.studio-head p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--ink-500);
}

.empty-card,
.loading-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 34px 24px;
  text-align: center;
  color: var(--ink-500);
}

.empty-card h3 {
  margin: 0 0 6px;
  color: var(--ink-900);
}

.empty-acts {
  margin-top: 14px;
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* Unified Command Header (No ugly form inputs!) */
.command-bar {
  flex-shrink: 0;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 15px 18px 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow: hidden;
}

.cb-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-bottom: 11px;
  border-bottom: 1px solid var(--border-hairline);
}

.natal-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
}

.badge-tag {
  background: var(--jade-100);
  color: var(--jade-900);
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
}

.pillars-inline {
  font-family: var(--font-serif);
  font-weight: 700;
  color: var(--jade-700);
  letter-spacing: 0.05em;
}

.cb-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ctrl-select {
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 6px 11px;
  font-size: 12.5px;
  background: var(--bg-canvas);
  color: var(--ink-900);
  cursor: pointer;
}

.cb-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 12px;
}

.coord-pills {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.coord-chip {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 8px;
  background: var(--bg-subtle);
  color: var(--ink-900);
  border: 1px solid var(--border-hairline);
}

.coord-chip.jade {
  background: var(--jade-50);
  color: var(--jade-950);
  border-color: var(--jade-700);
}

.coord-chip.accent {
  background: var(--amber-100);
  color: var(--amber-700);
  border-color: transparent;
}

.coord-sep {
  color: var(--ink-400);
  font-size: 13px;
}

.quick-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.seg-group {
  display: inline-flex;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 3px;
  gap: 2px;
}

.seg-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 12px;
  font-weight: 500;
  padding: 5px 11px;
  border-radius: 7px;
  cursor: pointer;
  transition: background 0.15s, color 0.15s, box-shadow 0.15s;
}

.seg-btn:hover {
  color: var(--ink-900);
}

.seg-btn.active {
  background: var(--bg-surface);
  color: var(--jade-950);
  font-weight: 600;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

/* Modern Pill Switch for Solar Arc */
.arc-switch {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 5px 11px 5px 6px;
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.arc-switch.on {
  border-color: var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
  font-weight: 600;
}

.switch-track {
  width: 28px;
  height: 16px;
  border-radius: 999px;
  background: var(--border-strong);
  position: relative;
  transition: background 0.18s;
}

.arc-switch.on .switch-track {
  background: var(--jade-700);
}

.switch-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #fff;
  transition: transform 0.18s var(--ease-spring);
}

.arc-switch.on .switch-thumb {
  transform: translateX(12px);
}

.sync-track {
  height: 2px;
  margin: 0 -18px;
  background: transparent;
  overflow: hidden;
  opacity: 0;
  transition: opacity 0.15s;
}

.sync-track.active {
  opacity: 1;
}

.sync-bar {
  height: 100%;
  width: 100%;
  background: linear-gradient(90deg, transparent 0%, var(--jade-700) 50%, transparent 100%);
  background-size: 200% 100%;
  animation: sync-shimmer 1.1s linear infinite;
}

@keyframes sync-shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

.btn-solid {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 10px;
  padding: 8px 18px;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
}

.btn-outline {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 10px;
  padding: 7px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-outline:hover {
  border-color: var(--jade-700);
  color: var(--jade-950);
}

.btn-outline.sm {
  padding: 5px 11px;
  font-size: 12px;
}

.err-banner {
  background: var(--red-100);
  color: var(--red-700);
  padding: 8px 12px;
  border-radius: 9px;
  font-size: 12.5px;
  margin-bottom: 12px;
}

.result-stack {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
  transition: opacity 0.16s ease;
}

.result-stack.is-syncing {
  opacity: 0.72;
}

/* Executive Hero Card */
.hero-summary-card {
  background: var(--tint-almanac-bg);
  border: 1px solid var(--tint-almanac-border);
  border-radius: 16px;
  padding: 18px 22px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.hsc-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.hsc-kicker {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade-700);
}

.hsc-top h3 {
  margin: 2px 0 0;
  font-size: 18px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.hsc-overview {
  margin: 0;
  font-size: 14px;
  line-height: 1.75;
  color: var(--ink-900);
}

.hsc-sub {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-500);
}

/* Panel & Cascade Tiers */
.panel-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.tier-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tier-divider {
  border: none;
  border-top: 1px dashed var(--border-hairline);
  margin: 2px 0;
}

.tier-head,
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.tier-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.tier-num {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.tier-title-wrap h3 {
  margin: 0;
  font-size: 15px;
  color: var(--ink-900);
}

.tier-sub {
  font-size: 12px;
  color: var(--ink-400);
}

.meta-pill {
  font-size: 11.5px;
  color: var(--ink-500);
  background: var(--bg-subtle);
  padding: 3px 10px;
  border-radius: 999px;
}

/* Tier 1: Dayun Strip */
.dayun-strip {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 8px;
}

.dayun-card {
  position: relative;
  overflow: hidden;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 10px 6px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  cursor: pointer;
  transition: transform 0.14s var(--ease-spring), border-color 0.15s, background 0.15s;
}

.dayun-card:hover {
  transform: translateY(-2px);
  border-color: var(--jade-700);
}

.dayun-card.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  box-shadow: 0 3px 10px rgba(20, 73, 68, 0.12);
}

.dy-age,
.dy-yr {
  font-size: 10.5px;
  color: var(--ink-400);
}

.dy-gz {
  font-size: 19px;
  font-family: var(--font-serif);
  display: inline-flex;
  gap: 2px;
}

.dy-wx {
  font-size: 11px;
  color: var(--jade-700);
  font-weight: 600;
}

.decade-detail-card {
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 13px 16px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.ddc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.ddc-head strong {
  font-size: 14px;
  color: var(--jade-950);
  margin-right: 8px;
}

.ddc-meta {
  font-size: 12px;
  color: var(--ink-500);
}

.mini-toggle {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-500);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11.5px;
  cursor: pointer;
}

.ddc-desc,
.ddc-bal {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-700);
}

.ddc-bal {
  color: var(--jade-700);
  font-weight: 500;
}

.ddc-dims {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 2px;
}

.ddc-dim {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 9px 11px;
}

.ddc-dim span {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--jade-700);
}

.ddc-dim p {
  margin: 3px 0 0;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-700);
}

/* Tier 2: 10 Years Strip */
.year-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
}

.year-pill {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 9px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  cursor: pointer;
  text-align: left;
  transition: transform 0.14s var(--ease-spring), border-color 0.15s, background 0.15s;
}

.year-pill:hover {
  transform: translateY(-1px);
  border-color: var(--jade-700);
}

.year-pill.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  box-shadow: 0 2px 10px rgba(20, 73, 68, 0.12);
}

.year-pill.isNow:not(.active) {
  border-style: dashed;
  border-color: var(--jade-700);
}

.yp-top {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--ink-500);
}

.yp-yr {
  font-weight: 700;
  color: var(--ink-900);
}

.yp-gz {
  font-size: 17px;
  font-family: var(--font-serif);
  display: inline-flex;
  gap: 2px;
}

.yp-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--ink-500);
}

.yp-tag {
  font-style: normal;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--ink-500);
  font-size: 10.5px;
}

.yp-tag.warn {
  background: var(--amber-100);
  color: var(--amber-700);
  font-weight: 600;
}

.yp-tag.good {
  background: var(--jade-100);
  color: var(--jade-900);
  font-weight: 600;
}

.annual-detail-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.inter-plain-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.inter-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-700);
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 8px 12px;
}

.inter-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--jade-700);
  margin-top: 7px;
  flex-shrink: 0;
}

.inter-dot.warn {
  background: var(--amber-700);
}

.dim-grid-4 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.dim-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 11px 13px;
}

.dim-card h4 {
  margin: 0 0 5px;
  font-size: 13px;
  color: var(--jade-950);
}

.dim-card p {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ink-700);
}

/* Tier 3: 12 Solar-Term Months */
.month-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 8px;
}

.month-tile {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 9px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  cursor: pointer;
  text-align: left;
  transition: transform 0.14s var(--ease-spring), border-color 0.15s, background 0.15s;
}

.month-tile:hover {
  transform: translateY(-1px);
  border-color: var(--jade-700);
}

.month-tile.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  box-shadow: 0 2px 10px rgba(20, 73, 68, 0.12);
}

.mt-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11.5px;
}

.mt-m {
  font-weight: 700;
  color: var(--ink-900);
}

.mt-jq {
  font-size: 10.5px;
  color: var(--ink-400);
}

.mt-gz {
  font-size: 17px;
  font-family: var(--font-serif);
  display: inline-flex;
  gap: 2px;
}

.mt-bot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 10.5px;
  color: var(--ink-500);
}

.mt-dot {
  padding: 1px 5px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 600;
}

.mt-dot.dot-good {
  background: var(--jade-100);
  color: var(--jade-900);
}

.mt-dot.dot-steady {
  background: var(--bg-subtle);
  color: var(--ink-500);
}

.mt-dot.dot-caution {
  background: var(--amber-100);
  color: var(--amber-700);
}

.month-detail-card {
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 13px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mdc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.mdc-head strong {
  font-size: 14px;
  color: var(--jade-950);
  margin-right: 8px;
}

.mdc-meta {
  font-size: 12px;
  color: var(--ink-500);
}

.lvl-badge {
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 10px;
  border-radius: 999px;
}

.lvl-badge.lvl-good { background: var(--jade-100); color: var(--jade-900); }
.lvl-badge.lvl-steady { background: var(--bg-surface); color: var(--ink-500); border: 1px solid var(--border-hairline); }
.lvl-badge.lvl-caution { background: var(--amber-100); color: var(--amber-700); }

.mdc-desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-900);
}

.mdc-notes {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12.5px;
  color: var(--ink-500);
}

.mdc-tips {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.mdc-tip {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 9px 11px;
}

.mdc-tip span {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--jade-700);
}

.mdc-tip p {
  margin: 3px 0 0;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-700);
}

/* Tier 4: Daily Liuri Calendar + Day Detail */
.cal-legend {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 11.5px;
  color: var(--ink-500);
}

.lg-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.lg-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}

.lg-dot.harmony { background: var(--jade-700); }
.lg-dot.clash { background: var(--red-700); }

.liuri-layout {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 14px;
  align-items: start;
}

.cal-wrap {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 10px;
}

.cal-weekdays {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  text-align: center;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-400);
  margin-bottom: 6px;
}

.cal-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 5px;
}

.cal-blank {
  min-height: 58px;
}

.cal-cell {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 5px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  cursor: pointer;
  transition: border-color 0.14s, background 0.14s, transform 0.12s;
}

.cal-cell:hover {
  border-color: var(--jade-700);
  transform: translateY(-1px);
}

.cal-cell.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  box-shadow: 0 2px 8px rgba(20, 73, 68, 0.14);
}

.cal-cell.isToday:not(.active) {
  border-style: dashed;
  border-color: var(--jade-700);
}

.cc-top {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 2px;
}

.cc-day {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink-900);
}

.cc-rel {
  font-size: 9.5px;
  font-weight: 700;
  padding: 0 4px;
  border-radius: 4px;
}

.cc-rel.harmony {
  background: var(--jade-100);
  color: var(--jade-900);
}

.cc-rel.clash {
  background: var(--red-100);
  color: var(--red-700);
}

.cc-gz {
  font-family: var(--font-serif);
  font-size: 13.5px;
  font-weight: 700;
  display: inline-flex;
  gap: 1px;
}

.cc-sub {
  font-size: 10px;
  color: var(--ink-400);
}

.cc-sub.jq {
  color: var(--jade-700);
  font-weight: 600;
}

.day-detail-card {
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 15px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.day-d-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}

.day-d-kicker {
  font-size: 11.5px;
  color: var(--ink-500);
}

.day-d-head h4 {
  margin: 3px 0 0;
  font-size: 16px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.rel-badge {
  font-size: 11.5px;
  font-weight: 700;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--bg-surface);
  color: var(--ink-500);
  border: 1px solid var(--border-hairline);
}

.rel-badge.harmony { background: var(--jade-100); color: var(--jade-900); border-color: transparent; }
.rel-badge.clash { background: var(--red-100); color: var(--red-700); border-color: transparent; }

.day-d-tip {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--ink-900);
}

.day-d-rel {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-500);
}

.day-yj-box {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.yj-line {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.yj-lbl {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  font-size: 11.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.yj-lbl.yi { background: var(--jade-100); color: var(--jade-900); }
.yj-lbl.ji { background: var(--red-100); color: var(--red-700); }

.yj-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.yj-t {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--bg-subtle);
  color: var(--ink-700);
}

/* Tier 5: Western Astrology Transits */
.astro-summary-box {
  margin: 0;
  padding: 11px 14px;
  border-radius: 10px;
  background: var(--tint-astro-bg);
  border: 1px solid var(--tint-astro-border);
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-900);
}

.aspect-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.aspect-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 11px 13px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ac-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--ink-900);
}

.ac-badges {
  display: flex;
  gap: 5px;
}

.orb-badge {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--ink-500);
}

.wt-badge {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--jade-50);
  color: var(--jade-700);
}

.wt-badge.heavy {
  background: var(--amber-100);
  color: var(--amber-700);
  font-weight: 600;
}

.ac-meaning {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-700);
}

.ac-advice {
  margin: 0;
  font-size: 12px;
  color: var(--jade-700);
}

.solar-arc-box {
  margin-top: 6px;
  padding-top: 12px;
  border-top: 1px dashed var(--border-hairline);
}

.solar-arc-box h4 {
  margin: 0 0 8px;
  font-size: 13px;
  color: var(--jade-950);
}

.empty-inline {
  font-size: 13px;
  color: var(--ink-500);
}

@media (max-width: 980px) {
  .dayun-strip {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .month-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .liuri-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .studio-page {
    padding: 12px 12px 88px;
    gap: 12px;
  }
  .command-bar {
    padding: 12px 12px 0;
  }
  .cb-actions {
    width: 100%;
    justify-content: space-between;
  }
  .ctrl-select {
    flex: 1;
    min-width: 0;
  }
  .quick-controls {
    width: 100%;
    justify-content: space-between;
    gap: 8px;
  }
  .panel-card {
    padding: 14px 12px;
    border-radius: 14px;
  }
  .dayun-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 7px;
  }
  .year-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 7px;
  }
  .month-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }
  .cal-wrap {
    padding: 7px 5px;
  }
  .cal-weekdays {
    font-size: 10.5px;
    margin-bottom: 4px;
  }
  .cal-grid {
    gap: 3px;
  }
  .cal-blank {
    min-height: 44px;
  }
  .cal-cell {
    padding: 4px 1px;
    border-radius: 7px;
    min-width: 0;
  }
  .cc-top {
    padding: 0 1px;
  }
  .cc-day {
    font-size: 10px;
  }
  .cc-rel {
    font-size: 8.5px;
    padding: 0 2px;
  }
  .cc-gz {
    font-size: 11.5px;
  }
  .cc-sub {
    font-size: 8.5px;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ddc-dims,
  .dim-grid-4,
  .mdc-tips,
  .aspect-cards {
    grid-template-columns: 1fr;
  }
}
</style>
