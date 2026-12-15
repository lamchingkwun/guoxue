<script setup>
import { ref, computed } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { computeLiveTransitPlanets } from '../../utils/psychology.js';

const props = defineProps({
  astro: { type: Object, required: true },
  size: { type: Number, default: 380 },
});

const { theme } = storeToRefs(useAgentStore());
const showTransits = ref(false);
const liveTransitsRaw = computed(() => (showTransits.value ? computeLiveTransitPlanets(new Date()) : []));

const hoveredPlanet = ref(null);
const lockedPlanet = ref(null);
const activePlanetKey = computed(() => hoveredPlanet.value || lockedPlanet.value);

const connectedPlanetKeys = computed(() => {
  const key = activePlanetKey.value;
  if (!key) return new Set();
  const s = new Set([key]);
  for (const ch of aspectChords.value) {
    if (ch.a === key) s.add(ch.b);
    if (ch.b === key) s.add(ch.a);
  }
  return s;
});

function toggleLockPlanet(key) {
  lockedPlanet.value = lockedPlanet.value === key ? null : key;
}

const outerTicks = Array.from({ length: 36 }, (_, i) => {
  const rad = (i * 10 * Math.PI) / 180;
  const isMajor = i % 3 === 0;
  const r1 = 197;
  const r2 = isMajor ? 205 : 201;
  return {
    i,
    isMajor,
    x1: 210 + r1 * Math.cos(rad),
    y1: 210 + r1 * Math.sin(rad),
    x2: 210 + r2 * Math.cos(rad),
    y2: 210 + r2 * Math.sin(rad),
  };
});

const SIGNS = [
  { key: 'Aries', cn: '白羊', sym: '♈', elem: 'fire' },
  { key: 'Taurus', cn: '金牛', sym: '♉', elem: 'earth' },
  { key: 'Gemini', cn: '双子', sym: '♊', elem: 'air' },
  { key: 'Cancer', cn: '巨蟹', sym: '♋', elem: 'water' },
  { key: 'Leo', cn: '狮子', sym: '♌', elem: 'fire' },
  { key: 'Virgo', cn: '处女', sym: '♍', elem: 'earth' },
  { key: 'Libra', cn: '天秤', sym: '♎', elem: 'air' },
  { key: 'Scorpio', cn: '天蝎', sym: '♏', elem: 'water' },
  { key: 'Sagittarius', cn: '射手', sym: '♐', elem: 'fire' },
  { key: 'Capricorn', cn: '摩羯', sym: '♑', elem: 'earth' },
  { key: 'Aquarius', cn: '水瓶', sym: '♒', elem: 'air' },
  { key: 'Pisces', cn: '双鱼', sym: '♓', elem: 'water' },
];

const ELEM_BG = {
  fire: '#fdf0ec',
  earth: '#faf5e6',
  air: '#eef6f4',
  water: '#edf4fa',
};

const ELEM_COLOR = {
  fire: '#c44933',
  earth: '#9e6f24',
  air: '#1f7a5a',
  water: '#24628f',
};

const PLANET_META = {
  Sun: { sym: '☉', cn: '太阳', color: '#c86a24' },
  Moon: { sym: '☽', cn: '月亮', color: '#396f9c' },
  Mercury: { sym: '☿', cn: '水星', color: '#1f7a5a' },
  Venus: { sym: '♀', cn: '金星', color: '#b5526c' },
  Mars: { sym: '♂', cn: '火星', color: '#c44933' },
  Jupiter: { sym: '♃', cn: '木星', color: '#7a5a9e' },
  Saturn: { sym: '♄', cn: '土星', color: '#5c5952' },
  Uranus: { sym: '♅', cn: '天王星', color: '#2b8a8a' },
  Neptune: { sym: '♆', cn: '海王星', color: '#3f5aa6' },
  Pluto: { sym: '♇', cn: '冥王星', color: '#6b4259' },
};

const CX = 210;
const CY = 210;
const R_OUTER = 194;
const R_SIGN_IN = 158;
const R_HOUSE_IN = 122;
const R_PLANET = 139;
const R_ASPECT = 104;

// Ascendant anchors at 9 o'clock (180° in standard SVG coords)
const ascLon = computed(() => {
  const asc = props.astro?.angles?.ASC?.lon ?? props.astro?.angles?.asc?.lon;
  if (typeof asc === 'number') return asc;
  return 0;
});

function lonToSvgRad(lon) {
  // Counter-clockwise zodiac from ASC at 180° (left)
  const deg = 180 - (lon - ascLon.value);
  return (deg * Math.PI) / 180;
}

function polar(r, lon) {
  const rad = lonToSvgRad(lon);
  return {
    x: CX + r * Math.cos(rad),
    y: CY + r * Math.sin(rad),
  };
}

function ringSectorPath(r1, r2, lonStart, lonEnd) {
  const p1 = polar(r2, lonStart);
  const p2 = polar(r2, lonEnd);
  const p3 = polar(r1, lonEnd);
  const p4 = polar(r1, lonStart);
  return `M ${p1.x.toFixed(2)} ${p1.y.toFixed(2)} A ${r2} ${r2} 0 0 0 ${p2.x.toFixed(2)} ${p2.y.toFixed(2)} L ${p3.x.toFixed(2)} ${p3.y.toFixed(2)} A ${r1} ${r1} 0 0 1 ${p4.x.toFixed(2)} ${p4.y.toFixed(2)} Z`;
}

const signSectors = computed(() =>
  SIGNS.map((s, idx) => {
    const start = idx * 30;
    const mid = start + 15;
    const pos = polar((R_OUTER + R_SIGN_IN) / 2, mid);
    return {
      ...s,
      path: ringSectorPath(R_SIGN_IN, R_OUTER, start, start + 30),
      bg: ELEM_BG[s.elem],
      color: ELEM_COLOR[s.elem],
      tx: pos.x,
      ty: pos.y,
    };
  }),
);

const houseCusps = computed(() => {
  const cuspsRaw = props.astro?.houses?.cusps || props.astro?.house_cusps;
  const list = [];
  for (let i = 0; i < 12; i++) {
    const lon = Array.isArray(cuspsRaw) && typeof cuspsRaw[i] === 'number'
      ? cuspsRaw[i]
      : (ascLon.value + i * 30) % 360;
    const nextLon = Array.isArray(cuspsRaw) && typeof cuspsRaw[(i + 1) % 12] === 'number'
      ? cuspsRaw[(i + 1) % 12]
      : (ascLon.value + (i + 1) * 30) % 360;
    let span = (nextLon - lon + 360) % 360;
    if (span === 0) span = 30;
    const mid = (lon + span / 2) % 360;
    const outer = polar(R_SIGN_IN, lon);
    const inner = polar(R_ASPECT, lon);
    const lbl = polar(R_ASPECT + 9, mid);
    list.push({
      num: i + 1,
      x1: outer.x,
      y1: outer.y,
      x2: inner.x,
      y2: inner.y,
      lx: lbl.x,
      ly: lbl.y,
      isAxis: i % 3 === 0,
    });
  }
  return list;
});

const placedPlanets = computed(() => {
  const raw = props.astro?.planets || {};
  const arr = Object.entries(raw)
    .filter(([k, v]) => PLANET_META[k] && typeof v?.lon === 'number')
    .map(([k, v]) => ({
      key: k,
      ...PLANET_META[k],
      lon: v.lon,
      dispLon: v.lon,
      sign: v.sign_cn || v.sign || '',
      formatted: v.formatted || '',
      house: v.house,
      retro: Boolean(v.retrograde),
    }))
    .sort((a, b) => a.lon - b.lon);

  // Iterative angular separation to prevent close conjunction overlap
  const minGap = 11.5;
  for (let pass = 0; pass < 4; pass++) {
    for (let i = 0; i < arr.length; i++) {
      const curr = arr[i];
      const next = arr[(i + 1) % arr.length];
      let diff = (next.dispLon - curr.dispLon + 360) % 360;
      if (diff < minGap && arr.length > 1) {
        const push = (minGap - diff) / 2;
        curr.dispLon = (curr.dispLon - push + 360) % 360;
        next.dispLon = (next.dispLon + push) % 360;
      }
    }
  }

  return arr.map((p) => {
    const pos = polar(R_PLANET, p.dispLon);
    const tickOuter = polar(R_SIGN_IN, p.lon);
    const tickInner = polar(R_SIGN_IN - 6, p.lon);
    const chordPt = polar(R_ASPECT, p.lon);
    return {
      ...p,
      x: pos.x,
      y: pos.y,
      tx1: tickOuter.x,
      ty1: tickOuter.y,
      tx2: tickInner.x,
      ty2: tickInner.y,
      cx: chordPt.x,
      cy: chordPt.y,
    };
  });
});

const aspectChords = computed(() => {
  const pMap = new Map(placedPlanets.value.map((p) => [p.key, p]));
  const rawAspects = props.astro?.aspects || [];
  const out = [];
  for (const a of rawAspects.slice(0, 22)) {
    const p1 = pMap.get(a.a);
    const p2 = pMap.get(a.b);
    if (!p1 || !p2) continue;
    const name = String(a.aspect || '');
    const isTension = /刑|冲|Square|Opposition/i.test(name);
    const isConj = /合|Conj/i.test(name);
    const color = isTension ? '#c44933' : isConj ? '#a87628' : '#1f7a5a';
    out.push({
      id: `${a.a}-${a.b}-${name}`,
      a: a.a,
      b: a.b,
      aspect: name,
      orb: a.orb,
      x1: p1.cx,
      y1: p1.cy,
      x2: p2.cx,
      y2: p2.cy,
      color,
      dashed: /六合|Sextile/i.test(name),
    });
  }
  return out;
});

const placedTransits = computed(() => {
  if (!showTransits.value) return [];
  return liveTransitsRaw.value.map((t) => {
    const pos = polar(199, t.lon);
    const chord = polar(R_ASPECT, t.lon);
    return { ...t, x: pos.x, y: pos.y, cx: chord.x, cy: chord.y };
  });
});

const transitHits = computed(() => {
  if (!showTransits.value || !placedTransits.value.length || !placedPlanets.value.length) return [];
  const ASPECT_DEFS = [
    { deg: 0, label: '合相', orb: 5.5 },
    { deg: 120, label: '三合拱', orb: 5.0 },
    { deg: 90, label: '四分刑', orb: 4.5 },
    { deg: 180, label: '二分冲', orb: 5.0 },
    { deg: 60, label: '六合', orb: 4.0 },
  ];
  const hits = [];
  for (const tp of placedTransits.value) {
    for (const np of placedPlanets.value) {
      let diff = Math.abs(tp.lon - np.lon) % 360;
      if (diff > 180) diff = 360 - diff;
      for (const def of ASPECT_DEFS) {
        const orb = Math.abs(diff - def.deg);
        if (orb <= def.orb) {
          hits.push({
            id: `tr-${tp.key}-${np.key}-${def.label}`,
            tCn: tp.cn,
            tSym: tp.sym,
            nCn: np.cn,
            nSym: np.sym,
            aspect: def.label,
            orb: orb.toFixed(1),
            x1: tp.cx,
            y1: tp.cy,
            x2: np.cx,
            y2: np.cy,
          });
          break;
        }
      }
    }
  }
  return hits.sort((a, b) => Number(a.orb) - Number(b.orb)).slice(0, 6);
});

const activePlanetObj = computed(() => {
  if (!activePlanetKey.value) return null;
  const p = placedPlanets.value.find((item) => item.key === activePlanetKey.value);
  if (!p) return null;
  const rel = aspectChords.value
    .filter((ch) => ch.a === p.key || ch.b === p.key)
    .map((ch) => {
      const other = ch.a === p.key ? ch.b : ch.a;
      return `${ch.aspect} ${PLANET_META[other]?.cn || other}`;
    })
    .slice(0, 4);
  return { ...p, rel };
});
</script>

<template>
  <div class="astro-wheel-wrap" :class="{ 'is-dark': theme === 'dark' }">
    <div class="wheel-top-bar">
      <button
        type="button"
        class="transit-toggle-btn"
        :class="{ active: showTransits }"
        @click="showTransits = !showTransits"
      >
        <span>✦ {{ showTransits ? '已叠加今日实时天象（行运 Transit）' : '叠加今日实时天象（行运 Transit）' }}</span>
      </button>
    </div>

    <svg
      class="astro-svg"
      viewBox="0 0 420 420"
      :style="{ maxWidth: `${size}px` }"
      role="img"
      aria-label="西洋占星本命星盘"
    >
      <defs>
        <filter id="astro-glow" x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="2.6" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <radialGradient id="astro-core-sheen" cx="50%" cy="50%" r="55%">
          <stop offset="0%" stop-color="rgba(207, 169, 98, 0.14)" />
          <stop offset="65%" stop-color="rgba(59, 176, 164, 0.05)" />
          <stop offset="100%" stop-color="rgba(207, 169, 98, 0)" />
        </radialGradient>
      </defs>

      <!-- Slow-rotating outer celestial gilt calibration ring -->
      <g class="astrolabe-outer-ring">
        <circle :cx="CX" :cy="CY" r="206" fill="none" stroke="rgba(207, 169, 98, 0.32)" stroke-width="0.8" stroke-dasharray="3 5" />
        <line
          v-for="t in outerTicks"
          :key="t.i"
          :x1="t.x1"
          :y1="t.y1"
          :x2="t.x2"
          :y2="t.y2"
          :stroke="t.isMajor ? '#cfa962' : 'rgba(207, 169, 98, 0.45)'"
          :stroke-width="t.isMajor ? 1.3 : 0.7"
        />
      </g>

      <!-- Subtle backdrop circle -->
      <circle :cx="CX" :cy="CY" :r="R_OUTER + 3" class="wheel-outer-disc" stroke-width="1.2" />

      <!-- 12 Zodiac Sign Sectors -->
      <g>
        <path
          v-for="s in signSectors"
          :key="s.key"
          :d="s.path"
          :fill="s.bg"
          class="zodiac-sector"
          stroke-width="0.9"
        />
        <text
          v-for="s in signSectors"
          :key="`sym-${s.key}`"
          :x="s.tx"
          :y="s.ty"
          :fill="s.color"
          text-anchor="middle"
          dominant-baseline="central"
          class="zodiac-glyph"
        >
          {{ s.sym + '\uFE0E' }}
        </text>
      </g>

      <!-- Inner Rings -->
      <circle :cx="CX" :cy="CY" :r="R_SIGN_IN" class="wheel-inner-ring" stroke-width="1.15" />
      <circle :cx="CX" :cy="CY" :r="R_HOUSE_IN" fill="none" class="wheel-dashed-ring" stroke-width="0.85" stroke-dasharray="2 3" />
      <circle :cx="CX" :cy="CY" :r="R_ASPECT" class="wheel-aspect-disc" stroke-width="1" />
      <circle :cx="CX" :cy="CY" :r="R_ASPECT" fill="url(#astro-core-sheen)" />

      <!-- House Cusp Lines & Numbers -->
      <g>
        <line
          v-for="h in houseCusps"
          :key="`hl-${h.num}`"
          :x1="h.x1"
          :y1="h.y1"
          :x2="h.x2"
          :y2="h.y2"
          :class="h.isAxis ? 'cusp-axis' : 'cusp-line'"
          :stroke-width="h.isAxis ? 1.5 : 0.85"
          :opacity="h.isAxis ? 0.78 : 0.88"
        />
        <text
          v-for="h in houseCusps"
          :key="`hn-${h.num}`"
          :x="h.lx"
          :y="h.ly"
          text-anchor="middle"
          dominant-baseline="central"
          class="house-num"
        >
          {{ h.num }}
        </text>
      </g>

      <!-- Aspect Chords -->
      <g>
        <line
          v-for="ch in aspectChords"
          :key="ch.id"
          :x1="ch.x1"
          :y1="ch.y1"
          :x2="ch.x2"
          :y2="ch.y2"
          :stroke="activePlanetKey && (ch.a === activePlanetKey || ch.b === activePlanetKey) ? '#e8bd68' : ch.color"
          :stroke-dasharray="ch.dashed ? '3 3' : undefined"
          :stroke-width="activePlanetKey && (ch.a === activePlanetKey || ch.b === activePlanetKey) ? 2.5 : 1.05"
          :opacity="!activePlanetKey ? 0.45 : ch.a === activePlanetKey || ch.b === activePlanetKey ? 1 : 0.08"
          :filter="activePlanetKey && (ch.a === activePlanetKey || ch.b === activePlanetKey) ? 'url(#astro-glow)' : undefined"
          class="aspect-line"
        />
      </g>

      <!-- Axis Labels when ASC exists -->
      <g v-if="astro?.angles?.ASC">
        <text :x="CX - R_OUTER + 10" :y="CY - 6" class="axis-tag">ASC</text>
        <text :x="CX + R_OUTER - 28" :y="CY - 6" class="axis-tag">DSC</text>
      </g>

      <!-- Planet Ticks & Interactive Badges -->
      <g
        v-for="p in placedPlanets"
        :key="p.key"
        class="planet-node"
        :class="{ dimmed: activePlanetKey && !connectedPlanetKeys.has(p.key), highlighted: activePlanetKey===p.key }"
        @mouseenter="hoveredPlanet = p.key"
        @mouseleave="hoveredPlanet = null"
        @click="toggleLockPlanet(p.key)"
      >
        <line :x1="p.tx1" :y1="p.ty1" :x2="p.tx2" :y2="p.ty2" :stroke="p.color" stroke-width="1.35" />
        <circle
          v-if="activePlanetKey === p.key"
          :cx="p.x"
          :cy="p.y"
          r="15.5"
          fill="none"
          stroke="#e8bd68"
          stroke-width="1.6"
          class="planet-pulse-ring"
        />
        <circle
          :cx="p.x"
          :cy="p.y"
          :r="activePlanetKey === p.key ? 13 : 10.6"
          class="planet-circle"
          :stroke="activePlanetKey === p.key ? '#e8bd68' : p.color"
          :stroke-width="activePlanetKey === p.key ? 2.2 : 1.4"
          :filter="activePlanetKey === p.key ? 'url(#astro-glow)' : undefined"
        />
        <text
          :x="p.x"
          :y="p.y + 0.5"
          :fill="p.color"
          text-anchor="middle"
          dominant-baseline="central"
          class="planet-glyph"
        >
          {{ p.sym }}
        </text>
      </g>

      <!-- Live Sky Transit Aspect Beams (when toggled ON) -->
      <g v-if="showTransits && transitHits.length">
        <line
          v-for="th in transitHits"
          :key="th.id"
          :x1="th.x1"
          :y1="th.y1"
          :x2="th.x2"
          :y2="th.y2"
          stroke="#f3d27d"
          stroke-width="1.65"
          stroke-dasharray="4 3"
          opacity="0.9"
          filter="url(#astro-glow)"
        />
      </g>

      <!-- Live Sky Transit Outer Planetary Nodes -->
      <g v-if="showTransits && placedTransits.length">
        <g v-for="tp in placedTransits" :key="'tr-' + tp.key">
          <circle
            :cx="tp.x"
            :cy="tp.y"
            r="9"
            fill="#173834"
            stroke="#f3d27d"
            stroke-width="1.5"
            filter="url(#astro-glow)"
          />
          <text
            :x="tp.x"
            :y="tp.y + 0.5"
            fill="#f7e2a4"
            text-anchor="middle"
            dominant-baseline="central"
            class="transit-glyph"
          >
            {{ tp.sym }}
          </text>
        </g>
      </g>

      <!-- Dynamic Center Emblem -->
      <circle :cx="CX" :cy="CY" :r="activePlanetObj ? 23 : 17" class="wheel-center-disc" stroke-width="1.2" />
      <template v-if="activePlanetObj">
        <text
          :x="CX"
          :y="CY - 4"
          :fill="activePlanetObj.color"
          text-anchor="middle"
          dominant-baseline="central"
          class="center-planet-sym"
        >
          {{ activePlanetObj.sym }}
        </text>
        <text :x="CX" :y="CY + 10" text-anchor="middle" dominant-baseline="central" class="center-mark">
          {{ activePlanetObj.cn }}
        </text>
      </template>
      <text v-else :x="CX" :y="CY + 1" text-anchor="middle" dominant-baseline="central" class="center-mark">星盘</text>
    </svg>

    <!-- Live Hover Inspector Bar -->
    <div class="wheel-caption">
      <template v-if="activePlanetObj">
        <strong :style="{ color: activePlanetObj.color }">
          {{ activePlanetObj.sym }} {{ activePlanetObj.cn }}
        </strong>
        <span>{{ activePlanetObj.sign }} {{ activePlanetObj.formatted }}</span>
        <span v-if="activePlanetObj.house">· 第 {{ activePlanetObj.house }} 宫</span>
        <span v-if="activePlanetObj.retro" class="retro-badge">逆行</span>
        <span v-if="activePlanetObj.rel.length" class="rel-hint">· {{ activePlanetObj.rel.join(' / ') }}</span>
      </template>
      <template v-else>
        <span class="legend-dot" style="background: #1f7a5a" /><span>和谐相位（拱/六合）</span>
        <span class="legend-dot" style="background: #a87628" /><span>合相</span>
        <span class="legend-dot" style="background: #c44933" /><span>张力相位（刑/冲）</span>
        <span class="hover-tip">· 悬停行星查看相位</span>
      </template>
    </div>

    <!-- Live Sky Transit Impact Strip -->
    <div v-if="showTransits" class="transit-readout">
      <span class="tr-badge">今日实时行运触动</span>
      <template v-if="transitHits.length">
        <span v-for="th in transitHits.slice(0, 4)" :key="'txt-' + th.id" class="tr-chip">
          行运{{ th.tSym }}{{ th.tCn }} {{ th.aspect }} 本命{{ th.nSym }}{{ th.nCn }}（{{ th.orb }}°）
        </span>
      </template>
      <span v-else class="tr-empty">今日行运星象与本命盘呈温和流动，无强容许度紧相位。</span>
    </div>
  </div>
</template>

<style scoped>
.astro-wheel-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.wheel-top-bar {
  width: 100%;
  display: flex;
  justify-content: center;
}

.transit-toggle-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 5px 14px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease, box-shadow 0.16s ease;
}

.transit-toggle-btn:hover {
  border-color: #cfa962;
  color: var(--jade-950);
}

.transit-toggle-btn.active {
  border-color: #e2bd6a;
  background: linear-gradient(135deg, rgba(207, 169, 98, 0.24), rgba(59, 176, 164, 0.18));
  color: var(--jade-950);
  box-shadow: 0 0 14px rgba(207, 169, 98, 0.28);
}

.transit-glyph {
  font-size: 10px;
  font-weight: 700;
  pointer-events: none;
}

.transit-readout {
  width: 100%;
  padding: 8px 12px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border: 1px solid rgba(207, 169, 98, 0.36);
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  font-size: 11.5px;
}

.tr-badge {
  font-weight: 700;
  padding: 1px 8px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.22);
  color: var(--amber-700);
}

.tr-chip {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  color: var(--jade-950);
}

.tr-empty {
  color: var(--ink-500);
}

.astro-svg {
  width: 100%;
  height: auto;
  display: block;
  user-select: none;
  filter: drop-shadow(0 8px 22px rgba(20, 73, 68, 0.08));
}

.astrolabe-outer-ring {
  transform-origin: 210px 210px;
  animation: astro-ring-spin 90s linear infinite;
}

@keyframes astro-ring-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.wheel-outer-disc {
  fill: var(--bg-surface);
  stroke: var(--border-strong);
}

.zodiac-sector {
  stroke: #e2dfd4;
  transition: opacity 0.2s ease;
}

.wheel-inner-ring {
  fill: #fdfcf9;
  stroke: #d4d0c3;
}

.wheel-dashed-ring {
  stroke: #ece9e0;
}

.wheel-aspect-disc {
  fill: #ffffff;
  stroke: #dedad0;
}

.cusp-axis {
  stroke: #144944;
}

.cusp-line {
  stroke: #dedad0;
}

.wheel-center-disc {
  fill: #f7f6f2;
  stroke: #cfa962;
  transition: r 0.18s ease;
}

.center-planet-sym {
  font-size: 14px;
  font-weight: 700;
}

.zodiac-glyph {
  font-family: "Segoe UI Symbol","Apple Symbols","Noto Sans Symbols 2",sans-serif;
  font-variant-emoji:text;
  font-size: 14px;
  font-weight: 600;
}

.house-num {
  font-size: 9.5px;
  fill: #87928c;
  font-weight: 600;
}

.axis-tag {
  font-size: 9px;
  font-weight: 700;
  fill: #144944;
  letter-spacing: 0.04em;
}

.planet-node {
  cursor: pointer;
  transition: opacity 0.18s ease;
}

.planet-node.dimmed {
  opacity: 0.32;
}

.planet-circle {
  fill: #ffffff;
  transition: r 0.16s ease, stroke-width 0.16s ease;
}

.planet-pulse-ring {
  transform-box: fill-box;
  transform-origin: center;
  animation: planet-beacon 1.6s ease-out infinite;
}

@keyframes planet-beacon {
  0% { opacity: 0.9; transform: scale(0.82); }
  100% { opacity: 0; transform: scale(1.42); }
}

.astro-wheel-wrap.is-dark .zodiac-sector {
  opacity: 0.18;
  stroke: rgba(207, 169, 98, 0.25);
}
.astro-wheel-wrap.is-dark .zodiac-glyph{fill:#ffe0a4}
.astro-wheel-wrap.is-dark .planet-glyph{fill:#eef2ff}
.astro-wheel-wrap.is-dark .house-num{fill:#bfccdd}
.astro-wheel-wrap.is-dark .planet-circle{stroke:var(--jade-700)}
.astro-wheel-wrap.is-dark .planet-node.highlighted .planet-circle{stroke:#f7d083}

.astro-wheel-wrap.is-dark .wheel-inner-ring {
  fill: var(--bg-subtle);
  stroke: var(--border-strong);
}

.astro-wheel-wrap.is-dark .wheel-dashed-ring {
  stroke: rgba(207, 169, 98, 0.18);
}

.astro-wheel-wrap.is-dark .wheel-aspect-disc {
  fill: var(--bg-canvas);
  stroke: var(--border-strong);
}

.astro-wheel-wrap.is-dark .cusp-axis {
  stroke: #e8d094;
}

.astro-wheel-wrap.is-dark .cusp-line {
  stroke: var(--border-strong);
}

.astro-wheel-wrap.is-dark .planet-circle {
  fill: var(--bg-surface);
}

.astro-wheel-wrap.is-dark .wheel-center-disc {
  fill: var(--bg-surface);
  stroke: #cfa962;
}

.astro-wheel-wrap.is-dark .axis-tag {
  fill: #e8d094;
}

.astro-wheel-wrap.is-dark .center-mark {
  fill: #c7d4ce;
}

@media (prefers-reduced-motion: reduce) {
  .astrolabe-outer-ring,
  .planet-pulse-ring {
    animation: none;
  }
}

.planet-glyph {
  font-size: 12px;
  font-weight: 700;
  pointer-events: none;
}

.aspect-line {
  transition: opacity 0.18s ease, stroke-width 0.18s ease;
}

.center-mark {
  font-family: var(--font-serif);
  font-size: 10px;
  fill: #636e69;
}

.wheel-caption {
  min-height: 28px;
  width: 100%;
  padding: 6px 12px;
  border-radius: 9px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  font-size: 12px;
  color: var(--ink-700);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
}

.legend-dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  display: inline-block;
  margin-left: 4px;
}

.hover-tip,
.rel-hint {
  color: var(--ink-500);
}

.retro-badge {
  font-size: 11px;
  color: var(--amber-700);
  background: var(--amber-100);
  padding: 0 5px;
  border-radius: 4px;
}
</style>
