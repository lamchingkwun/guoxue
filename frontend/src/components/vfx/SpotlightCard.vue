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
  transition: opacity 0.25s ease;
  z-index: 0;
}

.vfx-spotlight-card.is-hovering .vfx-spot-layer {
  opacity: 1;
}

.vfx-spotlight-card.tone-jade .vfx-spot-layer {
  background: radial-gradient(
    280px circle at var(--spot-x) var(--spot-y),
    rgba(40, 134, 124, 0.14),
    rgba(207, 169, 98, 0.05) 45%,
    transparent 74%
  );
}

.vfx-spotlight-card.tone-gold .vfx-spot-layer {
  background: radial-gradient(
    280px circle at var(--spot-x) var(--spot-y),
    rgba(207, 169, 98, 0.2),
    rgba(40, 134, 124, 0.06) 48%,
    transparent 74%
  );
}

.vfx-spotlight-card.tone-subtle .vfx-spot-layer {
  background: radial-gradient(
    240px circle at var(--spot-x) var(--spot-y),
    rgba(40, 134, 124, 0.09),
    transparent 72%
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
