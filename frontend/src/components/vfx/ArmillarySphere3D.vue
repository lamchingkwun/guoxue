<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, onActivated, onDeactivated } from 'vue';
import { WUXING_RESONANCE_NOTES } from '../../utils/psychology.js';
import { playGuqinPluck } from '../../utils/vfx/soundscape.js';

const props = defineProps({
  dominantElement: { type: String, default: '木' },
  dayMasterElement: { type: String, default: '木' },
  dayGanzhi: { type: String, default: '乙卯' },
  theme: { type: String, default: 'dark' },
  motionLevel: { type: String, default: 'rich' },
  height: { type: Number, default: 324 },
});

const emit = defineEmits(['select-element']);

const mountEl = ref(null);
const selectedEl = ref(props.dominantElement || '木');
const dragging = ref(false);
const webglReady = ref(false);

const ELEMENTS = [
  { key: '木', hex: 0x3bb0a4, css: '#3bb0a4', idx: 0 },
  { key: '火', hex: 0xec785e, css: '#ec785e', idx: 1 },
  { key: '土', hex: 0xe3b864, css: '#e3b864', idx: 2 },
  { key: '金', hex: 0xe6dfd3, css: '#dcd4c5', idx: 3 },
  { key: '水', hex: 0x5ca9de, css: '#5ca9de', idx: 4 },
];

const activeNote = computed(
  () => WUXING_RESONANCE_NOTES[selectedEl.value] || WUXING_RESONANCE_NOTES[props.dominantElement] || WUXING_RESONANCE_NOTES['木'],
);

let generation = 0;
let observing = false;
let inView = false;
let visibilityObserver;
let reduceMotion;
let rafId = 0;
let renderer = null;
let scene = null;
let camera = null;
let rootGroup = null;
let coreUniforms = null;
let orbMeshes = [];
let orbHalos = [];
let disposables = [];
let listenersCleanup = null;

// Interactive physics rotation state
let rotX = 0.24;
let rotY = 0.35;
let velX = 0;
let velY = 0.0038;
let targetRotY = null;
let pointerDown = false;
let movedDist = 0;
let lastX = 0;
let lastY = 0;

function focusElement(wx, silent = false) {
  selectedEl.value = wx;
  const item = ELEMENTS.find((e) => e.key === wx);
  if (item) {
    const angle = (item.idx / 5) * Math.PI * 2;
    targetRotY = -angle + Math.PI * 0.5;
    velY = 0;
  }
  if (!silent) {
    playGuqinPluck(item ? item.idx : 2);
    emit('select-element', wx);
  }
}

function makeGlowTexture(THREE, hexColor) {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext('2d');
  const col = new THREE.Color(hexColor);
  const r = Math.round(col.r * 255);
  const g = Math.round(col.g * 255);
  const b = Math.round(col.b * 255);
  const grd = ctx.createRadialGradient(32, 32, 2, 32, 32, 31);
  grd.addColorStop(0, `rgba(255,255,255,0.95)`);
  grd.addColorStop(0.28, `rgba(${r},${g},${b},0.78)`);
  grd.addColorStop(0.65, `rgba(${r},${g},${b},0.22)`);
  grd.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = grd;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  disposables.push(tex);
  return tex;
}

function teardown() {
  generation += 1;
  pointerDown = false;
  dragging.value = false;
  if (rafId) {
    cancelAnimationFrame(rafId);
    rafId = 0;
  }
  if (listenersCleanup) {
    listenersCleanup();
    listenersCleanup = null;
  }
  for (const d of disposables) {
    try {
      d.dispose?.();
    } catch {
      /* ignore */
    }
  }
  disposables = [];
  orbMeshes = [];
  orbHalos = [];
  if (renderer) {
    try {
      renderer.dispose();
      renderer.forceContextLoss?.();
    } catch {
      /* ignore */
    }
    if (renderer.domElement?.parentNode) {
      renderer.domElement.parentNode.removeChild(renderer.domElement);
    }
  }
  renderer = null;
  scene = null;
  camera = null;
  rootGroup = null;
  coreUniforms = null;
  webglReady.value = false;
}

async function bootThree() {
  teardown();
  if (!observing || !inView || document.hidden || !mountEl.value?.isConnected) return;
  const limited = navigator.connection?.saveData || navigator.deviceMemory <= 4 || navigator.hardwareConcurrency <= 4;
  if (props.motionLevel !== 'rich' || reduceMotion?.matches || limited || !window.WebGL2RenderingContext) return;
  const ticket = generation;
  try {
    const THREE = await import('three');
    if (ticket !== generation || !mountEl.value?.isConnected) return;

    const host = mountEl.value;
    const width = Math.max(240, host.clientWidth || 340);
    const height = Math.max(240, host.clientHeight || props.height);
    const dpr = Math.min(window.devicePixelRatio || 1, window.innerWidth <= 768 ? 1 : 1.5);

    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' });
    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.className = 'armillary-gl-canvas';
    host.appendChild(renderer.domElement);

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 60);
    camera.position.set(0, 0.35, 6.75);

    const isDark = props.theme === 'dark';

    // Ambient + sculptural rim lights
    scene.add(new THREE.AmbientLight(isDark ? 0xd8f3ee : 0xfff8eb, isDark ? 0.95 : 1.35));
    const keyLight = new THREE.PointLight(0xf3d48a, isDark ? 4.2 : 3.2, 22);
    keyLight.position.set(4.5, 3.8, 5.2);
    scene.add(keyLight);
    const rimLight = new THREE.PointLight(0x3bb0a4, isDark ? 3.8 : 2.6, 22);
    rimLight.position.set(-4.5, -2.5, 4.0);
    scene.add(rimLight);

    rootGroup = new THREE.Group();
    scene.add(rootGroup);

    // 1. Core Primordial Celestial Plasma Sphere (custom GLSL)
    coreUniforms = {
      uTime: { value: 0 },
      uDark: { value: isDark ? 1.0 : 0.0 },
    };
    const coreGeo = new THREE.SphereGeometry(0.56, 36, 36);
    const coreMat = new THREE.ShaderMaterial({
      uniforms: coreUniforms,
      transparent: true,
      vertexShader: /* glsl */ `
        varying vec3 vNormal;
        varying vec3 vPos;
        void main() {
          vNormal = normalize(normalMatrix * normal);
          vPos = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: /* glsl */ `
        uniform float uTime;
        uniform float uDark;
        varying vec3 vNormal;
        varying vec3 vPos;
        void main() {
          float fresnel = pow(1.0 - max(0.0, dot(vNormal, vec3(0.0, 0.0, 1.0))), 2.1);
          float swirl = 0.5 + 0.5 * sin(vPos.x * 5.2 + uTime * 1.4 + cos(vPos.y * 4.8 - uTime * 1.1) * 1.6);
          vec3 jade = mix(vec3(0.11, 0.45, 0.41), vec3(0.24, 0.76, 0.69), uDark);
          vec3 gold = vec3(0.92, 0.77, 0.44);
          vec3 col = mix(jade, gold, swirl * 0.52 + fresnel * 0.58);
          col += vec3(1.0, 0.94, 0.78) * pow(fresnel, 2.6) * 0.68;
          gl_FragColor = vec4(col, 0.94);
        }
      `,
    });
    disposables.push(coreGeo, coreMat);
    const coreMesh = new THREE.Mesh(coreGeo, coreMat);
    rootGroup.add(coreMesh);

    // Soft core aura halo sprite
    const coreSpriteMat = new THREE.SpriteMaterial({
      map: makeGlowTexture(THREE, 0xe8c97a),
      transparent: true,
      blending: THREE.AdditiveBlending,
      opacity: isDark ? 0.62 : 0.42,
      depthWrite: false,
    });
    disposables.push(coreSpriteMat);
    const coreSprite = new THREE.Sprite(coreSpriteMat);
    coreSprite.scale.set(2.35, 2.35, 1);
    rootGroup.add(coreSprite);

    // 2. Outer Celestial Equator Ring (Gilded Armillary Ring + 12 Earthly Branch Nodes)
    const equatorGroup = new THREE.Group();
    const goldMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0xd9b466 : 0xb88b35,
      metalness: 0.82,
      roughness: 0.24,
      emissive: isDark ? 0x423110 : 0x261a05,
      emissiveIntensity: 0.5,
    });
    const jadeMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x3bb0a4 : 0x1b635c,
      metalness: 0.68,
      roughness: 0.26,
      emissive: isDark ? 0x103b36 : 0x092420,
      emissiveIntensity: 0.55,
    });
    const thinGoldMat = new THREE.MeshBasicMaterial({
      color: isDark ? 0xe8d094 : 0xa87c2a,
      transparent: true,
      opacity: isDark ? 0.42 : 0.36,
    });
    disposables.push(goldMat, jadeMat, thinGoldMat);

    const outerTorusGeo = new THREE.TorusGeometry(2.14, 0.026, 16, 100);
    const outerHairGeo = new THREE.TorusGeometry(2.28, 0.008, 8, 100);
    disposables.push(outerTorusGeo, outerHairGeo);
    equatorGroup.add(new THREE.Mesh(outerTorusGeo, goldMat));
    equatorGroup.add(new THREE.Mesh(outerHairGeo, thinGoldMat));

    // 12 Earthly Branch golden pegs around equator
    const pegGeo = new THREE.OctahedronGeometry(0.055, 0);
    disposables.push(pegGeo);
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      const peg = new THREE.Mesh(pegGeo, i % 3 === 0 ? goldMat : jadeMat);
      peg.position.set(Math.cos(a) * 2.14, Math.sin(a) * 2.14, 0);
      peg.rotation.z = a;
      equatorGroup.add(peg);
    }
    equatorGroup.rotation.x = Math.PI * 0.42;
    rootGroup.add(equatorGroup);

    // 3. Tilted Ecliptic Jade Ring (23.5° oblique celestial orbit + 24 Solar Term pearls)
    const eclipticGroup = new THREE.Group();
    const midTorusGeo = new THREE.TorusGeometry(1.74, 0.024, 16, 90);
    const beadGeo = new THREE.SphereGeometry(0.028, 10, 10);
    disposables.push(midTorusGeo, beadGeo);
    eclipticGroup.add(new THREE.Mesh(midTorusGeo, jadeMat));
    for (let i = 0; i < 24; i++) {
      const a = (i / 24) * Math.PI * 2;
      const bead = new THREE.Mesh(beadGeo, i % 6 === 0 ? goldMat : thinGoldMat);
      bead.position.set(Math.cos(a) * 1.74, Math.sin(a) * 1.74, 0);
      eclipticGroup.add(bead);
    }
    eclipticGroup.rotation.x = Math.PI * 0.28;
    eclipticGroup.rotation.y = 0.48;
    rootGroup.add(eclipticGroup);

    // 4. Inner Meridian Gyroscope Ring
    const meridianGroup = new THREE.Group();
    const innerTorusGeo = new THREE.TorusGeometry(1.18, 0.017, 14, 72);
    disposables.push(innerTorusGeo);
    meridianGroup.add(new THREE.Mesh(innerTorusGeo, goldMat));
    meridianGroup.rotation.y = Math.PI * 0.5;
    meridianGroup.rotation.z = 0.35;
    rootGroup.add(meridianGroup);

    // 5. Five Floating Wu Xing Elemental Orbs + Generative Pentagram Energy Filaments
    const wxGroup = new THREE.Group();
    const orbRadius = 1.48;
    const orbGeo = new THREE.SphereGeometry(0.145, 22, 22);
    const orbRingGeo = new THREE.TorusGeometry(0.22, 0.012, 10, 36);
    disposables.push(orbGeo, orbRingGeo);

    const orbPositions = [];
    ELEMENTS.forEach((el, idx) => {
      const angle = (idx / 5) * Math.PI * 2;
      const x = Math.cos(angle) * orbRadius;
      const z = Math.sin(angle) * orbRadius;
      const y = Math.sin(angle * 2.0) * 0.24;
      const pos = new THREE.Vector3(x, y, z);
      orbPositions.push(pos);

      const mat = new THREE.MeshStandardMaterial({
        color: el.hex,
        emissive: el.hex,
        emissiveIntensity: el.key === props.dominantElement ? 0.95 : 0.45,
        metalness: 0.35,
        roughness: 0.2,
      });
      disposables.push(mat);

      const mesh = new THREE.Mesh(orbGeo, mat);
      mesh.position.copy(pos);
      mesh.userData = { element: el.key };
      wxGroup.add(mesh);
      orbMeshes.push(mesh);

      // Additive halo glow per Wu Xing orb
      const glowMat = new THREE.SpriteMaterial({
        map: makeGlowTexture(THREE, el.hex),
        transparent: true,
        blending: THREE.AdditiveBlending,
        opacity: el.key === props.dominantElement ? 0.92 : 0.54,
        depthWrite: false,
      });
      disposables.push(glowMat);
      const glow = new THREE.Sprite(glowMat);
      glow.position.copy(pos);
      glow.scale.set(0.75, 0.75, 1);
      wxGroup.add(glow);
      orbHalos.push(glow);

      // Crown ring on dominant or day-master orb
      if (el.key === props.dominantElement || el.key === props.dayMasterElement) {
        const crown = new THREE.Mesh(orbRingGeo, goldMat);
        crown.position.copy(pos);
        crown.rotation.x = Math.PI * 0.35;
        wxGroup.add(crown);
      }
    });

    // Connecting generating cycle (outer pentagon) + controlling cycle (inner star) lines
    const linePts = [];
    for (let i = 0; i < 5; i++) {
      linePts.push(orbPositions[i], orbPositions[(i + 1) % 5]);
      linePts.push(orbPositions[i], orbPositions[(i + 2) % 5]);
    }
    const lineGeo = new THREE.BufferGeometry().setFromPoints(linePts);
    const lineMat = new THREE.LineBasicMaterial({
      color: isDark ? 0x6cd4c8 : 0x1b635c,
      transparent: true,
      opacity: isDark ? 0.28 : 0.22,
    });
    disposables.push(lineGeo, lineMat);
    wxGroup.add(new THREE.LineSegments(lineGeo, lineMat));
    rootGroup.add(wxGroup);

    // 6. Orbiting Celestial Stardust Cloud (260 GPU Points)
    const starCount = props.motionLevel === 'balanced' ? 140 : 260;
    const starPos = new Float32Array(starCount * 3);
    const starCols = new Float32Array(starCount * 3);
    const cGold = new THREE.Color(0xf2d48c);
    const cJade = new THREE.Color(0x4cc4b8);
    for (let i = 0; i < starCount; i++) {
      const r = 1.6 + Math.random() * 1.45;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      starPos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      starPos[i * 3 + 1] = r * Math.cos(phi) * 0.72;
      starPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
      const c = Math.random() > 0.45 ? cGold : cJade;
      starCols[i * 3] = c.r;
      starCols[i * 3 + 1] = c.g;
      starCols[i * 3 + 2] = c.b;
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
    starGeo.setAttribute('color', new THREE.BufferAttribute(starCols, 3));
    const starMat = new THREE.PointsMaterial({
      size: isDark ? 0.055 : 0.048,
      vertexColors: true,
      transparent: true,
      opacity: isDark ? 0.82 : 0.58,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    disposables.push(starGeo, starMat);
    const starCloud = new THREE.Points(starGeo, starMat);
    rootGroup.add(starCloud);

    // Raycaster for interactive orb clicking
    const raycaster = new THREE.Raycaster();
    const pointerNdc = new THREE.Vector2();
    const canvas = renderer.domElement;

    const onDown = (e) => {
      pointerDown = true;
      dragging.value = true;
      movedDist = 0;
      targetRotY = null;
      lastX = e.clientX;
      lastY = e.clientY;
    };
    const onMove = (e) => {
      if (!pointerDown) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      movedDist += Math.abs(dx) + Math.abs(dy);
      velY = dx * 0.0085;
      velX = dy * 0.0065;
      rotY += velY;
      rotX = Math.max(-0.95, Math.min(0.95, rotX + velX));
      lastX = e.clientX;
      lastY = e.clientY;
    };
    const cancelDrag = () => { pointerDown = false; dragging.value = false; };
    const onUp = (e) => {
      if (!pointerDown) return;
      pointerDown = false;
      dragging.value = false;
      if (movedDist < 7 && camera && orbMeshes.length) {
        const rect = canvas.getBoundingClientRect();
        pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
        raycaster.setFromCamera(pointerNdc, camera);
        const hits = raycaster.intersectObjects(orbMeshes, false);
        if (hits.length > 0 && hits[0].object?.userData?.element) {
          focusElement(hits[0].object.userData.element);
        }
      }
    };

    const ro = new ResizeObserver(() => {
      if (!renderer || !camera || !mountEl.value) return;
      const w = Math.max(220, mountEl.value.clientWidth);
      const h = Math.max(220, mountEl.value.clientHeight);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    ro.observe(host);

    canvas.addEventListener('pointerdown', onDown);
    canvas.addEventListener('pointercancel', cancelDrag);
    canvas.addEventListener('webglcontextlost', teardown);
    window.addEventListener('pointermove', onMove, { passive: true });
    window.addEventListener('pointerup', onUp, { passive: true });

    listenersCleanup = () => {
      ro.disconnect();
      canvas.removeEventListener('pointerdown', onDown);
      canvas.removeEventListener('pointercancel', cancelDrag);
      canvas.removeEventListener('webglcontextlost', teardown);
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };

    webglReady.value = true;
    let lastTs = performance.now();
    const scale = new THREE.Vector3();
    const tick = (now) => {
      if (ticket !== generation || !renderer || !scene || !camera || !rootGroup) return;
      rafId = requestAnimationFrame(tick);
      if (!pointerDown && now - lastTs < 32) return;
      const dt = Math.min(0.05, (now - lastTs) / 1000);
      lastTs = now;
      const t = now * 0.001;
      if (coreUniforms) coreUniforms.uTime.value = t;

      // Smooth orbital motion + drag inertia
      if (!pointerDown) {
        if (targetRotY !== null) {
          const diff = targetRotY - rotY;
          rotY += diff * 0.085;
          if (Math.abs(diff) < 0.01) targetRotY = null;
        } else {
          rotY += velY;
          velY = velY * 0.95 + 0.0034 * 0.05;
        }
        rotX += velX;
        velX *= 0.92;
        rotX += (0.24 - rotX) * 0.012;
      }

      rootGroup.rotation.y = rotY;
      rootGroup.rotation.x = rotX;
      equatorGroup.rotation.z += dt * 0.14;
      eclipticGroup.rotation.z -= dt * 0.19;
      meridianGroup.rotation.x += dt * 0.25;
      starCloud.rotation.y -= dt * 0.06;

      // Pulse selected Wu Xing orb
      orbMeshes.forEach((m, i) => {
        const isSel = m.userData.element === selectedEl.value;
        const targetScale = isSel ? 1.38 + Math.sin(t * 3.4) * 0.08 : 1.0;
        m.scale.lerp(scale.setScalar(targetScale), 0.12);
        if (orbHalos[i]) {
          const hs = isSel ? 1.18 + Math.sin(t * 3.4) * 0.1 : 0.72;
          orbHalos[i].scale.set(hs, hs, 1);
        }
      });

      renderer.render(scene, camera);
    };
    rafId = requestAnimationFrame(tick);
  } catch {
    if (ticket === generation) teardown();
  }
}

watch(() => props.dominantElement, (v) => {
  if (v) selectedEl.value = v;
});
watch(() => [props.theme, props.motionLevel, props.dominantElement, props.dayMasterElement], bootThree);

function connect() {
  if (observing || !mountEl.value) return;
  observing = true;
  reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)');
  reduceMotion?.addEventListener?.('change', bootThree);
  document.addEventListener('visibilitychange', bootThree);
  if (!window.IntersectionObserver) {
    inView = true;
    bootThree();
    return;
  }
  visibilityObserver = new IntersectionObserver(([entry], observer) => {
    if (visibilityObserver !== observer || inView === entry.isIntersecting) return;
    inView = entry.isIntersecting;
    bootThree();
  });
  visibilityObserver.observe(mountEl.value);
}

function disconnect() {
  observing = false;
  inView = false;
  visibilityObserver?.disconnect();
  visibilityObserver = null;
  reduceMotion?.removeEventListener?.('change', bootThree);
  document.removeEventListener('visibilitychange', bootThree);
  teardown();
}

onMounted(connect);
onActivated(connect);
onDeactivated(disconnect);
onBeforeUnmount(disconnect);
</script>

<template>
  <div class="armillary-stage" :class="{ dragging, static: !webglReady }">
    <!-- 3D WebGL Canvas Stage -->
    <div ref="mountEl" class="armillary-canvas-wrap" :style="{ height: `${height}px` }">
      <!-- Graceful 2D SVG Fallback (Minimal motion or before WebGL mounts) -->
      <svg v-if="!webglReady" viewBox="0 0 260 260" class="armillary-fallback-svg" aria-hidden="true">
        <circle cx="130" cy="130" r="108" fill="none" stroke="rgba(207,169,98,0.45)" stroke-width="1.3" stroke-dasharray="5 6" />
        <ellipse cx="130" cy="130" rx="92" ry="42" fill="none" stroke="rgba(59,176,164,0.55)" stroke-width="1.4" transform="rotate(-24 130 130)" />
        <ellipse cx="130" cy="130" rx="88" ry="38" fill="none" stroke="rgba(232,208,148,0.5)" stroke-width="1.2" transform="rotate(34 130 130)" />
        <circle cx="130" cy="130" r="34" fill="rgba(40,134,124,0.22)" stroke="#cfa962" stroke-width="1.5" />
        <text x="130" y="135" text-anchor="middle" fill="#e8d094" font-size="18" font-family="var(--font-serif)">{{ dayGanzhi }}</text>
      </svg>

      <!-- Floating Top-Left Label -->
      <div class="arm-tag-tl">
        <span v-if="webglReady" class="arm-live-dot" />
        <span>{{ webglReady ? '浑天仪' : '五行图' }} · {{ dayGanzhi }}</span>
      </div>

      <!-- Subtle Drag Gesture Hint -->
      <div v-if="webglReady" class="arm-drag-hint">拖动旋转，点选星珠</div>
    </div>

    <!-- Interactive 5-Element Selector Pills & Live Resonance Readout -->
    <div class="arm-wx-bar">
      <button
        v-for="el in ELEMENTS"
        :key="el.key"
        type="button"
        class="arm-wx-pill"
        :aria-pressed="selectedEl === el.key"
        :class="{ active: selectedEl === el.key, dominant: el.key === dominantElement }"
        @click="focusElement(el.key)"
      >
        <span class="arm-wx-dot" :style="{ background: el.css }" />
        <span>{{ el.key }}</span>
        <em v-if="el.key === dominantElement">旺</em>
      </button>
    </div>

    <p class="arm-wx-caption" aria-live="polite">
      <strong :style="{ color: activeNote.color }">{{ activeNote.name }}</strong>
      <span> · {{ activeNote.tip }}</span>
    </p>
  </div>
</template>

<style scoped>
.armillary-stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  width: 100%;
  user-select: none;
}

.armillary-canvas-wrap {
  position: relative;
  width: 100%;
  border-radius: 18px;
  overflow: hidden;
  cursor: grab;
  touch-action: pan-y;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at 50% 48%, rgba(59, 176, 164, 0.14) 0%, rgba(207, 169, 98, 0.06) 44%, transparent 74%);
}

.armillary-stage.dragging .armillary-canvas-wrap {
  cursor: grabbing;
}

.armillary-canvas-wrap :deep(.armillary-gl-canvas) {
  display: block;
  width: 100% !important;
  height: 100% !important;
}

.armillary-fallback-svg {
  width: 240px;
  height: 240px;
}

.arm-tag-tl {
  position: absolute;
  top: 10px;
  left: 12px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-700);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  backdrop-filter: blur(10px);
  pointer-events: none;
}

.arm-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #3bb0a4;
  box-shadow: 0 0 8px rgba(59, 176, 164, 0.8);
  animation: pulse-jade 2.2s ease-in-out infinite;
}

.arm-drag-hint {
  position: absolute;
  bottom: 8px;
  left: 50%;
  transform: translateX(-50%);
  white-space: nowrap;
  font-size: 11px;
  color: var(--ink-500);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  padding: 2px 10px;
  border-radius: 999px;
  backdrop-filter: blur(8px);
  pointer-events: none;
  opacity: 0.86;
}

.arm-wx-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
}

.arm-wx-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.16s var(--ease-spring), border-color 0.16s ease, box-shadow 0.16s ease;
}

.arm-wx-pill:hover {
  transform: translateY(-1px);
  border-color: var(--jade-700);
}

.arm-wx-pill.active {
  border-color: #cfa962;
  color: var(--jade-950);
  box-shadow: 0 0 12px rgba(207, 169, 98, 0.28);
}

.arm-wx-pill em {
  font-style: normal;
  font-size: 10px;
  padding: 0 4px;
  border-radius: 4px;
  background: rgba(207, 169, 98, 0.22);
  color: var(--amber-700);
}

.arm-wx-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.arm-wx-caption {
  margin: 0;
  width: 100%;
  padding: 2px 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-500);
  text-align: center;
}

.arm-wx-caption strong {
  font-size: 12px;
  font-weight: 600;
}
.static .armillary-canvas-wrap { cursor: default; max-height: 194px; }
.static .armillary-fallback-svg { height: 100%; width: auto; max-width: 100%; }
.arm-wx-pill { min-height: 36px; }
.arm-wx-pill:focus-visible { outline: 2px solid var(--jade-700); outline-offset: 3px; }
@media (max-width: 550px) {
  .armillary-canvas-wrap { max-height: 220px; }
  .arm-wx-pill { min-height: 40px; padding-inline: 7px; }
}
</style>
