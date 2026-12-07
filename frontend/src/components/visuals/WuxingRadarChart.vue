<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts/core';
import { RadarChart } from 'echarts/charts';
import { RadarComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([RadarChart, RadarComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps({
  strength: { type: Object, required: true }, // { 木, 火, 土, 金, 水 }
  theme: { type: String, default: 'light' },
});

const chartEl = ref(null);
let chart = null;
let ro = null;

const ELEMENTS = ['木', '火', '土', '金', '水'];

function renderRadar() {
  if (!chartEl.value || !props.strength) return;
  if (!chart) chart = echarts.init(chartEl.value);

  const vals = ELEMENTS.map((el) => Number(props.strength[el] || 0));
  const maxVal = Math.max(3.5, ...vals) * 1.18;
  const dark = props.theme === 'dark';

  chart.setOption({
    backgroundColor: 'transparent',
    animationDuration: 620,
    tooltip: {
      trigger: 'item',
      backgroundColor: dark ? 'rgba(20, 30, 28, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: dark ? '#2e4742' : '#d4d0c3',
      textStyle: { color: dark ? '#eceae2' : '#1c221f', fontSize: 12 },
    },
    radar: {
      radius: '68%',
      center: ['50%', '52%'],
      splitNumber: 4,
      indicator: ELEMENTS.map((name, i) => ({
        name: `${name} ${vals[i].toFixed(1)}`,
        max: Number(maxVal.toFixed(1)),
      })),
      axisName: {
        color: dark ? '#c3c8c2' : '#3d4743',
        fontSize: 12,
        fontWeight: 700,
      },
      splitLine: { lineStyle: { color: dark ? 'rgba(142,152,146,0.22)' : 'rgba(99,110,105,0.16)' } },
      splitArea: {
        areaStyle: {
          color: dark
            ? ['rgba(40,134,124,0.06)', 'rgba(20,30,28,0.02)']
            : ['rgba(27,99,92,0.04)', 'rgba(255,255,255,0.02)'],
        },
      },
      axisLine: { lineStyle: { color: dark ? 'rgba(142,152,146,0.2)' : 'rgba(99,110,105,0.15)' } },
    },
    series: [
      {
        type: 'radar',
        name: '五行能量分布',
        data: [
          {
            value: vals,
            name: '原局五行力量',
            symbol: 'circle',
            symbolSize: 6,
            itemStyle: { color: '#cfa962' },
            lineStyle: { width: 2.2, color: dark ? '#4cc4b8' : '#1b635c' },
            areaStyle: {
              color: new echarts.graphic.RadialGradient(0.5, 0.5, 0.7, [
                { offset: 0, color: dark ? 'rgba(207, 169, 98, 0.25)' : 'rgba(207, 169, 98, 0.22)' },
                { offset: 1, color: dark ? 'rgba(59, 176, 164, 0.36)' : 'rgba(27, 99, 92, 0.26)' },
              ]),
            },
          },
        ],
      },
    ],
  });
}

watch(() => [props.strength, props.theme], renderRadar, { deep: true });

onMounted(() => {
  renderRadar();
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
  <div ref="chartEl" class="wx-radar-box" />
</template>

<style scoped>
.wx-radar-box {
  width: 100%;
  height: 224px;
}
</style>
