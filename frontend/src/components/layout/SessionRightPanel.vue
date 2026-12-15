<script setup>
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { charColor } from '../../utils/wuxing.js';

defineProps({
  visible: { type: Boolean, default: false },
});

const emit = defineEmits(['close', 'import-chart', 'quick-import', 'open-natal']);
const store = useAgentStore();
const { sessionSummary, appProfiles, mockDb, steps } = storeToRefs(store);
</script>

<template>
  <div v-if="visible" class="right-panel-scrim" @click="emit('close')" />

  <aside v-if="visible" class="right-panel">
    <div class="rp-mobile-head">
      <span>命盘与推演面板</span>
      <button type="button" class="rp-mobile-close" aria-label="关闭命盘面板" @click="emit('close')">×</button>
    </div>

    <section class="panel-block">
      <div class="panel-heading-row">
        <h3 class="panel-heading" style="margin: 0">当前会话命盘</h3>
        <select
          v-if="appProfiles.length || mockDb.profiles.length"
          class="panel-import-select"
          aria-label="导入已保存命盘"
          @change="emit('import-chart', $event)"
        >
          <option value="">{{ sessionSummary?.has_profile ? '切换命盘…' : '导入命盘…' }}</option>
          <optgroup v-if="appProfiles.length" label="个人中心档案">
            <option v-for="ap in appProfiles" :key="'ap-' + ap.id" :value="`app:${ap.id}`">
              {{ ap.name }}（{{ ap.relation_tag }}）
            </option>
          </optgroup>
          <optgroup v-if="mockDb.profiles.length" label="对话确认命盘">
            <option v-for="mp in mockDb.profiles" :key="'mp-' + mp.id" :value="`mock:${mp.id}`">
              {{ mp.label }}
            </option>
          </optgroup>
        </select>
      </div>

      <template v-if="sessionSummary?.has_profile">
        <div class="profile-meta">
          <span>{{ sessionSummary.profile.birth_date }}</span>
          <span>{{ sessionSummary.profile.birth_time || '时辰未知' }}</span>
          <span v-if="sessionSummary.profile.gender">{{ sessionSummary.profile.gender }}</span>
          <span v-if="sessionSummary.profile.birth_place">{{ sessionSummary.profile.birth_place }}</span>
        </div>

        <div v-if="sessionSummary.bazi_summary" class="bazi-grid">
          <div
            v-for="pItem in [
              { lbl: '年柱', val: sessionSummary.bazi_summary.pillars.year },
              { lbl: '月柱', val: sessionSummary.bazi_summary.pillars.month },
              { lbl: '日主', val: sessionSummary.bazi_summary.pillars.day, primary: true },
              { lbl: '时柱', val: sessionSummary.bazi_summary.pillars.time || '未知' },
            ]"
            :key="pItem.lbl"
            class="pillar-col"
            :class="{ primary: pItem.primary }"
          >
            <span class="pillar-lbl">{{ pItem.lbl }}</span>
            <span class="pillar-val">
              <template v-if="pItem.val && pItem.val !== '未知'">
                <span :style="{ color: charColor(pItem.val[0]) }">{{ pItem.val[0] }}</span>
                <span :style="{ color: charColor(pItem.val[1]) }">{{ pItem.val[1] }}</span>
              </template>
              <template v-else>未知</template>
            </span>
          </div>
        </div>

        <div v-if="sessionSummary.astro_summary" class="astro-strip">
          <div class="astro-item">
            <span class="astro-lbl">太阳</span>
            <span class="astro-val">{{ sessionSummary.astro_summary.sun_sign }}</span>
          </div>
          <div class="astro-item">
            <span class="astro-lbl">月亮</span>
            <span class="astro-val">{{ sessionSummary.astro_summary.moon_sign }}</span>
          </div>
          <div class="astro-item">
            <span class="astro-lbl">上升</span>
            <span class="astro-val">{{ sessionSummary.astro_summary.asc_sign || '待补地点' }}</span>
          </div>
        </div>
      </template>

      <div v-else class="empty-chart-box">
        <p class="empty-hint">
          尚未关联档案。
        </p>
        <div v-if="appProfiles.length" class="quick-import-list">
          <button
            v-for="ap in appProfiles.slice(0, 3)"
            :key="'qi-' + ap.id"
            type="button"
            class="quick-import-btn"
            @click="emit('quick-import', ap.id)"
          >
            <span>导入「{{ ap.name }}」</span>
            <em>{{ ap.birth_date }}</em>
          </button>
        </div>
        <button v-if="store.activeView !== 'natal'" type="button" class="btn-outline sm" style="width: 100%; margin-top: 6px" @click="emit('open-natal')">
          选择生辰排盘
        </button>
      </div>

      <div v-if="sessionSummary?.tarot_summary" class="tarot-strip">
        <div class="tarot-strip-head">
          <span>最近抽牌</span>
          <span class="tarot-seed">{{ sessionSummary.tarot_summary.spread }}</span>
        </div>
        <div v-for="c in sessionSummary.tarot_summary.cards" :key="c.position" class="tarot-strip-row">
          <span class="t-pos">{{ c.position }}</span>
          <span class="t-card">{{ c.name_zh }}（{{ c.orientation }}）</span>
        </div>
      </div>
    </section>

    <section v-if="steps.some(s => s.status !== 'pending')" class="panel-block">
      <h3 class="panel-heading">推演进度</h3>
      <ol class="side-trace">
        <li v-for="s in steps" :key="s.step_no" class="side-trace-row" :class="s.status">
          <span class="side-dot">
            <span v-if="s.status === 'running'" class="wf-pulse" />
            <svg v-else-if="s.status === 'done'" viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.2">
              <path d="M3.5 8.5l3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <span v-else-if="s.status === 'warn'">!</span>
            <span v-else-if="s.status === 'blocked'">×</span>
          </span>
          <div class="side-trace-info">
            <div class="side-trace-name">{{ s.title }}</div>
            <div v-if="s.summary && !['error','warn'].includes(s.status) && !/降级|Traceback|Exception/.test(s.summary)" class="side-trace-desc">{{ s.summary }}</div>
          </div>
        </li>
      </ol>
    </section>
  </aside>
</template>

<style scoped>
.right-panel-scrim {
  display: none;
}

.right-panel {
  width: 288px;
  flex-shrink: 0;
  border-left: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  overflow-y: auto;
  padding: 16px 15px 28px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.rp-mobile-head {
  display: none;
}

.panel-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.panel-heading-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.panel-heading {
  font-size: 13px;
  font-weight: 700;
  color: var(--jade-950);
  margin: 0;
}

.panel-import-select {
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  padding: 3px 7px;
  font-size: 11.5px;
  background: var(--bg-canvas);
  color: var(--ink-700);
  max-width: 120px;
}

.profile-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-500);
}

.bazi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
}

.pillar-col {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 7px 4px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pillar-col.primary {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.pillar-lbl {
  font-size: 10.5px;
  color: var(--ink-400);
}

.pillar-val {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 700;
}

.astro-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.astro-item {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 6px 5px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.astro-lbl {
  font-size: 10.5px;
  color: var(--ink-400);
}

.astro-val {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-900);
}

.empty-hint {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-500);
}

.quick-import-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 6px;
}

.quick-import-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 9px;
  padding: 7px 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--ink-900);
  cursor: pointer;
}

.quick-import-btn:hover {
  border-color: var(--jade-700);
}

.quick-import-btn em {
  font-style: normal;
  font-size: 11px;
  color: var(--ink-400);
}

.btn-outline.sm {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 9px;
  padding: 6px 11px;
  font-size: 12px;
  cursor: pointer;
}

.tarot-strip {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 9px 10px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.tarot-strip-head {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade-700);
}

.tarot-seed {
  color: var(--ink-400);
  font-weight: 500;
}

.tarot-strip-row {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
}

.t-pos {
  color: var(--ink-400);
}

.t-card {
  color: var(--ink-900);
  font-weight: 500;
}

.side-trace {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.side-trace-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  font-size: 12px;
  color: var(--ink-500);
}

.side-trace-row.done {
  color: var(--ink-900);
}

.side-trace-row.running {
  color: var(--jade-700);
}

.side-dot {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 1px solid var(--border-strong);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
  font-size: 10px;
}

.side-trace-row.done .side-dot {
  background: var(--jade-100);
  border-color: var(--jade-700);
  color: var(--jade-900);
}

.side-trace-name {
  font-weight: 600;
}

.side-trace-desc {
  font-size: 11px;
  line-height: 1.45;
  color: var(--ink-400);
  margin-top: 1px;
}

.wf-pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--jade-700);
  animation: pulse-dot 1.1s ease-in-out infinite;
}

@keyframes pulse-dot {
  0%, 100% { opacity: 0.4; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1.15); }
}

@media (max-width: 1099px) {
  .right-panel-scrim {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 44;
    background: rgba(8, 12, 14, 0.45);
    backdrop-filter: blur(4px);
  }
  .right-panel {
    position: fixed;
    top: 0;
    right: 0;
    bottom: 0;
    z-index: 45;
    width: min(310px, 88vw);
    box-shadow: -12px 0 36px rgba(0, 0, 0, 0.25);
  }
  .rp-mobile-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 14px;
    font-weight: 700;
    color: var(--jade-950);
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border-hairline);
  }
  .rp-mobile-close {
    border: none;
    background: var(--bg-subtle);
    color: var(--ink-700);
    width: 28px;
    height: 28px;
    border-radius: 8px;
    font-size: 18px;
    cursor: pointer;
  }
}
</style>
