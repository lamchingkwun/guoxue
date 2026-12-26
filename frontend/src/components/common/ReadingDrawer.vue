<script setup>
import { computed, ref, watch, nextTick } from 'vue';
import { opened as page, openedId, entries, jobs, savePage, exportPage, storageError } from '../../engine/notebook.js';
import { evidence } from '../../engine/interpretation.js';
import { ask, drafts, pending, finished } from '../../composables/useReading.js';
import { useAgentStore } from '../../stores/agent.js';
import MarkdownMessage from '../chat/MarkdownMessage.vue';
const store = useAgentStore();
const drawer = ref(null);
const list = ref(null);
const busy = computed(()=>pending.has(openedId.value));
const ready = computed(()=>entries.value.find(p=>p.id===finished.value));
const draft = computed({get:()=>drafts.get(openedId.value)||'',set:v=>drafts.set(openedId.value,v)});
const facts = computed(()=>page.value ? evidence(page.value) : {});
function submit(){
  const p = page.value;
  p.error = '';
  ask(p,draft.value);
}
function source(s) {
  openedId.value = '';
  store.openKbDocument(s.system,s.source_file,s.chunk_id);
}
watch(page,async p=>{
  if (!p) return drawer.value?.close();
  if (finished.value === p.id) finished.value = '';
  await nextTick();
  if (page.value && !drawer.value.open) drawer.value.showModal();
});
watch([busy,page],async ()=>{
  await nextTick();
  if(list.value) list.value.scrollTop = list.value.scrollHeight;
});
</script>
<template>
  <button v-if="ready && !page" class="finished btn-solid" @click="openedId=ready.id">{{ready.title}} · 查看解读</button>
  <dialog ref="drawer" aria-labelledby="read-title" @cancel="openedId=''" @click.self="openedId=''">
    <section v-if="page" class="sheet">
      <header><h2 id="read-title">{{page.title}}</h2>
        <button :aria-pressed="!!page.starred" @click="page.starred=!page.starred;savePage(page)">{{page.starred?'已收藏':'收藏'}}</button>
        <button @click="exportPage(page)">导出</button>
        <button class="close" aria-label="关闭解读" autofocus @click="openedId=''">×</button>
      </header>
      <details class="original" :open="!page.turns.length && !busy">
        <summary>{{page.dateStr}}　{{page.legacy?'原摘要':'原始记录'}} · {{page.facts.length+page.sources.length}} 项</summary>
        <div class="scroll">
          <p>{{page.question}}</p>
          <p v-for="(f,id) in facts" :key="id"><b>{{id}}</b>　{{f}}</p>
          <button v-for="s in page.sources.filter(s=>s.source_file && s.system)" :key="s.chunk_id" @click="source(s)">查阅 {{s.book}} ›</button>
        </div>
      </details>
      <div class="conversation" ref="list">
        <p v-if="!page.turns.length && !busy && !page.legacy">可以围绕这次记录继续提问。</p>
        <article v-for="(turn,i) in page.turns" :key="i">
          <p class="question">{{turn.question}}</p>
          <div class="answer-prose">
            <small>{{turn.mode}}</small>
            <section v-for="(part,j) in turn.parts" :key="j">
              <MarkdownMessage :text="part.text"/>
              <details v-if="part.refs.length" class="proof">
                <summary>查看依据</summary>
                <p v-for="id in part.refs" :key="id"><b>{{id[0]==='K'?'典籍摘录':'原始记录'}}</b>　{{facts[id]}}</p>
              </details>
            </section>
          </div>
          <button v-if="i===page.turns.length-1 && !busy && !page.legacy" @click="ask(page,turn.question,{replace:turn})">重新解读本轮</button>
        </article>
        <p v-if="busy" role="status" class="processing">正在核对原始记录…</p>
        <p v-if="page.error || storageError" role="alert">{{page.error || storageError}}</p>
      </div>
      <form v-if="!page.legacy" @submit.prevent="submit">
        <textarea v-model="draft" rows="2" maxlength="1200" aria-label="追问" placeholder="继续问这次解读…" @keydown.enter.exact="e=>{if(!e.isComposing){e.preventDefault();submit()}}"/>
        <button v-if="busy" type="button" @click="jobs.get(page.id)?.abort()">停止</button>
        <button v-else class="send" :disabled="!draft.trim()">发送</button>
      </form>
      <p v-else class="legacy">旧记录只保留了摘要，无法恢复完整解读。</p>
    </section>
  </dialog>
</template>
<style scoped>
dialog{margin:0 0 0 auto;padding:0;max-height:100dvh;height:100dvh;width:min(490px,100vw);max-width:100vw;border:0;background:var(--bg-surface);color:var(--ink-900);box-shadow:-16px 0 80px #05161b30;overflow:hidden}
dialog::backdrop{background:#081b242b}
.sheet{display:flex;flex-direction:column;height:100%;line-height:1.75;font-size:14px;overflow-wrap:anywhere}
header,form{display:flex;align-items:center;gap:8px;padding:12px 20px}
header{background:var(--bg-subtle);border-bottom:1px solid var(--border-hairline)}
h2{flex:1;margin:0;font:600 21px var(--font-serif)}
button,summary{cursor:pointer;font:inherit;font-size:13px;color:var(--jade-700);background:none;border:0;min-height:36px;padding:4px}
.close{font-size:24px;width:36px}
.original{padding:4px 20px;border-bottom:1px solid var(--border-hairline)}
.scroll{max-height:26dvh;overflow:auto}
.conversation{padding:8px 22px 24px;overflow:auto;flex:1;overscroll-behavior:contain}
.question{margin:20px 0 14px auto;background:var(--jade-50);padding:10px 15px;border-radius:16px 16px 3px;max-width:88%;width:fit-content}
.answer-prose{font-size:15px;line-height:1.85;color:var(--ink-900)}
.answer-prose :deep(p){margin:6px 0}
small,b{color:var(--amber-700)}
.proof{font-size:13px;color:var(--ink-500);border-left:2px solid var(--border-strong);padding-left:10px;margin:8px 0 14px}
.proof summary{min-height:28px;padding:0}
form,.legacy{border-top:1px solid var(--border-hairline);padding-bottom:max(16px,env(safe-area-inset-bottom))}
textarea{resize:none;flex:1;min-width:0;background:var(--bg-subtle);color:inherit;font:inherit;border:1px solid var(--border-hairline);border-radius:12px;padding:9px 14px}
.send,.finished{color:var(--selected-ink);background:var(--selected-bg);border-radius:10px;padding:9px 16px}
.finished{position:fixed;bottom:24px;right:24px;z-index:150}
.send:disabled{opacity:.5}
@media(max-width:700px){dialog{margin:auto 0 0;width:100%;height:86dvh;border-radius:22px 22px 0 0}header,form{padding-inline:14px}textarea{font-size:16px}}
@media(prefers-reduced-motion:no-preference){dialog[open]{animation:slide .2s ease-out}@keyframes slide{from{opacity:.5;transform:translateY(18px)}}}
</style>
