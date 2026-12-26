import table from './hexagrams.json' with {type:'json'};

// The Python SDK shares this table. Bit zero is the first (bottom) line.
const {names, palaces, elements, branches, branchElements, animals, phase, kin, changes, host, animalStart} = table;
const title = mask => names[mask>>3][mask&7];

export function resolveLines(values,day) {
  if (typeof day !== 'string' || day.length !== 2) throw new Error('请填写当日干支，如甲子。');
  const stem = '甲乙丙丁戊己庚辛壬癸'.indexOf(day[0]);
  const branch = '子丑寅卯辰巳午未申酉戌亥'.indexOf(day[1]);
  if (stem < 0 || branch < 0 || stem%2 !== branch%2) throw new Error('当日干支无效。');
  if (!Array.isArray(values) || values.length!==6 || [...values].some(n=>![6,7,8,9].includes(n))) throw new Error('请从初爻到上爻录入 6、7、8 或 9。');
  const bits = arr=>arr.reduce((sum,n,i)=>sum | ((n%2)<<i),0);
  const main=bits(values), changed=bits(values.map(n=>n===6?7:n===9?8:n));
  const stage=changes.findIndex(x=>((x^main)&7)===((x^main)>>3));
  const palace=(main^changes[stage])&7;
  const shi=host[stage];
  const first=animalStart[stem];
  const rows=values.map((n,i)=>{
    const zhi=branches[i<3?main&7:main>>3][i];
    const wx=branchElements[zhi];
    return {n,rank:i+1,animal:animals[(first+i)%6],zhi,wx,moving:n===6||n===9,
      relative:kin[(phase.indexOf(wx)-phase.indexOf(elements[palace])+5)%5],
      mark:i+1===shi?'世':Math.abs(i+1-shi)===3?'应':''};
  });
  const moves=rows.filter(r=>r.moving).map(r=>r.rank);
  const facts=[day+'日 · '+palaces[palace]+'宫 · 本卦'+title(main)+(moves.length?'，变卦'+title(changed)+'，第'+moves.join('、')+'爻动':'，静卦'),
    ...rows.map(r=>('第'+r.rank+'爻 · '+['老阴','少阳','少阴','老阳'][r.n-6]+' '+r.animal+' '+r.relative+' '+r.zhi+r.wx+' '+r.mark).trimEnd())];
  return {day,main:title(main),changed:moves.length?title(changed):null,palace:palaces[palace],moves,rows,facts,title:title(main)+(moves.length?' → '+title(changed):' · 静卦')};
}
export function toss() {
  const coins=crypto.getRandomValues(new Uint8Array(3));
  return Array.from(coins,v=>2+(v&1));
}
