<script setup>
import { ref, computed, watch } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { charColor } from '../../utils/wuxing.js';

const emit = defineEmits(['open-chat', 'open-natal']);
const store = useAgentStore();
const { sessionSummary } = storeToRefs(store);

const targetYear = ref(new Date().getFullYear());
const targetDate = ref(new Date().toISOString().slice(0, 10));
const includeSolarArc = ref(false);

const loading = ref(false);
const errorText = ref('');
const result = ref(null);

const hasChart = computed(() => Boolean(sessionSummary.value?.has_profile));

watch(targetYear, (y) => {
  if (y >= 1900 && y <= 2098 && targetDate.value) {
    targetDate.value = `${y}${targetDate.value.slice(4)}`;
  }
});

async function runFortune() {
  errorText.value = '';
  loading.value = true;
  try {
    result.value = await store.calcFortuneDirect({
      target_year: Number(targetYear.value),
      target_date: targetDate.value,
      include_solar_arc: includeSolarArc.value,
    });
  } catch (err) {
    errorText.value = err.message || '推演失败，请确认本命盘已排完。';
  } finally {
    loading.value = false;
  }
}

function selectDayunYear(dy) {
  targetYear.value = dy.start_year;
  runFortune();
}

function askAiFortune() {
  const sa = includeSolarArc.value ? '及太阳弧推运' : '';
  emit(
    'open-chat',
    `结合当前会话已核验的本命盘，请帮我深度解读 ${targetYear.value} 年（行运参考日 ${targetDate.value}）的八字大运流年与占星行运${sa}走势，并标明典籍出处。`,
  );
}
</script>

<template>
  <div class="studio-page">
    <div class="studio-head">
      <div>
        <h2>大运与行运推演台</h2>
        <p>遵循「先本命盘后行运」原则，基于当前已核验命盘同步推演十年大运、流年引动与西洋行运相位。</p>
      </div>
    </div>

    <!-- Precondition Guard when no natal chart exists -->
    <div v-if="!hasChart" class="empty-card">
      <h3>尚未排算本命盘</h3>
      <p>推算八字大运顺逆与西洋占星行运前，需要先完成本命盘排盘。</p>
      <button class="btn-solid" @click="emit('open-natal')">前往排盘对照台</button>
    </div>

    <template v-else>
      <!-- Active Natal Banner + Target Controls -->
      <form class="studio-form" @submit.prevent="runFortune">
        <div class="natal-banner">
          <div class="natal-info">
            <span class="badge-tag">当前已核验命盘</span>
            <strong>
              {{ sessionSummary.profile.birth_date }} {{ sessionSummary.profile.birth_time || '时辰未知' }}
              <span v-if="sessionSummary.profile.gender">· {{ sessionSummary.profile.gender }}</span>
              <span v-if="sessionSummary.profile.birth_place">· {{ sessionSummary.profile.birth_place }}</span>
            </strong>
            <span v-if="sessionSummary.bazi_summary" class="pillars-inline">
              {{ sessionSummary.bazi_summary.pillars.year }} {{ sessionSummary.bazi_summary.pillars.month }} {{ sessionSummary.bazi_summary.pillars.day }} {{ sessionSummary.bazi_summary.pillars.time || '未知' }}
            </span>
          </div>
          <button type="button" class="btn-outline sm" @click="emit('open-natal')">更换命盘</button>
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
        <div class="result-toolbar">
          <button class="btn-solid" @click="askAiFortune">AI 深度解读本年走势</button>
        </div>

        <!-- Bazi Dayun Timeline -->
        <section v-if="result.bazi_fortune" class="panel-card">
          <div class="card-head">
            <h3>八字大运与 {{ result.bazi_fortune.target_year }} 年流年</h3>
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
              :class="{ active: result.bazi_fortune.active_dayun?.index === dy.index }"
              @click="selectDayunYear(dy)"
            >
              <span class="dy-age">{{ dy.start_age }}–{{ dy.end_age }}岁</span>
              <strong class="dy-gz">
                <span :style="{ color: charColor(dy.ganzhi[0]) }">{{ dy.ganzhi[0] }}</span>
                <span :style="{ color: charColor(dy.ganzhi[1]) }">{{ dy.ganzhi[1] }}</span>
              </strong>
              <span class="dy-wx">{{ dy.gan_wuxing }}{{ dy.zhi_wuxing }}</span>
              <span class="dy-yr">{{ dy.start_year }}–{{ dy.end_year }}</span>
            </button>
          </div>

          <div class="liunian-box">
            <div>
              <span class="ln-lbl">{{ result.bazi_fortune.liunian.year }} 流年干支</span>
              <strong class="ln-gz">
                <span :style="{ color: charColor(result.bazi_fortune.liunian.ganzhi[0]) }">{{ result.bazi_fortune.liunian.ganzhi[0] }}</span>
                <span :style="{ color: charColor(result.bazi_fortune.liunian.ganzhi[1]) }">{{ result.bazi_fortune.liunian.ganzhi[1] }}</span>
              </strong>
              <span class="ln-wx">（{{ result.bazi_fortune.liunian.gan_wuxing }}{{ result.bazi_fortune.liunian.zhi_wuxing }}）</span>
            </div>
            <div class="ln-inter">
              <span v-if="!result.bazi_fortune.liunian.interactions_with_natal.length">与原局四柱无直接正冲或伏吟。</span>
              <span v-else v-for="it in result.bazi_fortune.liunian.interactions_with_natal" :key="it" class="inter-pill">
                {{ it }}
              </span>
            </div>
          </div>
        </section>

        <!-- Astrology Transits -->
        <section v-if="result.astro_fortune" class="panel-card">
          <div class="card-head">
            <h3>西洋占星行运相位（{{ result.astro_fortune.target_date }}）</h3>
            <span class="meta-pill">{{ result.astro_fortune.orb_note }}</span>
          </div>

          <div v-if="result.astro_fortune.top_aspects?.length" class="aspect-list">
            <div v-for="(h, i) in result.astro_fortune.top_aspects" :key="i" class="aspect-row">
              <span class="weight-pill" :class="{ heavy: h.weight === '重' }">{{ h.weight }}</span>
              <strong>行运{{ h.a_cn }} {{ h.aspect }} 本命{{ h.b_cn }}</strong>
              <span class="orb-txt">容许度 {{ Number(h.orb).toFixed(2) }}° {{ h.phase || '' }}</span>
            </div>
          </div>
          <p v-else class="muted-text">当日未检出紧密主要行运相位，整体走势平稳。</p>

          <div v-if="result.astro_fortune.solar_arc?.solar_arc_aspects?.length" class="sa-box">
            <div class="sa-title">太阳弧推运命中相位</div>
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
  padding: 24px 28px 36px;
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

.badge-tag {
  font-size: 11.5px;
  font-weight: 600;
  background: var(--jade-100);
  color: var(--jade-900);
  padding: 2px 8px;
  border-radius: 999px;
}

.pillars-inline {
  font-family: var(--font-serif);
  font-weight: 700;
  color: var(--jade-900);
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
  grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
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
  transition: border-color 0.15s, background 0.15s;
}

.dayun-card:hover {
  border-color: var(--jade-700);
}

.dayun-card.active {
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
  font-size: 11.5px;
  color: var(--jade-700);
  font-weight: 600;
}

.liunian-box {
  background: var(--bg-subtle);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ln-lbl {
  font-size: 12.5px;
  color: var(--ink-500);
  margin-right: 8px;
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

.ln-inter {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12.5px;
  color: var(--ink-700);
}

.inter-pill {
  background: var(--amber-100);
  color: var(--amber-700);
  padding: 2px 9px;
  border-radius: 6px;
  font-weight: 500;
}

.aspect-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.aspect-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 9px;
  background: var(--bg-subtle);
  font-size: 13.5px;
}

.weight-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 5px;
  background: var(--bg-surface);
  color: var(--ink-500);
  border: 1px solid var(--border-hairline);
}

.weight-pill.heavy {
  background: var(--jade-100);
  color: var(--jade-900);
  border-color: #b7d8d3;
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
</style>
