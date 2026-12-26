<script setup>
import { computed, ref } from 'vue';
import { entries, openedId, labels, savePage, removePage, exportPage, storageError } from '../../engine/notebook.js';
const search = ref('');
const filter = ref('');
const starred = ref(false);
const shown = computed(()=>entries.value.filter(p=>
  (!filter.value || p.kind===filter.value) && (!starred.value || p.starred) &&
  [p.title,p.question,p.summary,p.note,...p.facts,...p.turns.flatMap(t=>[t.question,...t.parts.map(b=>b.text)])].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())));
function discard(p){if(confirm('删除「'+p.title+'」和全部追问？删除后无法恢复。')) removePage(p)}
function review(p,outcome){
  p.verifiedOutcome=outcome;
  p.verifiedAt=Date.now();
  savePage(p);
}
const weekAgo=Date.now()-7*86400000;
</script>
<template>
<section class="notebook">
  <header>
    <input type="search" aria-label="搜索手记" v-model="search" placeholder="搜索问题、解读和后记"/>
    <select v-model="filter" aria-label="筛选手记"><option value="">全部</option>
      <option v-for="(label,k) in labels" :key="k" :value="k">{{label}}</option>
    </select>
    <button :aria-pressed="starred" @click="starred=!starred">只看收藏</button>
  </header>
  <p v-if="storageError" role="alert">{{storageError}}</p>
  <p v-if="!shown.length">{{entries.length?'没有符合条件的记录':'抽牌、起卦或解读命盘后，可以在这里回看。'}}</p>
  <article v-for="p in shown" :key="p.id">
    <div class="meta">{{p.dateStr}}　{{labels[p.kind]}}　{{p.turns.length}} 轮
      <span v-if="p.createdAt<weekAgo && !p.verifiedOutcome && !p.note">七日回顾</span>
      <button :aria-pressed="!!p.starred" @click="p.starred=!p.starred;savePage(p)">{{p.starred?'★ 已收藏':'☆ 收藏'}}</button>
    </div>
    <h3>{{p.title}}</h3>
    <p>{{p.question}}</p><p class="summary">{{p.summary}}</p>
    <div class="actions">
      <button class="primary" @click="openedId=p.id">{{p.legacy?'查看摘要':'回看与追问'}}</button>
      <button @click="exportPage(p)">导出文本</button>
      <button @click="discard(p)">删除</button>
    </div>
    <details><summary>{{p.note?'后记 · '+p.note.slice(0,32):'记录后续'}} {{p.verifiedOutcome}}</summary>
      <textarea :value="p.note" maxlength="3000" aria-label="后记" placeholder="后来发生了什么？后记不会发送给模型" @change="p.note=$event.target.value;savePage(p)" />
      <button v-for="x in ['符合预期','部分吻合','不同于预期','尚无结果']" :key="x" :aria-pressed="p.verifiedOutcome===x" @click="review(p,p.verifiedOutcome===x?'':x)">{{x}}</button>
    </details>
  </article>
</section>
</template>
<style scoped>
.notebook{max-width:860px;width:100%;margin:0 auto;text-align:left;color:var(--ink-900);overflow-wrap:anywhere}
header,.meta,.actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
input,select,textarea,button{background:var(--bg-surface);border:1px solid var(--border-hairline);border-radius:9px;font:inherit;font-size:14px;color:inherit;padding:9px 12px;min-height:40px}
input{flex:1;min-width:135px}
textarea{width:100%;display:block;margin-bottom:8px}
button,summary{cursor:pointer}
button:hover,button[aria-pressed=true]{color:var(--jade-700);border-color:currentColor}
button.primary{background:var(--selected-bg);color:var(--selected-ink)}
@media(max-width:640px){header{display:grid;grid-template-columns:minmax(0,1fr) auto}header input{grid-column:1/-1}header select{min-width:0}header button{min-height:44px}}
article{border-bottom:1px solid var(--border-strong);padding:20px 0}
.summary{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.meta,.summary,summary{color:var(--ink-500);font-size:13px}
.meta button{margin-left:auto;background:none;border:none}
.meta span{color:var(--amber-700)}
summary{padding:12px 0}
p{margin:8px 0 14px;line-height:1.7}
h3{font:600 20px var(--font-serif);margin:6px 0}
</style>
