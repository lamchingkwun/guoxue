<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';

const props = defineProps({
  motionLevel: { type: String, default: 'rich' },
  theme: { type: String, default: 'light' },
});

const canvasEl = ref(null);
let ctx = null;
let rafId = 0;
let sparks = [];
let ripples = [];
let cursorX = -999;
let cursorY = -999;
let cursorAlpha = 0;
let isTouch = false;

function resize() {
  const c = canvasEl.value;
  if (!c) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  c.width = window.innerWidth * dpr;
  c.height = window.innerHeight * dpr;
  c.style.width = `${window.innerWidth}px`;
  c.style.height = `${window.innerHeight}px`;
  ctx = c.getContext('2d');
  if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}

function onPointerDown(e) {
  if (props.motionLevel === 'minimal') return;
  const x = e.clientX;
  const y = e.clientY;
  const rays = props.motionLevel === 'balanced' ? 8 : 12;
  const now = performance.now();

  for (let i = 0; i < rays; i++) {
    const angle = (Math.PI * 2 * i) / rays + (Math.random() - 0.5) * 0.22;
    sparks.push({
      x,
      y,
      angle,
      speed: 1.8 + Math.random() * 2.2,
      len: 10 + Math.random() * 9,
      born: now,
      life: 440 + Math.random() * 160,
      gold: i % 2 === 0,
    });
  }
  ripples.push({ x, y, born: now, life: 520 });
}

function onPointerMove(e) {
  if (e.pointerType === 'touch') {
    isTouch = true;
    return;
  }
  cursorX = e.clientX;
  cursorY = e.clientY;
  cursorAlpha = 1;
}

function onPointerLeave() {
  cursorAlpha = 0;
}

function drawLoop(now) {
  rafId = requestAnimationFrame(drawLoop);
  if (!ctx || document.hidden) return;
  const w = window.innerWidth;
  const h = window.innerHeight;
  ctx.clearRect(0, 0, w, h);

  if (props.motionLevel === 'minimal') return;

  const isDark = props.theme === 'dark';

  // Subtle floating celestial cursor aura on desktop
  if (!isTouch && cursorAlpha > 0.02 && props.motionLevel === 'rich') {
    const grd = ctx.createRadialGradient(cursorX, cursorY, 0, cursorX, cursorY, 96);
    if (isDark) {
      grd.addColorStop(0, 'rgba(76, 196, 184, 0.14)');
      grd.addColorStop(0.45, 'rgba(207, 169, 98, 0.07)');
      grd.addColorStop(1, 'transparent');
    } else {
      grd.addColorStop(0, 'rgba(27, 99, 92, 0.09)');
      grd.addColorStop(0.5, 'rgba(207, 169, 98, 0.06)');
      grd.addColorStop(1, 'transparent');
    }
    ctx.fillStyle = grd;
    ctx.beginPath();
    ctx.arc(cursorX, cursorY, 96, 0, Math.PI * 2);
    ctx.fill();
  }

  // Click ring ripples
  ripples = ripples.filter((rp) => {
    const p = (now - rp.born) / rp.life;
    if (p >= 1) return false;
    const ease = 1 - Math.pow(1 - p, 3);
    const radius = 8 + ease * 42;
    ctx.strokeStyle = isDark
      ? `rgba(232, 208, 148, ${(1 - p) * 0.55})`
      : `rgba(27, 99, 92, ${(1 - p) * 0.42})`;
    ctx.lineWidth = 1.6 * (1 - p * 0.5);
    ctx.beginPath();
    ctx.arc(rp.x, rp.y, radius, 0, Math.PI * 2);
    ctx.stroke();
    return true;
  });

  // Vue-Bits-style radial ClickSpark starlight rays
  sparks = sparks.filter((sp) => {
    const p = (now - sp.born) / sp.life;
    if (p >= 1) return false;
    const ease = 1 - Math.pow(1 - p, 3);
    const dist = ease * sp.speed * 26;
    const segLen = sp.len * (1 - p);
    const x1 = sp.x + Math.cos(sp.angle) * dist;
    const y1 = sp.y + Math.sin(sp.angle) * dist;
    const x2 = sp.x + Math.cos(sp.angle) * (dist + segLen);
    const y2 = sp.y + Math.sin(sp.angle) * (dist + segLen);

    ctx.strokeStyle = sp.gold
      ? `rgba(218, 178, 96, ${(1 - p) * 0.95})`
      : isDark
        ? `rgba(76, 196, 184, ${(1 - p) * 0.95})`
        : `rgba(27, 99, 92, ${(1 - p) * 0.85})`;
    ctx.lineWidth = 2.0 * (1 - p * 0.4);
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    return true;
  });
}

onMounted(() => {
  if (typeof window === 'undefined') return;
  resize();
  window.addEventListener('resize', resize, { passive: true });
  window.addEventListener('pointerdown', onPointerDown, { passive: true });
  window.addEventListener('pointermove', onPointerMove, { passive: true });
  document.addEventListener('pointerleave', onPointerLeave, { passive: true });
  rafId = requestAnimationFrame(drawLoop);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(rafId);
  window.removeEventListener('resize', resize);
  window.removeEventListener('pointerdown', onPointerDown);
  window.removeEventListener('pointermove', onPointerMove);
  document.removeEventListener('pointerleave', onPointerLeave);
});

watch(
  () => props.motionLevel,
  (v) => {
    if (v === 'minimal') {
      sparks = [];
      ripples = [];
    }
  },
);
</script>

<template>
  <canvas ref="canvasEl" class="global-click-spark" aria-hidden="true" />
</template>

<style scoped>
.global-click-spark {
  position: fixed;
  inset: 0;
  z-index: 999;
  pointer-events: none;
}
</style>
