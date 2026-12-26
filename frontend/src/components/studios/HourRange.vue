<script setup>
import {ref,watch} from 'vue';
import {compareRange} from '../../engine/chartComparison.js';
const props=defineProps({input:Object});
const start=ref('15:00'),end=ref('17:00'),error=ref(''),result=ref(null);
watch([start,end,()=>props.input],()=>{result.value=null;error.value=''}, {deep:true});
function calculate(){
  try {
    if(!props.input.birth_date) throw new Error('请先选择出生日期。');
    result.value=compareRange(props.input,start.value,end.value);
  } catch(e){error.value=e.message}
}
</script>
<template>
<details class="range">
  <summary>只记得大致时段</summary>
  <div class="fields">
    <input v-model="start" type="time" aria-label="开始时间"/> 至
    <input v-model="end" type="time" aria-label="结束时间"/>
    <button type="button" class="btn-outline sm" @click="calculate">对照四柱</button>
  </div>
  <p v-if="error" role="alert">{{error}}</p>
  <template v-if="result">
    <p>北京时间 · {{result.stable.length?result.stable.join('、')+'不变':'四柱均有变化'}}</p>
    <table><thead><tr><th>时段</th><th v-for="k in ['年','月','日','时']" :key="k">{{k}}</th></tr></thead>
      <tbody><tr v-for="(row,i) in result.rows" :key="row.from"><td>{{row.from===row.to?row.from:row.from+'–'+row.to}}</td>
        <td v-for="(v,j) in row.pillars" :key="j" :class="{changed:i>0 && v!==result.rows[i-1].pillars[j]}">{{v}}</td>
      </tr></tbody>
    </table>
  </template>
</details>
</template>
<style scoped>
.range{color:var(--ink-700);font-size:14px}
summary{cursor:pointer;padding-block:8px;color:var(--jade-700)}
.fields{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
input{font:inherit;background:var(--bg-subtle);color:inherit;border-radius:8px;border:1px solid var(--border-hairline);padding:8px}
table{width:100%;border-collapse:collapse;max-width:640px;text-align:center;font-variant-numeric:tabular-nums}
td,th{padding:8px 1px;border-block-end:1px solid var(--border-hairline)}
.changed{color:var(--red-700);font-weight:700;background:var(--red-100)}
</style>
