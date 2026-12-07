<script setup>
import { computed, ref } from 'vue';
import { MANSION_QUADRANTS, build30DayHeatmap } from '../../utils/psychology.js';

const props = defineProps({
  moods: { type: Array, default: () => [] },
});

const hoveredCell = ref(null);
const heatmap = computed(() => build30DayHeatmap(props.moods));

const quadrantsWithStatus = computed(() => {
  const totalLit = heatmap.value.litTotal;
  return MANSION_QUADRANTS.map((q, qIdx) => {
    const startIdx = qIdx * 7;
    const litInThis = Math.max(0, Math.min(7, totalLit - startIdx));
    const lines = [];
    for (let i = 0; i < q.mansions.length - 1; i++) {
      lines.push({
        key: `${q.key}-${i}`,
        x1: q.mansions[i].x,
        y1: q.mansions[i].y,
        x2: q.mansions[i + 1].x,
        y2: q.mansions[i + 1].y,
        lit: i + 1 < litInThis,
      });
    }
    return { ...q, litInThis, lines };
  });
});

const patternSummary = computed(() => {
  const cells = heatmap.value.cells;
  const greatDays = cells.filter((c) => c.mood === 'great').length;
  const microDays = cells.filter((c) => c.microDone).length;
  const intentDays = cells.filter((c) => c.intentionLabel).length;
  return {
    activeDays: heatmap.value.active30Count,
    greatDays,
    microDays,
    intentDays,
  };
});
</script>

<template>
  <div class="cg-wrap">
    <!-- Part 1: Full 28 Chinese Lunar Mansions Constellation Gallery -->
    <section class="cg-panel">
      <div class="cg-head">
        <div>
          <h3>二十八宿 · 四象星轨收藏馆</h3>
          <p>每一次完成微行动、封存守护一念或记录心情，都会永久点亮一颗古老星宿（非惩罚机制，绝不因断签清零）。</p>
        </div>
        <div class="cg-total-badge">
          <strong>{{ heatmap.litTotal }}</strong>
          <span>/ 28 宿已点亮</span>
        </div>
      </div>

      <div class="quadrant-grid">
        <div v-for="q in quadrantsWithStatus" :key="q.key" class="quad-card">
          <div class="qc-top">
            <strong :style="{ color: q.color }">{{ q.title }}</strong>
            <span class="qc-cnt">{{ q.litInThis }} / 7 宿</span>
          </div>
          <svg viewBox="0 0 296 72" class="qc-svg" role="img" :aria-label="q.title">
            <line
              v-for="ln in q.lines"
              :key="ln.key"
              :x1="ln.x1"
              :y1="ln.y1"
              :x2="ln.x2"
              :y2="ln.y2"
              :stroke="ln.lit ? '#e8c97a' : 'rgba(148,168,162,0.3)'"
              :stroke-width="ln.lit ? 1.8 : 1.1"
              :stroke-dasharray="ln.lit ? undefined : '3 4'"
            />
            <g v-for="(m, idx) in q.mansions" :key="m.name">
              <circle v-if="idx < q.litInThis" :cx="m.x" :cy="m.y" r="8.5" :fill="q.color" opacity="0.24" />
              <circle
                :cx="m.x"
                :cy="m.y"
                :r="idx < q.litInThis ? 4 : 2.8"
                :fill="idx < q.litInThis ? '#f4d992' : 'var(--border-strong)'"
                :stroke="idx < q.litInThis ? q.color : 'none'"
                stroke-width="1.2"
              />
              <text
                :x="m.x"
                :y="m.y > 40 ? m.y - 10 : m.y + 15"
                text-anchor="middle"
                class="qc-lbl"
                :class="{ lit: idx < q.litInThis }"
              >
                {{ m.name }}
              </text>
            </g>
          </svg>
          <div class="qc-season">{{ q.season }}</div>
        </div>
      </div>
    </section>

    <!-- Part 2: 30-Day Mood × Ganzhi Resonance Heatmap -->
    <section class="cg-panel">
      <div class="cg-head">
        <div>
          <h3>近 30 天心境 × 干支觉察热力图</h3>
          <p>沉淀属于你自己的身心节律样本，看清哪些流日十神与行动模式最让你顺畅。</p>
        </div>
        <div class="hm-stats">
          <span>近 30 天点星 <strong>{{ patternSummary.activeDays }}</strong> 天</span>
          <span>微行动 <strong>{{ patternSummary.microDays }}</strong> 次</span>
          <span>立念 <strong>{{ patternSummary.intentDays }}</strong> 次</span>
        </div>
      </div>

      <div class="hm-grid-30">
        <button
          v-for="cell in heatmap.cells"
          :key="cell.date"
          type="button"
          class="hm-cell"
          :class="`lvl-${cell.level}`"
          @mouseenter="hoveredCell = cell"
          @click="hoveredCell = cell"
        >
          <span class="hm-day">{{ cell.dayNum }}</span>
          <span v-if="cell.lit" class="hm-star">✦</span>
        </button>
      </div>

      <div class="hm-inspector">
        <template v-if="hoveredCell">
          <strong>{{ hoveredCell.date }}</strong>
          <span v-if="hoveredCell.dayGanzhi">· 流日 {{ hoveredCell.dayGanzhi }}</span>
          <span v-if="hoveredCell.intentionLabel">· 守护一念「{{ hoveredCell.intentionLabel }}」</span>
          <span v-if="hoveredCell.microDone">· 已完成微行动</span>
          <span v-if="hoveredCell.note">· 随记：{{ hoveredCell.note }}</span>
          <span v-if="!hoveredCell.lit" class="muted">当日暂无觉察记录</span>
        </template>
        <template v-else>
          <span class="muted">悬停或轻点任意日期格，查看当日守护一念、微行动与干支应验记录</span>
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.cg-wrap {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cg-panel {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  backdrop-filter: blur(14px);
}

.cg-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.cg-head h3 {
  margin: 0 0 3px;
  font-family: var(--font-serif);
  font-size: 17px;
  color: var(--jade-950);
}

.cg-head p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-500);
}

.cg-total-badge {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  padding: 5px 13px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.18);
  border: 1px solid rgba(207, 169, 98, 0.42);
  color: var(--amber-700);
  font-size: 12px;
}

.cg-total-badge strong {
  font-size: 18px;
  color: var(--jade-950);
}

.quadrant-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.quad-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 13px;
  padding: 11px 13px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.qc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
}

.qc-cnt {
  font-size: 11px;
  color: var(--ink-500);
}

.qc-svg {
  width: 100%;
  height: 68px;
}

.qc-lbl {
  font-size: 9.5px;
  fill: var(--ink-400);
}

.qc-lbl.lit {
  fill: var(--jade-950);
  font-weight: 700;
}

.qc-season {
  font-size: 11px;
  color: var(--ink-400);
}

.hm-stats {
  display: inline-flex;
  gap: 12px;
  font-size: 12px;
  color: var(--ink-500);
  flex-wrap: wrap;
}

.hm-grid-30 {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  gap: 6px;
}

.hm-cell {
  aspect-ratio: 1 / 0.85;
  border-radius: 9px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-500);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  cursor: pointer;
  font-size: 11px;
  transition: transform 0.14s ease, border-color 0.14s ease;
}

.hm-cell:hover {
  transform: translateY(-1px);
  border-color: #cfa962;
}

.hm-cell.lvl-1 {
  background: rgba(207, 169, 98, 0.18);
  border-color: rgba(207, 169, 98, 0.45);
  color: var(--amber-700);
}

.hm-cell.lvl-2 {
  background: rgba(59, 176, 164, 0.2);
  border-color: rgba(59, 176, 164, 0.5);
  color: var(--jade-950);
}

.hm-cell.lvl-3 {
  background: linear-gradient(135deg, rgba(59, 176, 164, 0.34), rgba(207, 169, 98, 0.34));
  border-color: #cfa962;
  color: var(--jade-950);
  font-weight: 700;
}

.hm-star {
  font-size: 9px;
  color: #e2bd6a;
  line-height: 1;
}

.hm-inspector {
  min-height: 32px;
  padding: 7px 12px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  font-size: 12px;
  color: var(--ink-700);
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.hm-inspector .muted {
  color: var(--ink-400);
}

@media (max-width: 720px) {
  .quadrant-grid {
    grid-template-columns: 1fr;
  }
  .hm-grid-30 {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}
</style>
