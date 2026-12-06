<script setup>
import { charStyle } from '../../utils/wuxing.js';

defineProps({
  cards: { type: Array, default: () => [] },
});

const WX_META = [
  { key: '木', color: '#2d7a5e' },
  { key: '火', color: '#c4513f' },
  { key: '土', color: '#a87d39' },
  { key: '金', color: '#7a8288' },
  { key: '水', color: '#2f6b8f' },
];

function maxWx(wxObj) {
  if (!wxObj) return 1;
  return Math.max(1, ...Object.values(wxObj));
}
</script>

<template>
  <div v-if="cards.length" class="rich-stack">
    <template v-for="(card, idx) in cards" :key="idx">
      <!-- 1. Natal Bazi + Astro Visual Summary Card -->
      <div v-if="card.type === 'natal'" class="rc-card natal">
        <div class="rc-head">
          <span class="rc-kicker">本命盘速览</span>
          <span v-if="card.solar" class="rc-sub">{{ card.solar }}</span>
        </div>

        <div class="rc-natal-grid">
          <div v-if="card.pillars" class="rc-pillars">
            <div
              v-for="p in [
                { lbl: '年', val: card.pillars.year },
                { lbl: '月', val: card.pillars.month },
                { lbl: '日', val: card.pillars.day, isDay: true },
                { lbl: '时', val: card.pillars.time },
              ]"
              :key="p.lbl"
              class="rc-pil"
              :class="{ isDay: p.isDay }"
            >
              <span class="rc-plbl">{{ p.lbl }}</span>
              <template v-if="p.val && p.val !== '未知'">
                <span class="rc-ch" :style="charStyle(p.val[0])">{{ p.val[0] }}</span>
                <span class="rc-ch" :style="charStyle(p.val[1])">{{ p.val[1] }}</span>
              </template>
              <span v-else class="rc-unk">未知</span>
            </div>
          </div>

          <div v-if="card.wuxing" class="rc-wx-mini">
            <div v-for="w in WX_META" :key="w.key" class="rc-wx-row">
              <span>{{ w.key }}</span>
              <div class="rc-wx-bar">
                <div
                  class="rc-wx-fill"
                  :style="{
                    width: `${Math.min(100, ((card.wuxing[w.key] || 0) / maxWx(card.wuxing)) * 100)}%`,
                    background: w.color,
                  }"
                />
              </div>
              <em>{{ card.wuxing[w.key] ?? 0 }}</em>
            </div>
          </div>
        </div>

        <div v-if="card.astro_summary" class="rc-astro-row">
          <span>太阳 <strong>{{ card.astro_summary.sun_sign }}</strong></span>
          <span>月亮 <strong>{{ card.astro_summary.moon_sign }}</strong></span>
          <span v-if="card.astro_summary.asc_sign">上升 <strong>{{ card.astro_summary.asc_sign }}</strong></span>
        </div>
      </div>

      <!-- 2. Almanac Yi/Ji + Shichen Card -->
      <div v-else-if="card.type === 'almanac'" class="rc-card almanac">
        <div class="rc-head">
          <span class="rc-kicker">黄历择日卡 · {{ card.solar }}</span>
          <span v-if="card.verdict" class="rc-verdict">{{ card.verdict }}</span>
        </div>

        <div class="rc-alm-meta">
          <span v-if="card.lunar">{{ card.lunar }}</span>
          <span v-if="card.zhixing">建除：<strong>{{ card.zhixing }}日</strong></span>
          <span v-if="card.tianshen?.name">值神：<strong>{{ card.tianshen.name }}</strong></span>
          <span v-if="card.chong?.desc">冲{{ card.chong.desc }}</span>
        </div>

        <div class="rc-yiji">
          <div v-if="card.yi?.length" class="rc-yj-row">
            <span class="yj-badge yi">宜</span>
            <div class="yj-chips">
              <span v-for="t in card.yi" :key="t" class="yj-chip">{{ t }}</span>
            </div>
          </div>
          <div v-if="card.ji?.length" class="rc-yj-row">
            <span class="yj-badge ji">忌</span>
            <div class="yj-chips">
              <span v-for="t in card.ji" :key="t" class="yj-chip">{{ t }}</span>
            </div>
          </div>
        </div>

        <div v-if="card.good_hours?.length" class="rc-hours">
          黄道吉时：<strong>{{ card.good_hours.join(' · ') }}</strong>
        </div>
      </div>

      <!-- 3. Tarot 3-Card Spread Strip -->
      <div v-else-if="card.type === 'tarot' && card.cards?.length" class="rc-card tarot">
        <div class="rc-head">
          <span class="rc-kicker">塔罗牌阵 · {{ card.spread || '三牌阵' }}</span>
        </div>
        <div class="rc-tarot-grid">
          <div v-for="(c, ci) in card.cards" :key="ci" class="rc-tcard">
            <span class="rc-tpos">{{ c.position || `第 ${ci + 1} 张` }}</span>
            <strong>{{ c.name_zh || c.name }}</strong>
            <span class="rc-tori" :class="{ rev: String(c.orientation || '').includes('逆') }">
              {{ c.orientation || '正位' }}
            </span>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.rich-stack {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 12px;
}

.rc-card {
  border-radius: 13px;
  padding: 12px 14px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.rc-card.natal {
  background: linear-gradient(145deg, #ffffff 0%, #f5faf9 100%);
  border-color: rgba(27, 99, 92, 0.22);
}

.rc-card.almanac {
  background: linear-gradient(145deg, #ffffff 0%, #fbf7ef 100%);
  border-color: #e9d9bd;
}

.rc-card.tarot {
  background: linear-gradient(145deg, #ffffff 0%, #f5f2f9 100%);
  border-color: #ddd4e8;
}

.rc-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.rc-kicker {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--jade-900);
}

.rc-sub {
  font-size: 11.5px;
  color: var(--ink-500);
}

.rc-verdict {
  font-size: 11.5px;
  font-weight: 700;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.rc-natal-grid {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 14px;
  align-items: center;
}

.rc-pillars {
  display: flex;
  gap: 6px;
}

.rc-pil {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 5px 6px;
  border-radius: 9px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}

.rc-pil.isDay {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.rc-plbl {
  font-size: 10px;
  color: var(--ink-400);
}

.rc-ch {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
}

.rc-unk {
  font-size: 11px;
  color: var(--ink-400);
  padding: 6px 2px;
}

.rc-wx-mini {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rc-wx-row {
  display: grid;
  grid-template-columns: 18px 1fr 28px;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-700);
}

.rc-wx-row em {
  font-style: normal;
  text-align: right;
  font-size: 11px;
  color: var(--ink-500);
  font-variant-numeric: tabular-nums;
}

.rc-wx-bar {
  height: 6px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.rc-wx-fill {
  height: 100%;
  border-radius: 999px;
}

.rc-astro-row {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-700);
  padding-top: 6px;
  border-top: 1px dashed var(--border-hairline);
}

.rc-alm-meta {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-700);
}

.rc-yiji {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.rc-yj-row {
  display: flex;
  align-items: flex-start;
  gap: 7px;
}

.yj-badge {
  width: 20px;
  height: 20px;
  border-radius: 5px;
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.yj-badge.yi {
  background: #e2f4ec;
  color: #1a6d4f;
}

.yj-badge.ji {
  background: #fcebe9;
  color: #ad3933;
}

.yj-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.yj-chip {
  font-size: 11.5px;
  color: var(--ink-700);
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid var(--border-hairline);
  padding: 1px 7px;
  border-radius: 6px;
}

.rc-hours {
  font-size: 12px;
  color: var(--jade-900);
}

.rc-tarot-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
  gap: 8px;
}

.rc-tcard {
  background: rgba(255, 255, 255, 0.86);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  text-align: center;
}

.rc-tpos {
  font-size: 10.5px;
  color: var(--ink-400);
}

.rc-tcard strong {
  font-family: var(--font-serif);
  font-size: 14px;
  color: var(--jade-950);
}

.rc-tori {
  font-size: 11px;
  color: var(--jade-700);
}

.rc-tori.rev {
  color: var(--amber-700);
}

@media (max-width: 600px) {
  .rc-natal-grid {
    grid-template-columns: 1fr;
  }
}
</style>
