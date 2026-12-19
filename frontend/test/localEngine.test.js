import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  calcLocalSolarTerm,
  calcLocalBaziQuick,
  calcLocalFortune,
  calcLocalAlmanac,
  scanLocalAlmanac30Days,
  calcLocalDailyFate,
} from '../src/engine/localBaziEngine.js';
import {
  injectLocalKbIndexForTest,
  searchLocalKb,
  getChunkLocal,
} from '../src/engine/localKbEngine.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const kbIndexPath = path.resolve(__dirname, '../public/kb-index.json');

describe('Browser Local-First Bazi/Almanac/Fortune Engine', () => {
  it('calcLocalBaziQuick matches canonical pillars for synthetic fixture 1998-05-12 08:30 male', () => {
    const t0 = performance.now();
    const res = calcLocalBaziQuick({
      calendar: 'solar',
      birth_date: '1998-05-12',
      birth_time: '08:30',
      gender: 'male',
    });
    const dt = performance.now() - t0;
    assert.equal(res.bazi.year, '戊寅');
    assert.equal(res.bazi.month, '丁巳');
    assert.equal(res.bazi.day, '己未');
    assert.equal(res.bazi.time, '戊辰');
    assert.equal(res.day_master.gan, '己');
    assert.ok(dt < 30, `Expected < 30ms, got ${dt.toFixed(2)}ms`);
  });

  it('calcLocalFortune returns full 4 tiers with all 31 days rich detail in < 80ms', () => {
    const t0 = performance.now();
    const res = calcLocalFortune({
      birth_date: '1998-05-12',
      birth_time: '08:30',
      gender: 'male',
      target_year: 2026,
      target_date: '2026-12-13',
    });
    const dt = performance.now() - t0;
    const bz = res.bazi_fortune;
    assert.equal(bz.dayun_list.length, 8);
    assert.equal(bz.liuyue_list.length, 12);
    assert.equal(bz.liuri_list.length, 31);
    assert.ok(bz.liuri_list.every((d) => d.detail && d.detail.mechanism && d.detail.action_dims.length === 4));
    assert.equal(bz.selected_liuri.date, '2026-12-13');
    assert.ok(dt < 80, `Expected < 80ms, got ${dt.toFixed(2)}ms`);
  });

  it('calcLocalAlmanac and scanLocalAlmanac30Days produce valid verdicts & 30-day calendar', () => {
    const alm = calcLocalAlmanac({
      target_date: '2026-12-13',
      activity: '签约',
      bazi_pillars: { year: '戊寅', month: '丁巳', day: '己未', time: '戊辰' },
    });
    assert.equal(alm.almanac.solar, '2026-12-13');
    assert.equal(alm.almanac.times.length, 13);
    assert.ok(alm.assessment.verdict.length > 0);

    const t0 = performance.now();
    const scan = scanLocalAlmanac30Days({
      start_date: '2026-12-13',
      days: 30,
      activity: '签约',
      bazi_pillars: { year: '戊寅', month: '丁巳', day: '己未', time: '戊辰' },
    });
    const dt = performance.now() - t0;
    assert.equal(scan.calendar.length, 30);
    assert.equal(scan.top_days.length, 3);
    assert.ok(dt < 120, `Expected 30-day scan < 120ms, got ${dt.toFixed(2)}ms`);
  });

  it('calcLocalDailyFate & calcLocalSolarTerm compute real personalized scores offline', () => {
    const st = calcLocalSolarTerm(new Date('2026-12-13T12:00:00'));
    assert.equal(st.current_term, '大雪');
    const daily = calcLocalDailyFate({
      target_date: '2026-12-13',
      profile: { name: '示例命盘', birth_date: '1998-05-12', birth_time: '08:30', gender: 'male' },
    });
    assert.equal(daily.date, '2026-12-13');
    assert.equal(daily.ribbon.length, 7);
    assert.ok(daily.score >= 52 && daily.score <= 96);
    assert.equal(daily.active_profile.is_demo, false);
  });

  it('keeps the daily base, individual points and upper limit visible even on neutral days', () => {
    for (const [target_date, expected, deltas] of [
      ['2026-12-19', 79, [3]],
      ['2026-12-21', 76, []],
      ['2027-01-03', 96, [9, 8, 4, 3]],
    ]) {
      const {score, score_breakdown: detail} = calcLocalDailyFate({target_date});
      assert.equal(detail.base, 76);
      assert.deepEqual(detail.items.map(item => item.delta), deltas);
      assert.ok(detail.items.every(item => item.reason && item.label));
      assert.equal(score, expected);
      assert.equal(Math.max(detail.min, Math.min(detail.max, detail.base + deltas.reduce((a,b) => a+b, 0))), score);
    }
  });
});

describe('Browser Local-First 668-Chunk KB Search Engine', () => {
  const rawIndex = JSON.parse(fs.readFileSync(kbIndexPath, 'utf-8'));
  injectLocalKbIndexForTest(rawIndex);

  it('retrieves authoritative Bazi classics and isolates systems in < 30ms', async () => {
    const t0 = performance.now();
    const res = await searchLocalKb({
      system: 'bazi_classics',
      query: '甲木生于酉月调候用神穷通宝典',
      top_k: 4,
    });
    const dt = performance.now() - t0;
    assert.equal(res.insufficient_evidence, false);
    assert.ok(res.chunks.length >= 1);
    assert.ok(res.chunks.every((c) => c.system === 'bazi_classics'));
    assert.ok(dt < 30, `Expected search < 30ms, got ${dt.toFixed(2)}ms`);

    const fetched = await getChunkLocal(res.chunks[0].chunk_id);
    assert.equal(fetched.chunk_id, res.chunks[0].chunk_id);
  });

  it('rejects out-of-domain hallucinated queries with insufficient_evidence=true', async () => {
    const res = await searchLocalKb({
      system: 'bazi_classics',
      query: '量子超导芯片光刻机参数',
      top_k: 4,
    });
    assert.equal(res.insufficient_evidence, true);
    assert.equal(res.chunks.length, 0);
  });
});
