<script setup>
import { ref } from 'vue';
import { calcLocalBaziQuick } from '../../engine/localBaziEngine.js';
import { resolveLines, toss } from '../../engine/liuyao.js';
import { addPage } from '../../engine/notebook.js';
import { openReading } from '../../composables/useReading.js';
import { useAgentStore } from '../../stores/agent.js';
const store=useAgentStore();
const input=ref(''), question=ref(''), rolls=ref([]), cast=ref(null), page=ref(null);
const coins=ref([3,2,3]);
function reset(){rolls.value=[];cast.value=null;page.value=null;input.value=''}
async function draw(mode) {
  if (cast.value) return;
  if (mode==='manual') rolls.value=Array.from(input.value,Number);
  else do {
    coins.value=toss();
    rolls.value.push(coins.value.reduce((a,b)=>a+b,0));
  } while(mode==='quick' && rolls.value.length<6);
  if (rolls.value.length!==6) return;
  const now=new Date(Date.now()+28800000).toISOString();
  const day=calcLocalBaziQuick({birth_date:now.slice(0,10),birth_time:now.slice(11,16)}).bazi.day;
  cast.value=resolveLines(rolls.value,day);
  page.value=await addPage({kind:'liuyao',question:question.value,title:cast.value.title,
    facts:cast.value.facts,summary:cast.value.facts[0],
    keyword:cast.value.title.split(' ')[0],task:'根据世应、六亲、动爻解释本卦和变化。静卦不要补造动爻。'});
}
</script>
<template>
<section class="bronze">
  <div class="ritual">
    <h3>六爻问事</h3>
    <input v-model.trim="question" class="ctrl-input" :disabled="!!cast" aria-label="六爻所问" maxlength="260" placeholder="写下所问（选填）"/>
    <div class="coins" :key="rolls.length" :class="{rich:store.motionLevel==='rich'}" aria-hidden="true">
      <i v-for="(side,i) in coins" :key="i" :class="{back:side===2}">{{side===3?'陽':'陰'}}</i>
    </div>
    <div v-if="!cast" class="buttons">
      <button class="btn-solid" @click="draw('one')">投第 {{rolls.length+1}} 爻</button>
      <button class="btn-outline" @click="draw('quick')">{{rolls.length?'投完余下各爻':'快速起卦'}}</button>
    </div>
    <div v-else class="buttons">
      <button class="btn-solid" :disabled="!page" @click="openReading('liuyao',page.question || '如何理解这次卦象？',{id:page.id})">解读此卦</button>
      <button class="btn-outline" @click="reset">重新起卦</button>
    </div>
    <details v-if="!rolls.length"><summary>手动录入</summary>
      <form @submit.prevent="draw('manual')"><input v-model="input" class="ctrl-input" required inputmode="numeric" pattern="[6789]{6}" maxlength="6" aria-label="六爻数值" placeholder="自下而上，如 789686"/>
        <button class="btn-outline" :disabled="!/^[6789]{6}$/.test(input)">排卦</button></form>
    </details>
    <button v-else-if="!cast" class="btn-outline" @click="reset">重新投掷</button>
  </div>
  <div class="lines" aria-live="polite">
    <h3>{{cast?.title || '初爻起，自下而上'}}</h3>
    <p>{{cast?.facts[0] || '阴面记 2，阳面记 3。合计为 6 或 9 时变爻。'}}</p>
    <div v-for="i in [5,4,3,2,1,0]" :key="i" class="yao" :class="{moving:cast?.rows[i].moving}">
      <span>{{'初二三四五上'[i]}}</span>
      <span>{{cast?.rows[i].animal}}</span>
      <b :class="{yin:rolls[i]%2===0,blank:!rolls[i]}"></b>
      <span>{{rolls[i]}}</span>
      <span v-if="cast">{{cast.rows[i].relative}} {{cast.rows[i].zhi}}{{cast.rows[i].wx}}</span><span v-else></span>
      <strong>{{cast?.rows[i].mark}}</strong>
    </div>
  </div>
</section>
</template>
<style scoped>
.bronze{display:grid;grid-template-columns:1fr 1fr;border:1px solid var(--border-hairline);background:var(--bg-surface);border-radius:18px;overflow:hidden;color:var(--ink-900)}
.ritual,.lines{padding:clamp(14px,3vw,36px);min-width:0}
.ritual{background:radial-gradient(ellipse at 50% 46%,color-mix(in srgb,var(--amber-700) 12%,transparent),transparent 74%),var(--bg-subtle);display:flex;flex-direction:column;gap:16px}
h3{font:600 23px var(--font-serif);margin:0 0 6px}
.coins,.buttons,form{display:flex;align-items:center;justify-content:center;gap:10px;flex-wrap:wrap}
.coins{margin:14px 0;perspective:640px}
.coins i{border-radius:50%;aspect-ratio:1;width:27%;max-width:98px;display:grid;place-content:center;color:#59330f;font:26px var(--font-dial);background:conic-gradient(#f4deb0,#ba8537,#eece87,#ae7c3f,#f4deb0);border:4px double #644521;outline:1px solid #b08950;outline-offset:-10px;box-shadow:0 4px 0 #765129,0 12px 18px #38180f26}
.coins .back{filter:saturate(.55);color:#473321}
summary{cursor:pointer;padding-block:10px;font-size:14px}
.lines p{color:var(--ink-500);font-size:14px;line-height:1.8}
.yao{display:grid;grid-template-columns:1em 2.4em 1fr 1em 5.6em 1em;gap:6px;align-items:center;font:15px/2.8 var(--font-serif)}
.yao b{height:8px;background:currentColor}
.yao b.yin{background:linear-gradient(90deg,currentColor 44%,transparent 44% 56%,currentColor 56%)}
.blank{opacity:.1}.moving{color:var(--red-700)}
@media(max-width:920px){.bronze{grid-template-columns:1fr}.yao{font-size:13px}}
@media(prefers-reduced-motion:no-preference){.rich i{animation:toss .64s ease-out}.rich i:nth-child(2){animation-delay:60ms}.rich i:nth-child(3){animation-delay:100ms}@keyframes toss{0%{transform:rotateX(-520deg)}35%{transform:translateY(-32px) rotateX(-280deg)}80%{transform:rotateX(-20deg)}90%{transform:translateY(-5px)}}}
</style>
