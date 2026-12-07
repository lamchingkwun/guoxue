<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue';

const props = defineProps({
  value: { type: Number, required: true },
  duration: { type: Number, default: 780 },
  decimals: { type: Number, default: 0 },
  disabled: { type: Boolean, default: false },
});

const current = ref(props.value);
let rafId = 0;

function animateTo(target) {
  cancelAnimationFrame(rafId);
  const to = Number(target) || 0;
  if (props.disabled || (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)) {
    current.value = to;
    return;
  }
  const from = Number(current.value) || 0;
  if (Math.abs(to - from) < 0.01) {
    current.value = to;
    return;
  }
  const start = performance.now();
  const dur = Math.max(180, props.duration);
  const step = (now) => {
    const p = Math.min(1, (now - start) / dur);
    // Exponential ease-out
    const eased = p === 1 ? 1 : 1 - Math.pow(2, -10 * p);
    current.value = from + (to - from) * eased;
    if (p < 1) {
      rafId = requestAnimationFrame(step);
    } else {
      current.value = to;
    }
  };
  rafId = requestAnimationFrame(step);
}

watch(() => props.value, (v) => animateTo(v));
onMounted(() => {
  if (!props.disabled) {
    current.value = Math.max(0, (Number(props.value) || 0) - 22);
    animateTo(props.value);
  }
});
onBeforeUnmount(() => cancelAnimationFrame(rafId));
</script>

<template>
  <span class="vfx-ticker">{{ decimals > 0 ? current.toFixed(decimals) : Math.round(current) }}</span>
</template>

<style scoped>
.vfx-ticker {
  font-variant-numeric: tabular-nums;
}
</style>
