<script setup>
import { computed } from 'vue';
import { getConstellationProgress } from '../../utils/psychology.js';

const props = defineProps({
  litCount: { type: Number, default: 0 },
  todayLit: { type: Boolean, default: false },
});

const progress = computed(() => getConstellationProgress(props.litCount));

const lineSegments = computed(() => {
  const list = progress.value.quadrant.mansions;
  const segs = [];
  for (let i = 0; i < list.length - 1; i++) {
    segs.push({
      key: `${list[i].name}-${list[i + 1].name}`,
      x1: list[i].x,
      y1: list[i].y,
      x2: list[i + 1].x,
      y2: list[i + 1].y,
      lit: i + 1 < progress.value.litInQuadrant,
    });
  }
  return segs;
});
</script>

<template>
  <div class="constellation-card">
    <div class="cs-head">
      <div class="cs-title">
        <span class="cs-tag">二十八宿星轨</span>
        <strong>{{ progress.quadrant.title }}</strong>
      </div>
      <span class="cs-stat">
        已点亮 <strong>{{ progress.totalLit }}</strong> 宿
        <em v-if="todayLit" class="today-lit-pill">今日已点星</em>
      </span>
    </div>

    <svg viewBox="0 0 296 72" class="cs-svg" role="img" :aria-label="progress.quadrant.title">
      <!-- Constellation connection lines -->
      <line
        v-for="seg in lineSegments"
        :key="seg.key"
        :x1="seg.x1"
        :y1="seg.y1"
        :x2="seg.x2"
        :y2="seg.y2"
        :stroke="seg.lit ? '#e8c97a' : 'rgba(148, 168, 162, 0.34)'"
        :stroke-width="seg.lit ? 1.8 : 1.1"
        :stroke-dasharray="seg.lit ? undefined : '3 4'"
      />

      <!-- 7 Mansions in Current Quadrant -->
      <g v-for="(m, idx) in progress.quadrant.mansions" :key="m.name">
        <circle
          v-if="idx < progress.litInQuadrant"
          :cx="m.x"
          :cy="m.y"
          r="9"
          :fill="progress.quadrant.color"
          opacity="0.22"
        />
        <circle
          v-else-if="idx === progress.litInQuadrant"
          :cx="m.x"
          :cy="m.y"
          r="7.5"
          fill="none"
          stroke="rgba(232, 200, 120, 0.65)"
          stroke-width="1"
          stroke-dasharray="2 2"
        />
        <circle
          :cx="m.x"
          :cy="m.y"
          :r="idx < progress.litInQuadrant ? 4.2 : 3"
          :fill="idx < progress.litInQuadrant ? '#f4d992' : 'var(--border-strong)'"
          :stroke="idx < progress.litInQuadrant ? progress.quadrant.color : 'none'"
          stroke-width="1.3"
        />
        <text
          :x="m.x"
          :y="m.y > 40 ? m.y - 11 : m.y + 16"
          text-anchor="middle"
          class="cs-lbl"
          :class="{ lit: idx < progress.litInQuadrant }"
        >
          {{ m.name }}宿
        </text>
      </g>
    </svg>

    <div class="cs-foot">
      <span>{{ progress.quadrant.season }} · 非惩罚收藏体系（不因断签清零）</span>
      <span v-if="!todayLit && progress.nextMansion">下一待亮：<strong>{{ progress.nextMansion.name }}宿</strong></span>
    </div>
  </div>
</template>

<style scoped>
.constellation-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 12px 14px 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.cs-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.cs-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--jade-950);
}

.cs-tag {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-700);
}

.cs-stat {
  font-size: 11.5px;
  color: var(--ink-500);
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.today-lit-pill {
  font-style: normal;
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.22);
  color: var(--amber-700);
  font-weight: 600;
}

.cs-svg {
  width: 100%;
  height: 70px;
  display: block;
}

.cs-lbl {
  font-size: 9.5px;
  fill: var(--ink-400);
}

.cs-lbl.lit {
  fill: var(--jade-950);
  font-weight: 700;
}

.cs-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--ink-400);
}
</style>
