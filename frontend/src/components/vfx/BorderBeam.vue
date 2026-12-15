<script setup>
defineProps({
  active: { type: Boolean, default: true },
  duration: { type: Number, default: 6 },
  colorFrom: { type: String, default: '#28867c' },
  colorVia: { type: String, default: '#e2bd6a' },
  borderWidth: { type: Number, default: 2.3 },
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
  padding: var(--beam-bw, 2.3px);
  pointer-events: none;
  z-index: 3;
  overflow: hidden;
  -webkit-mask:
    linear-gradient(#fff 0 0) content-box,
    linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  filter: drop-shadow(0 0 8px rgba(207, 169, 98, 0.35));
}

.vfx-border-beam::before {
  content: '';
  position: absolute;
  inset: -135%;
  background: conic-gradient(
    from 0deg,
    transparent 0deg,
    transparent 70deg,
    var(--beam-c1, #28867c) 115deg,
    var(--beam-c2, #e2bd6a) 148deg,
    transparent 175deg,
    transparent 250deg,
    var(--beam-c1, #28867c) 295deg,
    var(--beam-c2, #e2bd6a) 332deg,
    transparent 360deg
  );
  animation: beam-orbit var(--beam-dur, 6s) linear infinite;
}

@keyframes beam-orbit {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .vfx-border-beam::before {
    animation: none;
    opacity: 0.4;
  }
}
</style>
