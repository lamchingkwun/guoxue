<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts/core';
import { GraphChart, EffectScatterChart } from 'echarts/charts';
import { GridComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([GraphChart, EffectScatterChart, GridComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps({
  result: { type: Object, required: true },
  theme: { type: String, default: 'light' },
});

const chartEl = ref(null);
let chart = null;
let ro = null;

function renderGraph() {
  if (!chartEl.value || !props.result) return;
  if (!chart) chart = echarts.init(chartEl.value);

  const dark = props.theme === 'dark';
  const r = props.result;
  const nameA = r.person_a?.name || '甲方';
  const nameB = r.person_b?.name || '乙方';

  const nodes = [
    {
      id: 'coreA',
      name: `${nameA}\n${r.person_a?.day_master || ''}日主`,
      value: [105, 120],
      detail: `${nameA} · ${r.person_a?.day_master || ''}日主`,
      symbolSize: 54,
      itemStyle: {
        color: '#1b635c',
        borderColor: '#e8d094',
        borderWidth: 2.5,
        shadowBlur: 22,
        shadowColor: 'rgba(59, 176, 164, 0.55)',
      },
      label: { show: true, color: '#fff', fontSize: 11.5, fontWeight: 700 },
    },
    {
      id: 'coreB',
      name: `${nameB}\n${r.person_b?.day_master || ''}日主`,
      value: [415, 120],
      detail: `${nameB} · ${r.person_b?.day_master || ''}日主`,
      symbolSize: 54,
      itemStyle: {
        color: '#936621',
        borderColor: '#f3dfb0',
        borderWidth: 2.5,
        shadowBlur: 22,
        shadowColor: 'rgba(207, 169, 98, 0.55)',
      },
      label: { show: true, color: '#fff', fontSize: 11.5, fontWeight: 700 },
    },
  ];

  const links = [];
  const highlights = (r.bazi_synastry?.highlights || []).slice(0, 4);
  const harmonies = (r.astro_synastry?.harmonies || []).slice(0, 3);
  const tensions = (r.astro_synastry?.tensions || []).slice(0, 2);

  const satellites = [
    ...highlights.map((h, i) => ({
      id: `hl-${i}`,
      name: (h.title || h.tag || '八字呼应').slice(0, 8),
      detail: h.detail || h.title || '',
      kind: h.type === 'tension' ? 'tension' : 'harmony',
    })),
    ...harmonies.map((a, i) => ({
      id: `ah-${i}`,
      name: `${a.a_cn}${a.aspect}${a.b_cn}`.slice(0, 9),
      detail: `星盘和谐共振（容许度 ${a.orb}°）`,
      kind: 'harmony',
    })),
    ...tensions.map((t, i) => ({
      id: `at-${i}`,
      name: `${t.a_cn}${t.aspect}${t.b_cn}`.slice(0, 9),
      detail: `星盘磨合课题（容许度 ${t.orb}°）`,
      kind: 'tension',
    })),
  ].slice(0, 6);

  const n = Math.max(1, satellites.length);
  const satBeacons = [];
  satellites.forEach((sat, i) => {
    const yStep = 198 / (n + 1);
    const yPos = 22 + yStep * (i + 1);
    const xPos = 260 + (i % 2 === 0 ? -18 : 18);
    const isTension = sat.kind === 'tension';
    nodes.push({
      id: sat.id,
      name: sat.name,
      value: [xPos, yPos],
      detail: sat.detail,
      symbolSize: 30,
      itemStyle: {
        color: isTension ? (dark ? '#4d2b24' : '#faf0e1') : (dark ? '#173834' : '#e6f3f1'),
        borderColor: isTension ? '#d18e3b' : '#3bb0a4',
        borderWidth: 1.8,
        shadowBlur: 10,
        shadowColor: isTension ? 'rgba(209, 142, 59, 0.35)' : 'rgba(59, 176, 164, 0.35)',
      },
      label: {
        show: true,
        position: 'top',
        color: dark ? '#d5dbd7' : '#3d4743',
        fontSize: 10.5,
      },
    });
    satBeacons.push({
      value: [xPos, yPos],
      symbolSize: 10,
      itemStyle: {
        color: isTension ? 'rgba(209, 142, 59, 0.65)' : 'rgba(59, 176, 164, 0.65)',
      },
    });
    const edgeColor = isTension ? '#d18e3b' : '#28867c';
    links.push(
      {
        source: 'coreA',
        target: sat.id,
        lineStyle: {
          color: edgeColor,
          width: 2.1,
          curveness: 0.16,
          type: isTension ? 'dashed' : 'solid',
          shadowBlur: 8,
          shadowColor: isTension ? 'rgba(209, 142, 59, 0.35)' : 'rgba(59, 176, 164, 0.35)',
        },
      },
      {
        source: sat.id,
        target: 'coreB',
        lineStyle: {
          color: edgeColor,
          width: 2.1,
          curveness: -0.16,
          type: isTension ? 'dashed' : 'solid',
          shadowBlur: 8,
          shadowColor: isTension ? 'rgba(209, 142, 59, 0.35)' : 'rgba(59, 176, 164, 0.35)',
        },
      },
    );
  });

  chart.setOption({
    backgroundColor: 'transparent',
    animationDuration: 720,
    grid: { left: 10, right: 10, top: 8, bottom: 8 },
    xAxis: { type: 'value', min: 20, max: 500, show: false },
    yAxis: { type: 'value', min: 0, max: 240, show: false },
    tooltip: {
      backgroundColor: dark ? 'rgba(20, 30, 28, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: dark ? '#2e4742' : '#d4d0c3',
      textStyle: { color: dark ? '#eceae2' : '#1c221f', fontSize: 12 },
      formatter: (p) => (p.data?.detail ? `<b>${p.data.name}</b><br/>${p.data.detail}` : p.name),
    },
    series: [
      {
        type: 'effectScatter',
        coordinateSystem: 'cartesian2d',
        z: 1,
        silent: true,
        rippleEffect: {
          brushType: 'stroke',
          scale: 2.25,
          period: 3.6,
        },
        data: [
          {
            value: [105, 120],
            symbolSize: 52,
            itemStyle: {
              color: 'rgba(59, 176, 164, 0.34)',
              shadowBlur: 20,
              shadowColor: 'rgba(59, 176, 164, 0.55)',
            },
          },
          {
            value: [415, 120],
            symbolSize: 52,
            itemStyle: {
              color: 'rgba(207, 169, 98, 0.34)',
              shadowBlur: 20,
              shadowColor: 'rgba(207, 169, 98, 0.55)',
            },
          },
        ],
      },
      {
        type: 'effectScatter',
        coordinateSystem: 'cartesian2d',
        z: 1,
        silent: true,
        rippleEffect: {
          brushType: 'stroke',
          scale: 3.2,
          period: 4.4,
        },
        data: satBeacons,
      },
      {
        type: 'graph',
        coordinateSystem: 'cartesian2d',
        layout: 'none',
        z: 3,
        roam: false,
        data: nodes,
        links,
        emphasis: { focus: 'adjacency', lineStyle: { width: 3.4 } },
      },
    ],
  });
}

watch(() => [props.result, props.theme], renderGraph, { deep: true });

onMounted(() => {
  renderGraph();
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
  <div class="gravity-shell">
    <div class="gv-head">
      <span class="gv-title">双星引力共振网络</span>
      <span class="gv-legend">
        <span><i class="dot green" /> 翡翠实线：合拍与互补</span>
        <span><i class="dot amber" /> 琥珀虚线：磨合与张力</span>
      </span>
    </div>
    <div ref="chartEl" class="gv-canvas" />
  </div>
</template>

<style scoped>
.gravity-shell {
  background: var(--bg-surface);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 12px 14px 6px;
}

.gv-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.gv-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--jade-950);
}

.gv-legend {
  display: inline-flex;
  gap: 12px;
  font-size: 11px;
  color: var(--ink-500);
}

.gv-legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.dot.green { background: #28867c; }
.dot.amber { background: #d18e3b; }

.gv-canvas {
  width: 100%;
  height: 245px;
}
</style>
