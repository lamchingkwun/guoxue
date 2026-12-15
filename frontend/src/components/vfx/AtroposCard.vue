<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';
import Atropos from 'atropos';
import 'atropos/css';

const props = defineProps({
  disabled: { type: Boolean, default: false },
  holo: { type: Boolean, default: false },
  activeOffset: { type: Number, default: 36 },
  rotateXMax: { type: Number, default: 13 },
  rotateYMax: { type: Number, default: 13 },
  shadowScale: { type: Number, default: 1.03 },
});

const rootEl = ref(null);
const glareX = ref(50);
const glareY = ref(50);
const hovering = ref(false);
let instance = null;

function onMove(e) {
  if (props.disabled || !rootEl.value) return;
  const r = rootEl.value.getBoundingClientRect();
  if (!r.width || !r.height) return;
  glareX.value = Math.round(((e.clientX - r.left) / r.width) * 100);
  glareY.value = Math.round(((e.clientY - r.top) / r.height) * 100);
  hovering.value = true;
}

function onLeave() {
  hovering.value = false;
}

function mountAtropos() {
  destroyAtropos();
  if (props.disabled || !rootEl.value) return;
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
  try {
    instance = Atropos({
      el: rootEl.value,
      activeOffset: props.activeOffset,
      rotateXMax: props.rotateXMax,
      rotateYMax: props.rotateYMax,
      shadowScale: props.shadowScale,
      shadow: true,
      highlight: true,
      rotateTouch: false,
      duration: 240,
    });
  } catch {
    instance = null;
  }
}

function destroyAtropos() {
  if (instance) {
    try {
      instance.destroy();
    } catch {
      /* ignore */
    }
    instance = null;
  }
}

watch(() => props.disabled, () => mountAtropos());
onMounted(mountAtropos);
onBeforeUnmount(destroyAtropos);
</script>

<template>
  <div v-if="disabled" class="atropos-static">
    <slot />
  </div>
  <div
    v-else
    ref="rootEl"
    class="atropos celestial-atropos"
    :class="{ 'has-holo': holo, 'is-hover': hovering }"
    :style="{ '--gx': `${glareX}%`, '--gy': `${glareY}%` }"
    @pointermove="onMove"
    @pointerleave="onLeave"
  >
    <div class="atropos-scale">
      <div class="atropos-rotate">
        <div class="atropos-inner celestial-atropos-inner">
          <slot />
          <div v-if="holo" class="holo-ambient-sweep" aria-hidden="true" />
          <div v-if="holo" class="holo-pointer-foil" aria-hidden="true" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.celestial-atropos {
  width: 100%;
  display: block;
}

.celestial-atropos-inner {
  border-radius: inherit;
  position: relative;
  overflow: hidden;
}

/* Periodic luxury silk-gold specular gleam even before hover */
.holo-ambient-sweep {
  position: absolute;
  inset: 0;
  pointer-events: none;
  border-radius: inherit;
  z-index: 4;
  background: linear-gradient(
    112deg,
    transparent 24%,
    rgba(232, 208, 148, 0.16) 44%,
    rgba(255, 252, 240, 0.28) 50%,
    rgba(76, 196, 184, 0.14) 56%,
    transparent 76%
  );
  background-size: 260% 260%;
  animation: holo-drift 7.5s ease-in-out infinite;
}

@keyframes holo-drift {
  0%, 15% { background-position: 140% 0%; }
  48%, 100% { background-position: -60% 100%; }
}

/* Interactive pointer-tracking iridescent celadon/gold foil spotlight */
.holo-pointer-foil {
  position: absolute;
  inset: 0;
  pointer-events: none;
  border-radius: inherit;
  z-index: 5;
  opacity: 0;
  background:
    radial-gradient(
      340px circle at var(--gx, 50%) var(--gy, 50%),
      rgba(246, 224, 162, 0.34),
      rgba(76, 196, 184, 0.2) 38%,
      rgba(162, 130, 232, 0.08) 62%,
      transparent 78%
    );
  transition: opacity 0.22s ease;
}

.celestial-atropos.is-hover .holo-pointer-foil,
.celestial-atropos.atropos-active .holo-pointer-foil {
  opacity: 1;
}

.atropos-static {
  width: 100%;
}

@media (prefers-reduced-motion: reduce) {
  .holo-ambient-sweep {
    animation: none;
    opacity: 0;
  }
}
</style>
