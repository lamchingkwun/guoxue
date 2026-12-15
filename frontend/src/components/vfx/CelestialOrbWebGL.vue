<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue';
import { Renderer, Program, Mesh, Triangle } from 'ogl';

const props = defineProps({
  size: { type: Number, default: 176 },
  energized: { type: Boolean, default: false },
  theme: { type: String, default: 'light' },
  motionLevel: { type: String, default: 'rich' },
});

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

// Vue Bits Iconic Swirling Celestial Plasma Orb Shader (Jade × Liquid Gold)
const FRAG = /* glsl */ `
  precision highp float;
  uniform float uTime;
  uniform float uHover;
  uniform float uEnergized;
  uniform float uDark;
  varying vec2 vUv;

  vec3 hash33(vec3 p3) {
    p3 = fract(p3 * vec3(0.1031, 0.11369, 0.13787));
    p3 += dot(p3, p3.yxz + 19.19);
    return -1.0 + 2.0 * fract(vec3(p3.x + p3.y, p3.x + p3.z, p3.y + p3.z) * p3.zyx);
  }

  float snoise3(vec3 p) {
    const float K1 = 0.333333333;
    const float K2 = 0.166666667;
    vec3 i = floor(p + (p.x + p.y + p.z) * K1);
    vec3 d0 = p - (i - (i.x + i.y + i.z) * K2);
    vec3 e = step(vec3(0.0), d0 - d0.yzx);
    vec3 i1 = e * (1.0 - e.zxy);
    vec3 i2 = 1.0 - e.zxy * (1.0 - e);
    vec3 d1 = d0 - (i1 - K2);
    vec3 d2 = d0 - (i2 - K1);
    vec3 d3 = d0 - 0.5;
    vec4 h = max(0.6 - vec4(dot(d0, d0), dot(d1, d1), dot(d2, d2), dot(d3, d3)), 0.0);
    vec4 n = h * h * h * h * vec4(
      dot(d0, hash33(i)),
      dot(d1, hash33(i + i1)),
      dot(d2, hash33(i + i2)),
      dot(d3, hash33(i + 1.0))
    );
    return dot(vec4(31.316), n);
  }

  void main() {
    vec2 uv = vUv * 2.0 - 1.0;
    float t = uTime * (1.0 + uEnergized * 1.9 + uHover * 0.55);

    // Subtle hover distortion
    float ang = atan(uv.y, uv.x);
    float len = length(uv);
    uv += (uHover * 0.055 + uEnergized * 0.07) * vec2(sin(uv.y * 6.0 + t * 2.2), cos(uv.x * 6.0 - t * 2.0));
    len = length(uv);

    float n0 = snoise3(vec3(uv * 1.35, t * 0.55)) * 0.5 + 0.5;
    float n1 = snoise3(vec3(uv * 2.5 - vec2(t * 0.4, -t * 0.3), t * 0.8)) * 0.5 + 0.5;

    // Breathing hollow plasma ring
    float innerR = 0.56 + 0.08 * sin(ang * 3.0 + t * 1.4) + 0.09 * n0;
    float ringDist = abs(len - innerR);
    float ring = exp(-ringDist * (7.2 - uEnergized * 2.0));
    float halo = exp(-max(0.0, len - innerR) * 4.5) * smoothstep(1.0, 0.55, len);
    float coreGlow = smoothstep(innerR + 0.08, 0.0, len) * (0.28 + 0.25 * n1);

    // Neo-Chinese Celadon Emerald + Liquid Gilt Gold + Pearl Aura
    vec3 colJade = uDark > 0.5 ? vec3(0.18, 0.86, 0.76) : vec3(0.08, 0.56, 0.50);
    vec3 colGold = vec3(0.95, 0.77, 0.38);
    vec3 colDeep = vec3(0.06, 0.32, 0.30);

    float mixWave = 0.5 + 0.5 * sin(ang * 2.0 - t * 1.5 + n0 * 3.8);
    vec3 plasma = mix(colJade, colGold, mixWave);
    plasma = mix(colDeep, plasma, smoothstep(0.1, 0.9, n1 + ring * 0.6));

    // Rotating luminous energy comet orbiting the ring
    vec2 cometPos = vec2(cos(t * 1.4), sin(t * 1.4)) * innerR;
    float comet = exp(-length(uv - cometPos) * 5.2);
    plasma += vec3(1.0, 0.93, 0.74) * comet * 0.95;

    float alpha = clamp(ring * 1.15 + halo * 0.52 + coreGlow * 0.65 + comet * 0.65, 0.0, 1.0);
    alpha *= smoothstep(1.0, 0.82, len);

    gl_FragColor = vec4(plasma, alpha);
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
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    renderer = new Renderer({ alpha: true, dpr, premultipliedAlpha: false });
    const gl = renderer.gl;
    gl.clearColor(0, 0, 0, 0);
    gl.canvas.className = 'orb-gl-canvas';
    renderer.setSize(props.size, props.size);
    el.appendChild(gl.canvas);

    let hoverVal = 0;
    let targetHover = 0;
    let energyVal = props.energized ? 1 : 0;

    const geometry = new Triangle(gl);
    program = new Program(gl, {
      vertex: VERT,
      fragment: FRAG,
      transparent: true,
      uniforms: {
        uTime: { value: 0 },
        uHover: { value: 0 },
        uEnergized: { value: energyVal },
        uDark: { value: props.theme === 'dark' ? 1.0 : 0.0 },
      },
    });
    const mesh = new Mesh(gl, { geometry, program });

    const onEnter = () => { targetHover = 1; };
    const onLeave = () => { targetHover = 0; };
    el.addEventListener('pointerenter', onEnter);
    el.addEventListener('pointerleave', onLeave);
    cleanup = () => {
      el.removeEventListener('pointerenter', onEnter);
      el.removeEventListener('pointerleave', onLeave);
    };

    let last = performance.now();
    const tick = (now) => {
      rafId = requestAnimationFrame(tick);
      if (document.hidden || !renderer || !program) return;
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      hoverVal += (targetHover - hoverVal) * 0.08;
      const targetE = props.energized ? 1 : 0;
      energyVal += (targetE - energyVal) * 0.1;
      program.uniforms.uTime.value += dt;
      program.uniforms.uHover.value = hoverVal;
      program.uniforms.uEnergized.value = energyVal;
      renderer.render({ scene: mesh });
    };
    rafId = requestAnimationFrame(tick);
  } catch {
    teardown();
  }
}

watch(() => props.theme, (v) => {
  if (program) program.uniforms.uDark.value = v === 'dark' ? 1.0 : 0.0;
});
watch(() => props.motionLevel, () => boot());
onMounted(boot);
onBeforeUnmount(teardown);
</script>

<template>
  <div
    ref="hostEl"
    class="celestial-orb-wrap"
    :class="{ energized }"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <div class="orb-center-slot">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.celestial-orb-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  user-select: none;
  background: radial-gradient(circle, rgba(40, 134, 124, 0.18) 0%, rgba(207, 169, 98, 0.1) 50%, transparent 72%);
}

.celestial-orb-wrap :deep(.orb-gl-canvas) {
  position: absolute;
  inset: 0;
  width: 100% !important;
  height: 100% !important;
  pointer-events: none;
}

.orb-center-slot {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}
</style>
