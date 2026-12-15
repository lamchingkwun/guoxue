<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue';

const props = defineProps({
  text: { type: String, required: true },
  disabled: { type: Boolean, default: false },
  speed: { type: Number, default: 36 }, // ms per tick
});

const CLASSICAL_GLYPHS = '☰☱☲☳☴☵☶☷甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥乾坤震巽坎离艮兑';
const displayed = ref(props.text);
let timer = null;

function runDecrypt(target) {
  clearInterval(timer);
  const full = String(target || '');
  if (!full || props.disabled || (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)) {
    displayed.value = full;
    return;
  }

  let revealed = 0;
  let tick = 0;
  const chars = Array.from(full);
  const step = Math.max(1, Math.ceil(chars.length / 26));

  timer = setInterval(() => {
    tick += 1;
    if (tick % 2 === 0) revealed += step;

    let out = '';
    for (let i = 0; i < chars.length; i++) {
      const ch = chars[i];
      if (i < revealed || /[\s，。、「」《》？！：；·—\-()]/.test(ch)) {
        out += ch;
      } else {
        const gIdx = (i * 7 + tick * 13) % CLASSICAL_GLYPHS.length;
        out += CLASSICAL_GLYPHS[gIdx];
      }
    }
    displayed.value = out;

    if (revealed >= chars.length) {
      displayed.value = full;
      clearInterval(timer);
      timer = null;
    }
  }, props.speed);
}

watch(() => props.text, (v) => runDecrypt(v));
onMounted(() => runDecrypt(props.text));
onBeforeUnmount(() => clearInterval(timer));
</script>

<template>
  <span class="vfx-decrypt">{{ displayed }}</span>
</template>

<style scoped>
.vfx-decrypt {
  display: inline;
}
</style>
