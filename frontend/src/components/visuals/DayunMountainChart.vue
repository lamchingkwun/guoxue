<script setup>
import { ref, watch, onMounted, onBeforeUnmount, computed } from 'vue';
import * as echarts from 'echarts/core';
import { LineChart, EffectScatterChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, MarkPointComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([LineChart, EffectScatterChart, GridComponent, TooltipComponent, MarkPointComponent, CanvasRenderer]);

const props = defineProps({
  dayunList: { type: Array, default: () => [] },
  activeIndex: { type: Number, default: 0 },
  theme: { type: String, default: 'light' },
});
const emit = defineEmits(['select']);

const chartEl = ref(null);
let chart = null;
let ro = null;

// Deterministic harmonic score per decade from ten-god / level / interactions
function scoreDecade(dy, idx) {
  if (typeof dy.score === 'number') return dy.score;
  const tg = String(dy.ten_god || dy.shishen || '');
  const baseMap = {
    正印: 84, 食神: 86, 正财: 85, 正官: 83, 偏财: 81,
    偏印: 75, 比肩: 78, 伤官: 76, 七杀: 73, 劫财: 72,
  };
  let sc = baseMap[tg] ?? (76 + ((idx * 7) % 13));
  const txt = `${dy.theme || ''} ${dy.headline || ''} ${dy.plain_summary || ''}`;
  if (/贵人|丰收|顺遂|跃升|机遇|相合/.test(txt)) sc += 5;
  if (/变动|磨砺|冲|谨慎|承压/.test(txt)) sc -= 4;
  return Math.max(58, Math.min(96, sc));
}

const seriesData = computed(() =>
  (props.dayunList || []).map((dy, idx) => ({
    idx,
    name: `${dy.ganzhi}`,
    ageLabel: `${dy.start_age}–${dy.end_age}岁`,
    years: `${dy.start_year}–${dy.end_year}`,
    tenGod: dy.ten_god || dy.shishen || '流转',
    value: scoreDecade(dy, idx),
  })),
);

function renderChart() {
  if (!chartEl.value || !seriesData.value.length) return;
  if (!chart) {
    chart = echarts.init(chartEl.value);
    chart.on('click', (params) => {
      if (typeof params.dataIndex === 'number') {
        emit('select', params.dataIndex);
      }
    });
  }
  const dark = props.theme === 'dark';
  const rows = seriesData.value;
  const active = rows[props.activeIndex] || rows[0];
  const peak = rows.reduce((best, r) => (r.value > best.value ? r : best), rows[0]);

  chart.setOption({
    backgroundColor: 'transparent',
    animationDuration: 680,
    animationEasing: 'cubicOut',
    grid: { left: 26, right: 20, top: 34, bottom: 44, containLabel: false },
    tooltip: {
      trigger: 'axis',
      backgroundColor: dark ? 'rgba(20, 30, 28, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: dark ? '#2e4742' : '#d4d0c3',
      borderWidth: 1,
      textStyle: { color: dark ? '#eceae2' : '#1c221f', fontSize: 12 },
      formatter: (params) => {
        const p = params?.[0];
        if (!p) return '';
        const item = rows[p.dataIndex];
        return `
          <div style="font-weight:700;margin-bottom:3px;color:${dark ? '#6cd4a8' : '#144944'}">
            ${item.name}大运（${item.tenGod}）· ${item.ageLabel}
          </div>
          <div style="font-size:11.5px;opacity:0.8">年份：${item.years}</div>
          <div style="font-size:11.5px;margin-top:2px">大运势能指数：<b>${item.value}</b>（点击切换此大运）</div>
        `;
      },
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: rows.map((r) => `${r.name}\n${r.ageLabel}`),
      axisLine: { lineStyle: { color: dark ? '#2c3d39' : '#dfdcd2' } },
      axisTick: { show: false },
      axisLabel: {
        color: dark ? '#9ca8a1' : '#636e69',
        fontSize: 11,
        lineHeight: 15,
        margin: 10,
      },
    },
    yAxis: {
      type: 'value',
      min: 50,
      max: 100,
      show: false,
    },
    series: [
      {
        type: 'line',
        smooth: 0.42,
        symbol: 'circle',
        symbolSize: (_, params) => (params.dataIndex === props.activeIndex ? 12 : 7),
        data: rows.map((r, i) => ({
          value: r.value,
          itemStyle: {
            color: i === props.activeIndex ? '#cfa962' : dark ? '#3bb0a4' : '#1b635c',
            borderColor: dark ? '#101514' : '#ffffff',
            borderWidth: 2,
          },
        })),
        lineStyle: {
          width: 3,
          shadowBlur: 12,
          shadowColor: dark ? 'rgba(76, 196, 184, 0.45)' : 'rgba(27, 99, 92, 0.25)',
          color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: dark ? '#28867c' : '#1b635c' },
            { offset: 0.55, color: dark ? '#4cc4b8' : '#22786f' },
            { offset: 1, color: '#cfa962' },
          ]),
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: dark ? 'rgba(59, 176, 164, 0.38)' : 'rgba(27, 99, 92, 0.25)' },
            { offset: 0.68, color: dark ? 'rgba(207, 169, 98, 0.12)' : 'rgba(207, 169, 98, 0.1)' },
            { offset: 1, color: 'rgba(27, 99, 92, 0.01)' },
          ]),
        },
        markPoint: {
          symbol: 'pin',
          symbolSize: 34,
          label: { fontSize: 10, color: '#fff', fontWeight: 700 },
          data: [
            {
              coord: [active.idx, active.value],
              value: '当前',
              itemStyle: { color: '#cfa962', shadowBlur: 10, shadowColor: 'rgba(207,169,98,0.6)' },
            },
            ...(peak.idx !== active.idx
              ? [{ coord: [peak.idx, peak.value], value: '高光', itemStyle: { color: '#1b635c' } }]
              : []),
          ],
        },
      },
      {
        type: 'effectScatter',
        coordinateSystem: 'cartesian2d',
        zlevel: 2,
        silent: true,
        rippleEffect: {
          brushType: 'stroke',
          scale: 4.4,
          period: 3.4,
        },
        symbolSize: 12,
        data: [
          {
            value: [active.idx, active.value],
            itemStyle: {
              color: '#e8d094',
              shadowBlur: 16,
              shadowColor: 'rgba(207, 169, 98, 0.85)',
            },
          },
          ...(peak.idx !== active.idx
            ? [
                {
                  value: [peak.idx, peak.value],
                  symbolSize: 9,
                  itemStyle: {
                    color: dark ? '#4cc4b8' : '#28867c',
                    shadowBlur: 12,
                    shadowColor: 'rgba(59, 176, 164, 0.7)',
                  },
                },
              ]
            : []),
        ],
      },
    ],
  });
}

watch(() => [props.dayunList, props.activeIndex, props.theme], renderChart, { deep: true });

onMounted(() => {
  renderChart();
  if (typeof ResizeObserver !== 'undefined' && chartEl.value) {
    ro = new ResizeObserver(() => chart?.resize());
    ro.observe(chartEl.value);
  }
});

onBeforeUnmount(() => {
  ro?.disconnect();
  chart?.dispose();
  chart = null;
});
</script>

<template>
  <div class="dayun-mountain-shell">
    <div class="dm-head">
      <span class="dm-title">百年大运势能山脉图</span>
      <span class="dm-hint">点击曲线上任意十年节点，立即联动下方流年 · 流月 · 流日</span>
    </div>
    <div ref="chartEl" class="dm-canvas" />
  </div>
</template>

<style scoped>
.dayun-mountain-shell {
  background: var(--bg-surface);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 12px 14px 6px;
}

.dm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 2px;
}

.dm-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--jade-950);
}

.dm-hint {
  font-size: 11.5px;
  color: var(--ink-400);
}

.dm-canvas {
  width: 100%;
  height: 196px;
}

@media (max-width: 720px) {
  .dm-canvas {
    height: 170px;
  }
}
</style>
