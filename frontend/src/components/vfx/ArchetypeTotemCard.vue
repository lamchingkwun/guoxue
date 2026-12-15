<script setup>
import { ref, computed } from 'vue';
import { charStyle, WUXING_PALETTE } from '../../utils/wuxing.js';
import { buildSoulArchetype } from '../../utils/psychology.js';
import BorderBeam from './BorderBeam.vue';
import BlurText from './BlurText.vue';
import { playGuqinPluck } from '../../utils/vfx/soundscape.js';

const props = defineProps({
  report: { type: Object, required: true },
  motionLevel: { type: String, default: 'rich' },
});

const emit = defineEmits(['share', 'print', 'ask-ai']);

const flipped = ref(false);
const archetype = computed(() => buildSoulArchetype(props.report));
const crest = computed(()=>{
  const palette=WUXING_PALETTE[archetype.value?.dmWx] || WUXING_PALETTE['土'];
  return {color:palette.color,background:palette.bg,borderColor:palette.border};
});

function toggleFlip() {
  flipped.value = !flipped.value;
  playGuqinPluck(flipped.value ? 3 : 1);
}
</script>

<template>
  <div class="totem-shell">
    <!-- Rock-Solid Top-Right Action Bar (Strictly Outside 3D Flip Plane for 100% Clickability) -->
    <div class="totem-actions no-print">
      <button type="button" class="btn-outline sm" @click="toggleFlip">
        {{ flipped ? '返回正面 ↺' : '查看背面 ↻' }}
      </button>
      <button type="button" class="btn-outline sm" @click="emit('share')">生成海报</button>
      <button type="button" class="btn-outline sm" @click="emit('print')">打印 / 导出 PDF</button>
      <button type="button" class="btn-solid sm" @click="emit('ask-ai')">继续提问</button>
    </div>

    <!-- 3D Double-Sided Collectible Holographic Totem Card (Two-Stage Y-Axis Flip — Zero Preserve-3D Clipping!) -->
    <div class="totem-scene" :class="[`skin-${archetype?.skin || 'jade-gold'}`, { flipped }]">
      <Transition name="totem-flip" mode="out-in">
        <!-- FRONT FACE: Poetic Archetype + Sacred Crest + 3-System Identity Strip -->
        <header v-if="!flipped" key="front" class="totem-face totem-front">
          <BorderBeam :active="motionLevel === 'rich'" :duration="8.5" color-from="#22786f" color-via="#cfa962" />
          <div v-if="motionLevel === 'rich'" class="holo-sheen" aria-hidden="true" />

          <div class="tf-kicker-row">
            <span class="tf-kicker">{{ report.target_year }} 年度报告</span>
          </div>

          <div class="tf-identity-row">
            <div class="tf-crest" :style="crest" :data-element="archetype?.dmWx" aria-hidden="true">
              <svg viewBox="0 0 68 68" width="60" height="60" fill="none">
                <g stroke="currentColor" class="crest-rim">
                  <circle cx="34" cy="34" r="29" stroke-width="2" stroke-dasharray="1.3 2.5" opacity=".65"/>
                  <circle cx="34" cy="34" r="24" opacity=".75"/>
                  <path d="M34 2l3 5-3 5-3-5Z M34 56l3 5-3 5-3-5Z M2 34l5-3 5 3-5 3Z M56 34l5-3 5 3-5 3Z" fill="currentColor" stroke="none"/>
                </g>
                <text x="34" y="43" text-anchor="middle" fill="currentColor" font-size="26" font-family="var(--font-brush)">
                  {{ archetype?.dmWx }}
                </text>
              </svg>
            </div>
            <div class="tf-titles">
              <div class="tf-totem-sub">{{ archetype?.totemName }}</div>
              <h1 class="tf-headline">{{ report.headline }}</h1>
            </div>
          </div>

          <div class="tf-tags">
            <span v-for="t in report.tags || []" :key="t" class="tf-tag">{{ t }}</span>
            <span class="tf-meta">
              {{ report.profile_name }} · {{ report.meta?.solar }}（{{ report.meta?.lunar }}）· {{ report.meta?.birth_time }}
              <template v-if="report.meta?.birth_place"> · {{ report.meta.birth_place }}</template>
            </span>
          </div>

          <div class="tri-strip">
            <div v-if="report.meta?.bazi" class="tri-card">
              <span class="tri-lbl">四柱八字</span>
              <div class="tri-pillars">
                <span v-for="k in ['year', 'month', 'day', 'time']" :key="k" class="tp-pair">
                  <template v-if="report.meta.bazi[k]">
                    <span class="tp-ch" :style="charStyle(report.meta.bazi[k][0])">{{ report.meta.bazi[k][0] }}</span>
                    <span class="tp-ch" :style="charStyle(report.meta.bazi[k][1])">{{ report.meta.bazi[k][1] }}</span>
                  </template>
                  <span v-else class="tp-unk">未知</span>
                </span>
              </div>
            </div>

            <div class="tri-card">
              <span class="tri-lbl">紫微斗数</span>
              <strong class="tri-val">{{ report.meta?.ziwei_bureau }} · 命宫{{ report.meta?.ziwei_ming }}</strong>
            </div>

            <div class="tri-card">
              <span class="tri-lbl">西洋占星</span>
              <strong class="tri-val">
                太阳{{ report.meta?.astro_summary?.sun_sign || '—' }} · 月亮{{ report.meta?.astro_summary?.moon_sign || '—' }}
                <template v-if="report.meta?.astro_summary?.asc_sign"> · 上升{{ report.meta.astro_summary.asc_sign }}</template>
              </strong>
            </div>
          </div>
        </header>

        <!-- BACK FACE: 3 Signature Psychological Dualities + Core Mantra + Balance Key -->
        <section v-else key="back" class="totem-face totem-back">
          <BorderBeam :active="motionLevel === 'rich'" :duration="8.5" color-from="#cfa962" color-via="#3bb0a4" />
          <div v-if="motionLevel === 'rich'" class="holo-sheen" aria-hidden="true" />

          <div class="tb-head">
            <div>
              <span class="tf-kicker">性格解读</span>
              <h2 class="tb-title">{{ archetype?.totemName }}</h2>
            </div>
            <span class="skin-badge">主气：{{ archetype?.dmWx }} · 宜补：{{ archetype?.weakWx }}</span>
          </div>

          <div class="duality-grid">
            <div v-for="(d, idx) in archetype?.dualities || []" :key="idx" class="duality-row">
              <div class="dr-labels">
                <div class="dr-pole left" :class="{ dominant: d.ratio >= 50 }">
                  <span class="dr-dot jade" aria-hidden="true" />
                  <strong>{{ d.left }}</strong>
                  <em class="dr-pct">{{ d.ratio }}%</em>
                </div>
                <div class="dr-pole right" :class="{ dominant: d.ratio < 50 }">
                  <em class="dr-pct">{{ 100 - d.ratio }}%</em>
                  <strong>{{ d.right }}</strong>
                  <span class="dr-dot gold" aria-hidden="true" />
                </div>
              </div>
              <div
                class="dr-split-track"
                role="meter"
                :aria-label="`${d.left} ${d.ratio}% 对 ${d.right} ${100 - d.ratio}%`"
                :aria-valuenow="d.ratio"
                aria-valuemin="0"
                aria-valuemax="100"
              >
                <div class="dr-seg-left" :style="{ width: `${d.ratio}%` }" />
                <div class="dr-seg-right" :style="{ width: `${100 - d.ratio}%` }" />
                <span class="dr-pivot" :style="{ left: `${d.ratio}%` }" aria-hidden="true" />
              </div>
              <div class="dr-caption">
                偏重「<strong>{{ d.ratio >= 50 ? d.left : d.right }}</strong>」{{ Math.max(d.ratio, 100 - d.ratio) }}%，兼含「{{ d.ratio >= 50 ? d.right : d.left }}」{{ Math.min(d.ratio, 100 - d.ratio) }}%
              </div>
            </div>
          </div>

          <blockquote class="tb-mantra">
            「<BlurText :text="archetype?.mantra || ''" :disabled="motionLevel === 'minimal'" :delay-ms="55" :step-ms="32" />」
          </blockquote>
          <p class="tb-balance">{{ archetype?.balanceTip }}</p>
        </section>
      </Transition>
    </div>
  </div>
</template>

<style scoped>
.totem-shell {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.totem-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.totem-actions :deep(.btn-outline),
.totem-actions .btn-outline {
  background: var(--bg-surface);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-strong);
  color: var(--jade-950);
  border-radius: 9px;
  padding: 6px 12px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.totem-actions .btn-solid {
  border-radius: 9px;
  padding: 6px 13px;
  font-size: 12.5px;
  font-weight: 600;
  border: none;
  background: var(--jade-900);
  color: #fff;
  cursor: pointer;
}

.totem-scene {
  perspective: 1400px;
  width: 100%;
}

.totem-flip-leave-active {
  transition: transform 0.22s ease-in, opacity 0.22s ease-in;
}

.totem-flip-enter-active {
  transition: transform 0.3s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.28s ease-out;
}

.totem-flip-leave-to {
  transform: perspective(1400px) rotateY(-88deg) scale(0.97);
  opacity: 0.25;
}

.totem-flip-enter-from {
  transform: perspective(1400px) rotateY(88deg) scale(0.97);
  opacity: 0.25;
}

.totem-face {
  position: relative;
  width: 100%;
  border-radius: 20px;
  padding: 24px 26px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 13px;
  border: 1px solid rgba(207, 169, 98, 0.32);
  box-shadow: var(--shadow-float), inset 0 1px 0 rgba(255, 248, 224, 0.16);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.totem-face {
  background:linear-gradient(118deg,var(--bg-surface) 20%,var(--bg-subtle));
}
.crest-rim {transform-origin:34px 34px}
.skin-badge {font-size:12px; color:var(--ink-700);font-weight:500}
html[data-motion=rich] .crest-rim {animation:beam-turn 26s linear infinite}
@keyframes beam-turn {to{transform:rotate(360deg)}}
@media print {
  .tf-crest {print-color-adjust:exact;-webkit-print-color-adjust:exact}
  .holo-sheen {display:none}
}

.holo-sheen {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: linear-gradient(
    114deg,
    transparent 24%,
    rgba(244, 218, 152, 0.12) 45%,
    rgba(255, 255, 255, 0.18) 50%,
    rgba(76, 196, 184, 0.12) 56%,
    transparent 76%
  );
  background-size: 240% 240%;
  animation: sheen-flow 8s ease-in-out infinite;
}

@keyframes sheen-flow {
  0%, 15% { background-position: 140% 0%; }
  50%, 100% { background-position: -60% 100%; }
}

.tf-kicker-row {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.tf-kicker {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade-700);
  letter-spacing: 0.04em;
}

.tf-identity-row {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 14px;
}

.tf-crest {
  flex-shrink: 0;
  width: 62px;
  height: 62px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid;
  box-shadow:inset 0 0 0 3px var(--bg-surface);
}

.tf-titles {
  min-width: 0;
}

.tf-totem-sub {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--amber-700);
  letter-spacing: 0.05em;
  margin-bottom: 2px;
}

.tf-headline {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 28px;
  line-height: 1.24;
  color: var(--jade-950);
}

.tf-tags {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.tf-tag {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 11px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-950);
}

.tf-meta {
  font-size: 12.5px;
  color: var(--ink-500);
}

.tri-strip {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1.15fr 1fr 1fr;
  gap: 10px;
}

.tri-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.tri-lbl {
  font-size: 11px;
  color: var(--ink-700);
  font-weight: 600;
}

.tri-val {
  font-size: 13px;
  color: var(--ink-900);
  font-weight: 600;
}

.tri-pillars {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.tp-pair {
  display: inline-flex;
  gap: 2px;
}

.tp-ch {
  width: 22px;
  height: 22px;
  border-radius: 5px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
}

.tp-unk {
  font-size: 12px;
  color: var(--ink-400);
}

/* Back Face Styles */
.tb-head {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.tb-title {
  margin: 2px 0 0;
  font-family: var(--font-serif);
  font-size: 24px;
  color: var(--jade-950);
}

.duality-grid {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.duality-row {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dr-labels {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: var(--ink-700);
}

.dr-pole {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.dr-pole strong {
  font-weight: 600;
  color: var(--ink-600);
}

.dr-pole.dominant strong {
  color: var(--jade-950);
  font-weight: 700;
}

.dr-pct {
  font-style: normal;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink-500);
}

.dr-pole.left.dominant .dr-pct {
  color: var(--jade-700);
}

.dr-pole.right.dominant .dr-pct {
  color: var(--gold-500);
}

.dr-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.dr-dot.jade {
  background: #2b8a7e;
}

.dr-dot.gold {
  background: #d4a84f;
}

.dr-split-track {
  position: relative;
  height: 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  display: flex;
  overflow: visible;
}

.dr-seg-left {
  height: 100%;
  border-radius: 999px 0 0 999px;
  background: linear-gradient(90deg, #1b635c, #3bb0a4);
  transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}

.dr-seg-right {
  height: 100%;
  border-radius: 0 999px 999px 0;
  background: linear-gradient(90deg, rgba(212, 168, 79, 0.48), #d4a84f);
  transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}

.dr-pivot {
  position: absolute;
  top: -2px;
  width: 3px;
  height: 12px;
  border-radius: 999px;
  background: #ffffff;
  border: 1px solid rgba(20, 73, 68, 0.55);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25);
  transform: translateX(-50%);
}

.dr-caption {
  font-size: 11px;
  color: var(--ink-500);
  line-height: 1.4;
}

.dr-caption strong {
  color: var(--jade-900);
}

.tb-mantra {
  position: relative;
  z-index: 1;
  margin: 0;
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
  padding: 8px 14px;
  border-left: 3px solid #cfa962;
  background: var(--bg-subtle);
  border-radius: 0 10px 10px 0;
}

.tb-balance {
  position: relative;
  z-index: 1;
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-500);
  line-height: 1.6;
}

@media (max-width: 820px) {
  .tri-strip,
  .duality-grid {
    grid-template-columns: 1fr;
  }
}
</style>
