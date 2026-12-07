<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';
import Atropos from 'atropos';
import 'atropos/css';

const props = defineProps({
  disabled: { type: Boolean, default: false },
  holo: { type: Boolean, default: false },
  activeOffset: { type: Number, default: 28 },
  rotateXMax: { type: Number, default: 12 },
  rotateYMax: { type: Number, default: 12 },
  shadowScale: { type: Number, default: 1.02 },
});

const rootEl = ref(null);
let instance = null;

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
      duration: 280,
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
  <div v-else ref="rootEl" class="atropos celestial-atropos" :class="{ 'has-holo': holo }">
    <div class="atropos-scale">
      <div class="atropos-rotate">
        <div class="atropos-inner celestial-atropos-inner">
          <slot />
          <div v-if="holo" class="holo-sheen" aria-hidden="true" />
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

.holo-sheen {
  position: absolute;
  inset: 0;
  pointer-events: none;
  border-radius: inherit;
  opacity: 0;
  background: linear-gradient(
    118deg,
    transparent 18%,
    rgba(232, 208, 148, 0.22) 38%,
    rgba(76, 196, 184, 0.18) 52%,
    rgba(255, 248, 224, 0.28) 64%,
    transparent 82%
  );
  mix-blend-mode: soft-light;
  transition: opacity 0.28s ease;
}

.celestial-atropos:hover .holo-sheen,
.celestial-atropos.atropos-active .holo-sheen {
  opacity: 1;
}

.atropos-static {
  width: 100%;
}
</style>
