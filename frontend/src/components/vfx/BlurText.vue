<script setup>
import { computed } from 'vue';

// Inspired by React Bits BlurText — poetic ink-crystallization word/clause reveal
const props = defineProps({
  text: { type: String, default: '' },
  disabled: { type: Boolean, default: false },
  delayMs: { type: Number, default: 42 },
});

const segments = computed(() => {
  const raw = String(props.text || '');
  if (!raw) return [];
  // Group Chinese text smoothly in 2-character poetic beats (or whitespace-delimited tokens)
  const out = [];
  let buf = '';
  for (const ch of raw) {
    if (!buf && out.length && /[，。、；：！？·」）]/.test(ch)) {
      out[out.length-1]+=ch;
      continue;
    }
    buf += ch;
    if (buf.length >= 2 || /[，。、；：！？·「」—\s]/.test(ch)) {
      out.push(buf);
      buf = '';
    }
  }
  if (buf) out.push(buf);
  return out;
});
</script>

<template>
  <span v-if="disabled" class="blur-text-static">{{ text }}</span>
  <span v-else :key="text" class="blur-text-wrap">
    <span
      v-for="(seg, idx) in segments"
      :key="idx"
      class="blur-seg"
      :style="{ animationDelay: `${Math.min(idx * delayMs, 680)}ms` }"
    >{{ seg }}</span>
  </span>
</template>

<style scoped>
.blur-text-wrap {
  display: inline;
}

.blur-seg {
  display: inline-block;
  white-space: pre-wrap;
  opacity: 0;
  filter: blur(7px);
  transform: translateY(6px);
  animation: ink-focus 0.56s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

@keyframes ink-focus {
  to {
    opacity: 1;
    filter: blur(0);
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .blur-seg {
    animation: none;
    opacity: 1;
    filter: none;
    transform: none;
  }
}
</style>
