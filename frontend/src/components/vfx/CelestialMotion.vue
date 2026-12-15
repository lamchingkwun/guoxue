<script setup>
import { onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, useId } from 'vue';

// Everything is painted within a single illustration. Only the parent receives input.
const props=defineProps({ preview:Boolean, compact:Boolean });
const layer=ref(null);
const id='sky-'+useId();
const stars=Array.from({length:49},(_,n)=>({
  x: (n*127+71)%548, y: 6+((n*n*7+n*47+11)%164), size: n%8===0?1.65:n%4===0?1.05:.7,
}));
const chain=[[222,56],[268,82],[313,76],[350,99],[380,87],[415,43],[468,52]];
const arcs=Array.from({length:15},(_,i)=>
  'M-20 '+(38+i*4)+' C105 '+(0+i*6)+' 184 '+(176-i*3)+' 301 '+(134-i*3)+
  ' S456 '+(15+i*5)+' 585 '+(63+i*3));
const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
let host,observer,frame=0;
let x=0,y=0;
function paintOffset(){
  frame=0;
  if(!layer.value) return;
  layer.value.style.setProperty('--sky-x',x+'px');
  layer.value.style.setProperty('--sky-y',y+'px');
}
function move(e){
  if(reduced.matches || !host || e.pointerType==='touch') return;
  if(frame) return;
  frame=requestAnimationFrame(()=>{
    const r=host.getBoundingClientRect();
    x=Math.round(24*((e.clientX-r.left)/Math.max(r.width,1)-.5));
    y=Math.round(15*((e.clientY-r.top)/Math.max(r.height,1)-.5));
    paintOffset();
  });
}
function reset(){
  x=y=0;
  cancelAnimationFrame(frame);
  frame=requestAnimationFrame(paintOffset);
}
function update(){
  if(layer.value) layer.value.hidden=reduced.matches;
}
function mount(){
  if(host || !layer.value) return;
  host=layer.value.parentElement;
  reduced.addEventListener('change',update);
  update();
  if(!props.preview && !props.compact){
    host.addEventListener('pointermove',move,{passive:true});
    host.addEventListener('pointerleave',reset);
    host.addEventListener('pointercancel',reset);
  }
  if('IntersectionObserver' in window){
    observer=new IntersectionObserver(([entry])=>layer.value?.classList.toggle('paused',!entry.isIntersecting));
    observer.observe(layer.value);
  }
}
function dispose(){
  observer?.disconnect();
  reduced.removeEventListener('change',update);
  host?.removeEventListener('pointermove',move);
  host?.removeEventListener('pointerleave',reset);
  host?.removeEventListener('pointercancel',reset);
  cancelAnimationFrame(frame);
  frame=0;
  host=null;
}
onMounted(mount);
onActivated(mount);
onDeactivated(dispose);
onBeforeUnmount(dispose);
</script>

<template>
  <div ref="layer" class="sky-field" :class="{preview,compact}" aria-hidden="true">
    <div class="sky-pan">
      <svg class="night-silk" viewBox="0 0 560 215" preserveAspectRatio="xMidYMid slice" fill="none">
        <defs>
          <linearGradient :id="id+'-silk'" x1="0%" x2="100%" y1="0%" y2="0%">
            <stop stop-color="#f6cb81" stop-opacity=".2"/>
            <stop offset=".32" stop-color="#ffe2a1"/>
            <stop offset=".56" stop-color="#a1e5de"/>
            <stop offset=".84" stop-color="#fdd89c"/>
            <stop offset="1" stop-color="#fdd89c" stop-opacity="0"/>
          </linearGradient>
          <radialGradient :id="id+'-light'">
            <stop stop-color="#fff6ce"/><stop offset=".24" stop-color="#ffd58d" stop-opacity=".55"/><stop offset="1" stop-color="#f9c682" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <g class="sky-mist" :stroke="'url(#'+id+'-silk)'">
          <path v-for="(curve,k) in arcs" :key="k" :d="curve" :opacity=".15+Math.sin(Math.PI*k/14)*.4" stroke-width=".55"/>
          <path class="silk-run" :d="arcs[5]" pathLength="100" stroke-width="1.3"/>
        </g>
        <g fill="#fff9dc">
          <circle v-for="(s,n) in stars" :key="n" :cx="s.x" :cy="s.y" :r="s.size" :opacity="n%3===1?.45:.9"/>
        </g>
        <g class="celestial-chain">
          <polyline :points="chain.map(p=>p.join(',')).join(' ')" stroke="#ffe7b1" stroke-width=".75" opacity=".55"/>
          <polyline class="thread" :points="chain.map(p=>p.join(',')).join(' ')" stroke="#fff9df" stroke-width="1.3" pathLength="1"/>
          <g v-for="([a,b],n) in chain" :key="n" :transform="'translate('+a+' '+b+')'">
            <circle :fill="'url(#'+id+'-light)'" r="10" class="starlight" :style="{'--phase':(-n*.36)+'s'}"/>
            <path v-if="n%3===0" d="M0 -6 Q.8 -.8 5 0 Q.8 .8 0 6 Q-.8 .8 -5 0 Q-.8 -.8 0 -6" fill="#fffae5"/>
            <circle v-else r="1.7" fill="#fffbe9"/>
          </g>
        </g>
      </svg>
    </div>
    <span v-for="n in 3" :key="n" class="meteor" :style="{'--n':n}"/>
  </div>
</template>
<style scoped>
.sky-field{position:absolute;inset:0;overflow:hidden;pointer-events:none;isolation:isolate;z-index:0;border-radius:inherit}
.sky-field[hidden]{display:none}
.sky-pan{position:absolute;inset:-12px -18px auto;height:75%;transform:translate3d(var(--sky-x,0),var(--sky-y,0),0);transition:transform .42s cubic-bezier(.18,.8,.26,1);mask-image:linear-gradient(90deg,#0001,#0003 24%,#000 55%),linear-gradient(#000 68%,transparent);mask-composite:intersect}
.night-silk{width:100%;height:100%;display:block}
.sky-mist{animation:tidal 10s ease-in-out infinite alternate;transform-origin:center}
.silk-run{stroke-dasharray:13 87;animation:stream 5.5s linear infinite}
.celestial-chain{transition:transform .53s ease-out;transform:translate(calc(var(--sky-x,0px) * .5),calc(var(--sky-y,0px) * .5))}
.thread{animation:light-path 6s ease-in-out infinite;stroke-dasharray:.2 1;stroke-linecap:round}
.starlight{animation:twinkle 3.6s var(--phase) ease-in-out infinite;transform-box:fill-box;transform-origin:center}
.meteor{position:absolute;top:calc(var(--n) * 5% - 7%);left:calc(31% + var(--n) * 19%);width:clamp(62px,13%,154px);height:1.5px;opacity:0;background:linear-gradient(90deg,#fff8d3,#ffcf8266 30%,transparent);animation:meteor-pass 7.5s cubic-bezier(.32,.24,.5,.93) infinite;animation-delay:calc((1 - var(--n)) * 2.35s)}
.meteor::before{content:'';position:absolute;left:0;top:-1px;width:3px;height:3px;border-radius:50%;background:#fff7db;box-shadow:0 0 8px 2px #ffd999}
.preview .sky-pan,.compact .sky-pan{inset:0;height:100%;mask-image:none}
.preview .sky-mist{stroke-width:2}
.preview .meteor{animation-duration:4.3s;animation-delay:calc((1 - var(--n)) * 1.4s)}
.compact .sky-pan{mask-image:linear-gradient(transparent,#000 25%,#000 76%,transparent)}
.paused *{animation-play-state:paused!important}
@keyframes tidal{from{transform:translate(-12px,-8px) scale(1.12) rotate(-3deg)}to{transform:translate(15px,11px) scale(1.16) rotate(4deg)}}
@keyframes stream{to{stroke-dashoffset:-100}}
@keyframes twinkle{0%,100%{opacity:.36;transform:scale(.7)}50%{opacity:1;transform:scale(1.35)}}
@keyframes light-path{0%{stroke-dashoffset:.2;opacity:0}15%,67%{opacity:1}85%,100%{stroke-dashoffset:-1;opacity:0}}
@keyframes meteor-pass{
  0%{opacity:0;transform:rotate(-32deg) translateX(20%) scaleX(.3)}
  5%{opacity:1}
  18%,100%{opacity:0;transform:rotate(-32deg) translateX(-180%) scaleX(1.12)}
}
@media(prefers-reduced-motion:reduce){.sky-field{display:none}}
</style>
