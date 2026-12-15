<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
const props = defineProps({ term: String, traditional: Boolean, english:Boolean, night:Boolean, time:String });
const emit = defineEmits(['step']);
const terms = '立春 雨水 惊蛰 春分 清明 谷雨 立夏 小满 芒种 夏至 小暑 大暑 立秋 处暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至 小寒 大寒'.split(' ');
const names = { '惊蛰':'驚蟄','谷雨':'穀雨','小满':'小滿','芒种':'芒種','处暑':'處暑' };
const active = computed(()=>Math.max(0,terms.indexOf(props.term)));
const clockAngle=computed(()=>{
  const [hour,minute]=props.time.split(':').map(Number);
  return (hour*60+minute)/4;
});
const ring = ref(null);
const angle = ref(-15*active.value);
const turn = ref(0);
const root = ref(null);
let start = null;
let targetTerm = null;
let gsap, context;
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
onMounted(async()=>{
  if (reduce.matches || document.documentElement.dataset.motion === 'minimal' || root.value?.closest('.quiet')) return;
  const motion = await import('gsap').catch(()=>null);
  if (!motion) return;
  if (!root.value || reduce.matches) return;
  gsap = motion.gsap;
  context = gsap.context(()=>{
    gsap.timeline({defaults:{ease:'power3.out'}})
      .from('.ticks',{rotation:-14,svgOrigin:'0 0',duration:1.2})
      .from('.star-link',{strokeDashoffset:270,duration:1.15,ease:'power1.inOut'},0)
      .from('.sun-orbit',{scale:.84,svgOrigin:'0 0',duration:.95},.05);
  },root.value);
});
onBeforeUnmount(()=>{context?.revert(); gsap?.killTweensOf(ring.value);});
watch(active,(now,previous)=>{
  const delta=(now-previous+36)%24-12;
  angle.value-=15*delta;
  turn.value=0;
  if (!ring.value) return;
  if (gsap && !reduce.matches) gsap.to(ring.value,{rotation:angle.value, duration:.64, ease:'power3.out',overwrite:true,svgOrigin:'0 0'});
  else ring.value.setAttribute('transform','rotate('+angle.value+')');
});
function polar(e) {
  const rect = root.value.getBoundingClientRect();
  return Math.atan2(e.clientY-rect.y-rect.height/2,e.clientX-rect.x-rect.width/2)*180/Math.PI;
}
function begin(e) {
  if(!e.isPrimary || e.button !== 0) return;
  root.value.setPointerCapture(e.pointerId);
  gsap?.killTweensOf(ring.value);
  targetTerm=e.target.closest('[data-index]')?.dataset.index;
  start=polar(e);
}
function move(e) {
  if (start===null || !root.value.hasPointerCapture(e.pointerId)) return;
  turn.value=(polar(e)-start+540)%360-180;
}
function finish(e,cancelled=false) {
  if (start===null) return;
  if (root.value.hasPointerCapture(e.pointerId)) root.value.releasePointerCapture(e.pointerId);
  const steps = Math.round(-turn.value/15);
  start=null;
  turn.value=0;
  if (!cancelled && steps) emit('step',steps);
  else if(!cancelled && targetTerm!=null && Number(targetTerm)!==active.value) emit('step',(Number(targetTerm)-active.value+36)%24-12);
  else if (gsap) gsap.set(ring.value,{rotation:angle.value,svgOrigin:'0 0'});
}
</script>
<template>
  <svg ref="root" viewBox="-246 -246 492 492" role="slider" tabindex="0"
    :aria-label="english?'Solar term':'二十四节气'" :aria-valuenow="active+1"
    aria-valuemin="1" aria-valuemax="24" :aria-valuetext="term"
    @keydown.right.prevent="emit('step',1)" @keydown.up.prevent="emit('step',1)"
    @keydown.left.prevent="emit('step',-1)" @keydown.down.prevent="emit('step',-1)"
    @keydown.home.prevent="emit('step',-active)" @keydown.end.prevent="emit('step',23-active)"
    @pointerdown="begin" @pointermove="move" @pointerup="finish" @pointercancel="finish($event,true)">
    <defs>
      <radialGradient id="dial-halo">
        <stop stop-color="#ffd780" stop-opacity=".48"/><stop offset=".49" stop-color="#f6a75f" stop-opacity=".15"/><stop offset="1" stop-color="#f8bc77" stop-opacity="0"/>
      </radialGradient>
      <radialGradient id="dial-sun" cx=".36" cy=".27" r=".79">
        <stop stop-color="#fffacf"/><stop offset=".5" stop-color="#ffda8d"/><stop offset="1" stop-color="#ff9955"/>
      </radialGradient>
      <radialGradient id="dial-moon" cx=".38" cy=".27" r=".72">
        <stop stop-color="#fffdeb"/><stop offset=".62" stop-color="#ffebbc"/><stop offset="1" stop-color="#e0b783"/>
      </radialGradient>
      <linearGradient id="dial-gold" x1=".2" x2=".6" y1="0" y2="1">
        <stop stop-color="#fff1b6"/><stop offset=".47" stop-color="#e6c181"/><stop offset="1" stop-color="#f0d99b"/>
      </linearGradient>
    </defs>
    <circle r="239" fill="url(#dial-halo)"/>
    <g fill="none" stroke="url(#dial-gold)">
      <circle v-for="r in [226,220,187,166,161,120,72]" :key="r" :r="r" :stroke-width="r===220?1.2:.85" :opacity="r===120 ? .5 : .92"/>
      <ellipse rx="160" ry="71" transform="rotate(-30)" opacity=".85"/>
      <ellipse rx="160" ry="71" transform="rotate(30)" opacity=".72"/>
      <ellipse ry="160" rx="71" opacity=".68"/>
    </g>
    <g class="ticks" stroke="#ebd299" stroke-width="1">
      <path v-for="n in 144" :key="n" :transform="'rotate('+n*2.5+')'" :d="n%6 ? 'M0 -184v5':'M0 -184v13'" :opacity="n%6 ? .66 : 1"/>
      <path v-for="n in 48" :key="'inner'+n" :transform="'rotate('+n*7.5+')'" d="M0 -67v3" opacity=".82"/>
    </g>
    <g :transform="'rotate('+turn+')'">
      <g ref="ring" :transform="'rotate('+angle+')'">
        <g font-family="var(--font-dial)" text-anchor="middle" font-size="15.6">
          <g v-for="(name,i) of terms" :key="name" :data-index="i" :transform="'rotate('+i*15+')'">
            <rect class="hit" x="-24" y="-219" width="48" height="30" rx="5" fill="transparent"/>
            <rect v-if="i===active" x="-23" y="-217" width="46" height="26" rx="5" fill="#b43f27" stroke="#efd09a"/>
            <text y="-199" :fill="i===active?'#fffbd8':'#ffecbc'">{{ traditional?names[name] || name:name }}</text>
          </g>
        </g>
      </g>
    </g>
    <g v-if="time" class="time-mark" :style="{transform:'rotate('+clockAngle+'deg)'}">
      <circle cy="-166" r="13" fill="#ffe9b9" opacity=".24"/>
      <circle cy="-166" r="5" fill="#fffbe2" stroke="#c59154" stroke-width="2"/>
    </g>
    <g class="sun-orbit" pointer-events="none">
      <circle r="91" fill="url(#dial-halo)"/>
      <circle r="43" :fill="night?'url(#dial-moon)':'url(#dial-sun)'"/>
      <path class="moon-shadow" :class="{visible:night}" d="M-19 -39A43 43 0 1 1 -28 33A38 38 0 0 0 -19 -39" fill="#203654"/>
      <circle r="48" fill="none" stroke="#ffe8a9"/>
      <path d="M-4 -232L0 -226L4 -232L0 -239Z M-4 232L0 226L4 232L0 239Z" fill="#f6d689"/>
      <path class="star-link" d="M-134 -23L-93 -61L-66 -57L-38 -96L-17 -90L10 -119L34 -93" stroke="#f5e5c1" stroke-width=".86" stroke-dasharray="270 270" fill="none"/>
      <g fill="#fff5cb"><circle v-for="p in [[-134,-23],[-93,-61],[-66,-57],[-38,-96],[-17,-90],[10,-119],[34,-93],[107,54],[-57,83],[117,-28]]" :key="p[0]" :cx="p[0]" :cy="p[1]" r="2.9"/></g>
      <path v-for="(p,n) in [[137,-73],[-95,103],[92,94]]" :key="n" :transform="'translate('+p+')'" d="M0 -10Q1 0 8 0Q1 1 0 10Q-1 1 -8 0Q-1 -1 0 -10" fill="#fff5cc"/>
    </g>
  </svg>
</template>
<style scoped>
svg{display:block;overflow:visible;cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;border-radius:50%}
svg:active{cursor:grabbing}
svg:focus-visible{outline:2px solid #ffe4ac;outline-offset:2px}
text{paint-order:stroke;stroke:#05233760;stroke-width:1.5px}
[data-index]:hover .hit{fill:#ffebb339}
.moon-shadow{opacity:0;transform:translateX(35px);transition:opacity .18s,transform .42s var(--ease-spring)}
.moon-shadow.visible{opacity:1;transform:none}
.time-mark{transform-origin:center;transition:transform .38s var(--ease-spring)}
</style>
