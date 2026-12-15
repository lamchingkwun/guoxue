<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';
import { Renderer, Program, Mesh, Triangle } from 'ogl';

const props = defineProps({
  theme: { type: String, default: 'light' }, // 'light' | 'dark'
  season: { type: String, default: 'winter' }, // 'spring' | 'summer' | 'autumn' | 'winter'
  motionLevel: { type: String, default: 'rich' }, // 'rich' | 'balanced' | 'minimal'
});

const containerEl = ref(null);
let rafId = 0;
let renderer = null;
let program = null;
let cleanupEvents = null;

// Seasonal Eastern Mineral Pigment Palettes [base, accent1, accent2]
const LIGHT_PALETTES = {
  spring: [[0.96, 0.97, 0.95], [0.76, 0.89, 0.85], [0.89, 0.94, 0.88]],
  summer: [[0.98, 0.96, 0.92], [0.92, 0.86, 0.76], [0.81, 0.90, 0.87]],
  autumn: [[0.97, 0.95, 0.91], [0.91, 0.84, 0.72], [0.84, 0.89, 0.86]],
  winter: [[0.96, 0.96, 0.94], [0.80, 0.89, 0.88], [0.89, 0.86, 0.79]],
};

const DARK_PALETTES = {
  spring: [[0.055, 0.085, 0.082], [0.11, 0.38, 0.34], [0.68, 0.56, 0.32]],
  summer: [[0.062, 0.075, 0.078], [0.14, 0.36, 0.34], [0.76, 0.58, 0.30]],
  autumn: [[0.060, 0.074, 0.072], [0.12, 0.35, 0.33], [0.78, 0.62, 0.34]],
  winter: [[0.048, 0.072, 0.075], [0.10, 0.34, 0.35], [0.72, 0.59, 0.35]],
};

const VERT = /* glsl */ `
  attribute vec2 uv;
  attribute vec2 position;
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position, 0.0, 1.0);
  }
`;

// OGL Fragment Shader: Light = Xuan-Paper Silk Mist; Dark = Celestial Aurora + Twinkling Stars
const FRAG = /* glsl */ `
  precision mediump float;
  uniform float uTime;
  uniform vec2 uResolution;
  uniform vec2 uMouse;
  uniform float uDark;
  uniform vec3 uColorA;
  uniform vec3 uColorB;
  uniform vec3 uColorC;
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
      p = rot * p * 2.02 + vec2(1.3, 0.7);
      a *= 0.5;
    }
    return v;
  }

  void main() {
    vec2 st = vUv;
    float aspect = uResolution.x / max(1.0, uResolution.y);
    vec2 p = vec2((st.x - 0.5) * aspect, st.y - 0.5);

    vec2 mOffset = (uMouse - 0.5) * 0.14;
    float t = uTime * 0.14;

    float q = fbm(p * 1.9 + vec2(t, -t * 0.6) + mOffset);
    float r = fbm(p * 2.4 + vec2(q * 1.8 - t * 0.4, q * 1.3 + t * 0.35));
    float silk = clamp(fbm(p * 1.5 + vec2(r, q * 0.9)), 0.0, 1.0);

    vec3 col = mix(uColorA, uColorB, smoothstep(0.22, 0.78, silk));
    col = mix(col, uColorC, smoothstep(0.45, 0.95, r) * (uDark > 0.5 ? 0.34 : 0.45));

    if (uDark > 0.5) {
      // Subtle aurora silk ribbon across upper arch
      float ribbon = exp(-pow((st.y - 0.62 - 0.16 * sin(st.x * 3.8 + t * 2.1 + q * 2.2)), 2.0) * 18.0);
      col += uColorB * ribbon * 0.42;
      col += uColorC * ribbon * smoothstep(0.3, 0.9, r) * 0.24;

      // Delicate procedural celestial starfield
      vec2 grid = floor(st * vec2(74.0 * aspect, 48.0));
      vec2 gv = fract(st * vec2(74.0 * aspect, 48.0)) - 0.5;
      float rnd = hash(grid);
      if (rnd > 0.955) {
        float d = length(gv);
        float twinkle = 0.55 + 0.45 * sin(uTime * (1.2 + fract(rnd * 37.0) * 2.4) + rnd * 62.0);
        float star = smoothstep(0.24, 0.02, d) * twinkle;
        col += mix(vec3(0.86, 0.95, 0.93), vec3(0.96, 0.85, 0.62), fract(rnd * 19.0)) * star * 0.72;
      }
    } else {
      // Soft mineral vignette glow for light silk banner
      float halo = smoothstep(0.85, 0.1, length(p - mOffset * 1.2));
      col += vec3(0.02, 0.035, 0.03) * halo * 0.4;
    }

    gl_FragColor = vec4(col, 1.0);
  }
`;

function currentPalette() {
  const table = props.theme === 'dark' ? DARK_PALETTES : LIGHT_PALETTES;
  return table[props.season] || table.winter;
}

function updatePaletteUniforms() {
  if (!program) return;
  const [a, b, c] = currentPalette();
  program.uniforms.uDark.value = props.theme === 'dark' ? 1.0 : 0.0;
  program.uniforms.uColorA.value = a;
  program.uniforms.uColorB.value = b;
  program.uniforms.uColorC.value = c;
}

function destroyWebGL() {
  if (rafId) {
    cancelAnimationFrame(rafId);
    rafId = 0;
  }
  if (cleanupEvents) {
    cleanupEvents();
    cleanupEvents = null;
  }
  if (renderer?.gl) {
    try {
      renderer.gl.getExtension('WEBGL_lose_context')?.loseContext();
    } catch {
      /* ignore */
    }
    if (renderer.gl.canvas && renderer.gl.canvas.parentNode) {
      renderer.gl.canvas.parentNode.removeChild(renderer.gl.canvas);
    }
  }
  renderer = null;
  program = null;
}

function initWebGL() {
  destroyWebGL();
  if (props.motionLevel === 'minimal') return;
  if (typeof window === 'undefined' || !containerEl.value) return;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

  try {
    const el = containerEl.value;
    const isMobile = window.innerWidth <= 768;
    const dpr = Math.min(window.devicePixelRatio || 1, isMobile ? 1.0 : 1.5);
    renderer = new Renderer({ alpha: true, dpr, antialias: false, powerPreference: 'low-power' });
    const gl = renderer.gl;
    gl.canvas.className = 'celestial-gl-canvas';
    el.appendChild(gl.canvas);

    const [a, b, c] = currentPalette();
    const mouse = [0.5, 0.5];
    const targetMouse = [0.5, 0.5];

    const geometry = new Triangle(gl);
    program = new Program(gl, {
      vertex: VERT,
      fragment: FRAG,
      uniforms: {
        uTime: { value: 0 },
        uResolution: { value: [el.clientWidth || 640, el.clientHeight || 200] },
        uMouse: { value: mouse },
        uDark: { value: props.theme === 'dark' ? 1.0 : 0.0 },
        uColorA: { value: a },
        uColorB: { value: b },
        uColorC: { value: c },
      },
    });
    const mesh = new Mesh(gl, { geometry, program });

    const resize = () => {
      if (!renderer || !el) return;
      const w = Math.max(1, el.clientWidth);
      const h = Math.max(1, el.clientHeight);
      renderer.setSize(w, h);
      if (program) program.uniforms.uResolution.value = [w, h];
    };
    resize();

    const onPointerMove = (e) => {
      const rect = el.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      targetMouse[0] = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
      targetMouse[1] = Math.min(1, Math.max(0, 1 - (e.clientY - rect.top) / rect.height));
    };

    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(resize) : null;
    ro?.observe(el);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    cleanupEvents = () => {
      ro?.disconnect();
      window.removeEventListener('pointermove', onPointerMove);
    };

    const speed = props.motionLevel === 'balanced' ? 0.55 : 1.0;
    let lastTs = performance.now();
    const renderLoop = (ts) => {
      rafId = requestAnimationFrame(renderLoop);
      if (document.hidden || !renderer || !program) return;
      const dt = Math.min(0.05, (ts - lastTs) / 1000);
      lastTs = ts;
      program.uniforms.uTime.value += dt * speed;
      mouse[0] += (targetMouse[0] - mouse[0]) * 0.06;
      mouse[1] += (targetMouse[1] - mouse[1]) * 0.06;
      program.uniforms.uMouse.value = mouse;
      renderer.render({ scene: mesh });
    };
    rafId = requestAnimationFrame(renderLoop);
  } catch {
    destroyWebGL();
  }
}

watch(() => [props.theme, props.season], updatePaletteUniforms);
watch(() => props.motionLevel, () => initWebGL());

onMounted(initWebGL);
onBeforeUnmount(destroyWebGL);
</script>

<template>
  <div ref="containerEl" class="celestial-bg-host" :class="[`season-${season}`, `theme-${theme}`]" aria-hidden="true" />
</template>

<style scoped>
.celestial-bg-host {
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
  border-radius: inherit;
  z-index: 0;
  background: linear-gradient(125deg, rgba(27, 99, 92, 0.08) 0%, rgba(207, 169, 98, 0.09) 100%);
}

.celestial-bg-host.theme-dark {
  background: radial-gradient(circle at 20% 20%, rgba(40, 134, 124, 0.24), rgba(14, 21, 20, 0.92) 72%);
}

.celestial-bg-host :deep(.celestial-gl-canvas) {
  width: 100% !important;
  height: 100% !important;
  display: block;
  opacity: 0.92;
}
</style>
