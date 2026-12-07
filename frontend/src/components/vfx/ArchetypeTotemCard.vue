<script setup>
import { ref, computed } from 'vue';
import { charStyle } from '../../utils/wuxing.js';
import { buildSoulArchetype } from '../../utils/psychology.js';
import BorderBeam from './BorderBeam.vue';
import BlurText from './BlurText.vue';
import { playGuqinPluck } from '../../utils/vfx/soundscape.js';

const props = defineProps({
  report: { type: Object, required: true },
  rarityPct: { type: String, default: '7.4' },
  motionLevel: { type: String, default: 'rich' },
});

const emit = defineEmits(['share', 'print', 'ask-ai']);

const flipped = ref(false);
const archetype = computed(() => buildSoulArchetype(props.report));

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
        {{ flipped ? '翻回正面 ↺' : '翻转看双面张力 ↻' }}
      </button>
      <button type="button" class="btn-outline sm" @click="emit('share')">生成电影海报长图</button>
      <button type="button" class="btn-outline sm" @click="emit('print')">打印 / 导出 PDF</button>
      <button type="button" class="btn-solid sm" @click="emit('ask-ai')">向 AI 追问报告</button>
    </div>

    <!-- 3D Double-Sided Collectible Holographic Totem Card (Two-Stage Y-Axis Flip — Zero Preserve-3D Clipping!) -->
    <div class="totem-scene" :class="[`skin-${archetype?.skin || 'jade-gold'}`, { flipped }]">
      <Transition name="totem-flip" mode="out-in">
        <!-- FRONT FACE: Poetic Archetype + Sacred Crest + 3-System Identity Strip -->
        <header v-if="!flipped" key="front" class="totem-face totem-front">
          <BorderBeam :active="motionLevel !== 'minimal'" :duration="8.5" color-from="#22786f" color-via="#cfa962" />
          <div class="holo-sheen" aria-hidden="true" />

          <div class="tf-kicker-row">
            <span class="tf-kicker">三盘全景深度报告 · {{ report.target_year }} 年度典藏版</span>
            <span class="vfx-gilt-pill rarity-badge">组合图鉴稀缺度 Top {{ rarityPct }}%</span>
            <span class="skin-badge">{{ archetype?.skinLabel }}</span>
          </div>

          <div class="tf-identity-row">
            <div class="tf-crest" aria-hidden="true">
              <svg viewBox="0 0 68 68" width="56" height="56" fill="none">
                <circle cx="34" cy="34" r="30" stroke="rgba(232,208,148,0.58)" stroke-width="1" stroke-dasharray="3 4" />
                <circle cx="34" cy="34" r="22" stroke="rgba(76,196,184,0.62)" stroke-width="1.2" />
                <polygon points="34,10 54,46 14,46" stroke="rgba(232,208,148,0.45)" stroke-width="1" />
                <text x="34" y="39" text-anchor="middle" fill="#f3d892" font-size="18" font-family="var(--font-serif)" font-weight="700">
                  {{ archetype?.dmWx }}
                </text>
              </svg>
            </div>
            <div class="tf-titles">
              <div class="tf-totem-sub">东方命格图腾 · {{ archetype?.totemName }}</div>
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
          <BorderBeam :active="motionLevel !== 'minimal'" :duration="8.5" color-from="#cfa962" color-via="#3bb0a4" />
          <div class="holo-sheen" aria-hidden="true" />

          <div class="tb-head">
            <div>
              <span class="tf-kicker">命格双面图鉴 · 深度自我验证镜像</span>
              <h2 class="tb-title">{{ archetype?.totemName }}</h2>
            </div>
            <span class="skin-badge">主气：{{ archetype?.dmWx }} · 宜补：{{ archetype?.weakWx }}</span>
          </div>

          <div class="duality-grid">
            <div v-for="(d, idx) in archetype?.dualities || []" :key="idx" class="duality-row">
              <div class="dr-labels">
                <strong>{{ d.left }}</strong>
                <span class="dr-x">×</span>
                <strong>{{ d.right }}</strong>
              </div>
              <div class="dr-track">
                <div class="dr-fill" :style="{ width: `${d.ratio}%` }" />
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

/* 4 Luxury Holographic Card Skins (High-Contrast Frosted Glass Base) */
.skin-jade-gold .totem-face {
  background:
    linear-gradient(148deg, rgba(20, 68, 62, 0.28) 0%, transparent 56%, rgba(207, 169, 98, 0.16) 100%),
    var(--bg-surface);
}

.skin-obsidian-gold .totem-face {
  background:
    linear-gradient(148deg, rgba(44, 38, 26, 0.32) 0%, transparent 54%, rgba(218, 178, 96, 0.18) 100%),
    var(--bg-surface);
}

.skin-ziwei-star .totem-face {
  background:
    linear-gradient(148deg, rgba(34, 58, 96, 0.28) 0%, transparent 55%, rgba(162, 130, 232, 0.16) 100%),
    var(--bg-surface);
}

.skin-cinnabar-gilt .totem-face {
  background:
    linear-gradient(148deg, rgba(118, 44, 32, 0.24) 0%, transparent 55%, rgba(218, 174, 96, 0.18) 100%),
    var(--bg-surface);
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

.rarity-badge {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 999px;
}

.skin-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  color: var(--ink-700);
  background: var(--bg-subtle);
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
  width: 58px;
  height: 58px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(18, 52, 48, 0.28);
  border: 1px solid rgba(232, 208, 148, 0.35);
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
  gap: 4px;
  font-size: 12px;
  color: var(--jade-950);
}

.dr-x {
  color: var(--amber-700);
  font-weight: 700;
}

.dr-track {
  height: 6px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.dr-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #28867c, #e2bd6a);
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
