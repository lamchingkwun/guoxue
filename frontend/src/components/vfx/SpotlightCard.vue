<script setup>
import { ref } from 'vue';

const props = defineProps({
  tone: { type: String, default: 'jade' }, // 'jade' | 'gold' | 'subtle'
  disabled: { type: Boolean, default: false },
  tag: { type: String, default: 'div' },
});

const cardEl = ref(null);
const posX = ref(0);
const posY = ref(0);
const hovering = ref(false);

function onMove(e) {
  if (props.disabled || !cardEl.value) return;
  const rect = cardEl.value.getBoundingClientRect();
  posX.value = e.clientX - rect.left;
  posY.value = e.clientY - rect.top;
  hovering.value = true;
}

function onLeave() {
  hovering.value = false;
}
</script>

<template>
  <component
    :is="tag"
    ref="cardEl"
    class="vfx-spotlight-card"
    :class="[`tone-${tone}`, { 'is-hovering': hovering && !disabled }]"
    :style="{
      '--spot-x': `${posX}px`,
      '--spot-y': `${posY}px`,
    }"
    @pointermove="onMove"
    @pointerleave="onLeave"
  >
    <div v-if="!disabled" class="vfx-spot-layer" aria-hidden="true" />
    <div v-if="!disabled" class="vfx-spot-border" aria-hidden="true" />
    <slot name="overlay" />
    <div class="vfx-spot-content">
      <slot />
    </div>
  </component>
</template>

<style scoped>
.vfx-spotlight-card {
  position: relative;
  overflow: hidden;
}

.vfx-spot-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.24s ease;
  z-index: 0;
}

.vfx-spot-border {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: 1.5px;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.24s ease;
  z-index: 2;
  background: radial-gradient(
    240px circle at var(--spot-x) var(--spot-y),
    rgba(232, 208, 148, 0.92),
    rgba(59, 176, 164, 0.52) 48%,
    transparent 76%
  );
  -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
}

.vfx-spotlight-card.is-hovering .vfx-spot-layer,
.vfx-spotlight-card.is-hovering .vfx-spot-border {
  opacity: 1;
}

.vfx-spotlight-card.tone-jade .vfx-spot-layer {
  background: radial-gradient(
    320px circle at var(--spot-x) var(--spot-y),
    rgba(59, 176, 164, 0.24),
    rgba(207, 169, 98, 0.1) 46%,
    transparent 74%
  );
}

.vfx-spotlight-card.tone-gold .vfx-spot-layer {
  background: radial-gradient(
    320px circle at var(--spot-x) var(--spot-y),
    rgba(232, 208, 148, 0.3),
    rgba(59, 176, 164, 0.11) 48%,
    transparent 74%
  );
}

.vfx-spotlight-card.tone-subtle .vfx-spot-layer {
  background: radial-gradient(
    280px circle at var(--spot-x) var(--spot-y),
    rgba(59, 176, 164, 0.16),
    rgba(207, 169, 98, 0.06) 50%,
    transparent 74%
  );
}

.vfx-spot-content {
  position: relative;
  z-index: 1;
  width: 100%;
  height: 100%;
  display: inherit;
  flex-direction: inherit;
  align-items: inherit;
  justify-content: inherit;
  gap: inherit;
}
</style>
