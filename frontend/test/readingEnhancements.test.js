import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveLines } from '../src/engine/liuyao.js';
import { compareRange } from '../src/engine/chartComparison.js';

test('six-line casting uses the traditional bottom-up branches, elements and relatives', () => {
  const reading = resolveLines([7,7,7,7,7,7], '甲子');
  assert.equal(reading.title, '乾为天 · 静卦');
  assert.deepEqual(reading.rows.map(row => row.zhi), ['子','寅','辰','午','申','戌']);
  assert.deepEqual(reading.rows.map(row => row.wx), ['水','木','土','火','金','土']);
  assert.deepEqual(reading.rows.map(row => row.relative), ['子孙','妻财','父母','官鬼','兄弟','父母']);
  assert.deepEqual(reading.rows.map(row => row.animal), ['青龙','朱雀','勾陈','腾蛇','白虎','玄武']);
  assert.equal(reading.rows[2].mark, '应');
  assert.equal(reading.rows[5].mark, '世');
});

test('every hexagram resolves and a moving first line creates the correct changed hexagram', () => {
  const names = new Set();
  for (let mask = 0; mask < 64; mask += 1) {
    const lines = Array.from({length:6}, (_, bit) => (mask & (1 << bit) ? 7 : 8));
    const result = resolveLines(lines, '甲子');
    names.add(result.title);
    assert.equal(result.rows.length, 6);
    assert.ok(result.rows.every(row => row.wx && row.relative));
  }
  assert.equal(names.size, 64);

  const changed = resolveLines([6,7,7,7,7,7], '甲子');
  assert.equal(changed.title, '天风姤 → 乾为天');
  assert.equal(changed.rows[0].mark, '世');
  assert.equal(changed.rows[3].mark, '应');
  assert.equal(changed.rows[0].moving, true);
});

test('hour-range comparison splits at actual two-hour boundaries', () => {
  const result = compareRange({birth_date:'1998-05-12'}, '00:30', '04:30');
  assert.deepEqual(result.rows.map(row => [row.from,row.to,row.pillars[3]]), [
    ['00:30','00:59','甲子'],
    ['01:00','02:59','乙丑'],
    ['03:00','04:30','丙寅'],
  ]);
});

test('hour-range comparison honors the late-Zi day-pillar mode', () => {
  const input = {birth_date:'1998-05-12',late_zi_mode:'next_day'};
  const result = compareRange(input, '22:00', '23:30');
  assert.equal(result.rows.at(-1).from, '23:00');
  assert.notEqual(result.rows[0].pillars[2], result.rows.at(-1).pillars[2]);
});

import { validatePages } from '../src/engine/notebook.js';
import { interpret, inspectPart, snapshotFacts } from '../src/engine/interpretation.js';
import { chartFacts } from '../src/engine/chartComparison.js';
import { liuyao } from '../src/sdk.js';

function example() {
  const reading = {kind:'tarot',spread:'单张牌',question:'准备面试',cards:[
    {name:'星星',position:'当下',orientation:'正位',meaning:'给自己留一点准备时间。'},
  ]};
  return {id:'note-1',kind:'tarot',dateStr:'2026-01-01',createdAt:1,title:'单张牌',
    question:reading.question,reading,facts:snapshotFacts(reading),summary:'面试',sources:[],turns:[]};
}

test('notebook allowlist drops raw profiles, stale settings and extra nested fields',()=>{
  const page=example();
  const dirty={...page,snapshot:{fullReport:'private'},provider_id:'private',error:'stale'};
  dirty.reading.cards[0].extra='private';
  dirty.turns.push({mode:'本机解读',question:'第一张？',parts:[{text:'星星',refs:['F1'],extra:'private'}]});
  const [saved]=validatePages([dirty]);
  assert.doesNotMatch(JSON.stringify(saved),/private|stale/);
  assert.equal(saved.reading.cards[0].orientation,'正位');
  assert.equal(saved.turns[0].parts[0].refs[0],'F1');
  assert.throws(()=>validatePages([page,page]));
  for (const patch of [
    {id:'../page'}, {question:'x'.repeat(1201)}, {kind:'other'}, {note:'x'.repeat(3001)},
    {reading:{...page.reading,cards:[]}}, {sources:[null]}, {facts:[]},
    {turns:[{question:'q',mode:'测试',parts:[{text:'a',refs:['K1']}]}]},
  ]) assert.throws(()=>validatePages([{...page,...patch}]),/手记格式/);
});

test('only invalid paragraphs are retried once and references must match the original cards',async()=>{
  const page=example();
  for (const raw of ['星星逆位 [F1]', '太阳 [F1]', '第二张为星星（正位） [F1]', '星星 [F2]', '无编号', '星星 F1']) {
    assert.equal(inspectPart(raw,page),null);
  }
  const requests=[];
  const result=await interpret({...page,note:'私密后记',snapshot:'完整命盘'},'面试',{},null,'',async (_,input)=>{
    requests.push(input);
    return input.repair ? '星星（正位）提醒你提前准备。[F1]' : '当下是星星。[F1]\n\n太阳 [F1]';
  });
  assert.equal(requests.length,2);
  assert.equal(requests[1].repair,'太阳 [F1]');
  assert.doesNotMatch(JSON.stringify(requests),/私密后记|完整命盘/);
  assert.equal(result.parts.length,2);
  assert.equal(result.parts[0].text,'当下是星星。');
  assert.match(result.parts[1].text,/提前准备/);
  const offline = await interpret(page,'第一张是什么？',{},null,'',async ()=>'错误 [F9]');
  assert.equal(offline.mode,'本机解读');
  assert.match(offline.parts[0].text,/星星（正位）/);
});

test('a previous investment follow-up retains one disclaimer and an unrelated topic drops it',async()=>{
  const page = example();
  const answer = await interpret(page,'这次投资要注意什么？',{},null,'',async ()=>'先看估值。[F1]\n\n免责声明 · 投资有风险。[F1]');
  assert.equal(answer.parts.filter(p=>p.text.includes('免责声明')).length,1);
  page.turns.push({...answer,question:'这次投资要注意什么？'});
  const next = await interpret(page,'为什么？',{deviceMode:true});
  assert.match(next.parts.at(-1).text,/不构成投资建议/);
  const other = await interpret(page,'第一张是什么？',{deviceMode:true});
  assert.doesNotMatch(other.parts.at(-1).text,/投资/);
});

test('chart summaries skip time-dependent positions when birth hour is unknown',()=>{
  const facts=chartFacts({bazi:{bazi:{year:'甲辰',month:'丙寅',day:'己未'},day_master:{gan:'己',wuxing:'土'}},
    ziwei:{bureau:'水二局'},astro:{summary:{sun_sign:'天秤座',moon_sign:'白羊座',asc_sign:'摩羯座'}}});
  assert.match(facts[0],/时柱未知/);
  assert.equal(facts[1],'紫微未排');
  assert.doesNotMatch(facts[2],/白羊座|摩羯座/);
  assert.throws(()=>compareRange({birth_date:'2000-01-01'},'00:01','25:00'));
});

test('JS six-line API validates day and cast, preserving all six moving lines',()=>{
  const result=liuyao([9,9,9,9,9,9],'甲子');
  assert.equal(result.changed,'坤为地');
  assert.deepEqual(result.moves,[1,2,3,4,5,6]);
  assert.throws(()=>liuyao([7,7,7,7,7,7],'甲丑'));
  assert.throws(()=>liuyao([7,7,7,7,7,5],'乙亥'));
  assert.throws(()=>liuyao(new Array(6),'乙亥'));
});
