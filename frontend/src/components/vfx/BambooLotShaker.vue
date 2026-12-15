<script setup>
import { ref, onBeforeUnmount } from 'vue';
import gsap from 'gsap';
import { playBambooClick, playBronzeBell } from '../../utils/vfx/soundscape.js';
import { burstGoldDust, hapticTap } from '../../utils/vfx/celebrate.js';

const props = defineProps({
  motionLevel: { type: String, default: 'rich' },
});

const emit = defineEmits(['drawn']);

const cylinderEl = ref(null);
const winningSlipEl = ref(null);
const shaking = ref(false);
const launched = ref(false);
const progress = ref(0);
const motionEnabled = ref(false);

let shakeTween = null;
let rafId = 0;
let lastClack = -1;
let lastMotionShake = 0;

const SLIPS = Array.from({ length: 11 }, (_, i) => ({
  id: i,
  rot: -18 + i * 3.6,
  x: -36 + i * 7.2,
  h: 64 + ((i * 11) % 16),
}));

function startShake() {
  if (shaking.value || launched.value) return;
  shaking.value = true;
  progress.value = 0;
  lastClack = -1;
  hapticTap(14);
  playBambooClick(0);

  if (cylinderEl.value && props.motionLevel !== 'minimal') {
    shakeTween?.kill();
    shakeTween = gsap.to(cylinderEl.value, {
      rotation: 9,
      x: 7,
      y: -4,
      duration: 0.085,
      repeat: -1,
      yoyo: true,
      ease: 'sine.inOut',
    });
  }

  const start = performance.now();
  const duration = 1350;
  const tick = (now) => {
    const pct = Math.min(100, ((now - start) / duration) * 100);
    progress.value = pct;
    const step = Math.floor(pct / 16);
    if (step > lastClack && step < 7) {
      lastClack = step;
      playBambooClick(step % 5);
      hapticTap(8);
    }
    if (pct >= 100) {
      finishShake();
      return;
    }
    rafId = requestAnimationFrame(tick);
  };
  rafId = requestAnimationFrame(tick);
}

function finishShake() {
  shaking.value = false;
  launched.value = true;
  shakeTween?.kill();
  if (cylinderEl.value) {
    gsap.to(cylinderEl.value, { rotation: 0, x: 0, y: 0, duration: 0.25, ease: 'power2.out' });
  }
  playBronzeBell();
  hapticTap([15, 35, 24]);
  burstGoldDust({ motionLevel: props.motionLevel, intensity: 'grand', origin: { x: 0.5, y: 0.45 } });

  if (winningSlipEl.value && props.motionLevel !== 'minimal') {
    gsap.fromTo(
      winningSlipEl.value,
      { y: 20, opacity: 0, scale: 0.85 },
      { y: -44, opacity: 1, scale: 1.06, duration: 0.48, ease: 'back.out(1.8)' },
    );
  }
  setTimeout(() => {
    launched.value = false;
    progress.value = 0;
    emit('drawn');
  }, 560);
}

function onDeviceMotion(e) {
  const acc = e.accelerationIncludingGravity;
  if (!acc) return;
  const mag = Math.abs(acc.x || 0) + Math.abs(acc.y || 0) + Math.abs(acc.z || 0);
  const now = performance.now();
  if (mag > 26 && now - lastMotionShake > 1600) {
    lastMotionShake = now;
    startShake();
  }
}

async function enablePhoneShake() {
  if (typeof window === 'undefined' || !('DeviceMotionEvent' in window)) return;
  try {
    if (typeof DeviceMotionEvent.requestPermission === 'function') {
      const state = await DeviceMotionEvent.requestPermission();
      if (state !== 'granted') return;
    }
    window.addEventListener('devicemotion', onDeviceMotion);
    motionEnabled.value = true;
  } catch {
    /* ignore */
  }
}

onBeforeUnmount(() => {
  shakeTween?.kill();
  if (rafId) cancelAnimationFrame(rafId);
  if (motionEnabled.value) {
    window.removeEventListener('devicemotion', onDeviceMotion);
  }
});
</script>

<template>
  <div class="shaker-stage">
    <div class="shaker-visual" @click="startShake">
      <!-- Ejected Glowing Golden Fortune Slip -->
      <div ref="winningSlipEl" class="ejected-slip" :class="{ visible: launched }">
        <span>灵签出筒</span>
      </div>

      <!-- Carved Jade-Bamboo Lot Cylinder -->
      <div ref="cylinderEl" class="bamboo-cylinder" :class="{ shaking }">
        <!-- 11 Protruding Bamboo Slips -->
        <div class="slips-fan">
          <span
            v-for="s in SLIPS"
            :key="s.id"
            class="bamboo-slip"
            :style="{
              transform: `translateX(${s.x}px) rotate(${s.rot}deg)`,
              height: `${s.h}px`,
            }"
          />
        </div>

        <!-- Cylinder Body -->
        <div class="cyl-rim" />
        <div class="cyl-body">
          <div class="cyl-ring top-ring" />
          <div class="cyl-emblem">
            <span class="cyl-char">签</span>
            <span class="cyl-sub">百签圣筒</span>
          </div>
          <div class="cyl-ring bot-ring" />
        </div>
      </div>
    </div>

    <!-- Shake Progress Bar -->
    <div class="shake-meter">
      <div class="shake-fill" :style="{ width: `${progress}%` }" />
    </div>

    <div class="shaker-actions">
      <button type="button" class="btn-solid" :disabled="shaking || launched" @click="startShake">
        {{ shaking ? '正在摇动签筒…' : launched ? '灵签跃出！' : '轻点摇动签筒出签' }}
      </button>
      <button
        v-if="!motionEnabled"
        type="button"
        class="shake-sensor-link"
        @click="enablePhoneShake"
      >
        手机可开启「摇一摇」体感
      </button>
      <span v-else class="shake-sensor-on">✦ 手机摇一摇体感已开启</span>
    </div>
  </div>
</template>

<style scoped>
.shaker-stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  padding: 16px 0 4px;
}

.shaker-visual {
  position: relative;
  width: 210px;
  height: 214px;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  cursor: pointer;
  user-select: none;
}

.ejected-slip {
  position: absolute;
  top: 26px;
  left: 50%;
  transform: translateX(-50%);
  width: 26px;
  height: 92px;
  border-radius: 6px 6px 3px 3px;
  background: linear-gradient(180deg, #f8e4a8 0%, #d4a64a 100%);
  border: 1.5px solid #fff3cf;
  box-shadow: 0 0 26px rgba(242, 210, 128, 0.85);
  display: flex;
  align-items: center;
  justify-content: center;
  writing-mode: vertical-rl;
  font-family: var(--font-serif);
  font-size: 11px;
  font-weight: 700;
  color: #3d2807;
  letter-spacing: 0.16em;
  opacity: 0;
  pointer-events: none;
  z-index: 4;
}

.ejected-slip.visible {
  opacity: 1;
}

.bamboo-cylinder {
  position: relative;
  width: 112px;
  height: 156px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  transform-origin: center 80%;
  filter: drop-shadow(0 16px 26px rgba(8, 22, 20, 0.36));
}

.slips-fan {
  position: absolute;
  bottom: 108px;
  left: 50%;
  width: 0;
  height: 0;
  z-index: 1;
}

.bamboo-slip {
  position: absolute;
  bottom: 0;
  left: -5px;
  width: 10px;
  border-radius: 4px 4px 1px 1px;
  background: linear-gradient(180deg, #f1dca5 0%, #c99d4e 68%, #9b732e 100%);
  border: 1px solid rgba(255, 245, 212, 0.52);
  transform-origin: bottom center;
  transition: transform 0.15s ease;
}

.bamboo-cylinder.shaking .bamboo-slip:nth-child(odd) {
  animation: slip-jostle 0.16s ease-in-out infinite alternate;
}

.bamboo-cylinder.shaking .bamboo-slip:nth-child(even) {
  animation: slip-jostle 0.19s ease-in-out infinite alternate-reverse;
}

@keyframes slip-jostle {
  from { margin-bottom: 0; }
  to { margin-bottom: 11px; }
}

.cyl-rim {
  position: relative;
  z-index: 3;
  width: 104px;
  height: 18px;
  border-radius: 50%;
  background: radial-gradient(ellipse at center, #0e2421 48%, #265952 80%, #cfa962 100%);
  border: 1.5px solid #e6c678;
  margin-bottom: -9px;
}

.cyl-body {
  position: relative;
  z-index: 2;
  width: 104px;
  height: 122px;
  border-radius: 10px 10px 22px 22px;
  background: linear-gradient(90deg, #0f3834 0%, #1c5f58 34%, #26786f 54%, #13443f 84%, #0c2b28 100%);
  border: 1.5px solid rgba(232, 200, 120, 0.58);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.cyl-ring {
  position: absolute;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, #9a742c, #f0d794, #9a742c);
  opacity: 0.78;
}

.top-ring { top: 14px; }
.bot-ring { bottom: 16px; }

.cyl-emblem {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px 12px;
  border-radius: 12px;
  border: 1px solid rgba(232, 200, 120, 0.48);
  background: rgba(12, 34, 31, 0.56);
}

.cyl-char {
  font-family: var(--font-serif);
  font-size: 26px;
  line-height: 1.1;
  color: #f4d892;
  text-shadow: 0 0 12px rgba(232, 200, 120, 0.45);
}

.cyl-sub {
  font-size: 9.5px;
  letter-spacing: 0.14em;
  color: rgba(244, 216, 146, 0.8);
}

.shake-meter {
  width: 210px;
  height: 5px;
  border-radius: 999px;
  background: var(--border-hairline);
  overflow: hidden;
}

.shake-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #28867c, #e8c97a);
  transition: width 0.08s linear;
}

.shaker-actions {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.shake-sensor-link {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 11.5px;
  cursor: pointer;
}

.shake-sensor-link:hover {
  color: var(--jade-700);
  text-decoration: underline;
}

.shake-sensor-on {
  font-size: 11.5px;
  color: var(--amber-700);
  font-weight: 600;
}
</style>
