<script setup>
import {computed,ref} from 'vue';
import {addPage,openedId} from '../../engine/notebook.js';
import {useAgentStore} from '../../stores/agent.js';
import {openReading} from '../../composables/useReading.js';
const store=useAgentStore();
const props=defineProps({kind:String});
const nameMode=computed(()=>props.kind==='name');
const name=ref(''),strokes=ref(''),compound=ref(false);
const dream=ref(''),mood=ref('');
const grids=computed(()=>{
  const n=Array.from(name.value.trim()).length;
  const counts=strokes.value.trim().split(/[、，,\s]+/).map(Number);
  const split=compound.value?2:1;
  if(!/^\p{Script=Han}+$/u.test(name.value) || !/^\d{1,2}(?:[、，,\s]+\d{1,2})+$/.test(strokes.value.trim()) || n<=split || n>split+2 || n!==counts.length || counts.some(x=>!Number.isInteger(x)||x<1||x>99)) return [];
  const sum=arr=>arr.reduce((a,b)=>a+b,0);
  const total=sum(counts);
  const sky=sum(counts.slice(0,split))+(split===1?1:0);
  const human=sum(counts.slice(split-1,split+1));
  const earth=sum(counts.slice(split))+(n-split===1?1:0);
  return ['天格 '+sky,'人格 '+human,'地格 '+earth,'外格 '+(sky+earth-human),'总格 '+total];
});
async function read(localOnly=false){
  const facts=nameMode.value?[...grids.value, '笔画数 '+strokes.value]:[dream.value,'醒来后的感受 · '+(mood.value||'未填写')];
  const question=nameMode.value?'这些字的读音和含义如何？':'这个梦可能和哪些近期感受有关？';
  const data={
    title:nameMode.value?'姓名 · '+name.value:'梦境手记',facts:nameMode.value?[name.value,...facts]:facts,
    task:nameMode.value?'解释读音、字义和五格的民俗由来，不据此判断命运。':'从梦境意象和感受出发提出反思问题，不诊断心理问题或预言未来。',
  };
  if (localOnly) {
    const page=await addPage({kind:props.kind,...data,question,summary:facts.join(' · ')});
    openedId.value=page.id;
  } else {
    await openReading(props.kind,question,data);
  }
}
</script>
<template>
  <form class="reflect" @submit.prevent="read()">
    <template v-if="nameMode">
      <h3>姓名五格</h3>
      <input class="ctrl-input" v-model.trim="name" aria-label="姓名" maxlength="4" placeholder="姓名"/>
      <label><input type="checkbox" v-model="compound"/> 复姓</label>
      <input class="ctrl-input" v-model="strokes" maxlength="20" aria-label="各字笔画" placeholder="按字输入笔画数，如 4 8 9"/>
      <p v-if="strokes && !grids.length" role="alert">请核对姓名字数和每个字的笔画数，支持一至二字名。</p>
      <output v-if="grids.length">{{grids.join('　')}}</output>
      <details><summary>计算方式</summary>天格取姓氏笔画，地格取名字笔画，单姓或单名各补一。人格取姓末字与名首字之和，外格为天格加地格减人格，总格取全部笔画之和。请按同一字典输入。</details>
    </template>
    <template v-else>
      <h3>梦境手记</h3>
      <textarea rows="6" v-model.trim="dream" class="ctrl-input" maxlength="1000" aria-label="梦境" placeholder="记下梦里的人、地点和细节"/>
      <input v-model.trim="mood" class="ctrl-input" maxlength="80" aria-label="醒来后的感受" placeholder="醒来后的感受（选填）"/>
    </template>
    <div class="controls">
      <button type="button" class="btn-outline" :disabled="nameMode?!grids.length:!dream" @click="read(true)">仅存手记</button>
      <button class="btn-solid" :disabled="nameMode?!grids.length:!dream">保存并解读</button>
    </div>
    <small v-if="store.isDirectAiActive || !store.deviceMode">选择解读时，会把{{nameMode?'姓名和笔画':'梦境和感受'}}发送至{{store.isDirectAiActive?'已配置的模型':'当前服务'}}。</small>
  </form>
</template>
<style scoped>
.controls{display:flex;gap:10px;flex-wrap:wrap}
.controls button{flex:1;white-space:nowrap}
small{color:var(--ink-500)}
.reflect label input[type=checkbox]{width:16px;min-height:16px;vertical-align:middle;accent-color:var(--jade-700)}
.reflect{max-width:620px;width:100%;align-self:center;display:grid;gap:16px;padding:clamp(16px,4vw,40px);border-top:2px solid var(--jade-700);background:var(--bg-surface);color:var(--ink-700);font-size:15px;line-height:1.8}
h3,output{font:600 22px/1.7 var(--font-serif);color:var(--jade-900);margin:0}
summary{cursor:pointer;color:var(--jade-700)}
</style>
