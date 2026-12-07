<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';
import { Renderer, Program, Mesh, Triangle } from 'ogl';

const props = defineProps({
  theme: { type: String, default: 'light' }, // 'light' | 'dark'
  season: { type: String, default: 'winter' },
  motionLevel: { type: String, default: 'rich' }, // 'rich' | 'balanced' | 'minimal'
  ambientMood: { type: String, default: 'neutral' }, // 'neutral' | 'calm' | 'focus' | 'breakthrough' | 'mystic'
});

const MOOD_TINTS = {
  neutral: [0.11, 0.56, 0.50],
  calm: [0.14, 0.44, 0.72],
  focus: [0.15, 0.62, 0.48],
  breakthrough: [0.76, 0.54, 0.24],
  mystic: [0.42, 0.34, 0.72],
};

const hostEl = ref(null);
let rafId = 0;
let renderer = null;
let program = null;
let cleanup = null;

const VERT = /* glsl */ `
  attribute vec2 uv;
  attribute vec2 position;
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position, 0.0, 1.0);
  }
`;

// Full-Viewport Living Eastern Celestial Shader:
// - Light mode: Visible luminous jade-emerald & liquid-gold silk aurora clouds + drifting golden stardust + pointer light ripple
// - Dark mode: Deep emerald-obsidian cosmos + vivid aurora curtains + 2-layer twinkling starfield + occasional diagonal meteor
const FRAG = /* glsl */ `
  precision highp float;
  uniform float uTime;
  uniform vec2 uResolution;
  uniform vec2 uMouse;
  uniform float uDark;
  uniform float uIntensity;
  uniform vec3 uMoodTint;
  varying vec2 vUv;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
  }

  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
      mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
      u.y
    );
  }

  float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(0.80, 0.60, -0.60, 0.80);
    for (int i = 0; i < 4; i++) {
      v += a * noise(p);
      p = rot * p * 2.02 + vec2(1.7, 0.9);
      a *= 0.5;
    }
    return v;
  }

  void main() {
    vec2 st = vUv;
    float aspect = uResolution.x / max(1.0, uResolution.y);
    vec2 p = vec2((st.x - 0.5) * aspect, st.y - 0.5);
    vec2 m = vec2((uMouse.x - 0.5) * aspect, uMouse.y - 0.5);
    float t = uTime * 0.16;

    // Fluid domain warping
    float dMouse = length(p - m);
    vec2 warpDir = (p - m) * exp(-dMouse * 2.6) * 0.22 * uIntensity;
    float q = fbm(p * 1.45 + vec2(t * 0.9, -t * 0.5) + warpDir);
    float r = fbm(p * 1.85 + vec2(q * 1.9 - t * 0.5, q * 1.4 + t * 0.45));
    float flow = fbm(p * 1.2 + vec2(r * 1.4, q * 1.2));

    // Flowing diagonal silk / aurora curtains
    float wave1 = exp(-pow((st.y - 0.68 - 0.18 * sin(st.x * 3.2 + t * 1.8 + q * 2.4)), 2.0) * 11.0);
    float wave2 = exp(-pow((st.y - 0.28 + 0.16 * cos(st.x * 2.6 - t * 1.5 + r * 2.2)), 2.0) * 12.0);
    float pointerGlow = exp(-dMouse * 2.4) * 0.42 * uIntensity;

    vec3 col;
    if (uDark > 0.5) {
      vec3 spaceBase = vec3(0.042, 0.068, 0.066);
      vec3 jadeGlow = mix(vec3(0.11, 0.56, 0.50), uMoodTint, 0.68);
      vec3 goldGlow = vec3(0.84, 0.68, 0.36);
      vec3 tealMist = mix(vec3(0.08, 0.30, 0.32), uMoodTint * 0.55, 0.45);

      col = mix(spaceBase, tealMist, smoothstep(0.28, 0.85, flow) * 0.72);
      col += jadeGlow * wave1 * (0.48 + 0.28 * r) * uIntensity;
      col += goldGlow * wave2 * (0.30 + 0.25 * q) * uIntensity;
      col += mix(jadeGlow, goldGlow, 0.45) * pointerGlow * 0.65;

      // Multi-layer twinkling celestial starfield
      for (int layer = 0; layer < 2; layer++) {
        float scale = layer == 0 ? 42.0 : 88.0;
        vec2 uvStar = st * vec2(scale * aspect, scale) + vec2(t * (layer == 0 ? 0.35 : -0.18), t * 0.12);
        vec2 gid = floor(uvStar);
        vec2 gv = fract(uvStar) - 0.5;
        float rnd = hash(gid + float(layer) * 31.7);
        if (rnd > (layer == 0 ? 0.945 : 0.962)) {
          float d = length(gv);
          float tw = 0.5 + 0.5 * sin(uTime * (1.4 + fract(rnd * 23.0) * 3.0) + rnd * 60.0);
          float core = smoothstep(0.24, 0.02, d) * tw;
          float crossRay = exp(-abs(gv.x) * 28.0) * exp(-abs(gv.y) * 6.0) + exp(-abs(gv.y) * 28.0) * exp(-abs(gv.x) * 6.0);
          vec3 sCol = mix(vec3(0.82, 0.98, 0.94), vec3(0.99, 0.86, 0.58), fract(rnd * 17.0));
          col += sCol * (core + crossRay * 0.22 * tw) * (layer == 0 ? 0.85 : 0.45);
        }
      }

      // Periodic diagonal meteor streak
      float mt = fract(uTime * 0.13);
      vec2 mOrigin = vec2(0.85 - mt * 1.15, 0.92 - mt * 0.68);
      vec2 md = st - mOrigin;
      float along = dot(md, normalize(vec2(-1.15, -0.68)));
      float perp = abs(dot(md, normalize(vec2(0.68, -1.15))));
      float meteor = smoothstep(0.004, 0.0, perp) * smoothstep(-0.18, 0.0, along) * smoothstep(0.015, 0.0, along);
      col += vec3(0.98, 0.90, 0.68) * meteor * smoothstep(0.0, 0.15, mt) * smoothstep(0.75, 0.45, mt) * 1.2 * uIntensity;
    } else {
      // Vivid yet refined Xuan-Paper + Jade Silk + Gilt Mist (clearly visible & alive!)
      vec3 paperBase = vec3(0.965, 0.958, 0.935);
      vec3 jadeSilk = vec3(0.68, 0.87, 0.84);
      vec3 giltCloud = vec3(0.95, 0.86, 0.68);
      vec3 celadonTint = vec3(0.82, 0.92, 0.89);

      col = mix(paperBase, celadonTint, smoothstep(0.25, 0.82, flow) * 0.62);
      col = mix(col, jadeSilk, wave1 * 0.46 * uIntensity);
      col = mix(col, giltCloud, wave2 * 0.44 * uIntensity);
      col = mix(col, mix(jadeSilk, giltCloud, 0.55), pointerGlow * 0.55);

      // Floating luminous golden dust motes in daylight
      vec2 uvMote = st * vec2(28.0 * aspect, 28.0) - vec2(t * 0.22, t * 0.48);
      vec2 gid = floor(uvMote);
      vec2 gv = fract(uvMote) - 0.5;
      float rnd = hash(gid);
      if (rnd > 0.93) {
        float d = length(gv);
        float pulse = 0.45 + 0.55 * sin(uTime * 1.6 + rnd * 50.0);
        float mote = smoothstep(0.22, 0.02, d) * pulse;
        col = mix(col, vec3(0.84, 0.65, 0.28), mote * 0.52 * uIntensity);
      }
    }

    gl_FragColor = vec4(col, 1.0);
  }
`;

function teardown() {
  if (rafId) {
    cancelAnimationFrame(rafId);
    rafId = 0;
  }
  if (cleanup) {
    cleanup();
    cleanup = null;
  }
  if (renderer?.gl) {
    try {
      renderer.gl.getExtension('WEBGL_lose_context')?.loseContext();
    } catch {
      /* ignore */
    }
    if (renderer.gl.canvas?.parentNode) {
      renderer.gl.canvas.parentNode.removeChild(renderer.gl.canvas);
    }
  }
  renderer = null;
  program = null;
}

function boot() {
  teardown();
  if (props.motionLevel === 'minimal' || typeof window === 'undefined' || !hostEl.value) return;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

  try {
    const el = hostEl.value;
    const isMobile = window.innerWidth <= 768;
    const dpr = Math.min(window.devicePixelRatio || 1, isMobile ? 1.0 : 1.35);
    renderer = new Renderer({ alpha: false, dpr, antialias: false, powerPreference: 'low-power' });
    const gl = renderer.gl;
    gl.canvas.className = 'global-cosmos-gl';
    el.appendChild(gl.canvas);

    const mouse = [0.5, 0.5];
    const targetMouse = [0.5, 0.5];
    const currentTint = [...(MOOD_TINTS[props.ambientMood] || MOOD_TINTS.neutral)];
    const geometry = new Triangle(gl);
    program = new Program(gl, {
      vertex: VERT,
      fragment: FRAG,
      uniforms: {
        uTime: { value: 0 },
        uResolution: { value: [window.innerWidth, window.innerHeight] },
        uMouse: { value: mouse },
        uDark: { value: props.theme === 'dark' ? 1.0 : 0.0 },
        uIntensity: { value: props.motionLevel === 'balanced' ? 0.62 : 1.0 },
        uMoodTint: { value: currentTint },
      },
    });
    const mesh = new Mesh(gl, { geometry, program });

    const onResize = () => {
      if (!renderer || !program) return;
      renderer.setSize(window.innerWidth, window.innerHeight);
      program.uniforms.uResolution.value = [window.innerWidth, window.innerHeight];
    };
    const onMove = (e) => {
      targetMouse[0] = e.clientX / Math.max(1, window.innerWidth);
      targetMouse[1] = 1 - e.clientY / Math.max(1, window.innerHeight);
    };

    onResize();
    window.addEventListener('resize', onResize, { passive: true });
    window.addEventListener('pointermove', onMove, { passive: true });
    cleanup = () => {
      window.removeEventListener('resize', onResize);
      window.removeEventListener('pointermove', onMove);
    };

    const speed = props.motionLevel === 'balanced' ? 0.65 : 1.0;
    let last = performance.now();
    const tick = (now) => {
      rafId = requestAnimationFrame(tick);
      if (document.hidden || !renderer || !program) return;
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      program.uniforms.uTime.value += dt * speed;
      mouse[0] += (targetMouse[0] - mouse[0]) * 0.055;
      mouse[1] += (targetMouse[1] - mouse[1]) * 0.055;
      program.uniforms.uMouse.value = mouse;
      const targetTint = MOOD_TINTS[props.ambientMood] || MOOD_TINTS.neutral;
      currentTint[0] += (targetTint[0] - currentTint[0]) * 0.035;
      currentTint[1] += (targetTint[1] - currentTint[1]) * 0.035;
      currentTint[2] += (targetTint[2] - currentTint[2]) * 0.035;
      program.uniforms.uMoodTint.value = currentTint;
      renderer.render({ scene: mesh });
    };
    rafId = requestAnimationFrame(tick);
  } catch {
    teardown();
  }
}

watch(
  () => props.theme,
  (v) => {
    if (program) program.uniforms.uDark.value = v === 'dark' ? 1.0 : 0.0;
  },
);
watch(
  () => props.motionLevel,
  () => boot(),
);

onMounted(boot);
onBeforeUnmount(teardown);
</script>

<template>
  <div ref="hostEl" class="global-cosmos-backdrop" :class="`mode-${theme}`" aria-hidden="true" />
</template>

<style scoped>
.global-cosmos-backdrop {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  background:
    radial-gradient(circle at 15% 18%, rgba(40, 134, 124, 0.16) 0%, transparent 45%),
    radial-gradient(circle at 84% 78%, rgba(207, 169, 98, 0.18) 0%, transparent 48%),
    var(--bg-canvas);
}

.global-cosmos-backdrop.mode-dark {
  background:
    radial-gradient(circle at 22% 20%, rgba(40, 134, 124, 0.24) 0%, transparent 50%),
    radial-gradient(circle at 82% 76%, rgba(207, 169, 98, 0.18) 0%, transparent 50%),
    #0b1110;
}

.global-cosmos-backdrop :deep(.global-cosmos-gl) {
  width: 100% !important;
  height: 100% !important;
  display: block;
}
</style>
