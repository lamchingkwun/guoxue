<script setup>
import { computed, ref, watch, onUnmounted } from 'vue';
import { storeToRefs } from 'pinia';
import { useChatStore } from '../../stores/chat.js';
import { friendlyToolLabel, scriptNameFrom, STATUS_TEXT } from '../../utils/toolLabel.js';

const COPIED_MS = 1400;
const API = import.meta.env.VITE_API_URL || '/api';

const props = defineProps({
  sessionId: { type: String, required: true },
});

const chat = useChatStore();
const { selectedToolUseId, messagesBySession } = storeToRefs(chat);
const copied = ref('');
let copiedTimer = null;

// A reactive lookup, NOT a snapshot: `resolveTool` mutates this same object in
// place, so status running→done and a late `detail` appear without a re-click.
const block = computed(() => {
  const id = selectedToolUseId.value;
  if (!id) return null;
  const msgs = messagesBySession.value[props.sessionId] || [];
  for (const msg of msgs) {
    const found = (msg.blocks || []).find((b) => b.type === 'tool' && b.toolUseId === id);
    if (found) return found;
  }
  return null;
});

const label = computed(() => (block.value ? friendlyToolLabel(block.value) : ''));
const statusText = computed(() => (block.value ? STATUS_TEXT[block.value.status] || '' : ''));
const running = computed(() => block.value?.status === 'running');

// Only the executed command / path. The .py source is not in `input`, so we never
// fabricate a "script code" view that no data backs.
const commandText = computed(() => {
  const b = block.value;
  if (!b) return '';
  const input = b.input || {};
  if (b.name === 'Bash') return String(input.command || '');
  if (b.name === 'Read') return String(input.file_path || input.path || '');
  if (b.name === 'Grep') {
    return [
      input.pattern && `pattern: ${input.pattern}`,
      (input.path || input.glob) && `path: ${input.path || input.glob}`,
    ]
      .filter(Boolean)
      .join('\n');
  }
  if (b.name === 'Glob') return String(input.pattern || '');
  return '';
});

const inputJson = computed(() =>
  block.value ? JSON.stringify(block.value.input || {}, null, 2) : '',
);

// Prefer the full `detail`; fall back to the 600-char pill preview when absent.
const resultText = computed(() => {
  const b = block.value;
  if (!b) return '';
  return b.detail ? b.detail : b.preview || '';
});

async function copy(text, which) {
  if (!text) return;
  clearTimeout(copiedTimer);
  try {
    await navigator.clipboard.writeText(text);
    copied.value = which;
  } catch (err) {
    // Clipboard is blocked outside a secure context. Say so inline rather than
    // pretending the copy worked.
    // eslint-disable-next-line no-console
    console.warn('[tool-panel] clipboard write failed:', err);
    copied.value = `${which}:error`;
  }
  copiedTimer = setTimeout(() => {
    copied.value = '';
  }, COPIED_MS);
}

function copyLabel(which) {
  if (copied.value === which) return '已复制';
  if (copied.value === `${which}:error`) return '复制失败';
  return '复制';
}

function close() {
  chat.clearToolSelection();
}

// --- the actual script source, fetched on demand -----------------------------
// The backend confines this read to the vendored skill dirs; a path outside
// them is refused, so a crafted command cannot make us display arbitrary files.
const source = ref(null); // { content, truncated, path } | null
const sourceError = ref('');
const scriptName = computed(() => scriptNameFrom(block.value));
// `geoweather.py` exists in two skills; the running skill disambiguates.
const skillName = computed(
  () => chat.sessions.find((s) => s.id === props.sessionId)?.skill || '',
);
let sourceSeq = 0;

async function loadSource(name) {
  const seq = (sourceSeq += 1);
  source.value = null;
  sourceError.value = '';
  if (!name) return;
  const query = new URLSearchParams({ name, skill: skillName.value });
  try {
    const res = await fetch(`${API}/skill-file?${query}`);
    const data = await res.json();
    if (seq !== sourceSeq) return; // a newer selection superseded this fetch
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    source.value = { content: data.content, truncated: data.truncated, path: data.path };
  } catch (err) {
    if (seq !== sourceSeq) return;
    // eslint-disable-next-line no-console
    console.warn('[tool-panel] loadSource failed:', name, err);
    sourceError.value = err.message; // shown inline; never swallowed
  }
}

watch(scriptName, loadSource, { immediate: true });

onUnmounted(() => clearTimeout(copiedTimer));
</script>

<template>
  <aside id="tool-detail-panel" class="detail-panel" role="region" aria-label="工具详情">
    <header class="dp-head">
      <div class="dp-title">
        <div class="dp-label">{{ label }}</div>
        <div class="dp-sub muted">
          <span class="dp-name">{{ block?.name }}</span>
          <span class="dp-status" :data-status="block?.status">{{ statusText }}</span>
        </div>
      </div>
      <button class="dp-close" type="button" aria-label="关闭详情" @click="close">✕</button>
    </header>

    <div v-if="block" class="dp-body">
      <section class="dp-section">
        <div class="dp-section-head">
          <h3>执行的命令 / 输入</h3>
          <button class="dp-copy" type="button" @click="copy(commandText || inputJson, 'cmd')">
            {{ copyLabel('cmd') }}
          </button>
        </div>
        <pre v-if="commandText" class="dp-pre"><code>{{ commandText }}</code></pre>
        <details v-else class="dp-json">
          <summary>原始 input</summary>
          <pre class="dp-pre"><code>{{ inputJson }}</code></pre>
        </details>
      </section>

      <section v-if="scriptName" class="dp-section">
        <div class="dp-section-head">
          <h3>脚本源码</h3>
          <button
            class="dp-copy"
            type="button"
            :disabled="!source"
            @click="copy(source?.content, 'src')"
          >
            {{ copyLabel('src') }}
          </button>
        </div>
        <p class="dp-path muted">{{ source?.path || scriptName }}</p>
        <pre v-if="source" class="dp-pre result"><code>{{ source.content }}</code></pre>
        <p v-else-if="sourceError" class="dp-note err">源码不可读：{{ sourceError }}</p>
        <p v-else class="dp-note muted">读取中…</p>
        <p v-if="source?.truncated" class="dp-trunc">⚠️ 源码过长，已截断。</p>
      </section>

      <section class="dp-section">
        <div class="dp-section-head">
          <h3>返回结果</h3>
          <button class="dp-copy" type="button" :disabled="!resultText" @click="copy(resultText, 'res')">
            {{ copyLabel('res') }}
          </button>
        </div>
        <div v-if="running" class="dp-empty muted"><span class="spin" /> 运行中…</div>
        <template v-else>
          <pre class="dp-pre result"><code>{{ resultText }}</code></pre>
          <p v-if="block.truncated" class="dp-trunc">⚠️ 内容过长，已截断（仅显示开头部分）。</p>
        </template>
      </section>
    </div>
  </aside>
</template>

<style scoped>
.detail-panel {
  width: 420px;
  flex-shrink: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--surface-1);
  border-left: 1px solid var(--border);
}
.dp-head {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}
.dp-title {
  flex: 1;
  min-width: 0;
}
.dp-label {
  font-weight: 600;
}
.dp-sub {
  display: flex;
  gap: 8px;
  font-size: 12px;
  margin-top: 2px;
}
.dp-status[data-status='done'] {
  color: var(--success);
}
.dp-status[data-status='error'] {
  color: var(--danger);
}
.dp-close {
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 14px;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
}
.dp-close:hover {
  background: var(--surface-2);
}
.dp-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px;
}
.dp-section + .dp-section {
  margin-top: 18px;
}
.dp-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}
.dp-section-head h3 {
  margin: 0;
  font-size: 13px;
  color: var(--accent-strong);
}
.dp-copy {
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--text-muted);
  font-size: 12px;
  padding: 3px 10px;
  border-radius: var(--radius-pill);
}
.dp-copy:hover {
  background: var(--surface-3);
}
.dp-copy:disabled {
  opacity: 0.4;
}
/* Tool output is untrusted: it is rendered as escaped text in <pre>, never v-html,
   and no syntax highlighter injects markup from the payload. */
.dp-pre {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 12px 14px;
  margin: 0;
  overflow: auto;
  font-family: 'Roboto Mono', ui-monospace, Menlo, monospace;
  font-size: 12.5px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}
.dp-pre.result {
  max-height: 52vh;
}
.dp-empty {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  padding: 10px 0;
}
.dp-trunc {
  color: #fdd663;
  font-size: 12px;
  margin: 6px 0 0;
}
.dp-note {
  font-size: 11px;
  margin: 6px 0 0;
}
.dp-note.err {
  color: var(--danger);
}
.dp-path {
  font-size: 11px;
  margin: 0 0 6px;
  word-break: break-all;
  font-family: 'Roboto Mono', ui-monospace, Menlo, monospace;
}
.dp-json summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 6px;
}

@media (max-width: 768px) {
  .detail-panel {
    position: fixed;
    inset: 0 0 0 auto;
    width: min(92vw, 420px);
    z-index: 40;
    box-shadow: var(--shadow-lg);
  }
}
</style>
