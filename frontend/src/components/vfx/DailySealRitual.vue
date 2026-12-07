<script setup>
import { ref, onBeforeUnmount } from 'vue';
import { burstGoldDust, hapticTap } from '../../utils/vfx/celebrate.js';
import { playBronzeBell, playGuqinPluck } from '../../utils/vfx/soundscape.js';

const props = defineProps({
  dayGanzhi: { type: String, default: '乙卯' },
  dateLabel: { type: String, default: '' },
  lunarLabel: { type: String, default: '' },
  motionLevel: { type: String, default: 'rich' },
});

const emit = defineEmits(['unseal', 'skip-forever']);

const charging = ref(false);
const cracking = ref(false);
const progress = ref(0);
let rafId = 0;

const CIRC = 2 * Math.PI * 58;

function triggerCrack() {
  if (cracking.value || charging.value) return;
  if (props.motionLevel === 'minimal') {
    emit('unseal');
    return;
  }
  charging.value = true;
  progress.value = 0;
  hapticTap(12);
  playGuqinPluck(1);
  const start = performance.now();
  const duration = 680;

  const step = (now) => {
    const pct = Math.min(100, ((now - start) / duration) * 100);
    progress.value = pct;
    if (pct >= 45 && pct < 52) {
      playGuqinPluck(3);
    }
    if (pct >= 100) {
      charging.value = false;
      cracking.value = true;
      playBronzeBell();
      hapticTap([14, 30, 22]);
      burstGoldDust({
        motionLevel: props.motionLevel,
        intensity: 'grand',
        origin: { x: 0.62, y: 0.45 },
      });
      setTimeout(() => {
        emit('unseal');
      }, 420);
      return;
    }
    rafId = requestAnimationFrame(step);
  };
  rafId = requestAnimationFrame(step);
}

onBeforeUnmount(() => {
  if (rafId) cancelAnimationFrame(rafId);
});
</script>

<template>
  <div class="seal-ritual-box" :class="{ charging, cracking }">
    <div class="sr-top-bar">
      <span class="sr-kicker">{{ dateLabel }} · {{ lunarLabel }}</span>
      <div class="sr-skip-links">
        <button type="button" class="sr-link" @click="emit('unseal')">直接查看</button>
        <button type="button" class="sr-link muted" @click="emit('skip-forever')">以后直达</button>
      </div>
    </div>

    <div class="sr-center">
      <button
        type="button"
        class="imperial-seal-btn"
        :class="{ charging, cracking }"
        @click="triggerCrack"
      >
        <svg viewBox="0 0 132 132" width="144" height="144" class="seal-progress-ring" aria-hidden="true">
          <circle cx="66" cy="66" r="58" fill="none" stroke="rgba(207, 169, 98, 0.24)" stroke-width="2.5" stroke-dasharray="4 5" />
          <circle
            cx="66"
            cy="66"
            r="58"
            fill="none"
            stroke="#e8c878"
            stroke-width="3.6"
            stroke-linecap="round"
            :stroke-dasharray="CIRC"
            :stroke-dashoffset="CIRC * (1 - progress / 100)"
            transform="rotate(-90 66 66)"
          />
        </svg>

        <div class="seal-medallion">
          <span class="seal-half left-half" />
          <span class="seal-half right-half" />
          <div class="seal-core-copy">
            <span class="seal-mini">今日封缄</span>
            <strong class="seal-gz">{{ dayGanzhi }}</strong>
            <span class="seal-cta">{{ charging ? '流金启封中…' : '轻触解印' }}</span>
          </div>
        </div>
      </button>

      <h3 class="sr-title">启封今日东方心法与能量签</h3>
      <p class="sr-sub">
        片刻凝神，亲手揭开「{{ dayGanzhi }}」流日主调、3 分钟微行动与隐藏金箔锦囊
      </p>
    </div>
  </div>
</template>

<style scoped>
.seal-ritual-box {
  position: relative;
  min-height: 340px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 6px 4px 10px;
}

.sr-top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.sr-kicker {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade-700);
  letter-spacing: 0.04em;
}

.sr-skip-links {
  display: inline-flex;
  gap: 10px;
}

.sr-link {
  border: none;
  background: transparent;
  font-size: 12px;
  color: var(--ink-500);
  cursor: pointer;
  padding: 2px 4px;
}

.sr-link:hover {
  color: var(--jade-950);
  text-decoration: underline;
}

.sr-link.muted {
  color: var(--ink-400);
}

.sr-center {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 12px;
  padding: 18px 8px;
}

.imperial-seal-btn {
  position: relative;
  width: 148px;
  height: 148px;
  border-radius: 50%;
  border: none;
  background: transparent;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.25s var(--ease-spring), filter 0.25s ease;
}

.imperial-seal-btn:hover {
  transform: scale(1.05);
  filter: drop-shadow(0 0 26px rgba(232, 200, 120, 0.45));
}

.imperial-seal-btn.charging {
  transform: scale(0.95);
  filter: drop-shadow(0 0 38px rgba(232, 200, 120, 0.72));
}

.seal-progress-ring {
  position: absolute;
  inset: 2px;
  pointer-events: none;
}

.seal-medallion {
  position: relative;
  width: 112px;
  height: 112px;
  border-radius: 26px;
  transform: rotate(0deg);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1.5px solid rgba(232, 200, 120, 0.65);
  box-shadow:
    0 12px 32px rgba(10, 26, 24, 0.34),
    inset 0 1px 0 rgba(255, 244, 212, 0.45);
  background: linear-gradient(145deg, rgba(20, 73, 68, 0.92) 0%, rgba(13, 38, 35, 0.96) 100%);
  transition: transform 0.36s var(--ease-spring), opacity 0.36s ease;
}

.seal-half {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 50%;
  background: linear-gradient(145deg, rgba(207, 169, 98, 0.18), transparent);
  transition: transform 0.38s var(--ease-spring), opacity 0.35s ease;
  pointer-events: none;
}

.seal-half.left-half {
  left: 0;
  border-right: 1px dashed rgba(232, 208, 148, 0.28);
}

.seal-half.right-half {
  right: 0;
}

.imperial-seal-btn.cracking .left-half {
  transform: translateX(-28px) rotate(-10deg);
  opacity: 0;
}

.imperial-seal-btn.cracking .right-half {
  transform: translateX(28px) rotate(10deg);
  opacity: 0;
}

.imperial-seal-btn.cracking .seal-medallion {
  transform: scale(1.18);
  opacity: 0;
}

.seal-core-copy {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  color: #f6e7c1;
}

.seal-mini {
  font-size: 10px;
  letter-spacing: 0.14em;
  opacity: 0.78;
}

.seal-gz {
  font-family: var(--font-serif);
  font-size: 30px;
  line-height: 1.15;
  letter-spacing: 0.08em;
  color: #f4d892;
  text-shadow: 0 0 14px rgba(232, 200, 120, 0.45);
}

.seal-cta {
  font-size: 10.5px;
  padding: 1px 8px;
  border-radius: 999px;
  background: rgba(232, 200, 120, 0.18);
  color: #f5e2b5;
  margin-top: 2px;
}

.sr-title {
  margin: 4px 0 0;
  font-family: var(--font-serif);
  font-size: 20px;
  color: var(--jade-950);
}

.sr-sub {
  margin: 0;
  font-size: 13px;
  color: var(--ink-500);
  max-width: 360px;
  line-height: 1.6;
}
</style>
