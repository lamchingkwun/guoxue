<script setup>
import { ref, computed, watch, onMounted } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { charColor } from '../../utils/wuxing.js';

const emit = defineEmits(['open-chat', 'open-natal']);
const store = useAgentStore();
const { sessionSummary, appProfiles } = storeToRefs(store);

const targetYear = ref(new Date().getFullYear());
const targetDate = ref(new Date().toISOString().slice(0, 10));
const includeSolarArc = ref(false);
const selectedProfileId = ref('');

const loading = ref(false);
const errorText = ref('');
const result = ref(null);
const inspectedDayunIdx = ref(null);

const hasChart = computed(() => Boolean(sessionSummary.value?.has_profile));

const inspectedDayun = computed(() => {
  const list = result.value?.bazi_fortune?.dayun_list || [];
  if (!list.length) return null;
  if (inspectedDayunIdx.value !== null) {
    const found = list.find((d) => d.index === inspectedDayunIdx.value);
    if (found) return found;
  }
  return result.value?.bazi_fortune?.active_dayun || list[0];
});

watch(targetYear, (y) => {
  if (y >= 1900 && y <= 2098 && targetDate.value) {
    targetDate.value = `${y}${targetDate.value.slice(4)}`;
  }
});

async function onSwitchSavedProfile() {
  if (!selectedProfileId.value) return;
  await store.activateAppProfile(selectedProfileId.value);
  await runFortune();
}

async function runFortune() {
  if (!hasChart.value) return;
  errorText.value = '';
  loading.value = true;
  try {
    const data = await store.calcFortuneDirect({
      target_year: Number(targetYear.value),
      target_date: targetDate.value,
      include_solar_arc: includeSolarArc.value,
    });
    result.value = data;
    inspectedDayunIdx.value = data?.bazi_fortune?.active_dayun?.index ?? data?.bazi_fortune?.dayun_list?.[0]?.index ?? null;
  } catch (err) {
    errorText.value = err.message || '推演失败，请确认本命盘已排完（大运需填写性别）。';
  } finally {
    loading.value = false;
  }
}

function selectDayunCard(dy) {
  inspectedDayunIdx.value = dy.index;
  if (targetYear.value < dy.start_year || targetYear.value > dy.end_year) {
    targetYear.value = dy.start_year;
    runFortune();
  }
}

function askAiFortune() {
  const sa = includeSolarArc.value ? '及太阳弧推运' : '';
  emit(
    'open-chat',
    `结合当前会话已核验的本命盘，请帮我用通俗易懂的话深度解读 ${targetYear.value} 年（行运参考日 ${targetDate.value}）的八字大运流年与占星行运${sa}走势，并标明典籍出处。`,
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
        <h2>大运与行运推演台</h2>
        <p>基于已核验本命盘同步推演十年大运、流年四维建议与西洋行运相位，页内直接呈现详尽白话解读。</p>
      </div>
    </div>

    <!-- Precondition Guard when no natal chart exists -->
    <div v-if="!hasChart" class="empty-card">
      <h3>尚未载入本命盘</h3>
      <p>推算八字大运顺逆与西洋占星行运前，请先从已存档案导入或前往三盘对照台排盘。</p>
      <div class="empty-acts">
        <select
          v-if="appProfiles.length"
          v-model="selectedProfileId"
          class="ctrl-input"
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
      <!-- Active Natal Banner + Target Controls -->
      <form class="studio-form" @submit.prevent="runFortune">
        <div class="natal-banner">
          <div class="natal-info">
            <span class="badge-tag">当前生效命盘</span>
            <strong>
              {{ sessionSummary.profile.birth_date }} {{ sessionSummary.profile.birth_time || '时辰未知' }}
              <span v-if="sessionSummary.profile.gender">· {{ sessionSummary.profile.gender }}</span>
              <span v-if="sessionSummary.profile.birth_place">· {{ sessionSummary.profile.birth_place }}</span>
            </strong>
            <span v-if="sessionSummary.bazi_summary" class="pillars-inline">
              {{ sessionSummary.bazi_summary.pillars.year }} {{ sessionSummary.bazi_summary.pillars.month }} {{ sessionSummary.bazi_summary.pillars.day }} {{ sessionSummary.bazi_summary.pillars.time || '未知' }}
            </span>
          </div>
          <div class="banner-tools">
            <select
              v-if="appProfiles.length"
              v-model="selectedProfileId"
              class="ctrl-input sm"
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

        <div class="controls-row">
          <div class="field">
            <label>流年年份</label>
            <input v-model.number="targetYear" type="number" min="1900" max="2098" class="ctrl-input" />
          </div>
          <div class="field">
            <label>行运目标日期</label>
            <input v-model="targetDate" type="date" class="ctrl-input" />
          </div>
          <label class="check-inline" style="margin-top: 22px">
            <input v-model="includeSolarArc" type="checkbox" />
            <span>叠加太阳弧推运</span>
          </label>
          <button class="btn-solid" style="margin-top: 18px" type="submit" :disabled="loading">
            {{ loading ? '推演中…' : '推演运势' }}
          </button>
        </div>
        <div v-if="errorText" class="err-banner">{{ errorText }}</div>
      </form>

      <div v-if="result" class="result-stack">
        <!-- 1. Executive Plain-Language Summary Banner -->
        <section v-if="result.bazi_fortune?.interpretation" class="hero-summary-card">
          <div class="hsc-top">
            <div>
              <span class="hsc-kicker">{{ result.bazi_fortune.target_year }} 年度运势白话总览</span>
              <h3>
                流年 {{ result.bazi_fortune.liunian.ganzhi }}（{{ result.bazi_fortune.liunian.ten_god }}）
                · {{ result.bazi_fortune.liunian.theme }}
              </h3>
            </div>
            <button class="btn-outline sm" @click="askAiFortune">向 AI 延伸追问 →</button>
          </div>
          <p class="hsc-overview">{{ result.bazi_fortune.interpretation.overview }}</p>
          <p class="hsc-sub">{{ result.bazi_fortune.interpretation.liunian_plain }}</p>
        </section>

        <!-- 2. Interactive 8-Decade Dayun Timeline + Detailed Decade Inspector -->
        <section v-if="result.bazi_fortune" class="panel-card">
          <div class="card-head">
            <h3>八字十年大运时间轴（点击任意一步查看详情）</h3>
            <span class="meta-pill">
              {{ result.bazi_fortune.direction }} · {{ result.bazi_fortune.start_age_detail }}（起运 {{ result.bazi_fortune.start_solar }}）
            </span>
          </div>

          <div class="dayun-strip">
            <button
              v-for="dy in result.bazi_fortune.dayun_list"
              :key="dy.index"
              type="button"
              class="dayun-card"
              :class="{
                active: result.bazi_fortune.active_dayun?.index === dy.index,
                inspected: inspectedDayun?.index === dy.index,
              }"
              @click="selectDayunCard(dy)"
            >
              <span class="dy-age">{{ dy.start_age }}–{{ dy.end_age }}岁</span>
              <strong class="dy-gz">
                <span :style="{ color: charColor(dy.ganzhi[0]) }">{{ dy.ganzhi[0] }}</span>
                <span :style="{ color: charColor(dy.ganzhi[1]) }">{{ dy.ganzhi[1] }}</span>
              </strong>
              <span class="dy-wx">{{ dy.ten_god }} · {{ dy.gan_wuxing }}{{ dy.zhi_wuxing }}</span>
              <span class="dy-yr">{{ dy.start_year }}–{{ dy.end_year }}</span>
            </button>
          </div>

          <!-- Selected Decade In-Depth Card -->
          <div v-if="inspectedDayun" class="decade-detail-card">
            <div class="ddc-head">
              <div>
                <strong>{{ inspectedDayun.ganzhi }} 大运 · {{ inspectedDayun.theme }}</strong>
                <span class="ddc-meta">
                  {{ inspectedDayun.start_age }}–{{ inspectedDayun.end_age }} 岁（{{ inspectedDayun.start_year }}–{{ inspectedDayun.end_year }}）· 十神：{{ inspectedDayun.ten_god }}
                </span>
              </div>
              <span v-if="result.bazi_fortune.active_dayun?.index === inspectedDayun.index" class="badge-tag">当前所行大运</span>
            </div>
            <p class="ddc-desc">{{ inspectedDayun.plain_desc }}</p>
            <p v-if="inspectedDayun.balance_note" class="ddc-balance">{{ inspectedDayun.balance_note }}</p>
          </div>

          <!-- Liunian Natal Interactions (Plain Translation) + 4 Life Dimensions -->
          <div class="liunian-box">
            <div class="ln-top">
              <span class="ln-lbl">{{ result.bazi_fortune.liunian.year }} 流年引动与原局对照</span>
              <strong class="ln-gz">
                <span :style="{ color: charColor(result.bazi_fortune.liunian.ganzhi[0]) }">{{ result.bazi_fortune.liunian.ganzhi[0] }}</span>
                <span :style="{ color: charColor(result.bazi_fortune.liunian.ganzhi[1]) }">{{ result.bazi_fortune.liunian.ganzhi[1] }}</span>
              </strong>
              <span class="ln-wx">（{{ result.bazi_fortune.liunian.ten_god }} · {{ result.bazi_fortune.liunian.gan_wuxing }}{{ result.bazi_fortune.liunian.zhi_wuxing }}）</span>
            </div>
            <ul class="ln-plain-list">
              <li v-for="(note, idx) in result.bazi_fortune.interpretation?.interaction_plain || []" :key="idx">
                {{ note }}
              </li>
            </ul>
          </div>

          <!-- 4 Concrete Annual Advice Dimensions -->
          <div v-if="result.bazi_fortune.interpretation?.dimensions?.length" class="dim-grid">
            <div v-for="dim in result.bazi_fortune.interpretation.dimensions" :key="dim.key" class="dim-card">
              <div class="dim-title">{{ dim.title }}</div>
              <p>{{ dim.text }}</p>
            </div>
          </div>
        </section>

        <!-- 3. Astrology Transits with Per-Aspect Plain-Language Breakdown -->
        <section v-if="result.astro_fortune" class="panel-card">
          <div class="card-head">
            <h3>西洋占星行运解析（{{ result.astro_fortune.target_date }}）</h3>
            <span class="meta-pill">{{ result.astro_fortune.orb_note }}</span>
          </div>

          <p v-if="result.astro_fortune.interpretation?.summary" class="astro-overview">
            {{ result.astro_fortune.interpretation.summary }}
          </p>

          <div v-if="result.astro_fortune.top_aspects?.length" class="aspect-list">
            <article v-for="(h, i) in result.astro_fortune.top_aspects" :key="i" class="aspect-card">
              <div class="ac-top">
                <span class="weight-pill" :class="{ heavy: h.weight === '重' }">{{ h.weight === '重' ? '重点长行运' : '短期节奏' }}</span>
                <strong>行运{{ h.a_cn }} {{ h.aspect }} 本命{{ h.b_cn }}</strong>
                <span class="orb-txt">容许度 {{ Number(h.orb).toFixed(2) }}° {{ h.phase || '' }}</span>
              </div>
              <p v-if="h.plain_meaning" class="ac-meaning">{{ h.plain_meaning }}</p>
              <p v-if="h.advice" class="ac-advice">行动提示：{{ h.advice }}</p>
            </article>
          </div>
          <p v-else class="muted-text">当日未检出紧密主要行运相位，整体走势平稳。</p>

          <div v-if="result.astro_fortune.solar_arc?.solar_arc_aspects?.length" class="sa-box">
            <div class="sa-title">太阳弧推运命中相位（中长期人生拐点参考）</div>
            <div class="tag-strip">
              <span v-for="(s, idx) in result.astro_fortune.solar_arc.solar_arc_aspects.slice(0, 8)" :key="idx" class="info-chip">
                SA {{ s.a }} {{ s.aspect }} 本命 {{ s.b }} ({{ Number(s.orb).toFixed(2) }}°)
              </span>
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
  overflow-y: auto;
  padding: 24px 28px 48px;
  max-width: 1080px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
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

.empty-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 36px 24px;
  text-align: center;
}

.empty-card h3 {
  margin: 0 0 8px;
  color: var(--jade-950);
}

.empty-card p {
  margin: 0 0 18px;
  color: var(--ink-500);
}

.empty-acts {
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}

.studio-form,
.panel-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-summary-card {
  background: var(--tint-almanac-bg);
  border: 1px solid var(--tint-almanac-border);
  border-radius: 16px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  animation: fade-rise 0.22s var(--ease-spring);
}

.hsc-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}

.hsc-kicker {
  display: block;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--jade-700);
  margin-bottom: 3px;
}

.hsc-top h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 19px;
  color: var(--jade-950);
}

.hsc-overview {
  margin: 2px 0 0;
  font-size: 14px;
  line-height: 1.75;
  color: var(--ink-900);
}

.hsc-sub {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-700);
}

.natal-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-hairline);
  flex-wrap: wrap;
}

.natal-info {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 13.5px;
}

.banner-tools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.badge-tag {
  font-size: 11.5px;
  font-weight: 600;
  background: var(--jade-100);
  color: var(--jade-900);
  padding: 2px 9px;
  border-radius: 999px;
}

.pillars-inline {
  font-family: var(--font-serif);
  font-weight: 700;
  color: var(--jade-700);
}

.controls-row {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.field label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-700);
}

.ctrl-input {
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 7px 10px;
  font-size: 13.5px;
  background: var(--bg-surface);
  color: var(--ink-900);
}

.ctrl-input.sm {
  padding: 5px 8px;
  font-size: 12px;
}

.check-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-700);
  cursor: pointer;
}

.err-banner {
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

.result-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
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

.dayun-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(112px, 1fr));
  gap: 8px;
}

.dayun-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  border-radius: 10px;
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, transform 0.14s var(--ease-spring);
}

.dayun-card:hover {
  border-color: var(--jade-700);
  transform: translateY(-1px);
}

.dayun-card.active,
.dayun-card.inspected {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.dy-age,
.dy-yr {
  font-size: 11px;
  color: var(--ink-500);
  font-variant-numeric: tabular-nums;
}

.dy-gz {
  font-family: var(--font-serif);
  font-size: 19px;
  color: var(--jade-950);
}

.dy-wx {
  font-size: 11px;
  color: var(--jade-700);
  font-weight: 600;
}

.decade-detail-card {
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.24);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ddc-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ddc-head strong {
  font-size: 14.5px;
  color: var(--jade-950);
  margin-right: 10px;
}

.ddc-meta {
  font-size: 12px;
  color: var(--ink-500);
}

.ddc-desc {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-900);
  line-height: 1.65;
}

.ddc-balance {
  margin: 0;
  font-size: 12.5px;
  color: var(--jade-700);
  font-weight: 500;
}

.liunian-box {
  background: var(--bg-subtle);
  border-radius: 11px;
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ln-top {
  display: flex;
  align-items: baseline;
  gap: 6px;
  flex-wrap: wrap;
}

.ln-lbl {
  font-size: 12.5px;
  color: var(--ink-500);
}

.ln-gz {
  font-family: var(--font-serif);
  font-size: 18px;
  color: var(--jade-950);
}

.ln-wx {
  font-size: 12.5px;
  color: var(--ink-700);
}

.ln-plain-list {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 13px;
  color: var(--ink-700);
  line-height: 1.65;
}

.dim-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.dim-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 12px 14px;
}

.dim-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--jade-950);
  margin-bottom: 5px;
}

.dim-card p {
  margin: 0;
  font-size: 13px;
  color: var(--ink-700);
  line-height: 1.6;
}

.astro-overview {
  margin: 0;
  padding: 11px 14px;
  border-radius: 10px;
  background: var(--tint-astro-bg);
  border: 1px solid var(--tint-astro-border);
  font-size: 13.5px;
  color: var(--ink-900);
  line-height: 1.65;
}

.aspect-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.aspect-card {
  padding: 12px 14px;
  border-radius: 11px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ac-top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13.5px;
}

.ac-meaning {
  margin: 0;
  font-size: 13px;
  color: var(--ink-900);
  line-height: 1.6;
}

.ac-advice {
  margin: 0;
  font-size: 12.5px;
  color: var(--jade-700);
}

.weight-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-surface);
  color: var(--ink-500);
  border: 1px solid var(--border-hairline);
}

.weight-pill.heavy {
  background: var(--jade-100);
  color: var(--jade-900);
  border-color: rgba(27, 99, 92, 0.3);
}

.orb-txt {
  margin-left: auto;
  font-size: 12px;
  color: var(--ink-500);
  font-variant-numeric: tabular-nums;
}

.sa-box {
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}

.sa-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-700);
  margin-bottom: 8px;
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
  padding: 7px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-outline.sm {
  padding: 5px 10px;
  font-size: 12px;
}

@media (max-width: 720px) {
  .dim-grid {
    grid-template-columns: 1fr;
  }
}
</style>
