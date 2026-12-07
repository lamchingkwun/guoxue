<script setup>
import { ref, computed, watch } from 'vue';
import { playBambooClick } from '../../utils/vfx/soundscape.js';
import { hapticTap } from '../../utils/vfx/celebrate.js';

// Inspired by dinggao.design Vernier Caliper Dial + React Bits ElasticSlider
// Precision tactile scrubber with major/minor ruler ticks, rubber-band elastic overscroll,
// bamboo click detent sound, keyboard arrows, and direct click-to-snap.
const props = defineProps({
  items: {
    type: Array,
    default: () => [],
    // Each item: { label: string, sub?: string, badge?: string }
  },
  modelValue: { type: Number, default: 0 },
  title: { type: String, default: '精密游标微调' },
  hint: { type: String, default: '左右拖动标尺或点击刻度切换' },
  motionLevel: { type: String, default: 'rich' },
  disabled: { type: Boolean, default: false },
});

const emit = defineEmits(['update:modelValue', 'change']);

const trackEl = ref(null);
const dragging = ref(false);
const elasticOffset = ref(0); // Rubber overscroll offset in px when pulling past ends
const liveIdx = ref(props.modelValue);

watch(
  () => props.modelValue,
  (v) => {
    if (!dragging.value) {
      liveIdx.value = clampIndex(v);
    }
  },
);

const maxIdx = computed(() => Math.max(0, props.items.length - 1));
const activeItem = computed(() => props.items[clampIndex(liveIdx.value)] || null);

const progressPct = computed(() => {
  if (maxIdx.value <= 0) return 0;
  return (clampIndex(liveIdx.value) / maxIdx.value) * 100;
});

// Generate major + 3 minor subdivisions between each pair of stops for crisp vernier aesthetic
const tickMarks = computed(() => {
  const n = props.items.length;
  if (n <= 1) return [];
  const subPerStep = 4;
  const totalIntervals = (n - 1) * subPerStep;
  const ticks = [];
  for (let i = 0; i <= totalIntervals; i += 1) {
    const isMajor = i % subPerStep === 0;
    const isHalf = !isMajor && i % (subPerStep / 2) === 0;
    ticks.push({
      key: i,
      pct: (i / totalIntervals) * 100,
      kind: isMajor ? 'major' : isHalf ? 'mid' : 'minor',
      itemIndex: isMajor ? i / subPerStep : -1,
    });
  }
  return ticks;
});

function clampIndex(idx) {
  if (props.items.length === 0) return 0;
  return Math.max(0, Math.min(props.items.length - 1, Math.round(idx)));
}

function commitIndex(nextIdx, emitNow = true) {
  const clamped = clampIndex(nextIdx);
  if (clamped !== liveIdx.value) {
    liveIdx.value = clamped;
    playBambooClick((clamped % 5) + 1);
    hapticTap(6);
    if (emitNow) {
      emit('update:modelValue', clamped);
      emit('change', clamped);
    }
  }
}

function idxFromClientX(clientX) {
  const el = trackEl.value;
  if (!el || maxIdx.value <= 0) return { idx: 0, overscroll: 0 };
  const rect = el.getBoundingClientRect();
  const rawRatio = (clientX - rect.left) / Math.max(1, rect.width);
  let overscroll = 0;
  if (rawRatio < 0) {
    // Logarithmic rubber-band resistance (ElasticSlider feel)
    overscroll = -Math.min(18, Math.pow(Math.abs(rawRatio) * 65, 0.72));
  } else if (rawRatio > 1) {
    overscroll = Math.min(18, Math.pow((rawRatio - 1) * 65, 0.72));
  }
  const clampedRatio = Math.max(0, Math.min(1, rawRatio));
  return {
    idx: Math.round(clampedRatio * maxIdx.value),
    overscroll: props.motionLevel === 'minimal' ? 0 : overscroll,
  };
}

function onPointerDown(e) {
  if (props.disabled || props.items.length <= 1) return;
  dragging.value = true;
  e.currentTarget?.setPointerCapture?.(e.pointerId);
  const { idx, overscroll } = idxFromClientX(e.clientX);
  elasticOffset.value = overscroll;
  commitIndex(idx, true);
}

function onPointerMove(e) {
  if (!dragging.value) return;
  const { idx, overscroll } = idxFromClientX(e.clientX);
  elasticOffset.value = overscroll;
  commitIndex(idx, true);
}

function onPointerUp(e) {
  if (!dragging.value) return;
  dragging.value = false;
  elasticOffset.value = 0;
  e.currentTarget?.releasePointerCapture?.(e.pointerId);
}

function onSelectStop(idx) {
  if (props.disabled) return;
  commitIndex(idx, true);
}

function onKeydown(e) {
  if (props.disabled || props.items.length <= 1) return;
  if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') {
    e.preventDefault();
    commitIndex(liveIdx.value - 1, true);
  } else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') {
    e.preventDefault();
    commitIndex(liveIdx.value + 1, true);
  } else if (e.key === 'Home') {
    e.preventDefault();
    commitIndex(0, true);
  } else if (e.key === 'End') {
    e.preventDefault();
    commitIndex(maxIdx.value, true);
  }
}
</script>

<template>
  <div class="vernier-shell" :class="{ dragging, disabled }">
    <div class="vernier-head">
      <div class="vh-left">
        <span class="vh-title">{{ title }}</span>
        <span v-if="activeItem" class="vh-readout">
          <strong>{{ activeItem.label }}</strong>
          <span v-if="activeItem.sub" class="vh-sub">{{ activeItem.sub }}</span>
          <span v-if="activeItem.badge" class="vh-badge">{{ activeItem.badge }}</span>
        </span>
      </div>
      <span class="vh-hint">{{ hint }}</span>
    </div>

    <!-- Tactile Vernier Caliper Scale -->
    <div
      class="vernier-track"
      role="slider"
      tabindex="0"
      :aria-label="title"
      :aria-valuemin="0"
      :aria-valuemax="maxIdx"
      :aria-valuenow="liveIdx"
      :aria-valuetext="activeItem ? `${activeItem.label} ${activeItem.sub || ''}`.trim() : ''"
      :style="{ transform: elasticOffset ? `translate3d(${elasticOffset.toFixed(1)}px, 0, 0)` : 'none' }"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerUp"
      @keydown="onKeydown"
    >
      <!-- Active Illuminated Fill -->
      <div class="vt-fill" :style="{ width: `calc(14px + (100% - 28px) * ${progressPct / 100})` }" aria-hidden="true" />

      <!-- Graduated Major / Mid / Minor Ruler Ticks + Precision Reticle in shared coordinate rail -->
      <div ref="trackEl" class="vt-ticks" aria-hidden="true">
        <span
          v-for="tk in tickMarks"
          :key="tk.key"
          class="vt-tick"
          :class="[tk.kind, { active: tk.itemIndex === liveIdx, passed: tk.itemIndex >= 0 && tk.itemIndex < liveIdx }]"
          :style="{ left: `${tk.pct}%` }"
        />

        <!-- Precision Reticle Thumb -->
        <div class="vt-reticle" :style="{ left: `${progressPct}%` }">
          <span class="vt-needle" />
          <span class="vt-jewel" />
        </div>
      </div>
    </div>

    <!-- Direct Click Stop Chips -->
    <div class="vernier-stops" :style="{ '--stop-count': items.length }">
      <button
        v-for="(item, idx) in items"
        :key="idx"
        type="button"
        class="vs-btn"
        :class="{ active: idx === liveIdx }"
        @click="onSelectStop(idx)"
      >
        <strong>{{ item.label }}</strong>
        <span v-if="item.shortSub || item.sub">{{ item.shortSub || item.sub }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.vernier-shell {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--shadow-xs);
  flex-shrink: 0;
}

.vernier-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.vh-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.vh-title {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--ink-500);
}

.vh-readout {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--jade-100);
  border: 1px solid rgba(59, 176, 164, 0.28);
}

.vh-readout strong {
  font-family: var(--font-serif);
  font-size: 14px;
  color: var(--jade-900);
}

.vh-sub {
  font-size: 12px;
  font-family: var(--font-mono);
  color: var(--ink-600);
}

.vh-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.18);
  color: var(--gold-500);
  font-weight: 600;
}

.vh-hint {
  font-size: 11.5px;
  color: var(--ink-500);
}

.vernier-track {
  position: relative;
  height: 40px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  cursor: ew-resize;
  touch-action: none;
  user-select: none;
  transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.2s ease, box-shadow 0.2s ease;
  padding: 0 12px;
}

.vernier-shell.dragging .vernier-track {
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
  border-color: var(--jade-700);
  box-shadow: 0 0 0 3px rgba(59, 176, 164, 0.14);
}

.vernier-track:focus-visible {
  outline: none;
  border-color: var(--jade-700);
  box-shadow: 0 0 0 3px rgba(59, 176, 164, 0.22);
}

.vt-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  border-radius: 9px 0 0 9px;
  background: linear-gradient(90deg, rgba(27, 99, 92, 0.12), rgba(207, 169, 98, 0.22));
  pointer-events: none;
  transition: width 0.16s cubic-bezier(0.22, 1, 0.36, 1);
}

.vernier-shell.dragging .vt-fill {
  transition: none;
}

.vt-ticks {
  position: absolute;
  left: 14px;
  right: 14px;
  top: 0;
  bottom: 0;
  pointer-events: none;
}

.vt-tick {
  position: absolute;
  bottom: 6px;
  width: 1px;
  transform: translateX(-50%);
  background: var(--border-strong);
  border-radius: 1px;
  transition: height 0.18s ease, background 0.18s ease;
}

.vt-tick.minor {
  height: 8px;
  opacity: 0.45;
}

.vt-tick.mid {
  height: 13px;
  opacity: 0.65;
}

.vt-tick.major {
  height: 20px;
  width: 1.5px;
  opacity: 0.85;
}

.vt-tick.major.passed {
  background: var(--jade-700);
}

.vt-tick.major.active {
  height: 26px;
  width: 2px;
  background: var(--gold-500);
  opacity: 1;
}

.vt-reticle {
  position: absolute;
  top: 3px;
  bottom: 3px;
  /* Account for 14px horizontal inset so reticle aligns exactly with tick percentages */
  left: 0;
  transform: translateX(-50%);
  pointer-events: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: space-between;
  transition: left 0.18s cubic-bezier(0.22, 1, 0.36, 1);
}

/* Re-anchor reticle inside the same 14px-inset coordinate space via margin trick */
.vernier-track .vt-reticle {
  margin-left: 0;
  width: 18px;
}

.vernier-shell.dragging .vt-reticle {
  transition: none;
}

.vt-needle {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  border-radius: 2px;
  background: linear-gradient(180deg, #e8d094 0%, #3bb0a4 100%);
  box-shadow: 0 0 10px rgba(232, 208, 148, 0.65);
}

.vt-jewel {
  position: relative;
  z-index: 2;
  margin-top: 2px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 35%, #fff5d6, #cfa962 65%, #8a6424 100%);
  box-shadow: 0 0 0 2px var(--bg-surface), 0 0 12px rgba(207, 169, 98, 0.72);
  transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1);
}

.vernier-shell.dragging .vt-jewel {
  transform: scale(1.22);
}

.vernier-stops {
  display: grid;
  grid-template-columns: repeat(var(--stop-count, 8), minmax(0, 1fr));
  gap: 5px;
}

.vs-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  padding: 6px 2px;
  border-radius: 9px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  cursor: pointer;
  color: var(--ink-600);
  min-width: 0;
  transition: background 0.16s ease, border-color 0.16s ease, color 0.16s ease, transform 0.14s ease;
}

.vs-btn strong {
  font-family: var(--font-serif);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.2;
  white-space: nowrap;
}

.vs-btn span {
  font-size: 10px;
  font-family: var(--font-mono);
  color: var(--ink-500);
  white-space: nowrap;
}

.vs-btn:hover {
  background: var(--bg-hover);
  border-color: var(--border-strong);
  color: var(--ink-900);
}

.vs-btn.active {
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.16), rgba(207, 169, 98, 0.14));
  border-color: rgba(207, 169, 98, 0.62);
  color: var(--jade-950);
  box-shadow: 0 2px 10px rgba(207, 169, 98, 0.14);
}

.vs-btn.active strong {
  color: var(--jade-950);
}

.vs-btn.active span {
  color: var(--gold-500);
}

@media (max-width: 960px) {
  .vernier-stops {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .vernier-stops {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .vh-hint {
    display: none;
  }
}
</style>
