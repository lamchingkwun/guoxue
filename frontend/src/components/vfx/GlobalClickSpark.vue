<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';

// Plan A: 「星尘墨韵 · 惯性微环」
// - Zero floating fog blob over text
// - Zero harsh 12-ray firework bursts
// - Invisible when still or reading; spawns delicate velocity-aware gilt/jade motes only during brisk glides
// - Spring-inertia hairline gilt ring appears softly ONLY when hovering interactive controls
// - Single refined ink/gold ripple on click (auto-suppressed on inputs, 3D sphere drag, and gold-foil scratch)

const props = defineProps({
  motionLevel: { type: String, default: 'rich' },
  theme: { type: String, default: 'dark' },
  enabled: { type: Boolean, default: true },
});

const canvasEl = ref(null);
let ctx = null;
let rafId = 0;

let motes = [];
let ripples = [];

let pointerX = -999;
let pointerY = -999;
let prevX = -999;
let prevY = -999;
let ringX = -999;
let ringY = -999;
let ringOpacity = 0;
let ringScale = 0.85;
let hoveringInteractive = false;
let pressing = false;
let isTouch = false;
let lastMoteTime = 0;

const SUPPRESS_SELECTOR = 'input, textarea, select, [contenteditable="true"], .armillary-canvas-wrap, .sc-foil-canvas';
const INTERACTIVE_SELECTOR = 'button, a, [role="button"], .side-btn, .int-pill, .arm-wx-pill, .prompt-card, .es-chip, .micro-action-card, .lucky-card, .hm-cell';

function isSuppressedTarget(target) {
  return Boolean(target && typeof target.closest === 'function' && target.closest(SUPPRESS_SELECTOR));
}

function isInteractiveTarget(target) {
  if (!target || typeof target.closest !== 'function') return false;
  if (isSuppressedTarget(target)) return false;
  return Boolean(target.closest(INTERACTIVE_SELECTOR));
}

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
  if (!props.enabled || props.motionLevel === 'minimal') return;
  if (e.pointerType === 'touch') isTouch = true;
  if (isSuppressedTarget(e.target)) return;

  pressing = true;
  const now = performance.now();
  ripples.push({
    x: e.clientX,
    y: e.clientY,
    born: now,
    life: 440,
    maxR: hoveringInteractive ? 30 : 36,
  });
  if (ripples.length > 6) ripples.shift();
}

function onPointerUp() {
  pressing = false;
}

function onPointerMove(e) {
  if (!props.enabled || props.motionLevel === 'minimal') return;
  if (e.pointerType === 'touch') {
    isTouch = true;
    hoveringInteractive = false;
    return;
  }
  isTouch = false;

  const x = e.clientX;
  const y = e.clientY;
  const now = performance.now();

  if (ringX < -500) {
    ringX = x;
    ringY = y;
    prevX = x;
    prevY = y;
  }
  pointerX = x;
  pointerY = y;
  hoveringInteractive = isInteractiveTarget(e.target);

  // Spawn ultra-delicate stardust motes ONLY on brisk glides (silent when reading/still or over inputs/canvases)
  if (!isSuppressedTarget(e.target) && props.motionLevel === 'rich') {
    const dx = x - prevX;
    const dy = y - prevY;
    const speed = Math.hypot(dx, dy);
    if (speed >= 8 && now - lastMoteTime >= 32) {
      lastMoteTime = now;
      const count = speed > 28 ? 2 : 1;
      for (let i = 0; i < count; i++) {
        motes.push({
          x: x + (Math.random() - 0.5) * 6,
          y: y + (Math.random() - 0.5) * 6,
          vx: dx * 0.04 + (Math.random() - 0.5) * 0.45,
          vy: dy * 0.04 - 0.28 - Math.random() * 0.32,
          r: 1.15 + Math.random() * 1.15,
          born: now,
          life: 320 + Math.random() * 180,
          gold: Math.random() > 0.38,
        });
      }
      if (motes.length > 16) motes = motes.slice(-16);
    }
  }

  prevX = x;
  prevY = y;
}

function onPointerLeave() {
  hoveringInteractive = false;
  pressing = false;
}

function drawLoop(now) {
  rafId = requestAnimationFrame(drawLoop);
  if (!ctx || document.hidden) return;
  const w = window.innerWidth;
  const h = window.innerHeight;
  ctx.clearRect(0, 0, w, h);

  if (!props.enabled || props.motionLevel === 'minimal') return;

  const isDark = props.theme === 'dark';

  // 1. Spring-Inertia Hairline Gilt Micro-Ring (ONLY softly visible on interactive controls)
  if (!isTouch && pointerX > -500) {
    ringX += (pointerX - ringX) * 0.22;
    ringY += (pointerY - ringY) * 0.22;
    const targetOpacity = hoveringInteractive ? (isDark ? 0.72 : 0.58) : 0;
    const targetScale = hoveringInteractive ? (pressing ? 0.8 : 1.0) : 0.72;
    ringOpacity += (targetOpacity - ringOpacity) * 0.18;
    ringScale += (targetScale - ringScale) * 0.22;

    if (ringOpacity > 0.015) {
      const radius = 13.5 * ringScale;
      ctx.save();
      ctx.translate(ringX, ringY);
      ctx.strokeStyle = isDark
        ? `rgba(232, 204, 134, ${ringOpacity})`
        : `rgba(176, 132, 46, ${ringOpacity})`;
      ctx.lineWidth = 1.05;
      ctx.beginPath();
      ctx.arc(0, 0, radius, 0, Math.PI * 2);
      ctx.stroke();

      // 4 subtle astrolabe compass ticks
      const tickLen = 2.6 * ringScale;
      ctx.strokeStyle = isDark
        ? `rgba(76, 196, 184, ${ringOpacity * 0.85})`
        : `rgba(27, 99, 92, ${ringOpacity * 0.8})`;
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * (radius - 1), Math.sin(a) * (radius - 1));
        ctx.lineTo(Math.cos(a) * (radius + tickLen), Math.sin(a) * (radius + tickLen));
        ctx.stroke();
      }
      ctx.restore();
    }
  }

  // 2. Refined Watercolor / Gilt Ink Ripple on Click (single serene concentric echo)
  ripples = ripples.filter((rp) => {
    const p = (now - rp.born) / rp.life;
    if (p >= 1) return false;
    const ease = 1 - Math.pow(1 - p, 3);
    const radius = 5 + ease * rp.maxR;
    const alpha = (1 - p) * (1 - p);

    // Outer hairline gilt/jade ripple
    ctx.strokeStyle = isDark
      ? `rgba(232, 204, 134, ${alpha * 0.62})`
      : `rgba(27, 99, 92, ${alpha * 0.45})`;
    ctx.lineWidth = 1.25 * (1 - p * 0.45);
    ctx.beginPath();
    ctx.arc(rp.x, rp.y, radius, 0, Math.PI * 2);
    ctx.stroke();

    // Inner feather ink echo
    if (p < 0.72) {
      const innerR = 3 + ease * rp.maxR * 0.56;
      const innerA = (1 - p / 0.72) * 0.24;
      ctx.strokeStyle = isDark
        ? `rgba(76, 196, 184, ${innerA})`
        : `rgba(186, 142, 52, ${innerA})`;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(rp.x, rp.y, innerR, 0, Math.PI * 2);
      ctx.stroke();
    }
    return true;
  });

  // 3. Velocity-Aware Delicate Stardust Motes
  motes = motes.filter((m) => {
    const p = (now - m.born) / m.life;
    if (p >= 1) return false;
    m.x += m.vx;
    m.y += m.vy;
    m.vx *= 0.96;
    m.vy *= 0.97;
    const alpha = Math.sin(p * Math.PI) * (1 - p * 0.35);
    const r = m.r * (1 - p * 0.3);

    const fill = m.gold
      ? isDark
        ? `rgba(242, 214, 144, ${alpha * 0.85})`
        : `rgba(184, 138, 44, ${alpha * 0.72})`
      : isDark
        ? `rgba(88, 208, 196, ${alpha * 0.82})`
        : `rgba(27, 99, 92, ${alpha * 0.65})`;

    ctx.fillStyle = fill;
    ctx.beginPath();
    ctx.arc(m.x, m.y, r, 0, Math.PI * 2);
    ctx.fill();
    return true;
  });
}

onMounted(() => {
  if (typeof window === 'undefined') return;
  resize();
  window.addEventListener('resize', resize, { passive: true });
  window.addEventListener('pointerdown', onPointerDown, { passive: true });
  window.addEventListener('pointerup', onPointerUp, { passive: true });
  window.addEventListener('pointermove', onPointerMove, { passive: true });
  document.addEventListener('pointerleave', onPointerLeave, { passive: true });
  rafId = requestAnimationFrame(drawLoop);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(rafId);
  window.removeEventListener('resize', resize);
  window.removeEventListener('pointerdown', onPointerDown);
  window.removeEventListener('pointerup', onPointerUp);
  window.removeEventListener('pointermove', onPointerMove);
  document.removeEventListener('pointerleave', onPointerLeave);
});

watch(
  () => [props.motionLevel, props.enabled],
  ([ml, en]) => {
    if (ml === 'minimal' || !en) {
      motes = [];
      ripples = [];
      ringOpacity = 0;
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
