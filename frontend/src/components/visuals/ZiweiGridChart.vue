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

const sanfangLines = computed(() => {
  const sel = selectedPalace.value;
  if (!sel) return [];
  const fromPos = BRANCH_GRID_POS[sel.branch_idx];
  if (!fromPos) return [];
  const cx = (col) => col * 100 - 50;
  const cy = (row) => row * 100 - 50;
  const x1 = cx(fromPos.col);
  const y1 = cy(fromPos.row);
  const oppIdx = (sel.branch_idx + 6) % 12;
  return (sel.sanfang_branches || [])
    .filter((b) => b !== sel.branch_idx && BRANCH_GRID_POS[b])
    .map((b) => {
      const toPos = BRANCH_GRID_POS[b];
      return {
        key: `${sel.branch_idx}-${b}`,
        x1,
        y1,
        x2: cx(toPos.col),
        y2: cy(toPos.row),
        isOpp: b === oppIdx,
      };
    });
});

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
      <!-- Animated Sanfang-Sizheng Geometric Light Beams Overlay -->
      <svg class="zw-beams-svg" viewBox="0 0 400 400" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <filter id="zw-glow" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="2.4" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        <line
          v-for="ln in sanfangLines"
          :key="ln.key"
          :x1="ln.x1"
          :y1="ln.y1"
          :x2="ln.x2"
          :y2="ln.y2"
          class="zw-beam-line"
          :class="{ opp: ln.isOpp }"
          filter="url(#zw-glow)"
        />
        <circle
          v-for="ln in sanfangLines"
          :key="'pt-' + ln.key"
          :cx="ln.x2"
          :cy="ln.y2"
          r="5"
          :fill="ln.isOpp ? '#f2d282' : '#4cc4b8'"
          class="zw-beam-node"
        />
      </svg>

      <!-- 12 Outer Palaces -->
      <button
        v-for="p in ziwei.palaces || []"
        :key="p.branch_idx"
        type="button"
        class="zw-cell"
        :class="{
          selected: p.branch_idx === selectedBranchIdx,
          sanfang: p.branch_idx !== selectedBranchIdx && sanfangSet.has(p.branch_idx),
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
            <span class="zc-kicker">紫微斗数十二宫</span>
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
        <div v-if="selectedPalace" class="zc-inspector">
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
            本宫无十四主星，传统上参考对宫「{{ oppositePalace?.palace_name }}」主星能量：
            <strong>{{ oppositePalace?.stars?.map((s) => `${s.name}(${s.archetype})`).join('、') || '平稳随缘' }}</strong>。
          </div>
        </div>

        <div class="zc-tip">点击任意宫位，自动联动高亮其「三方四正」</div>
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
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.zw-grid {
  position: relative;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  grid-template-rows: repeat(4, minmax(112px, auto));
  gap: 6px;
  background: var(--bg-canvas);
  padding: 8px;
  border-radius: 14px;
  border: 1px solid var(--border-hairline);
}

.zw-beams-svg {
  position: absolute;
  inset: 8px;
  width: calc(100% - 16px);
  height: calc(100% - 16px);
  pointer-events: none;
  z-index: 3;
}

.zw-beam-line {
  stroke: rgba(76, 196, 184, 0.72);
  stroke-width: 2.2;
  stroke-dasharray: 7 5;
  animation: zw-dash-flow 10s linear infinite;
}

.zw-beam-line.opp {
  stroke: rgba(232, 200, 120, 0.92);
  stroke-width: 2.6;
}

.zw-beam-node {
  opacity: 0.85;
  animation: pulse-jade 2s ease-in-out infinite;
}

@keyframes zw-dash-flow {
  to {
    stroke-dashoffset: -120;
  }
}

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
  background: #eff7f5;
  border-color: #9dc8bf;
}

.zw-cell.selected {
  background: #e4f3ef;
  border: 1.5px solid var(--jade-900);
  box-shadow: 0 4px 12px rgba(20, 73, 68, 0.1);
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
  background: linear-gradient(160deg, #ffffff 0%, #f8faf9 100%);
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

.zc-kicker {
  display: block;
  font-size: 11px;
  color: var(--jade-700);
  font-weight: 600;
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

.zc-tip {
  font-size: 11px;
  color: var(--ink-400);
  text-align: right;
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

@media (max-width: 780px) {
  .zw-beams-svg {
    display: none;
  }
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
</style>
