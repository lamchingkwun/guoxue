<script setup>
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { renderMarkdown } from '../../composables/useMarkdown.js';

defineProps({
  activeDbTitle: { type: String, default: '' },
  activeDbRows: { type: Array, default: () => [] },
});

const emit = defineEmits(['activate-profile', 'drawer-link-click']);
const store = useAgentStore();
const { inspectedCitation, activeDbDrawer } = storeToRefs(store);

function openSource(chunk) {
  const path = chunk.source?.path;
  const system = path?.split('/')[0] || chunk.system;
  const filename = path?.split('/').slice(1).join('/') || chunk.source_file;
  store.openKbDocument(system, filename, chunk.chunk_id || chunk.chapter);
}
</script>

<template>
  <!-- Slide-over Drawer: Classic Source Reader -->
  <div v-if="inspectedCitation" class="drawer-scrim" @click.self="inspectedCitation = null">
    <div class="drawer-panel">
      <div class="drawer-head">
        <h3>{{ inspectedCitation.book }}</h3>
        <button class="close-btn" aria-label="关闭典籍抽屉" @click="inspectedCitation = null">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
          </svg>
        </button>
      </div>
      <div class="drawer-meta">
        <span>{{ inspectedCitation.chapter }}</span>
        <button
          v-if="inspectedCitation.source_file"
          type="button"
          class="btn-outline sm"
          @click="openSource(inspectedCitation)"
        >
          在知识库定位
        </button>
      </div>
      <details v-if="inspectedCitation.source" class="source-detail">
        <summary>{{ inspectedCitation.chunk_id }} · 整理稿 · {{ inspectedCitation.source.review_status === 'reviewed' ? '已人工审核' : '待人工审核' }}</summary>
        <div>{{ inspectedCitation.source.path }} · 章节始于第 {{ inspectedCitation.section_line }} 行</div>
        <div>文内所引作者 {{ inspectedCitation.source.author || '未注明' }} · 年代 {{ inspectedCitation.source.period || '未注明' }}</div>
        <div>参考版本 {{ inspectedCitation.source.edition || '未注明' }}</div>
        <div>版权 {{ inspectedCitation.source.rights_note || '整理稿授权待核实' }}</div>
        <div>本地 SHA-256 <code>{{ inspectedCitation.source.sha256 }}</code></div>
        <div v-if="inspectedCitation.source.links?.length">
          文中链接（未经核实）
          <a v-for="(url, i) in inspectedCitation.source.links" :key="url" :href="url" target="_blank" rel="noopener noreferrer">{{ i + 1 }}</a>
        </div>
        <div v-else>文中未列出可用链接</div>
      </details>
      <div
        class="drawer-excerpt md-body"
        v-html="renderMarkdown(inspectedCitation.excerpt)"
        @click="emit('drawer-link-click', $event)"
      />
    </div>
  </div>

  <!-- Slide-over Drawer: Local Archive Viewer (Mock) -->
  <div v-if="activeDbDrawer" class="drawer-scrim" @click.self="activeDbDrawer = null">
    <div class="drawer-panel wide">
      <div class="drawer-head">
        <div class="head-left">
          <h3>{{ activeDbTitle }}</h3>
          <span class="mock-tag">本地模拟存储</span>
        </div>
        <div class="head-right">
          <button v-if="activeDbRows.length" class="btn-outline sm" @click="store.resetMockDb()">清空全部</button>
          <button class="close-btn" aria-label="关闭档案抽屉" @click="activeDbDrawer = null">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
            </svg>
          </button>
        </div>
      </div>
      <p class="drawer-sub">以下记录仅保存在本机模拟档案库中，经您二次确认后写入。</p>

      <div v-if="activeDbRows.length === 0" class="empty-drawer">暂无已保存记录。</div>
      <div v-else class="archive-list">
        <div v-for="row in activeDbRows" :key="row.id" class="archive-row">
          <div class="archive-main">
            <div class="archive-title">
              {{ row.label || row.title || `${row.target_date} ${row.activity}` }}
            </div>
            <div class="archive-meta">
              <span v-if="row.bazi_summary">四柱：{{ row.bazi_summary }}</span>
              <span v-if="row.verdict">倾向：{{ row.verdict }}</span>
              <span v-if="row.conflict_note">{{ row.conflict_note }}</span>
              <span v-if="row.summary">{{ row.summary }}</span>
              <span class="receipt-code">{{ row.receipt_id }}</span>
            </div>
          </div>
          <div class="archive-acts">
            <button
              v-if="activeDbDrawer === 'profiles'"
              class="btn-solid sm"
              @click="emit('activate-profile', row.id)"
            >
              设为当前命盘
            </button>
            <button class="btn-outline sm" @click="store.deleteMockDbItem(activeDbDrawer, row.id)">删除</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.source-detail { font-size: 13px; line-height: 1.7; overflow-wrap: anywhere; }
.source-detail summary { cursor: pointer; }
.source-detail a { margin-inline: 5px; color: inherit; text-decoration: underline; }

.drawer-scrim {
  position: fixed;
  inset: 0;
  z-index: 55;
  background: rgba(10, 14, 15, 0.52);
  backdrop-filter: blur(6px);
  display: flex;
  justify-content: flex-end;
}

.drawer-panel {
  width: min(480px, 94vw);
  height: 100%;
  background: var(--bg-surface);
  border-left: 1px solid var(--border-strong);
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow-y: auto;
}

.drawer-panel.wide {
  width: min(560px, 95vw);
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.drawer-head h3 {
  margin: 0;
  font-size: 16.5px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.head-left,
.head-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.close-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.close-btn:hover {
  background: var(--bg-subtle);
  color: var(--ink-900);
}

.drawer-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
  color: var(--ink-500);
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-hairline);
}

.drawer-excerpt {
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--ink-800);
}

.mock-tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-weight: 600;
}

.drawer-sub {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-500);
}

.empty-drawer {
  padding: 36px 0;
  text-align: center;
  color: var(--ink-400);
  font-size: 13px;
}

.archive-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.archive-row {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 12px 14px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.archive-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-900);
  margin-bottom: 4px;
}

.archive-meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  color: var(--ink-500);
}

.receipt-code {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--jade-700);
}

.archive-acts {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}

.btn-solid.sm {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 8px;
  padding: 5px 11px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.btn-outline.sm {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 8px;
  padding: 5px 11px;
  font-size: 12px;
  cursor: pointer;
}
</style>
