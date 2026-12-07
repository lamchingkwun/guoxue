<script setup>
import { charStyle } from '../../utils/wuxing.js';

defineProps({
  cards: { type: Array, default: () => [] },
});

const emit = defineEmits(['jump-studio']);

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
          <div class="rc-head-right">
            <span v-if="card.solar" class="rc-sub">{{ card.solar }}</span>
            <button type="button" class="rc-jump" @click="emit('jump-studio', 'natal')">三盘微调 →</button>
          </div>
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
          <div class="rc-head-right">
            <span v-if="card.verdict" class="rc-verdict">{{ card.verdict }}</span>
            <button type="button" class="rc-jump" @click="emit('jump-studio', 'almanac')">30天吉日 →</button>
          </div>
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
          <button type="button" class="rc-jump" @click="emit('jump-studio', 'divination')">灵感占卜馆 →</button>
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

      <!-- 4. Fortune Dayun + Liunian Card -->
      <div v-else-if="card.type === 'fortune'" class="rc-card fortune">
        <div class="rc-head">
          <span class="rc-kicker">大运流年速览 · {{ card.target_year || '' }}</span>
          <button type="button" class="rc-jump" @click="emit('jump-studio', 'fortune')">游标巡航 →</button>
        </div>
        <div class="rc-ft-grid">
          <div v-if="card.dayun" class="rc-ft-box">
            <span class="rc-ft-lbl">当值大运 {{ card.dayun_span }}</span>
            <strong>{{ card.dayun }}</strong>
            <em v-if="card.dayun_theme">{{ card.dayun_theme }}</em>
          </div>
          <div v-if="card.liunian" class="rc-ft-box">
            <span class="rc-ft-lbl">年度流年 · {{ card.liunian_tengod || '' }}</span>
            <strong>{{ card.liunian }}</strong>
            <em v-if="card.liunian_theme">{{ card.liunian_theme }}</em>
          </div>
        </div>
      </div>

      <!-- 5. Synastry Resonance Mini Card -->
      <div v-else-if="card.type === 'synastry'" class="rc-card synastry">
        <div class="rc-head">
          <span class="rc-kicker">双人合盘契合 · {{ card.person_a }} × {{ card.person_b }}</span>
          <div class="rc-head-right">
            <span class="rc-verdict">契合 {{ card.overall_score }} 分</span>
            <button type="button" class="rc-jump" @click="emit('jump-studio', 'synastry')">双星引力图 →</button>
          </div>
        </div>
        <div v-if="card.dimensions?.length" class="rc-syn-dims">
          <span v-for="d in card.dimensions" :key="d.label" class="rc-syn-pill">
            {{ d.label }} <strong>{{ d.score }}</strong>
          </span>
        </div>
      </div>

      <!-- 6. Meihua Yishu Hexagram Card -->
      <div v-else-if="card.type === 'meihua'" class="rc-card meihua">
        <div class="rc-head">
          <span class="rc-kicker">梅花易数卦象 · 第 {{ card.moving_yao }} 爻动</span>
          <div class="rc-head-right">
            <span v-if="card.verdict" class="rc-verdict">{{ card.verdict }}</span>
            <button type="button" class="rc-jump" @click="emit('jump-studio', 'divination')">重演六爻 →</button>
          </div>
        </div>
        <div class="rc-mh-row">
          <div class="rc-mh-gua"><span>本卦</span><strong>{{ card.ben_gua }}</strong></div>
          <span class="rc-mh-arrow">→</span>
          <div class="rc-mh-gua"><span>互卦</span><strong>{{ card.hu_gua }}</strong></div>
          <span class="rc-mh-arrow">→</span>
          <div class="rc-mh-gua"><span>变卦</span><strong>{{ card.bian_gua }}</strong></div>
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
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.rc-card.natal {
  border-color: rgba(59, 176, 164, 0.34);
}

.rc-card.almanac {
  border-color: rgba(207, 169, 98, 0.42);
}

.rc-card.tarot,
.rc-card.meihua {
  border-color: rgba(154, 126, 209, 0.36);
}

.rc-card.fortune {
  border-color: rgba(59, 176, 164, 0.4);
}

.rc-card.synastry {
  border-color: rgba(207, 169, 98, 0.45);
}

.rc-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.rc-head-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.rc-kicker {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--jade-900);
  letter-spacing: 0.03em;
}

.rc-sub {
  font-size: 11.5px;
  color: var(--ink-500);
}

.rc-jump {
  border: 1px solid var(--border-strong);
  background: var(--bg-subtle);
  color: var(--jade-900);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.rc-jump:hover {
  border-color: var(--gold-500);
  background: var(--jade-100);
}

.rc-verdict {
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.18);
  color: var(--gold-500);
}

.rc-natal-grid {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 14px;
  align-items: center;
}

.rc-pillars {
  display: flex;
  gap: 7px;
}

.rc-pil {
  width: 44px;
  padding: 6px 4px;
  border-radius: 9px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.rc-pil.isDay {
  border-color: var(--jade-700);
  background: var(--jade-100);
}

.rc-plbl {
  font-size: 10px;
  color: var(--ink-500);
}

.rc-ch {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
}

.rc-unk {
  font-size: 11px;
  color: var(--ink-500);
  padding: 12px 0;
}

.rc-wx-mini {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rc-wx-row {
  display: grid;
  grid-template-columns: 16px minmax(0, 1fr) 26px;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--ink-700);
}

.rc-wx-row em {
  font-style: normal;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-500);
  text-align: right;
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
  flex-wrap: wrap;
  gap: 12px;
  padding-top: 7px;
  border-top: 1px dashed var(--border-hairline);
  font-size: 12px;
  color: var(--ink-600);
}

.rc-astro-row strong {
  color: var(--ink-900);
}

.rc-alm-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--ink-600);
}

.rc-alm-meta strong {
  color: var(--ink-900);
}

.rc-yiji {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.rc-yj-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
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
  background: var(--jade-100);
  color: var(--jade-900);
}

.yj-badge.ji {
  background: rgba(196, 81, 63, 0.16);
  color: var(--cinnabar-600);
}

.yj-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.yj-chip {
  font-size: 11.5px;
  padding: 2px 7px;
  border-radius: 6px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  color: var(--ink-700);
}

.rc-hours {
  font-size: 12px;
  color: var(--ink-600);
  padding-top: 6px;
  border-top: 1px dashed var(--border-hairline);
}

.rc-hours strong {
  color: var(--jade-900);
}

.rc-tarot-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
  gap: 8px;
}

.rc-tcard {
  padding: 9px 10px;
  border-radius: 9px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.rc-tpos {
  font-size: 10.5px;
  color: var(--ink-500);
}

.rc-tcard strong {
  font-family: var(--font-serif);
  font-size: 13px;
  color: var(--ink-900);
}

.rc-tori {
  font-size: 11px;
  color: var(--jade-700);
  font-weight: 600;
}

.rc-tori.rev {
  color: var(--cinnabar-600);
}

.rc-ft-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.rc-ft-box {
  padding: 9px 11px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.rc-ft-lbl {
  font-size: 11px;
  color: var(--ink-500);
}

.rc-ft-box strong {
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
}

.rc-ft-box em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--ink-600);
}

.rc-syn-dims {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.rc-syn-pill {
  font-size: 11.5px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  color: var(--ink-700);
}

.rc-syn-pill strong {
  color: var(--jade-900);
  margin-left: 3px;
}

.rc-mh-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.rc-mh-gua {
  flex: 1;
  min-width: 84px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.rc-mh-gua span {
  font-size: 10.5px;
  color: var(--ink-500);
}

.rc-mh-gua strong {
  font-family: var(--font-serif);
  font-size: 14px;
  color: var(--jade-950);
}

.rc-mh-arrow {
  color: var(--gold-500);
  font-weight: 700;
}

@media (max-width: 640px) {
  .rc-natal-grid,
  .rc-ft-grid {
    grid-template-columns: 1fr;
  }
}
</style>
