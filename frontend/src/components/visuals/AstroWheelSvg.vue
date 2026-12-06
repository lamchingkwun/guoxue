<script setup>
import { ref, computed } from 'vue';

const props = defineProps({
  astro: { type: Object, required: true },
  size: { type: Number, default: 380 },
});

const hoveredPlanet = ref(null);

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

const activePlanetObj = computed(() => {
  if (!hoveredPlanet.value) return null;
  const p = placedPlanets.value.find((item) => item.key === hoveredPlanet.value);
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
  <div class="astro-wheel-wrap">
    <svg
      class="astro-svg"
      viewBox="0 0 420 420"
      :style="{ maxWidth: `${size}px` }"
      role="img"
      aria-label="西洋占星本命星盘"
    >
      <!-- Subtle backdrop circle -->
      <circle :cx="CX" :cy="CY" :r="R_OUTER + 4" fill="#ffffff" stroke="#e6e3da" stroke-width="1" />

      <!-- 12 Zodiac Sign Sectors -->
      <g>
        <path
          v-for="s in signSectors"
          :key="s.key"
          :d="s.path"
          :fill="s.bg"
          stroke="#e2dfd4"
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
          {{ s.sym }}
        </text>
      </g>

      <!-- Inner Rings -->
      <circle :cx="CX" :cy="CY" :r="R_SIGN_IN" fill="#fdfcf9" stroke="#d4d0c3" stroke-width="1.1" />
      <circle :cx="CX" :cy="CY" :r="R_HOUSE_IN" fill="none" stroke="#ece9e0" stroke-width="0.8" stroke-dasharray="2 3" />
      <circle :cx="CX" :cy="CY" :r="R_ASPECT" fill="#ffffff" stroke="#dedad0" stroke-width="1" />

      <!-- House Cusp Lines & Numbers -->
      <g>
        <line
          v-for="h in houseCusps"
          :key="`hl-${h.num}`"
          :x1="h.x1"
          :y1="h.y1"
          :x2="h.x2"
          :y2="h.y2"
          :stroke="h.isAxis ? '#144944' : '#dedad0'"
          :stroke-width="h.isAxis ? 1.4 : 0.85"
          :opacity="h.isAxis ? 0.65 : 0.9"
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
          :stroke="ch.color"
          :stroke-dasharray="ch.dashed ? '3 3' : undefined"
          :stroke-width="hoveredPlanet && (ch.a === hoveredPlanet || ch.b === hoveredPlanet) ? 2.1 : 1.05"
          :opacity="!hoveredPlanet ? 0.42 : ch.a === hoveredPlanet || ch.b === hoveredPlanet ? 0.95 : 0.08"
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
        @mouseenter="hoveredPlanet = p.key"
        @mouseleave="hoveredPlanet = null"
      >
        <line :x1="p.tx1" :y1="p.ty1" :x2="p.tx2" :y2="p.ty2" :stroke="p.color" stroke-width="1.3" />
        <circle
          :cx="p.x"
          :cy="p.y"
          :r="hoveredPlanet === p.key ? 12.5 : 10.5"
          fill="#ffffff"
          :stroke="p.color"
          :stroke-width="hoveredPlanet === p.key ? 2 : 1.35"
          class="planet-circle"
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

      <!-- Center Emblem -->
      <circle :cx="CX" :cy="CY" r="16" fill="#f7f6f2" stroke="#e6e3da" stroke-width="1" />
      <text :x="CX" :y="CY + 1" text-anchor="middle" dominant-baseline="central" class="center-mark">星盘</text>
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
  </div>
</template>

<style scoped>
.astro-wheel-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.astro-svg {
  width: 100%;
  height: auto;
  display: block;
  user-select: none;
}

.zodiac-glyph {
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
}

.planet-circle {
  transition: r 0.16s ease, stroke-width 0.16s ease;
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
