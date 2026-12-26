<script setup>
import MomentField from '../common/MomentField.vue';
import { ref, computed, watch, onBeforeUnmount, nextTick } from 'vue';
import { storeToRefs } from 'pinia';
import gsap from 'gsap';
import { useAgentStore } from '../../stores/agent.js';
import { localDate } from '../../utils/preferences.js';
import BorderBeam from '../vfx/BorderBeam.vue';
import FluidToggle from '../vfx/FluidToggle.vue';
import MagneticActionBtn from '../vfx/MagneticActionBtn.vue';
import { playBambooClick, playGuqinPluck } from '../../utils/vfx/soundscape.js';

const emit = defineEmits(['open-chat']);
const store = useAgentStore();
const { sessionSummary, motionLevel } = storeToRefs(store);
const heroCardEl = ref(null);
const sealEl = ref(null);

let today = localDate();
const targetDate = ref(today);
const targetTime = ref('');
const activity = ref('签约');
const useSessionBazi = ref(true);
const wantCastMeihua = ref(false);

const loading = ref(false);
const scanning = ref(false);
const showScanner = ref(false);
const scanResult = ref(null);
const errorText = ref('');
const result = ref(null);
const pendingReminder = ref(null);
const saving = ref(false);
let querySeq = 0;
let scanSeq = 0;
const profileKey = computed(() => JSON.stringify([
  store.activeChatId, store.selectedId, sessionSummary.value?.profile, sessionSummary.value?.bazi_summary,
]));
const validDate = computed(() => targetDate.value >= '1900-01-01' && targetDate.value <= '2100-12-31');
const hasChart = computed(() => Boolean(sessionSummary.value?.bazi_summary?.pillars?.day));


async function runScan30Days() {
  if (!validDate.value) return;
  const seq = ++scanSeq;
  scanResult.value = null;
  scanning.value = true;
  showScanner.value = true;
  errorText.value = '';
  try {
    const data = await store.scanAlmanacDirect({
      start_date: targetDate.value,
      days: Math.min(30, 1 + Math.round((new Date('2100-12-31T12:00:00') - new Date(targetDate.value + 'T12:00:00')) / 86400000)),
      activity: activity.value,
      use_session_bazi: useSessionBazi.value && hasChart.value,
    });
    if (seq !== scanSeq) return;
    scanResult.value = data;
    playGuqinPluck(3);
  } catch (err) {
    if (seq !== scanSeq) return;
    errorText.value = err.message || '30 天吉日扫描失败。';
  } finally {
    if (seq === scanSeq) scanning.value = false;
  }
}

function selectScannedDay(dayIso) {
  targetDate.value = dayIso;
  playBambooClick(2);
}

const ACTIVITIES = ['签约', '搬家', '开业', '出行', '领证', '入职', '装修', '交易', '祈福'];

const verdictClass = computed(() => {
  const v = result.value?.assessment?.verdict || '';
  if (v.startsWith('吉')) return 'good';
  if (v.startsWith('凶')) return 'bad';
  return 'caution';
});

function pickQuickDate(offsetDays) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  targetDate.value = localDate(d);
}

async function runQuery() {
  const seq = ++querySeq;
  loading.value = false;
  result.value = null;
  if (!validDate.value) {
    errorText.value = '请选择 1900 至 2100 年之间的有效日期。';
    return;
  }
  errorText.value = '';
  pendingReminder.value = null;
  loading.value = true;
  try {
    const data = await store.queryAlmanacDirect({
      target_date: targetDate.value,
      target_time: targetTime.value || null,
      activity: activity.value || null,
      use_session_bazi: useSessionBazi.value && hasChart.value,
      want_cast_meihua: !store.deviceMode && wantCastMeihua.value && Boolean(targetTime.value),
    });
    if (seq !== querySeq) return;
    result.value = data;
    if (motionLevel.value === 'rich') {
      await nextTick();
      if (seq !== querySeq) return;
      if (heroCardEl.value) {
        gsap.fromTo(
          heroCardEl.value,
          { y: 4, opacity: 0.9 },
          { y: 0, opacity: 1, duration: 0.18, ease: 'power3.out', clearProps: 'transform' },
        );
      }
      if (sealEl.value) {
        gsap.fromTo(
          sealEl.value,
          { scale: 1.04, rotation: -8, opacity: 0.9 },
          { scale: 1, rotation: -6, opacity: 1, duration: 0.2, ease: 'power2.out' },
        );
      }
    }
  } catch (err) {
    if (seq !== querySeq) return;
    errorText.value = err.message || '查询失败，请核对日期范围（1900–2100）。';
  } finally {
    if (seq === querySeq) loading.value = false;
  }
}

watch([profileKey, () => store.activeView, targetDate, targetTime, useSessionBazi, wantCastMeihua, activity],
  ([key, view], previous) => {
    ++querySeq;
    ++scanSeq;
    loading.value = scanning.value = false;
    if (view !== 'almanac') return;
    const now = localDate();
    const followedToday = targetDate.value === today;
    today = now;
    if (followedToday && targetDate.value !== now) {
      targetDate.value = now;
      return;
    }
    const resetScan = previous?.[0] !== key || previous?.[4] !== useSessionBazi.value ||
      previous?.[6] !== activity.value || !scanResult.value?.calendar?.some((d) => d.date === targetDate.value);
    if (resetScan) scanResult.value = null;
    pendingReminder.value = null;
    // Editing a time must never submit a remote cast automatically.
    if (wantCastMeihua.value && targetTime.value && !store.deviceMode) {
      result.value = null;
      errorText.value = '';
    } else {
      runQuery();
    }
    if (resetScan && showScanner.value) runScan30Days();
  }, { immediate: true });

onBeforeUnmount(() => { ++querySeq; ++scanSeq; });

async function changeReminder(action) {
  if (store.deviceMode || saving.value || !result.value) return;
  const seq = querySeq;
  const { almanac: alm, assessment: asm } = result.value;
  const pending = pendingReminder.value;
  saving.value = true;
  errorText.value = '';
  try {
    if (action === 'propose') {
      const proposal = await store.proposeWriteDirect('mock_create_almanac_reminder', {
        target_date: alm.solar,
        activity: activity.value || '择日事项',
        verdict: asm.verdict,
        yi_summary: (alm.yi || []).slice(0, 6).join('、'),
        ji_summary: (alm.ji || []).slice(0, 6).join('、'),
        conflict_note: (asm.conflicts || []).map((c) => c.detail).join('；') || (asm.has_bazi_cross_check ? '未见明显本命冲突' : '未核对个人命盘'),
      });
      if (seq === querySeq) pendingReminder.value = proposal;
    } else if (pending?.status === 'pending') {
      if (action === 'confirm') {
        const res = await store.confirmDirectAction(pending);
        if (seq === querySeq && res) pendingReminder.value = { ...pending, status: 'confirmed', receipt: res.receipt };
      } else {
        await store.cancelDirectAction(pending);
        if (seq === querySeq) pendingReminder.value = { ...pending, status: 'cancelled' };
      }
    }
  } catch (error) {
    if (seq === querySeq) errorText.value = error.message || '提醒操作失败，请重试。';
  } finally {
    saving.value = false;
  }
}

function askAiAlmanac() {
  const a=result.value?.almanac;
  if(!a) return;
  const facts=[a.solar+' · '+a.zhixing+'日 · '+a.tianshen.name+' · 冲'+a.chong.desc+' 煞'+a.chong.sha,
    '宜 '+a.yi.join('、')+'，忌 '+a.ji.join('、'), result.value.assessment.verdict];
  const assessment=result.value.assessment;
  const hits=[...(assessment.matched_yi||[]),...(assessment.matched_ji||[])];
  if(activity.value) facts.push(hits.length ? '与'+activity.value+'相关的条目有'+hits.join('、') : '宜忌中未直接匹配「'+activity.value+'」。');
  for(const row of [...(assessment.conflicts||[]),...(assessment.vetoes||[])].slice(0,6)) {
    if(row.detail) facts.push(row.detail);
  }
  if(a.cast?.ben_gua) facts.push('本卦'+a.cast.ben_gua.name);
  emit('open-chat',a.solar+' 安排「'+activity.value+'」有哪些黄历讲究？',{title:a.solar+' · 择日',facts,keyword:'建除十二神',system:'huangli_folklore'});
}
</script>

<template>
  <div class="studio-page">
    <div class="studio-head">
      <div>
        <h2>黄历择日</h2>
      </div>
    </div>

    <form class="studio-form" @submit.prevent="runQuery">
      <div class="top-controls">
        <div class="field">
          <label for="almanac-date">日期</label>
          <div class="inline-row">
            <MomentField id="almanac-date" v-model="targetDate" label="日期" required />
            <button type="button" class="quick-day" @click="pickQuickDate(0)">今天</button>
            <button type="button" class="quick-day" @click="pickQuickDate(1)">明天</button>
            <button type="button" class="quick-day" @click="pickQuickDate(7)">下周今日</button>
          </div>
        </div>

        <div class="field">
          <label for="almanac-time">时刻（可选）</label>
          <MomentField id="almanac-time" v-model="targetTime" time label="时刻（可选）" />
        </div>

        <div class="field checks-col">
          <FluidToggle
            v-model="useSessionBazi"
            :disabled="!hasChart"
            :label="hasChart ? '结合当前命盘核查冲煞' : '结合命盘（请先排盘）'"
          />
          <FluidToggle
            v-if="!store.deviceMode"
            v-model="wantCastMeihua"
            :disabled="!targetTime"
            label="附梅花易数时间起卦（需选时刻）"
          />
        </div>

        <MagneticActionBtn
          type="submit"
          variant="gold"
          :state="loading ? 'loading' : 'idle'"
          loading-text="查询中…"
          :disabled="loading || saving"
          :magnetic="motionLevel === 'rich'"
          style="align-self: flex-end"
        >
          查询黄历
        </MagneticActionBtn>
      </div>

      <div class="act-row">
        <span class="act-lbl">活动</span>
        <button
          v-for="act in ACTIVITIES"
          :key="act"
          type="button"
          class="act-chip"
          :class="{ active: activity === act }"
          :aria-pressed="activity === act"
          @click="activity = act"
        >
          {{ act }}
        </button>
        <button
          type="button"
          class="scan-trigger-btn"
          :class="{ active: showScanner }"
          :disabled="scanning || !validDate"
          :aria-expanded="showScanner"
          @click="showScanner && scanResult ? (showScanner = false) : runScan30Days()"
        >
          <span>{{ scanning ? '计算中…' : showScanner ? '收起日历' : '查看未来 30 天' }}</span>
        </button>
      </div>
      <div v-if="errorText" class="err-banner" role="alert">{{ errorText }}</div>
    </form>

    <!-- 30-Day Auspicious Calendar Heatmap Scanner -->
    <section v-if="showScanner" class="panel-card scan-panel">
      <div class="scan-head">
        <div>
          <h3>未来 {{ scanResult?.days || 30 }} 天 · {{ activity }}</h3>
          <p v-if="scanResult">
            {{ scanResult.start_date }} 至 {{ scanResult.end_date }} · 优选吉日 <strong>{{ scanResult.auspicious_count }}</strong> 天 ·
            {{ scanResult.has_bazi_profile ? '已自动核验个人本命冲煞' : '通用黄历模式（排盘后自动排冲）' }}
          </p>
        </div>
        <button type="button" class="btn-outline sm" :disabled="scanning" @click="runScan30Days">
          {{ scanning ? '刷新中…' : '重新扫描' }}
        </button>
      </div>

      <div v-if="scanResult?.top_days?.length" class="scan-top-strip">
        <button
          v-for="(td, idx) in scanResult.top_days"
          :key="td.date"
          type="button"
          class="scan-top-card"
          :class="{ active: targetDate === td.date }"
          @click="selectScannedDay(td.date)"
        >
          <span class="stc-rank">优选 #{{ idx + 1 }}</span>
          <div class="stc-main">
            <strong>{{ td.date }} {{ td.weekday }}</strong>
            <span>{{ td.reason }}</span>
          </div>
          <span class="stc-score">{{ td.score }}分</span>
        </button>
      </div>

      <div v-if="scanResult?.calendar?.length" class="scan-grid">
        <button
          v-for="day in scanResult.calendar"
          :key="day.date"
          type="button"
          class="scan-tile"
          :aria-label="[day.date, day.weekday, day.verdict, day.score + '分'].join(' ')"
          :aria-pressed="targetDate === day.date"
          :class="[day.level, { selected: targetDate === day.date, conflict: day.has_bazi_conflict }]"
          :title="`${day.date} ${day.lunar_label} · ${day.verdict} (${day.score}分)`"
          @click="selectScannedDay(day.date)"
        >
          <div class="st-top">
            <span class="st-md">{{ day.short_md }}</span>
            <span class="st-wk">{{ day.weekday.replace('周', '') }}</span>
          </div>
          <strong class="st-gz">{{ day.zhixing }}日</strong>
          <div class="st-foot">
            <span class="st-sc">{{ day.score }}</span>
            <span v-if="day.has_bazi_conflict" class="st-chong">冲</span>
            <span v-else class="st-lv">{{ day.level === 'good' ? '吉' : day.level === 'bad' ? '慎' : '平' }}</span>
          </div>
        </button>
      </div>
    </section>

    <div v-if="result" class="result-stack">
      <!-- Summary Hero Tear-Calendar Card -->
      <section ref="heroCardEl" class="hero-card almanac-tear-card">
        <BorderBeam :active="motionLevel === 'rich'" :duration="9" color-from="#cfa962" color-via="#1b635c" />
        <div class="hero-left">
          <div class="solar-seal-row">
            <div class="solar-big">{{ result.almanac.solar }}</div>
            <span ref="sealEl" class="cinnabar-seal">{{ result.almanac.zhixing }}日</span>
          </div>
          <div class="lunar-line">
            农历 {{ result.almanac.lunar.label }}（{{ result.almanac.lunar.year_ganzhi }}年 · {{ result.almanac.lunar.month_ganzhi }}月 · {{ result.almanac.lunar.day_ganzhi }}日）
          </div>
          <div class="hero-facts">
            <span>建除：<strong>{{ result.almanac.zhixing }}日</strong></span>
            <span>值神：<strong>{{ result.almanac.tianshen.name }}</strong>（{{ result.almanac.tianshen.type }}·{{ result.almanac.tianshen.luck }}）</span>
            <span>冲煞：<strong>冲{{ result.almanac.chong.desc }}</strong> · 煞{{ result.almanac.chong.sha }}</span>
          </div>
        </div>

        <div class="hero-right">
          <div class="verdict-badge" role="status" :class="verdictClass">
            <span class="v-act">{{ activity }}倾向</span>
            <strong>{{ result.assessment.verdict }}</strong>
          </div>
          <div class="hero-actions">
            <button class="btn-solid sm" @click="askAiAlmanac">AI 典籍解读</button>
            <button v-if="store.deviceMode" type="button" class="btn-outline sm" @click="store.showSettingsModal = true">连接服务以起卦或保存提醒</button>
            <button v-else class="btn-outline sm" :disabled="saving || pendingReminder?.status === 'pending'" @click="changeReminder('propose')">存为择日提醒</button>
          </div>
        </div>
      </section>

      <p v-if="result.assessment?.matched_yi?.length || result.assessment?.matched_ji?.length" class="match-note">
        {{ activity }}对应的黄历条目
        <strong v-if="result.assessment.matched_yi?.length">宜 {{ result.assessment.matched_yi.join('、') }}</strong>
        <strong v-if="result.assessment.matched_ji?.length">忌 {{ result.assessment.matched_ji.join('、') }}</strong>
      </p>

      <!-- Two-Step Confirmation Card -->
      <div v-if="pendingReminder" class="confirm-banner" :class="pendingReminder.status">
        <div class="confirm-info">
          <strong>{{ pendingReminder.label }}</strong>
          <span>{{ pendingReminder.summary }}</span>
        </div>
        <div v-if="pendingReminder.status === 'pending'" class="confirm-btns" role="group" aria-label="确认保存择日提醒">
          <button class="btn-solid sm" :disabled="saving" @click="changeReminder('confirm')">确认保存</button>
          <button class="btn-outline sm" :disabled="saving" @click="changeReminder('cancel')">暂不保存</button>
        </div>
        <div v-else-if="pendingReminder.status === 'confirmed'" class="ok-text">
          {{ pendingReminder.receipt?.message }}
        </div>
        <div v-else class="muted-text">已取消保存</div>
      </div>

      <!-- Yi / Ji Columns -->
      <div class="yiji-grid">
        <section class="panel-card">
          <h3 class="yi-head">当日所宜</h3>
          <div class="term-wall">
            <span
              v-for="t in result.almanac.yi"
              :key="t"
              class="term-tag yi"
              :class="{ hit: result.assessment.matched_yi?.includes(t) }"
            >
              {{ t }}
            </span>
            <span v-if="!result.almanac.yi?.length" class="muted-text">无特别宜项</span>
          </div>
        </section>

        <section class="panel-card">
          <h3 class="ji-head">当日所忌</h3>
          <div class="term-wall">
            <span
              v-for="t in result.almanac.ji"
              :key="t"
              class="term-tag ji"
              :class="{ hit: result.assessment.matched_ji?.includes(t) }"
            >
              {{ t }}
            </span>
            <span v-if="!result.almanac.ji?.length" class="muted-text">无特别忌项</span>
          </div>
        </section>
      </div>

      <!-- Natal Conflict & Veto Check -->
      <section class="panel-card">
        <h3>本命冲突与警示核查</h3>
        <div v-if="result.assessment.vetoes?.length || result.assessment.conflicts?.length" class="alert-list">
          <div v-for="(v, i) in result.assessment.vetoes" :key="`v-${i}`" class="alert-item veto">
            <strong>{{ v.rule }}</strong>：{{ v.detail }}
          </div>
          <div v-for="(c, i) in result.assessment.conflicts" :key="`c-${i}`" class="alert-item">
            {{ c.detail }}
          </div>
        </div>
        <p v-else class="ok-note">
          {{
            result.assessment.has_bazi_cross_check
              ? '结合当前会话本命盘核对，当日未见明显正冲生肖或日支冲克，整体民俗参考偏向平稳。'
              : '未绑定个人命盘，当前仅展示通用黄历参考；排盘后可自动排查冲本命生肖。'
          }}
        </p>
      </section>

      <!-- Meihua Cast (when enabled with time) -->
      <section v-if="result.almanac.cast" class="panel-card">
        <div class="card-head">
          <h3>梅花易数时间起卦</h3>
          <span class="meta-pill">
            动爻：第 {{ result.almanac.cast.moving_yao }} 爻（{{ result.almanac.cast.moving_in }}）
          </span>
        </div>
        <div class="meihua-grid">
          <div class="mh-card">
            <span class="mh-lbl">本卦（事之初）</span>
            <strong>{{ result.almanac.cast.ben_gua?.name }}</strong>
            <span class="mh-sub">
              上{{ result.almanac.cast.upper_trigram?.name }}（{{ result.almanac.cast.upper_trigram?.wuxing }}） /
              下{{ result.almanac.cast.lower_trigram?.name }}（{{ result.almanac.cast.lower_trigram?.wuxing }}）
            </span>
          </div>
          <div class="mh-card">
            <span class="mh-lbl">互卦（事之中）</span>
            <strong>{{ result.almanac.cast.hu_gua?.name }}</strong>
            <span class="mh-sub">
              上{{ result.almanac.cast.hu_gua?.upper }} / 下{{ result.almanac.cast.hu_gua?.lower }}
            </span>
          </div>
          <div class="mh-card">
            <span class="mh-lbl">变卦（事之末）</span>
            <strong>{{ result.almanac.cast.bian_gua?.name }}</strong>
            <span class="mh-sub">
              上{{ result.almanac.cast.bian_gua?.upper }} / 下{{ result.almanac.cast.bian_gua?.lower }}
            </span>
          </div>
        </div>
        <div v-if="result.almanac.cast.ti_yong" class="tiyong-bar">
          <span>
            体卦：<strong>{{ result.almanac.cast.ti_yong.ti?.trigram }}（{{ result.almanac.cast.ti_yong.ti?.wuxing }}）</strong>
          </span>
          <span>
            用卦：<strong>{{ result.almanac.cast.ti_yong.yong?.trigram }}（{{ result.almanac.cast.ti_yong.yong?.wuxing }}）</strong>
          </span>
          <span>
            初势：<strong>{{ result.almanac.cast.ti_yong.ben?.relation }} · {{ result.almanac.cast.ti_yong.ben?.verdict }}</strong>
          </span>
          <span>
            终局：<strong>{{ result.almanac.cast.ti_yong.bian?.relation }} · {{ result.almanac.cast.ti_yong.bian?.verdict }}</strong>
          </span>
        </div>
      </section>

      <!-- 13 Shichen Bar -->
      <section class="panel-card">
        <div class="card-head">
          <h3>十三时辰吉凶一览</h3>
          <span class="meta-pill">绿色为黄道吉时</span>
        </div>
        <div class="shichen-grid">
          <div
            v-for="t in result.almanac.times"
            :key="t.index"
            class="sc-cell"
            :class="{ good: t.luck === '吉', active: result.almanac.current_shichen?.index === t.index }"
          >
            <div class="sc-top">
              <strong>{{ t.shichen_label }}</strong>
              <span class="sc-luck">{{ t.luck }}</span>
            </div>
            <div class="sc-range">{{ t.hour_range }}</div>
            <div class="sc-shen">{{ t.tianshen }} · 冲{{ t.chong_zodiac }}</div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.studio-page {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 36px;
  max-width: 1120px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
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

.studio-head {
  flex-shrink: 0;
}

.studio-form,
.panel-card,
.hero-card {
  position: relative;
  flex-shrink: 0;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 16px 20px;
}

.hero-card {
  overflow: hidden;
}

.solar-seal-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.cinnabar-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px 9px;
  border: 1.5px solid #ad3933;
  color: #ad3933;
  border-radius: 6px;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.08em;
  background: rgba(173, 57, 51, 0.06);
}

.studio-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.top-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 14px 18px;
  align-items: flex-start;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.field > label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-700);
}

.inline-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.moment-field {width:155px;max-width:100%}
.moment-field.is-time {width:125px}

.quick-day {
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  color: var(--ink-700);
  border-radius: 7px;
  padding: 6px 10px;
  font-size: 12px;
  cursor: pointer;
}

.quick-day:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
}

.checks-col {
  gap: 6px;
  padding-top: 16px;
}

.check-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--ink-700);
  cursor: pointer;
}

.act-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}

.act-lbl {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-500);
  margin-right: 4px;
}

.act-chip {
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 4px 12px;
  font-size: 12.5px;
  cursor: pointer;
}

.act-chip.active {
  background: var(--jade-700);
  border-color: var(--jade-700);
  color: #fff;
  font-weight: 600;
}

.err-banner {
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

.result-stack {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}

.solar-big {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  color: var(--jade-950);
  font-variant-numeric: tabular-nums;
}

.lunar-line {
  font-size: 14px;
  color: var(--ink-700);
  margin: 2px 0 8px;
}

.hero-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 13px;
  color: var(--ink-700);
}

.hero-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}

.verdict-badge {
  padding: 8px 16px;
  border-radius: 10px;
  text-align: center;
  min-width: 148px;
}

.verdict-badge.good {
  background: var(--jade-100);
  color: var(--jade-950);
}

.verdict-badge.caution {
  background: var(--amber-100);
  color: var(--amber-700);
}

.verdict-badge.bad {
  background: var(--red-100);
  color: var(--red-700);
}

.v-act {
  display: block;
  font-size: 11px;
  opacity: 0.8;
}

.verdict-badge strong {
  font-size: 17px;
}

.hero-actions {
  display: flex;
  gap: 8px;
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

.yiji-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.panel-card h3 {
  margin: 0 0 10px;
  font-size: 15px;
  color: var(--jade-950);
}

.yi-head {
  color: var(--jade-900) !important;
}

.ji-head {
  color: var(--red-700) !important;
}

.term-wall {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.term-tag {
  padding: 3px 10px;
  border-radius: 6px;
  font-size: 12.5px;
}

.term-tag.yi {
  background: var(--jade-50);
  color: var(--jade-900);
}

.term-tag.yi.hit {
  background: var(--jade-700);
  color: #fff;
  font-weight: 600;
}

.term-tag.ji {
  background: var(--red-100);
  color: var(--red-700);
}

.term-tag.ji.hit {
  background: var(--red-700);
  color: #fff;
  font-weight: 600;
}

.alert-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.alert-item {
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--amber-100);
  color: var(--amber-700);
  font-size: 13px;
}

.alert-item.veto {
  background: var(--red-100);
  color: var(--red-700);
}

.ok-note {
  margin: 0;
  font-size: 13px;
  color: var(--jade-900);
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.card-head h3 {
  margin: 0;
}

.meta-pill {
  font-size: 12px;
  color: var(--ink-500);
  background: var(--bg-subtle);
  padding: 2px 9px;
  border-radius: 999px;
}

.shichen-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(136px, 1fr));
  gap: 8px;
}

.sc-cell {
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 8px 10px;
  background: var(--bg-subtle);
  font-size: 12px;
}

.sc-cell.good {
  background: var(--jade-50);
  border-color: #c5ddd9;
}

.sc-cell.active {
  border-color: var(--jade-700);
  box-shadow: 0 0 0 1px var(--jade-700);
}

.sc-top {
  display: flex;
  justify-content: space-between;
  margin-bottom: 2px;
}

.sc-luck {
  font-weight: 700;
  color: var(--ink-500);
}

.sc-cell.good .sc-luck {
  color: var(--jade-700);
}

.sc-range {
  color: var(--ink-500);
  font-variant-numeric: tabular-nums;
}

.sc-shen {
  color: var(--ink-700);
  margin-top: 2px;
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

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-solid.sm,
.btn-outline.sm {
  padding: 6px 12px;
  font-size: 12.5px;
}

.meihua-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.mh-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.mh-lbl {
  font-size: 11.5px;
  color: var(--ink-400);
}

.mh-card strong {
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
}

.mh-sub {
  font-size: 12px;
  color: var(--ink-500);
}

.tiyong-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 18px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.22);
  font-size: 13px;
  color: var(--ink-700);
}

.tiyong-bar strong {
  color: var(--jade-950);
}

@media (max-width: 820px) {
  .studio-page {
    padding: 12px 12px 88px;
  }
  .studio-head h2 {
    font-size: 19px;
  }
  .studio-form,
  .panel-card,
  .hero-card {
    padding: 14px 12px;
  }
  .inline-row {
    flex-wrap: wrap;
  }
  .yiji-grid,
  .meihua-grid {
    grid-template-columns: 1fr;
  }
}

/* 30-Day Auspicious Calendar Scanner */
.scan-trigger-btn {
  margin-left: auto;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid rgba(207, 169, 98, 0.52);
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.14), rgba(207, 169, 98, 0.16));
  color: var(--jade-950);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
}

.scan-trigger-btn:hover,
.scan-trigger-btn.active {
  border-color: var(--gold-500);
  box-shadow: 0 3px 12px rgba(207, 169, 98, 0.22);
}

.scan-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex-shrink: 0;
}

.scan-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.scan-head h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
}

.scan-head p {
  margin: 4px 0 0;
  font-size: 12.5px;
  color: var(--ink-500);
}

.scan-top-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.scan-top-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgba(207, 169, 98, 0.42);
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.1), rgba(207, 169, 98, 0.08));
  cursor: pointer;
  text-align: left;
  color: var(--ink-900);
  transition: transform 0.15s ease, border-color 0.15s ease;
}

.scan-top-card:hover,
.scan-top-card.active {
  transform: translateY(-1px);
  border-color: var(--gold-500);
}

.stc-rank {
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--jade-900);
  color: #f3e0ae;
  flex-shrink: 0;
}

.stc-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stc-main strong {
  font-size: 13px;
  color: var(--jade-950);
}

.stc-main span {
  font-size: 11px;
  color: var(--ink-500);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stc-score {
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--gold-500);
  flex-shrink: 0;
}

.scan-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 7px;
}

.scan-tile {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 8px 9px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  cursor: pointer;
  text-align: left;
  transition: transform 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
}

.scan-tile.good {
  background: rgba(27, 99, 92, 0.12);
  border-color: rgba(59, 176, 164, 0.36);
}

.scan-tile.bad {
  background: rgba(196, 81, 63, 0.09);
  border-color: rgba(196, 81, 63, 0.28);
}

.scan-tile.selected {
  border-color: var(--gold-500);
  box-shadow: 0 0 0 2px rgba(207, 169, 98, 0.28);
}

.scan-tile:hover {
  transform: translateY(-1px);
}

.st-top,
.st-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 10.5px;
  color: var(--ink-500);
}

.st-gz {
  font-family: var(--font-serif);
  font-size: 13px;
  color: var(--ink-900);
}

.st-sc {
  font-family: var(--font-mono);
  font-weight: 600;
}

.st-lv {
  font-weight: 700;
  color: var(--jade-700);
}

.scan-tile.bad .st-lv,
.st-chong {
  font-weight: 700;
  color: var(--cinnabar-600);
}

@media (max-width: 900px) {
  .scan-top-strip {
    grid-template-columns: 1fr;
  }
  .scan-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .scan-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
.match-note { font-size: 14px; color: var(--ink-700); margin: 0; }
.match-note strong { margin-inline-start: 6px; }
.studio-page :is(input,button):focus-visible { outline: 2px solid var(--jade-700); outline-offset: 3px; }
@media (max-width: 600px) {
  .top-controls, .hero-actions, .hero-card, .scan-head, .confirm-banner { flex-wrap: wrap; }
  .top-controls .field, .hero-left, .hero-right { flex: 1 1 100%; min-width: 0; }
  .ctrl-input { max-width: 100%; min-width: 0; min-height: 40px; }
  .act-chip, .quick-day, .scan-trigger-btn, .hero-actions button { min-height: 38px; }
  .hero-right { align-items: flex-start; }
  .solar-big { font-size: clamp(22px, 7vw, 30px); }
  .scan-tile { min-width: 0; }
}
</style>
