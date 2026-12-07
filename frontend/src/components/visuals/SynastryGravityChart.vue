<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts/core';
import { GraphChart } from 'echarts/charts';
import { TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([GraphChart, TooltipComponent, CanvasRenderer]);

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
      x: 110,
      y: 120,
      symbolSize: 54,
      itemStyle: {
        color: '#1b635c',
        borderColor: '#cfa962',
        borderWidth: 2.5,
        shadowBlur: 18,
        shadowColor: 'rgba(27, 99, 92, 0.35)',
      },
      label: { show: true, color: '#fff', fontSize: 11.5, fontWeight: 700 },
    },
    {
      id: 'coreB',
      name: `${nameB}\n${r.person_b?.day_master || ''}日主`,
      x: 410,
      y: 120,
      symbolSize: 54,
      itemStyle: {
        color: '#936621',
        borderColor: '#e8d094',
        borderWidth: 2.5,
        shadowBlur: 18,
        shadowColor: 'rgba(207, 169, 98, 0.35)',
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
  satellites.forEach((sat, i) => {
    const yStep = 210 / (n + 1);
    const yPos = 18 + yStep * (i + 1);
    const isTension = sat.kind === 'tension';
    nodes.push({
      id: sat.id,
      name: sat.name,
      value: sat.detail,
      x: 260 + (i % 2 === 0 ? -18 : 18),
      y: yPos,
      symbolSize: 30,
      itemStyle: {
        color: isTension ? (dark ? '#4d2b24' : '#faf0e1') : (dark ? '#173834' : '#e6f3f1'),
        borderColor: isTension ? '#c98a38' : '#28867c',
        borderWidth: 1.8,
      },
      label: {
        show: true,
        position: 'top',
        color: dark ? '#d5dbd7' : '#3d4743',
        fontSize: 10.5,
      },
    });
    const edgeColor = isTension ? '#d18e3b' : '#28867c';
    links.push(
      {
        source: 'coreA',
        target: sat.id,
        lineStyle: { color: edgeColor, width: 1.8, curveness: 0.14, type: isTension ? 'dashed' : 'solid' },
      },
      {
        source: sat.id,
        target: 'coreB',
        lineStyle: { color: edgeColor, width: 1.8, curveness: -0.14, type: isTension ? 'dashed' : 'solid' },
      },
    );
  });

  chart.setOption({
    backgroundColor: 'transparent',
    animationDuration: 720,
    tooltip: {
      backgroundColor: dark ? 'rgba(20, 30, 28, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: dark ? '#2e4742' : '#d4d0c3',
      textStyle: { color: dark ? '#eceae2' : '#1c221f', fontSize: 12 },
      formatter: (p) => (p.data?.value ? `<b>${p.data.name}</b><br/>${p.data.value}` : p.name),
    },
    series: [
      {
        type: 'graph',
        layout: 'none',
        roam: false,
        data: nodes,
        links,
        emphasis: { focus: 'adjacency', lineStyle: { width: 3 } },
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
  background: var(--bg-canvas);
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
