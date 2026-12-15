<script setup>
// The home page's night sky: a static star field with meteors falling across it.
//
// Three constraints shape this component:
//  - It sits BEHIND the hero and must never eat a click, so the layer is
//    `pointer-events: none` and carries no interactive content.
//  - It must not cost anything on a slow machine, so every meteor animates
//    `transform` + `opacity` only (compositor-only — no layout, no repaint). Do not
//    "improve" it with `filter: blur()` or an animated `box-shadow`: those repaint
//    every frame, 12 times over.
//  - The geometry is rolled ONCE here, from a seeded PRNG rather than `Math.random()`,
//    so a re-render can never re-roll it and churn the style bindings mid-flight.
import { computed, onUnmounted, ref } from 'vue';

const METEOR_COUNT = 12;
const SEED = 0x9e3779b9;

// Reduced motion is a real preference, not a nicety: falling objects in the corner of the
// eye are exactly what it exists to stop. Honour it by rendering no meteor at all — the
// star field is static, and stays either way.
//
// Tracked as a ref with a live listener, not read once: the CSS @media fallback below can
// only stop meteors that already exist, so a user who turns the preference OFF while
// sitting on the home page would otherwise get an empty sky until they navigated away and
// back. matchMedia is guarded for non-browser environments (the unit tests import from
// this tree under plain node).
const media =
  typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : null;
const prefersReducedMotion = ref(Boolean(media?.matches));

function onPreferenceChange(event) {
  prefersReducedMotion.value = event.matches;
}
media?.addEventListener('change', onPreferenceChange);
onUnmounted(() => media?.removeEventListener('change', onPreferenceChange));

/** mulberry32 — a tiny deterministic PRNG. Same sky on every mount. */
function makeRandom(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const meteors = computed(() => {
  if (prefersReducedMotion.value) return [];
  const random = makeRandom(SEED);
  const lerp = (min, max) => min + random() * (max - min);
  return Array.from({ length: METEOR_COUNT }, (_, i) => ({
    id: i,
    style: {
      // Meteors travel down-left, so they enter from the top and the right edge.
      '--x': `${lerp(15, 125).toFixed(1)}%`,
      '--y': `${lerp(-12, 45).toFixed(1)}%`,
      '--len': `${lerp(70, 190).toFixed(0)}px`,
      '--dur': `${lerp(2.4, 5.5).toFixed(2)}s`,
      // Staggered well past the longest duration, so only two or three are ever
      // in flight at once — a shower, not a hailstorm.
      '--delay': `${lerp(0, 14).toFixed(2)}s`,
      '--fade': lerp(0.45, 0.95).toFixed(2),
    },
  }));
});
</script>

<template>
  <div class="sky" aria-hidden="true">
    <div class="stars" />
    <span v-for="meteor in meteors" :key="meteor.id" class="meteor" :style="meteor.style" />
  </div>
</template>

<style scoped>
.sky {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none; /* the composer and the showcase sit on top of this */
  contain: strict; /* the layer can never reflow anything outside itself */
}

/* A still field of faint stars. Three gradient layers, no animation at all: it is a
   single painted background, so it costs nothing after the first frame. */
.stars {
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(1px 1px at 12% 18%, rgba(255, 255, 255, 0.55), transparent),
    radial-gradient(1px 1px at 78% 12%, rgba(255, 255, 255, 0.4), transparent),
    radial-gradient(1.5px 1.5px at 42% 32%, rgba(214, 168, 92, 0.35), transparent),
    radial-gradient(1px 1px at 62% 58%, rgba(255, 255, 255, 0.32), transparent),
    radial-gradient(1px 1px at 27% 72%, rgba(255, 255, 255, 0.28), transparent),
    radial-gradient(1.5px 1.5px at 88% 66%, rgba(174, 203, 250, 0.3), transparent),
    radial-gradient(1px 1px at 8% 52%, rgba(255, 255, 255, 0.25), transparent),
    radial-gradient(1px 1px at 55% 88%, rgba(255, 255, 255, 0.2), transparent);
  opacity: 0.75;
}

.meteor {
  position: absolute;
  top: var(--y);
  left: var(--x);
  width: var(--len);
  height: 1px;
  /* The head is the leading edge; the tail trails off behind it. */
  background: linear-gradient(90deg, rgba(174, 203, 250, 0) 0%, rgba(226, 236, 255, 0.9) 100%);
  border-radius: 1px;
  opacity: 0;
  transform-origin: 100% 50%;
  will-change: transform, opacity;
  animation: meteor-fall var(--dur) linear var(--delay) infinite;
}

/* 145° = down and to the left. The element is drawn ALONG its own travel axis, so one
   rotate covers both the streak's angle and its direction. */
@keyframes meteor-fall {
  0% {
    opacity: 0;
    transform: rotate(145deg) translate3d(0, 0, 0);
  }
  8% {
    opacity: var(--fade);
  }
  70% {
    opacity: var(--fade);
  }
  100% {
    opacity: 0;
    transform: rotate(145deg) translate3d(115vmax, 0, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  /* Belt and braces: the JS guard already renders zero meteors, but a preference
     toggled after mount must not leave one falling. */
  .meteor {
    animation: none;
    opacity: 0;
  }
}
</style>
