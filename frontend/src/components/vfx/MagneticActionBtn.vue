<script setup>
import { ref, computed } from 'vue';
import { playGuqinPluck } from '../../utils/vfx/soundscape.js';
import { hapticTap } from '../../utils/vfx/celebrate.js';

// Inspired by dinggao.design (Optical Caustic Morphing Pill) + React Bits (Magnet & StarBorder)
const props = defineProps({
  variant: { type: String, default: 'solid' }, // 'solid' | 'outline' | 'gold'
  size: { type: String, default: 'md' }, // 'md' | 'sm'
  state: { type: String, default: 'idle' }, // 'idle' | 'loading' | 'success' | 'error'
  type: { type: String, default: 'button' },
  disabled: { type: Boolean, default: false },
  loadingText: { type: String, default: '推演中…' },
  successText: { type: String, default: '已完成' },
  magnetic: { type: Boolean, default: true },
});

const emit = defineEmits(['click']);

const btnEl = ref(null);
const outerX = ref(0);
const outerY = ref(0);
const innerX = ref(0);
const innerY = ref(0);
const spotX = ref(50);
const spotY = ref(50);
const hovering = ref(false);
const pressing = ref(false);

const isDisabled = computed(() => props.disabled || props.state === 'loading');

function onMove(e) {
  if (!props.magnetic || isDisabled.value || !btnEl.value) return;
  if (e.pointerType === 'touch' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const r = btnEl.value.getBoundingClientRect();
  if (!r.width || !r.height) return;
  const rx = (e.clientX - r.left) / r.width;
  const ry = (e.clientY - r.top) / r.height;
  spotX.value = Math.round(rx * 100);
  spotY.value = Math.round(ry * 100);
  const nx = (rx - 0.5) * 2;
  const ny = (ry - 0.5) * 2;
  // Layered depth pull: outer frame 3.5px, inner text 6.5px
  outerX.value = Number((nx * 3.5).toFixed(2));
  outerY.value = Number((ny * 2.5).toFixed(2));
  innerX.value = Number((nx * 3.0).toFixed(2));
  innerY.value = Number((ny * 2.0).toFixed(2));
  hovering.value = true;
}

function onLeave() {
  hovering.value = false;
  pressing.value = false;
  outerX.value = 0;
  outerY.value = 0;
  innerX.value = 0;
  innerY.value = 0;
}

function onDown() {
  if (isDisabled.value) return;
  pressing.value = true;
  hapticTap(8);
}

function onUp() {
  pressing.value = false;
}

function onClick(e) {
  if (isDisabled.value) return;
  playGuqinPluck(2);
  emit('click', e);
}
</script>

<template>
  <button
    ref="btnEl"
    :type="type"
    :disabled="isDisabled"
    class="mag-btn"
    :class="[`v-${variant}`, `sz-${size}`, `st-${state}`, { hovering, pressing }]"
    :style="{
      '--mx': `${outerX}px`,
      '--my': `${outerY}px`,
      '--ix': `${innerX}px`,
      '--iy': `${innerY}px`,
      '--sx': `${spotX}%`,
      '--sy': `${spotY}%`,
    }"
    @pointermove="onMove"
    @pointerleave="onLeave"
    @pointercancel="onLeave"
    @blur="onLeave"
    :aria-busy="state === 'loading'"
    @keydown.enter="onDown" @keyup.enter="onUp"
    @keydown.space="onDown" @keyup.space="onUp"
    @pointerdown="onDown"
    @pointerup="onUp"
    @click="onClick"
  >
    <span class="mag-caustic" aria-hidden="true" />
    <span v-if="state === 'success'" class="mag-ripple" aria-hidden="true" />

    <span class="mag-inner">
      <template v-if="state === 'loading'">
        <svg class="mag-spin" viewBox="0 0 20 20" width="14" height="14" fill="none" aria-hidden="true">
          <circle cx="10" cy="10" r="7.5" stroke="currentColor" stroke-opacity="0.26" stroke-width="2" />
          <path d="M10 2.5a7.5 7.5 0 0 1 7.5 7.5" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" />
        </svg>
        <span>{{ loadingText }}</span>
      </template>

      <template v-else-if="state === 'success'">
        <svg class="mag-check" viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.3" aria-hidden="true">
          <path d="M4.5 10.5l3.5 3.5 7.5-8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <span>{{ successText }}</span>
      </template>

      <template v-else>
        <slot />
      </template>
    </span>
  </button>
</template>

<style scoped>
.mag-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 11px;
  font-weight: 600;
  cursor: pointer;
  overflow: hidden;
  user-select: none;
  transform: translate3d(var(--mx, 0), var(--my, 0), 0) scale(1);
  transition:
    transform 0.24s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.22s ease,
    border-color 0.18s ease,
    background 0.2s ease;
}

.mag-btn.pressing:not(:disabled) {
  transform: translate3d(var(--mx, 0), var(--my, 0), 0) scale(0.955);
}

.mag-btn:disabled {
  opacity: 0.52;
  cursor: not-allowed;
}

.mag-btn.sz-md {
  padding: 9px 18px;
  font-size: 13.5px;
}

.mag-btn.sz-sm {
  padding: 6px 13px;
  font-size: 12.5px;
  border-radius: 9px;
}

/* Variants */
.mag-btn.v-solid {
  border: 1px solid rgba(232, 208, 148, 0.28);
  background: linear-gradient(135deg, var(--jade-900) 0%, var(--jade-700) 100%);
  color: #ffffff;
  box-shadow:
    0 6px 18px rgba(15, 56, 52, 0.24),
    inset 0 1px 0 rgba(255, 248, 224, 0.26);
}

.mag-btn.v-solid:hover:not(:disabled) {
  box-shadow:
    0 10px 26px rgba(20, 73, 68, 0.34),
    0 0 18px rgba(207, 169, 98, 0.28),
    inset 0 1px 0 rgba(255, 248, 224, 0.42);
}

.mag-btn.v-outline {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-950);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  box-shadow: inset 0 1px 0 rgba(255, 248, 224, 0.12);
}

.mag-btn.v-outline:hover:not(:disabled) {
  border-color: #cfa962;
  box-shadow: 0 6px 18px rgba(20, 73, 68, 0.16), 0 0 12px rgba(207, 169, 98, 0.2);
}

.mag-btn.v-gold {
  border: 1px solid rgba(244, 220, 156, 0.55);
  background: linear-gradient(118deg, #e6b86f, #ffdf9e 42%, #efc17e 75%, #ffe3aa);
  background-size: 180% 100%;
  color: #1c1507;
  box-shadow: 0 5px 13px -6px #92502350, inset 0 1px 0 #ffefca;
}
.mag-btn.v-gold:is(:hover,:focus-visible) {
  background-position:100% 0;
}

/* Success Morph State */
.mag-btn.st-success {
  border-color: #3bb0a4;
  background: linear-gradient(135deg, #1b6e5c 0%, #2b9a84 100%);
  color: #fff;
}

.mag-btn.st-error {
  animation: mag-shake 0.32s ease;
}

@keyframes mag-shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-4px); }
  75% { transform: translateX(4px); }
}

/* Optical Curved Bezel Caustic Sheen */
.mag-caustic {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0;
  background: radial-gradient(
    110px circle at var(--sx, 50%) var(--sy, 50%),
    rgba(255, 246, 212, 0.34),
    rgba(76, 196, 184, 0.16) 45%,
    transparent 74%
  );
  transition: opacity 0.22s ease;
}

.mag-btn.hovering:not(:disabled) .mag-caustic {
  opacity: 1;
}

.mag-ripple {
  position: absolute;
  inset: 0;
  pointer-events: none;
  border-radius: inherit;
  border: 1.5px solid rgba(255, 244, 212, 0.72);
  animation: mag-confirm-ring 0.55s ease-out forwards;
}

@keyframes mag-confirm-ring {
  from { transform: scale(0.88); opacity: 0.9; }
  to { transform: scale(1.16); opacity: 0; }
}

.mag-inner {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  transform: translate3d(var(--ix, 0), var(--iy, 0), 0);
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.mag-spin {
  animation: spin-slow 0.85s linear infinite;
}

.mag-check {
  animation: mag-pop 0.28s cubic-bezier(0.22, 1, 0.36, 1);
}

@keyframes mag-pop {
  from { transform: scale(0.5); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  .mag-btn,
  .mag-inner {
    transform: none !important;
  }
}
</style>
