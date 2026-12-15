import {test} from 'node:test';
import assert from 'node:assert/strict';
import {formatMoment,monthLength} from '../src/utils/moment.js';

test('typed dates stay civil dates and reject nonexistent days or out-of-range years',()=>{
  for(const date of ['20000229','2000-02-29','2000年2月29日','２０００/２/２９','2000.2.29'])
    assert.equal(formatMoment(date,false),'2000-02-29');
  for(const invalid of ['1900-02-29','20010229','2101-01-01','2026-13-08','2022-00-00','2025-02-32','2025-01-1x'])
    assert.equal(formatMoment(invalid,false),null);
  assert.equal(formatMoment('2099-11-09',false,'1900-01-01','2098-12-31'),null);
  assert.equal(monthLength(2100,2),28);
  assert.equal(monthLength(2000,2),29);
});
test('typed local time preserves the distinction between midnight and no time',()=>{
  assert.equal(formatMoment('',true),'');
  assert.equal(formatMoment('0000',true),'00:00');
  assert.equal(formatMoment('8:01',true),'08:01');
  assert.equal(formatMoment('２３５９',true),'23:59');
  for(const invalid of ['-1:02','24:00','12:60','07:4','00:00:00'])
    assert.equal(formatMoment(invalid,true),null);
});
