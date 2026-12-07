<script setup>
defineProps({
  active: { type: Boolean, default: true },
  duration: { type: Number, default: 7 },
  colorFrom: { type: String, default: '#22786f' },
  colorVia: { type: String, default: '#d7b46a' },
  borderWidth: { type: Number, default: 1.6 },
});
</script>

<template>
  <span
    v-if="active"
    class="vfx-border-beam"
    :style="{
      '--beam-dur': `${duration}s`,
      '--beam-c1': colorFrom,
      '--beam-c2': colorVia,
      '--beam-bw': `${borderWidth}px`,
    }"
    aria-hidden="true"
  />
</template>

<style scoped>
.vfx-border-beam {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: var(--beam-bw, 1.6px);
  pointer-events: none;
  z-index: 2;
  overflow: hidden;
  -webkit-mask:
    linear-gradient(#fff 0 0) content-box,
    linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
}

.vfx-border-beam::before {
  content: '';
  position: absolute;
  inset: -120%;
  background: conic-gradient(
    from 0deg,
    transparent 0deg,
    transparent 265deg,
    var(--beam-c1, #22786f) 300deg,
    var(--beam-c2, #d7b46a) 338deg,
    transparent 360deg
  );
  animation: beam-orbit var(--beam-dur, 7s) linear infinite;
}

@keyframes beam-orbit {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .vfx-border-beam::before {
    animation: none;
    opacity: 0.35;
  }
}
</style>
