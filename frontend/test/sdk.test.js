import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {bazi, almanac, createSearch} from '../src/sdk.js';

test('SDK checks clock time, calendar options and missing hours',()=>{
  assert.equal(bazi('2000-01-01').bazi.time,null);
  assert.equal(bazi('2023-02-01',null,{calendar:'lunar',leap:true}).solar,'2023-03-22');
  assert.equal(almanac('2026-04-05').lunar.label,'二〇二六年二月十八');
  for (const invalid of ['','2024-13-01','2024-02-30','1899-12-31','2024-1-1']) {
    assert.throws(()=>almanac(invalid), RangeError);
    assert.throws(()=>bazi(invalid), RangeError);
  }
  assert.throws(()=>bazi('2000-01-01','24:00'),RangeError);
  assert.throws(()=>bazi('2000-01-01',null,{leap:true}),RangeError);
});

test('one minute either side of the 2024 beginning of spring changes two pillars',()=>{
  const before=bazi('2024-02-04','16:27').bazi;
  const after=bazi('2024-02-04','16:28').bazi;
  assert.deepEqual([before.year,before.month,after.year,after.month],['癸卯','乙丑','甲辰','丙寅']);
  assert.equal(before.day,after.day);
  assert.equal(before.time,after.time);
});

test('SDK searches only the chosen index and checks query bounds',()=>{
  const search=createSearch(JSON.parse(readFileSync(new URL('../public/kb-index.json',import.meta.url),'utf8')));
  const empty=createSearch({docs:[],chunks:[]});
  assert.equal(search('十神',{limit:1}).chunks[0].chunk_id,'BZ-GZSS-001');
  assert.ok(empty('十神').insufficient_evidence);
  assert.throws(()=>search('十神',{limit:-1}),RangeError);
  assert.throws(()=>search('十神',{system:'missing'}),RangeError);
});
