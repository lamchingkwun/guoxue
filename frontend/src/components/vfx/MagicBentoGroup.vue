<script setup>
import { ref, onBeforeUnmount } from 'vue';

// Inspired by React Bits MagicBento: shared pointer proximity lighting across sibling bento cards
const props = defineProps({
  tag: { type: String, default: 'div' },
  disabled: { type: Boolean, default: false },
  glowColor: { type: String, default: 'rgba(232, 208, 148, 0.42)' },
  radius: { type: Number, default: 280 },
});

const rootEl = ref(null);
let rafId = 0;
let lastX = 0;
let lastY = 0;
let inside = false;

function updateCards() {
  rafId = 0;
  const el = rootEl.value;
  if (!el) return;
  const children = el.children;
  for (let i = 0; i < children.length; i += 1) {
    const child = children[i];
    if (!(child instanceof HTMLElement)) continue;
    if (!inside || props.disabled) {
      child.style.setProperty('--mb-alpha', '0');
      continue;
    }
    const rect = child.getBoundingClientRect();
    const x = lastX - rect.left;
    const y = lastY - rect.top;
    // Distance from pointer to nearest point on card box
    const dx = Math.max(0, rect.left - lastX, lastX - rect.right);
    const dy = Math.max(0, rect.top - lastY, lastY - rect.bottom);
    const dist = Math.hypot(dx, dy);
    const intensity = Math.max(0, 1 - dist / props.radius);
    child.style.setProperty('--mb-x', `${x.toFixed(1)}px`);
    child.style.setProperty('--mb-y', `${y.toFixed(1)}px`);
    child.style.setProperty('--mb-alpha', intensity.toFixed(3));
  }
}

function onPointerMove(e) {
  if (props.disabled) return;
  lastX = e.clientX;
  lastY = e.clientY;
  inside = true;
  if (!rafId) {
    rafId = requestAnimationFrame(updateCards);
  }
}

function onPointerLeave() {
  inside = false;
  if (!rafId) {
    rafId = requestAnimationFrame(updateCards);
  }
}

onBeforeUnmount(() => {
  if (rafId) cancelAnimationFrame(rafId);
});
</script>

<template>
  <component
    :is="tag"
    ref="rootEl"
    class="magic-bento-group"
    :style="{ '--mb-glow': glowColor }"
    @pointermove="onPointerMove"
    @pointerleave="onPointerLeave"
  >
    <slot />
  </component>
</template>

<style scoped>
.magic-bento-group :deep(> *) {
  position: relative;
  --mb-x: -999px;
  --mb-y: -999px;
  --mb-alpha: 0;
}

/* Shared proximity border halo — follows cursor even across sibling gaps */
.magic-bento-group :deep(> *)::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: 1.25px;
  background: radial-gradient(
    260px circle at var(--mb-x) var(--mb-y),
    var(--mb-glow, rgba(232, 208, 148, 0.52)),
    rgba(59, 176, 164, 0.24) 44%,
    transparent 74%
  );
  -webkit-mask:
    linear-gradient(#fff 0 0) content-box,
    linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  opacity: var(--mb-alpha, 0);
  pointer-events: none;
  z-index: 3;
  transition: opacity 0.22s ease;
}
</style>
