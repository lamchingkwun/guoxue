import { calcLocalBaziQuick, computeTenGod } from './localBaziEngine.js';

const keys = ['year','month','day','time'];
const labels = ['年柱','月柱','日柱','时柱'];
export function pillarsText(p) {
  return keys.map((k,i)=>labels[i]+(p?.[k]||'未知')).join('　');
}
export function chartFacts(chart, palace = '命宫') {
  const {bazi:b,ziwei:z,astro:a}=chart;
  const stars = z?.palaces?.find(p=>p.palace_name===palace);
  const s=a?.summary;
  const hasTime = b ? Boolean(b.bazi?.time) : Boolean(z||s?.has_houses);
  const day = b?.bazi?.day?.[0];
  const month = b?.bazi?.month?.[0];
  const relation = day && month ? '，月干'+month+'为'+computeTenGod(day,month) : '';
  return [
    b ? pillarsText(b.bazi)+'。日主'+b.day_master.gan+b.day_master.wuxing+relation : '八字未排',
    z && hasTime ? z.bureau+' · 命宫'+z.ming_summary+(stars?'。'+palace+'在'+stars.ganzhi+'，'+(stars.stars.map(s=>s.name).join('、')||'无主星'):'') : '紫微未排',
    s ? '太阳'+s.sun_sign+(hasTime?'，月亮'+s.moon_sign+(s.asc_sign?'，上升'+s.asc_sign:'，上升未知'):'，时辰未知，省略月亮和上升') : '星盘未排',
  ];
}

const toClock = n=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
const minute = s=>Number(s.slice(0,2))*60+Number(s.slice(3));
// One civil day: a particular pillar cannot change and change back within the interval.
// Bisect each changed pillar independently so a solar term near a double hour is retained.
export function compareRange(input,start,end){
  if (![start,end].every(t=>/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(t))) throw new Error('请选择有效的开始和结束时间。');
  const lo=minute(start),hi=minute(end);
  if(!start || !end || !(lo<hi)) throw new Error('结束时间需晚于开始时间，限同一天内。');
  if(input.use_true_solar_time || input.dst_adjust) throw new Error('区间对照按北京时间计算，请先关闭真太阳时和夏令时校正。');
  const cache=new Map();
  function at(n){
    if(!cache.has(n)) cache.set(n,calcLocalBaziQuick({...input,birth_time:toClock(n)}).bazi);
    return cache.get(n);
  }
  const breaks=new Set([lo]);
  for(let n=60;n<=1380;n+=120) if(n>lo && n<=hi) breaks.add(n);
  for(const k of keys.slice(0,3)){
    if(at(lo)[k]===at(hi)[k]) continue;
    let l=lo,r=hi;
    while(r-l>1){
      const m=(l+r)>>1;
      if(at(m)[k]===at(lo)[k]) l=m; else r=m;
    }
    breaks.add(r);
  }
  const rows=[...breaks].sort((a,b)=>a-b).map((n,i,points)=>({
    from:toClock(n),to:toClock((points[i+1]??hi+1)-1),pillars:keys.map(k=>at(n)[k])
  }));
  return {rows,stable:labels.filter((_,i)=>rows.every(x=>x.pillars[i]===rows[0].pillars[i]))};
}
