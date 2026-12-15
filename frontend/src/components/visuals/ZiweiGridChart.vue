<script setup>
import { ref, computed, watch } from 'vue';

const props = defineProps({
  ziwei: { type: Object, required: true },
});

// Traditional 4x4 square layout positions (1-based grid row/col) for Earthly Branches 0(子)..11(亥)
const BRANCH_GRID_POS = {
  5: { row: 1, col: 1 }, // 巳
  6: { row: 1, col: 2 }, // 午
  7: { row: 1, col: 3 }, // 未
  8: { row: 1, col: 4 }, // 申
  4: { row: 2, col: 1 }, // 辰
  9: { row: 2, col: 4 }, // 酉
  3: { row: 3, col: 1 }, // 卯
  10: { row: 3, col: 4 }, // 戌
  2: { row: 4, col: 1 }, // 寅
  1: { row: 4, col: 2 }, // 丑
  0: { row: 4, col: 3 }, // 子
  11: { row: 4, col: 4 }, // 亥
};

const SIHUA_CLASS = {
  化禄: 'sh-lu',
  化权: 'sh-quan',
  化科: 'sh-ke',
  化忌: 'sh-ji',
};

const selectedBranchIdx = ref(0);

watch(
  () => props.ziwei,
  (zw) => {
    const ming = zw?.palaces?.find((p) => p.is_ming);
    selectedBranchIdx.value = ming ? ming.branch_idx : 0;
  },
  { immediate: true },
);

const selectedPalace = computed(() => {
  const list = props.ziwei?.palaces || [];
  return list.find((p) => p.branch_idx === selectedBranchIdx.value) || list[0] || null;
});

const oppositePalace = computed(() => {
  if (!selectedPalace.value || !props.ziwei?.palaces) return null;
  const oppIdx = (selectedPalace.value.branch_idx + 6) % 12;
  return props.ziwei.palaces.find((p) => p.branch_idx === oppIdx) || null;
});

const sanfangSet = computed(() => new Set(selectedPalace.value?.sanfang_branches || []));

// Keep the relation diagram in its own square. Use the same orientation as the palace grid.
function point(branch, radius = 50) {
  const rad = (75 + 30 * branch) * Math.PI / 180;
  return { x: 80 + radius * Math.cos(rad), y: 80 + radius * Math.sin(rad) };
}
const nodes = computed(() => (props.ziwei.palaces || []).map(p => ({
  ...point(p.branch_idx), label:point(p.branch_idx, 65), id:p.branch_idx, name:p.branch,
})));
const links = computed(() => {
  const from = selectedBranchIdx.value;
  return nodes.value.filter(n=>n.id!==from && sanfangSet.value.has(n.id)).map(n=>({
    from:point(from), to:n, opposite:n.id === (from+6)%12,
  }));
});
const companions = computed(()=> (props.ziwei.palaces || []).filter(p=>
  p.branch_idx!==selectedBranchIdx.value && sanfangSet.value.has(p.branch_idx)
).sort((a,b)=>Number(b.branch_idx===oppositePalace.value?.branch_idx)-Number(a.branch_idx===oppositePalace.value?.branch_idx)));

function relationTag(bIdx) {
  if (!selectedPalace.value) return '';
  if (bIdx === selectedPalace.value.branch_idx) return '本宫';
  if (bIdx === (selectedPalace.value.branch_idx + 6) % 12) return '对宫';
  if (sanfangSet.value.has(bIdx)) return '三方';
  return '';
}

function cellStyle(bIdx) {
  const pos = BRANCH_GRID_POS[bIdx] || { row: 1, col: 1 };
  return {
    gridRow: pos.row,
    gridColumn: pos.col,
  };
}
</script>

<template>
  <div class="zw-wrap">
    <div class="zw-grid">
      <!-- 12 Outer Palaces -->
      <button
        v-for="p in ziwei.palaces || []"
        :key="p.branch_idx"
        type="button"
        class="zw-cell"
        :aria-pressed="p.branch_idx === selectedBranchIdx"
        :data-branch="p.branch_idx"
        :class="{
          selected: p.branch_idx === selectedBranchIdx,
          sanfang: p.branch_idx !== selectedBranchIdx && sanfangSet.has(p.branch_idx),
          opposite: p.branch_idx === oppositePalace?.branch_idx,
          ming: p.is_ming,
        }"
        :style="cellStyle(p.branch_idx)"
        @click="selectedBranchIdx = p.branch_idx"
      >
        <div class="cell-top">
          <div class="stars-col">
            <span v-for="st in p.stars" :key="st.name" class="star-chip">
              <span class="star-name">{{ st.name }}</span>
              <span v-if="st.sihua" class="sh-tag" :class="SIHUA_CLASS[st.sihua]">{{ st.sihua.slice(1) }}</span>
            </span>
            <span v-if="!p.stars?.length" class="empty-star">无主星</span>
          </div>
          <span v-if="relationTag(p.branch_idx)" class="rel-badge" :class="{ self: p.branch_idx === selectedBranchIdx }">
            {{ relationTag(p.branch_idx) }}
          </span>
        </div>

        <div class="cell-foot">
          <span class="gz-lbl">{{ p.ganzhi }}</span>
          <div class="palace-tags">
            <span v-if="p.is_shen" class="shen-mark">身</span>
            <strong class="palace-lbl" :class="{ isMing: p.is_ming }">{{ p.palace_name }}</strong>
          </div>
        </div>
      </button>

      <!-- Center 2x2 Court: Chart Identity + Selected Palace Plain-Language Inspector -->
      <div class="zw-center">
        <div class="zc-head">
          <div>

            <h4>{{ ziwei.bureau }} · {{ ziwei.year_ganzhi }}年 {{ ziwei.shichen }}</h4>
          </div>
          <span class="zc-ming-pill">命宫 {{ ziwei.ming_branch }} · 身宫{{ ziwei.shen_palace_name }}</span>
        </div>

        <div class="sihua-row">
          <span
            v-for="sh in ziwei.sihua || []"
            :key="sh.type"
            class="sihua-pill"
            :class="SIHUA_CLASS[sh.type]"
          >
            {{ sh.type }}·{{ sh.star }}
          </span>
        </div>

        <!-- Live Selected Palace Detail -->
        <div v-if="selectedPalace" class="zc-reading">
          <svg class="zw-map" viewBox="0 0 160 160" aria-hidden="true">
            <circle cx="80" cy="80" r="77" fill="none" stroke="currentColor" opacity=".24"/>
            <circle cx="80" cy="80" r="57" fill="none" stroke="currentColor" stroke-dasharray="1 2.98" opacity=".52"/>
            <circle cx="80" cy="80" r="50" fill="none" stroke="currentColor" opacity=".36"/>
            <g :key="selectedBranchIdx">
              <g v-for="ln in links" :key="ln.to.id" class="zw-link" :class="{opposite:ln.opposite}">
                <line :x1="ln.from.x" :y1="ln.from.y" :x2="ln.to.x" :y2="ln.to.y" pathLength="1"/>
                <circle class="traveller" r="2.2" :style="{ '--x':ln.from.x+'px','--y':ln.from.y+'px','--dx':ln.to.x+'px','--dy':ln.to.y+'px' }" />
              </g>
            </g>
            <g v-for="n in nodes" :key="n.id" :class="{linked:sanfangSet.has(n.id), opposite:n.id===oppositePalace?.branch_idx}">
              <circle :cx="n.x" :cy="n.y" :r="sanfangSet.has(n.id)?3.6:1.6" fill="currentColor"/>
              <circle v-if="n.id===selectedBranchIdx" :cx="n.x" :cy="n.y" r="6" fill="none" stroke="currentColor"/>
              <text :x="n.label.x" :y="n.label.y+3.5" text-anchor="middle" font-size="11" fill="currentColor">{{n.name}}</text>
            </g>
          </svg>
          <div class="zc-inspector" aria-live="polite" aria-atomic="true">
            <div class="zi-title">
              <strong>{{ selectedPalace.palace_name }}（{{ selectedPalace.ganzhi }}）</strong>
              <span class="zi-sub">{{ selectedPalace.plain_desc }}</span>
            </div>

            <div v-if="selectedPalace.stars?.length" class="zi-stars">
              <div v-for="s in selectedPalace.stars" :key="s.name" class="zi-star-row">
                <span class="zi-s-name">
                  {{ s.name }}
                  <em v-if="s.sihua" class="sh-inline" :class="SIHUA_CLASS[s.sihua]">{{ s.sihua }}</em>
                  · {{ s.archetype }}
                </span>
                <p>{{ s.plain }}</p>
              </div>
            </div>
            <div v-else class="zi-empty">
              本宫无主星，可参考对宫「{{ oppositePalace?.palace_name }}」。
              <strong>{{ oppositePalace?.stars?.map((s) => s.name).join('、') || '对宫也无主星' }}</strong>
            </div>
          </div>
        </div>
        <div class="zc-relations">
          <button v-for="p in companions" type="button" :key="p.branch_idx"
            :class="{opposite:p.branch_idx===oppositePalace?.branch_idx}" @click="selectedBranchIdx=p.branch_idx">
            <span>{{relationTag(p.branch_idx)}}</span>{{p.palace_name}}
          </button>
        </div>
      </div>
    </div>

    <div class="zw-legend">
      <span><i class="dot sh-lu" /> 化禄：机遇顺遂</span>
      <span><i class="dot sh-quan" /> 化权：掌控进阶</span>
      <span><i class="dot sh-ke" /> 化科：口碑贵人</span>
      <span><i class="dot sh-ji" /> 化忌：执念与留心点</span>
    </div>
  </div>
</template>

<style scoped>
.zw-wrap {
  container-type:inline-size;
  --link:var(--jade-700);
  --across:var(--amber-700);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.zw-grid {
  position: relative;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  grid-template-rows: repeat(4, minmax(90px, auto));
  gap: 6px;
  background: var(--bg-canvas);
  padding: 8px;
  border-radius: 14px;
  border: 1px solid var(--border-hairline);
}

.zc-reading {display:grid;grid-template-columns:minmax(112px,32%) minmax(0,1fr);align-items:center;gap:12px;flex:1}
.zw-map {width:100%;aspect-ratio:1;display:block;color:var(--ink-500);max-width:184px;justify-self:center}
.zw-link,.linked {color:var(--link)}
.zw-wrap .opposite {color:var(--across)}
.zw-link line {stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-dasharray:1;animation:trace-link .34s ease-out both}
.zw-link.opposite line{stroke-width:2}
.zw-link .traveller{display:none;opacity:0}
html[data-motion=rich] .zw-link .traveller{display:block;fill:currentColor;animation:trace-point 2.8s ease-in-out infinite;filter:drop-shadow(0 0 2px currentColor)}
@keyframes trace-link {from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes trace-point {
  0%,10%{transform:translate(var(--x),var(--y));opacity:0}
  25%,72%{opacity:1}
  88%,100%{transform:translate(var(--dx),var(--dy));opacity:0}
}
.zc-relations{display:flex;gap:6px;flex-wrap:wrap}
.zc-relations button{display:flex;align-items:center;justify-content:center;gap:6px;flex:1 0 auto;cursor:pointer;color:var(--link);background:var(--bg-subtle);border:1px solid var(--border-hairline);border-radius:8px;min-height:34px;font-size:13px;font-weight:600}
.zc-relations button:hover{border-color:currentColor}
.zc-relations button span{font-size:11px;font-weight:400;color:var(--ink-500)}
.zw-cell {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 8px 9px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, transform 0.14s var(--ease-spring);
}

.zw-cell:hover {
  border-color: var(--jade-600);
}

.zw-cell.sanfang {
  background:var(--jade-50);
  border-color:color-mix(in srgb,var(--link) 48%,var(--border-hairline));
}

.zw-cell.selected {
  background: var(--jade-100);
  border: 1px solid var(--jade-700);
  box-shadow: 0 4px 12px rgba(20, 73, 68, 0.1);
}

.zw-cell.opposite {background:var(--amber-100);border-color:color-mix(in srgb,var(--across) 56%,var(--border-hairline))}
.zw-cell.opposite .rel-badge {color:var(--across);background:var(--bg-surface)}
.zw-cell.sanfang .rel-badge{background:var(--bg-surface)}
.zw-cell:active {transform:scale(.98)}
.zw-cell {min-width:0;gap:10px}
@media (prefers-reduced-motion:no-preference){
  html[data-motion=rich] .zw-cell.selected{animation:palace-pulse .5s ease-out}
  @keyframes palace-pulse{from{box-shadow:inset 0 0 0 2px var(--link),0 0 16px -4px var(--link)}}
}
.cell-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 4px;
}

.stars-col {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.star-chip {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--jade-950);
}

.empty-star {
  font-size: 11px;
  color: var(--ink-400);
}

.sh-tag {
  font-size: 10px;
  font-weight: 700;
  padding: 0 4px;
  border-radius: 4px;
  line-height: 1.45;
}

.sh-lu {
  background: #e1f4ec;
  color: #1a6d4f;
}

.sh-quan {
  background: #fbf0dc;
  color: #936119;
}

.sh-ke {
  background: #e4f0fb;
  color: #265c88;
}

.sh-ji {
  background: #fcebe9;
  color: #ad3933;
}

.rel-badge {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(27, 99, 92, 0.14);
  color: var(--jade-900);
  font-weight: 600;
  flex-shrink: 0;
}

.rel-badge.self {
  background: var(--jade-900);
  color: #fff;
}

.cell-foot {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 4px;
  padding-top: 8px;
  border-top: 1px dashed var(--border-hairline);
}

.gz-lbl {
  font-family: var(--font-serif);
  font-size: 12px;
  color: var(--ink-500);
}

.palace-tags {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.shen-mark {
  font-size: 10px;
  font-weight: 700;
  padding: 0 4px;
  border-radius: 4px;
  background: var(--amber-100);
  color: var(--amber-700);
}

.palace-lbl {
  font-size: 12.5px;
  color: var(--ink-900);
}

.palace-lbl.isMing {
  color: var(--jade-900);
  background: var(--jade-100);
  padding: 1px 6px;
  border-radius: 5px;
}

/* Center Court (2x2) */
.zw-center {
  grid-row: 2 / 4;
  grid-column: 2 / 4;
  background:var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
}

.zc-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  flex-wrap: wrap;
}



.zc-head h4 {
  margin: 2px 0 0;
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
}

.zc-ming-pill {
  font-size: 11.5px;
  background: var(--bg-subtle);
  color: var(--ink-700);
  padding: 3px 9px;
  border-radius: 999px;
}

.sihua-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.sihua-pill {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}

.zc-inspector {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 7px;
  flex: 1;
}

.zi-title {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.zi-title strong {
  font-size: 13.5px;
  color: var(--jade-950);
}

.zi-sub {
  font-size: 11.5px;
  color: var(--ink-500);
}

.zi-stars {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.zi-star-row {
  font-size: 12px;
  line-height: 1.5;
}

.zi-s-name {
  font-weight: 700;
  color: var(--ink-900);
}

.sh-inline {
  font-style: normal;
  font-size: 10.5px;
  padding: 0 5px;
  border-radius: 4px;
  margin: 0 2px;
}

.zi-star-row p {
  margin: 2px 0 0;
  color: var(--ink-700);
}

.zi-empty {
  font-size: 12px;
  color: var(--ink-700);
  line-height: 1.55;
}



.zw-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 11.5px;
  color: var(--ink-500);
  padding: 0 4px;
}

.zw-legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  display: inline-block;
}

.zw-legend .dot {background:currentColor}
@container (max-width: 800px) {
  .zw-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-rows: auto;
  }
  .zw-cell {
    grid-row: auto !important;
    grid-column: auto !important;
  }
  .zw-center {
    grid-row: 1 !important;
    grid-column: 1 / -1 !important;
  }
}
@container (max-width: 460px) {
  .zc-reading {grid-template-columns:1fr;gap:6px}
  .zw-map{width:134px}
  .zw-center{padding:12px}
  .zc-relations button{flex-direction:column;gap:0;padding:4px;font-size:12px}
  .zw-legend{gap:6px 14px}
}
@media(prefers-reduced-motion:reduce) {.zw-link .traveller{visibility:hidden}}
</style>
