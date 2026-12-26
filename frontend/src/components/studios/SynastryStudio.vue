<script setup>
import MomentField from '../common/MomentField.vue';
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import { storeToRefs } from 'pinia';
import NumberFlow from '@number-flow/vue';
import { useAgentStore } from '../../stores/agent.js';
import { calcLocalBaziQuick } from '../../engine/localBaziEngine.js';
import { charStyle, splitPillar } from '../../utils/wuxing.js';
import { buildSynastryPsychology } from '../../utils/psychology.js';
import ShareCardModal from '../visuals/ShareCardModal.vue';
import CityPicker from '../common/CityPicker.vue';
import SynastryGravityChart from '../visuals/SynastryGravityChart.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import MagneticActionBtn from '../vfx/MagneticActionBtn.vue';
import MagicBentoGroup from '../vfx/MagicBentoGroup.vue';
import { burstGoldDust } from '../../utils/vfx/celebrate.js';
import { playBronzeBell, playGuqinPluck } from '../../utils/vfx/soundscape.js';

const emit = defineEmits(['open-chat']);
const store = useAgentStore();
const { mockDb, sessionSummary, theme, motionLevel } = storeToRefs(store);

const relationType = ref('love');
const RELATIONS = [
  { key: 'love', label: '恋爱情感' },
  { key: 'marriage', label: '伴侣婚姻' },
  { key: 'friendship', label: '知己友情' },
  { key: 'business', label: '事业合作' },
];

const savedProfiles = computed(() => [
  ...store.appProfiles.map((p) => ({ ...p, key: 'saved-' + p.id })),
  ...mockDb.value.profiles.map((p) => ({ ...p, key: 'mock-' + p.id })),
]);

function toPerson(row, fallback) {
  // Full-service summaries already expose a converted solar date. Saved rows retain their input calendar.
  const solar = row?.calendar === 'lunar' && row?.key
    ? calcLocalBaziQuick(row).solar : row?.birth_date;
  return {
    name: row?.name || row?.label || fallback,
    calendar: 'solar',
    birth_date: solar || '',
    birth_time: row?.birth_time || '',
    gender: ['女', 'female'].includes(row?.gender) ? 'female' : ['男', 'male'].includes(row?.gender) ? 'male' : '',
    birth_place: row?.birth_place || '',
  };
}

const personA = ref(toPerson(sessionSummary.value?.profile, '我'));
const personB = ref(toPerson(null, '对方'));
const editing = ref(true);
let requestSeq = 0;
const loading = ref(false);
const errorText = ref('');
const result = ref(null);
const showShare = ref(false);
const shareData = ref(null);
const copiedScriptIdx = ref(-1);
const synPsych = computed(() => buildSynastryPsychology(result.value));

async function copyNvcScript(text, idx) {
  try {
    await navigator.clipboard.writeText(text);
    copiedScriptIdx.value = idx;
    playGuqinPluck(3);
    setTimeout(() => {
      if (copiedScriptIdx.value === idx) copiedScriptIdx.value = -1;
    }, 1800);
  } catch {
    /* ignore */
  }
}

function fillFromSaved(side, event) {
  const row = savedProfiles.value.find((p) => p.key === event.target.value);
  event.target.value = '';
  if (!row) return;
  try {
    if (side === 'a') personA.value = toPerson(row, '我');
    else personB.value = toPerson(row, '对方');
  } catch {
    errorText.value = '无法转换这份档案的出生日期，请核对农历和闰月。';
  }
}

watch(() => JSON.stringify([store.selectedId, sessionSummary.value?.profile]), () => {
  personA.value = toPerson(sessionSummary.value?.profile, '我');
});

watch([relationType, personA, personB], () => {
  ++requestSeq;
  loading.value = false;
  result.value = null;
  showShare.value = false;
  errorText.value = '';
  editing.value = true;
}, { deep: true });
watch(() => store.activeView, (view) => {
  if (view !== 'synastry') {
    ++requestSeq;
    loading.value = false;
    showShare.value = false;
  }
});
onBeforeUnmount(() => { ++requestSeq; });

function pillarColsFor(bazi) {
  if (!bazi) return [];
  return [
    { label: '年', ...splitPillar(bazi.year) },
    { label: '月', ...splitPillar(bazi.month) },
    { label: '日', ...splitPillar(bazi.day) },
    { label: '时', ...splitPillar(bazi.time) },
  ];
}

const ringCirc = 2 * Math.PI * 42;
const ringDashOffset = computed(() => ringCirc * (1 - (result.value?.overall_score || 0) / 100));

async function runSynastry() {
  if (loading.value || store.deviceMode) return;
  const seq = ++requestSeq;
  result.value = null;
  errorText.value = '';
  loading.value = true;
  try {
    const data = await store.calcSynastryDirect({
      person_a: { ...personA.value, gender: personA.value.gender || null },
      person_b: { ...personB.value, gender: personB.value.gender || null },
      relation_type: relationType.value,
    });
    if (seq !== requestSeq) return;
    result.value = data;
    editing.value = false;
    playBronzeBell();
    if (motionLevel.value === 'rich' && (result.value?.overall_score || 0) >= 82) {
      burstGoldDust({ motionLevel: motionLevel.value, intensity: 'medium', origin: { x: 0.5, y: 0.45 } });
    }
  } catch (err) {
    if (seq === requestSeq) errorText.value = err.message || '合盘推演失败，请核对双方生辰。';
  } finally {
    if (seq === requestSeq) loading.value = false;
  }
}

function askAiSynastry() {
  if (!result.value) return;
  const r = result.value;
  const facts = [r.person_a,r.person_b].map((p,i)=>(i?'乙方':'甲方')+' · '+Object.values(p.bazi).filter(Boolean).join(' ')+'，太阳'+p.astro_summary.sun_sign+'，月亮'+p.astro_summary.moon_sign);
  facts.push(...r.bazi_highlights.map(h=>h.title+' · '+h.detail),
    ...[...r.astro_harmony_aspects,...r.astro_tension_aspects].slice(0,6).map(a=>'甲方'+a.planet_a+' '+a.aspect+' 乙方'+a.planet_b));
  emit('open-chat','从'+r.relation_label+'的角度，双方有哪些可以磨合的地方？',{title:'双人合盘 · '+r.relation_label, facts});
}

function openShare() {
  if (!result.value) return;
  const r = result.value;
  const sp = synPsych.value;
  shareData.value = {
    filename: 'suanmin-pair',
    posterTheme: 'ink-gold',
    dateLabel: '双人对照',
    headline: sp?.metaphor || '双人合盘',
    subtitle: '太阳' + r.person_a.astro_summary.sun_sign + ' × 太阳' + r.person_b.astro_summary.sun_sign,
    score: r.overall_score,
    body: sp?.metaphorDesc || '一次相互倾听的练习',
    bulletsTitle: '可以一起讨论',
    bullets: ['最近哪件事让你感到被理解？','有哪些期待可以直接说出来？'],
  };
  showShare.value = true;
}
</script>

<template>
  <div class="syn-page">
    <div class="syn-inner">
      <header class="syn-head">
        <h2>双人合盘</h2>
        <button v-if="result" type="button" class="btn-outline" :aria-expanded="editing" @click="editing = !editing">{{ editing ? '收起资料' : '编辑资料' }}</button>
      </header>

      <section v-if="store.deviceMode" class="panel-card service-required">
        <h3>双人合盘需要完整服务</h3>
        <p>切换模式后再填写资料。点击计算时会向服务端发送双方的出生信息。</p>
        <button type="button" class="btn-solid" @click="store.showSettingsModal = true">打开连接设置</button>
      </section>
      <form v-else-if="editing" class="syn-form" @submit.prevent="runSynastry">
        <div class="rel-row">
          <span class="rel-lbl">关系场景</span>
          <div class="rel-pills">
            <button
              v-for="rel in RELATIONS"
              :key="rel.key"
              type="button"
              class="rel-pill"
              :aria-pressed="relationType === rel.key"
              :class="{ active: relationType === rel.key }"
              @click="relationType = rel.key"
            >
              {{ rel.label }}
            </button>
          </div>
        </div>

        <div class="dual-inputs">
          <!-- Person A -->
          <div class="person-box">
            <div class="pb-head">
              <strong>甲方档案</strong>
              <select
                v-if="savedProfiles.length"
                class="pick-saved"
                aria-label="选择甲方档案"
                @change="fillFromSaved('a', $event)"
              >
                <option value="">从已存命盘快速填入…</option>
                <option v-for="p in savedProfiles" :key="p.key" :value="p.key">{{ p.name || p.label }}</option>
              </select>
            </div>
            <div class="pb-grid">
              <div class="field">
                <label for="personA-name">称呼</label>
                <input id="personA-name" v-model="personA.name" aria-label="甲方称呼" class="ctrl-input" />
              </div>
              <div class="field">
                <label for="personA-gender">性别</label>
                <select id="personA-gender" v-model="personA.gender" aria-label="甲方性别" class="ctrl-input">
                  <option value="">未填写</option>
                  <option value="male">男</option>
                  <option value="female">女</option>
                </select>
              </div>
              <div class="field">
                <label for="personA-birth_date">公历出生日</label>
                <MomentField id="personA-birth_date" v-model="personA.birth_date" label="甲方公历出生日" max="2098-12-31" required />
              </div>
              <div class="field">
                <label for="personA-birth_time">出生时刻</label>
                <MomentField id="personA-birth_time" v-model="personA.birth_time" label="甲方出生时刻" time />
              </div>
              <div class="field span-2">
                <label>出生城市</label>
                <CityPicker aria-label="甲方出生城市" v-model="personA.birth_place" placeholder="选择甲方出生城市" />
              </div>
            </div>
          </div>

          <!-- Person B -->
          <div class="person-box">
            <div class="pb-head">
              <strong>乙方档案</strong>
              <select
                v-if="savedProfiles.length"
                class="pick-saved"
                aria-label="选择乙方档案"
                @change="fillFromSaved('b', $event)"
              >
                <option value="">从已存命盘快速填入…</option>
                <option v-for="p in savedProfiles" :key="p.key" :value="p.key">{{ p.name || p.label }}</option>
              </select>
            </div>
            <div class="pb-grid">
              <div class="field">
                <label for="personB-name">称呼</label>
                <input id="personB-name" v-model="personB.name" aria-label="乙方称呼" class="ctrl-input" />
              </div>
              <div class="field">
                <label for="personB-gender">性别</label>
                <select id="personB-gender" v-model="personB.gender" aria-label="乙方性别" class="ctrl-input">
                  <option value="">未填写</option>
                  <option value="male">男</option>
                  <option value="female">女</option>
                </select>
              </div>
              <div class="field">
                <label for="personB-birth_date">公历出生日</label>
                <MomentField id="personB-birth_date" v-model="personB.birth_date" label="乙方公历出生日" max="2098-12-31" required />
              </div>
              <div class="field">
                <label for="personB-birth_time">出生时刻</label>
                <MomentField id="personB-birth_time" v-model="personB.birth_time" label="乙方出生时刻" time />
              </div>
              <div class="field span-2">
                <label>出生城市</label>
                <CityPicker aria-label="乙方出生城市" v-model="personB.birth_place" placeholder="选择乙方出生城市" />
              </div>
            </div>
          </div>
        </div>

        <div v-if="errorText" role="alert" class="err-box">{{ errorText }}</div>

        <p class="privacy-note">计算时会向服务端发送双方资料，请先征得对方同意。</p>
        <div class="form-submit-row">
          <MagneticActionBtn
            type="submit"
            variant="gold"
            :state="loading ? 'loading' : 'idle'"
            loading-text="正在计算双盘相位与合参…"
            :disabled="loading"
            :magnetic="motionLevel === 'rich'"
          >
            计算合盘
          </MagneticActionBtn>
        </div>
      </form>

      <!-- Synastry Results -->
      <div v-if="result" class="syn-results">
        <!-- Hero Resonance & 4 Dimensions -->
        <section class="panel-card syn-hero-card">
          <BorderBeam :active="motionLevel === 'rich'" :duration="7.5" color-from="#28867c" color-via="#cfa962" />
          <h3 class="result-heading" role="status">{{ result.person_a.name }} 与 {{ result.person_b.name }} · {{ result.relation_label }}</h3>
          <p class="privacy-note">评分来自传统规则，不能预测关系结果。</p>
          <div class="syn-hero-grid">
            <div class="syn-gauge-wrap">
              <svg viewBox="0 0 112 112" width="112" height="112">
                <circle cx="56" cy="56" r="42" fill="none" stroke="var(--border-hairline)" stroke-width="8" />
                <circle
                  cx="56"
                  cy="56"
                  r="42"
                  fill="none"
                  stroke="#1b635c"
                  stroke-width="8"
                  stroke-linecap="round"
                  :stroke-dasharray="ringCirc"
                  :stroke-dashoffset="ringDashOffset"
                  transform="rotate(-90 56 56)"
                />
              </svg>
              <div class="syn-score-center">
                <strong><NumberFlow :value="result.overall_score" /></strong>
                <span>规则评分</span>
              </div>
            </div>

            <div class="dim-bars">
              <div v-for="d in result.dimensions" :key="d.label" class="dim-row">
                <div class="dim-head">
                  <strong>{{ d.label }}</strong>
                  <span class="dim-desc">{{ d.desc }}</span>
                  <span class="dim-val">{{ d.score }}</span>
                </div>
                <div class="dim-track">
                  <div class="dim-fill" :style="{ width: `${d.score}%` }" />
                </div>
              </div>
            </div>
          </div>

          <div class="action-bar">
            <button type="button" class="btn-solid" @click="askAiSynastry">AI 深度合盘解读</button>
            <button type="button" class="btn-outline" @click="openShare">生成合盘分享长图</button>
          </div>
        </section>

        <!-- Dual-Star Gravity Network (ECharts) -->
        <SynastryGravityChart :result="result" :theme="theme" />

        <!-- Dyadic Metaphor + NVC Attachment Conflict Translator -->
        <section v-if="synPsych" class="panel-card nvc-panel">
          <div class="nvc-head">
            <div>
              <span class="nvc-kicker">双星关系隐喻 · 依恋心理与非暴力沟通解码</span>
              <h3 class="nvc-metaphor">{{ synPsych.metaphor }}</h3>
              <p class="nvc-desc">{{ synPsych.metaphorDesc }}</p>
            </div>
            <button type="button" class="btn-outline sm" @click="openShare">生成双星引力海报</button>
          </div>

          <MagicBentoGroup class="nvc-grid" :disabled="motionLevel !== 'rich'">
            <article v-for="(tr, idx) in synPsych.translators" :key="idx" class="nvc-card">
              <div class="nvc-scene">{{ tr.scene }}</div>
              <div class="nvc-cue">{{ tr.astroCue }}</div>
              <div class="nvc-subtext">
                <span>潜台词翻译：</span>{{ tr.subtext }}
              </div>
              <div class="nvc-script-box">
                <div class="nvc-script-top">
                  <span>推荐破冰话术</span>
                  <button type="button" class="nvc-copy-btn" @click="copyNvcScript(tr.script, idx)">
                    {{ copiedScriptIdx === idx ? '已复制 ✓' : '复制话术' }}
                  </button>
                </div>
                <p>{{ tr.script }}</p>
              </div>
            </article>
          </MagicBentoGroup>
        </section>

        <!-- Dual Vertical Pillars Comparison -->
        <div class="dual-chart-strip">
          <section class="panel-card">
            <div class="dc-head">
              <strong>{{ result.person_a.name }}</strong>
              <span class="dc-meta">
                太阳{{ result.person_a.astro_summary.sun_sign }} · 月亮{{ result.person_a.astro_summary.moon_sign }}
              </span>
            </div>
            <div class="v-pillars">
              <div v-for="col in pillarColsFor(result.person_a.bazi)" :key="col.label" class="vp-box">
                <span class="vp-l">{{ col.label }}</span>
                <span class="vp-c" :style="charStyle(col.gan)">{{ col.gan }}</span>
                <span class="vp-c" :style="charStyle(col.zhi)">{{ col.zhi }}</span>
              </div>
            </div>
          </section>

          <section class="panel-card">
            <div class="dc-head">
              <strong>{{ result.person_b.name }}</strong>
              <span class="dc-meta">
                太阳{{ result.person_b.astro_summary.sun_sign }} · 月亮{{ result.person_b.astro_summary.moon_sign }}
              </span>
            </div>
            <div class="v-pillars">
              <div v-for="col in pillarColsFor(result.person_b.bazi)" :key="col.label" class="vp-box">
                <span class="vp-l">{{ col.label }}</span>
                <span class="vp-c" :style="charStyle(col.gan)">{{ col.gan }}</span>
                <span class="vp-c" :style="charStyle(col.zhi)">{{ col.zhi }}</span>
              </div>
            </div>
          </section>
        </div>

        <!-- Bazi Cross Highlights -->
        <section class="panel-card">
          <h3>八字干支合参与五行互补</h3>
          <div class="hl-list">
            <div v-for="(h, idx) in result.bazi_highlights" :key="idx" class="hl-item" :class="h.kind">
              <strong>{{ h.title }}</strong>
              <p>{{ h.detail }}</p>
            </div>
          </div>
          <div class="comp-bar">
            <strong>五行互补观察：</strong>{{ result.complement_notes.join('；') }}。
          </div>
        </section>

        <!-- Western Astrology Synastry Aspects -->
        <section class="panel-card">
          <h3>西洋占星比较盘（Synastry）重点相位</h3>
          <div class="asp-cols">
            <div>
              <div class="asp-col-title harmony">和谐共鸣相位（{{ result.astro_harmony_aspects.length }}）</div>
              <div class="asp-list">
                <div v-for="(a, i) in result.astro_harmony_aspects" :key="i" class="asp-chip harmony">
                  <span>{{ result.person_a.name }}{{ a.planet_a }} {{ a.aspect }} {{ result.person_b.name }}{{ a.planet_b }}</span>
                  <span class="orb">容许度 {{ a.orb }}°</span>
                </div>
                <span v-if="!result.astro_harmony_aspects.length" class="muted">暂无紧密和谐主相位</span>
              </div>
            </div>
            <div>
              <div class="asp-col-title tension">磨合张力相位（{{ result.astro_tension_aspects.length }}）</div>
              <div class="asp-list">
                <div v-for="(a, i) in result.astro_tension_aspects" :key="i" class="asp-chip tension">
                  <span>{{ result.person_a.name }}{{ a.planet_a }} {{ a.aspect }} {{ result.person_b.name }}{{ a.planet_b }}</span>
                  <span class="orb">容许度 {{ a.orb }}°</span>
                </div>
                <span v-if="!result.astro_tension_aspects.length" class="muted">暂无紧密冲突主相位</span>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>

    <ShareCardModal :open="showShare" :card-data="shareData" @close="showShare = false" />
  </div>
</template>

<style scoped>
.syn-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px 40px;
}

.syn-inner {
  max-width: 1020px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.syn-head h2 {
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 22px;
  color: var(--jade-950);
}

.syn-head p {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-500);
}

.syn-form,
.panel-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.syn-hero-card {
  position: relative;
  overflow: hidden;
  background: var(--tint-synastry-bg);
  border-color: var(--tint-synastry-border);
}

.rel-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.rel-lbl {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-700);
}

.rel-pills {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.rel-pill {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.rel-pill.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.dual-inputs,
.dual-chart-strip,
.asp-cols {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.person-box {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pb-head,
.dc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pick-saved {
  font-size: 12px;
  padding: 4px 8px;
  border-radius: 8px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
}

.pb-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.field.span-2 {
  grid-column: span 2;
}

.field label {
  font-size: 12px;
  color: var(--ink-500);
}

.ctrl-input {
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-900);
  font-size: 13px;
}

.err-box {
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

.form-submit-row,
.action-bar {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.syn-results {
  display: flex;
  flex-direction: column;
  gap: 16px;
  animation: fade-rise 0.25s var(--ease-spring);
}

.syn-hero-grid {
  display: flex;
  align-items: center;
  gap: 24px;
  flex-wrap: wrap;
}

/* Dyadic Metaphor & NVC Conflict Translator */
.nvc-panel {
  gap: 14px;
}

.nvc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.nvc-kicker {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--amber-700);
  letter-spacing: 0.04em;
}

.nvc-metaphor {
  margin: 4px 0 6px;
  font-family: var(--font-serif);
  font-size: 22px;
  color: var(--jade-950);
}

.nvc-desc {
  margin: 0;
  font-size: 13px;
  color: var(--ink-500);
  max-width: 660px;
}

.nvc-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.nvc-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 13px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.nvc-scene {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--jade-950);
}

.nvc-cue {
  font-size: 11px;
  font-weight: 600;
  color: var(--jade-700);
  background: var(--jade-100);
  align-self: flex-start;
  padding: 2px 8px;
  border-radius: 999px;
}

.nvc-subtext {
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-700);
}

.nvc-subtext span {
  font-weight: 700;
  color: var(--amber-700);
}

.nvc-script-box {
  margin-top: auto;
  background: var(--bg-surface);
  border: 1px solid rgba(207, 169, 98, 0.34);
  border-radius: 10px;
  padding: 9px 10px;
}

.nvc-script-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  color: var(--jade-700);
  margin-bottom: 4px;
}

.nvc-copy-btn {
  border: none;
  background: var(--jade-100);
  color: var(--jade-950);
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}

.nvc-script-box p {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-700);
}

@media (max-width: 900px) {
  .nvc-grid {
    grid-template-columns: 1fr;
  }
}

.syn-gauge-wrap {
  position: relative;
  width: 112px;
  height: 112px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.syn-score-center {
  position: absolute;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.syn-score-center strong {
  font-size: 28px;
  line-height: 1;
  color: var(--jade-950);
}

.syn-score-center span {
  font-size: 11px;
  color: var(--ink-500);
  margin-top: 2px;
}

.dim-bars {
  flex: 1;
  min-width: 240px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dim-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 13px;
  margin-bottom: 4px;
}

.dim-desc {
  font-size: 11.5px;
  color: var(--ink-500);
}

.dim-val {
  margin-left: auto;
  font-weight: 700;
  color: var(--jade-900);
}

.dim-track {
  height: 7px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.dim-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #1b635c, #2f8a7e);
  transition: width 0.55s var(--ease-spring);
}

.dc-meta {
  font-size: 12.5px;
  color: var(--ink-500);
}

.v-pillars {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.vp-box {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 8px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.vp-l {
  font-size: 11px;
  color: var(--ink-400);
}

.vp-c {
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

.panel-card h3 {
  margin: 0;
  font-size: 15px;
  color: var(--jade-950);
}

.hl-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.hl-item {
  padding: 12px 14px;
  border-radius: 11px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
}

.hl-item.harmony {
  background: var(--jade-50);
  border-color: rgba(27, 99, 92, 0.28);
}

.hl-item.tension {
  background: var(--amber-100);
  border-color: rgba(147, 102, 33, 0.25);
}

.hl-item strong {
  font-size: 13.5px;
  color: var(--ink-900);
}

.hl-item p {
  margin: 5px 0 0;
  font-size: 12.5px;
  color: var(--ink-700);
  line-height: 1.55;
}

.comp-bar {
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--bg-subtle);
  font-size: 13px;
  color: var(--ink-700);
}

.asp-col-title {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 8px;
}

.asp-col-title.harmony {
  color: var(--jade-700);
}

.asp-col-title.tension {
  color: var(--red-700);
}

.asp-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.asp-chip {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 7px 11px;
  border-radius: 9px;
  font-size: 12.5px;
}

.asp-chip.harmony {
  background: var(--jade-50);
  color: var(--jade-950);
}

.asp-chip.tension {
  background: var(--red-100);
  color: var(--red-700);
}

.orb {
  font-size: 11.5px;
  opacity: 0.75;
}

.muted {
  font-size: 12.5px;
  color: var(--ink-400);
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
}

.btn-solid:hover:not(:disabled) {
  background: var(--jade-700);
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

@media (max-width: 820px) {
  .syn-page {
    padding: 12px 12px 88px;
  }
  .syn-head h2 {
    font-size: 19px;
  }
  .syn-form,
  .panel-card {
    padding: 14px 12px;
  }
  .dual-inputs,
  .dual-chart-strip,
  .asp-cols,
  .hl-list {
    grid-template-columns: 1fr;
  }
}
.syn-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.syn-page :is(input,button,select):focus-visible { outline: 2px solid var(--jade-700); outline-offset: 3px; }
.result-heading, .service-required h3 { margin: 0 0 6px; overflow-wrap: anywhere; color: var(--jade-950); }
.privacy-note, .service-required p { margin: 0 0 12px; color: var(--ink-700); font-size: 13px; line-height: 1.55; }
@media (max-width: 600px) {
  .pb-head, .rel-pills, .syn-hero-grid, .action-bar, .dim-head { flex-wrap: wrap; }
  .syn-form .pb-grid { grid-template-columns: minmax(0, 1fr); }
  .syn-form .field.span-2 { grid-column: auto; }
  .person-box, .dim-bars, .pick-saved, .syn-form .field { min-width: 0; max-width: 100%; }
  .dim-desc { order: 1; flex-basis: 100%; }
  .rel-pill, .ctrl-input, .pick-saved { min-height: 40px; }
}
</style>
