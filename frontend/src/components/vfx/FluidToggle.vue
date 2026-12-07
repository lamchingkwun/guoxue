<script setup>
import { ref } from 'vue';
import { playBambooClick } from '../../utils/vfx/soundscape.js';
import { hapticTap } from '../../utils/vfx/celebrate.js';

// Inspired by dinggao.design Fluid Toggle Switch (velocity-stretched spring thumb + inner glow)
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  label: { type: String, default: '' },
  desc: { type: String, default: '' },
  disabled: { type: Boolean, default: false },
});

const emit = defineEmits(['update:modelValue', 'change']);
const stretching = ref(false);

function toggle() {
  if (props.disabled) return;
  stretching.value = true;
  const next = !props.modelValue;
  playBambooClick(next ? 3 : 1);
  hapticTap(8);
  emit('update:modelValue', next);
  emit('change', next);
  setTimeout(() => {
    stretching.value = false;
  }, 190);
}
</script>

<template>
  <button
    type="button"
    role="switch"
    :aria-checked="modelValue"
    :disabled="disabled"
    class="fluid-toggle"
    :class="{ on: modelValue, stretching, disabled }"
    @click="toggle"
  >
    <span class="ft-track" aria-hidden="true">
      <span class="ft-glow" />
      <span class="ft-thumb" />
    </span>
    <span v-if="label || desc" class="ft-copy">
      <strong v-if="label">{{ label }}</strong>
      <em v-if="desc">{{ desc }}</em>
    </span>
  </button>
</template>

<style scoped>
.fluid-toggle {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  border: none;
  background: transparent;
  padding: 2px 0;
  cursor: pointer;
  text-align: left;
  color: var(--ink-700);
}

.fluid-toggle.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.ft-track {
  position: relative;
  width: 40px;
  height: 22px;
  border-radius: 999px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-strong);
  flex-shrink: 0;
  transition: background 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease;
  overflow: hidden;
}

.fluid-toggle.on .ft-track {
  background: linear-gradient(135deg, var(--jade-900) 0%, var(--jade-700) 100%);
  border-color: rgba(232, 208, 148, 0.55);
  box-shadow: 0 0 12px rgba(59, 176, 164, 0.35);
}

.ft-glow {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 75% 50%, rgba(232, 208, 148, 0.34), transparent 65%);
  opacity: 0;
  transition: opacity 0.24s ease;
}

.fluid-toggle.on .ft-glow {
  opacity: 1;
}

.ft-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 16px;
  height: 16px;
  border-radius: 999px;
  background: #ffffff;
  box-shadow: 0 2px 6px rgba(10, 28, 25, 0.32);
  transition:
    transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
    width 0.16s ease,
    left 0.28s cubic-bezier(0.22, 1, 0.36, 1);
}

.fluid-toggle.stretching .ft-thumb {
  width: 21px;
}

.fluid-toggle.on .ft-thumb {
  left: 20px;
  background: #fdf6e2;
}

.fluid-toggle.on.stretching .ft-thumb {
  left: 15px;
}

.ft-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.ft-copy strong {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-900);
}

.ft-copy em {
  font-style: normal;
  font-size: 11px;
  color: var(--ink-500);
}
</style>
