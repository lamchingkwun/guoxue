<script setup>
import { computed, ref, nextTick } from 'vue';
import ModelSelector from '../common/ModelSelector.vue';
import { useUploads } from '../../composables/useUploads.js';
import { ACCEPT_ATTR, formatBytes } from '../../utils/uploadRules.js';

const props = defineProps({
  busy: { type: Boolean, default: false },
  placeholder: { type: String, default: '写下你想问的事…' },
  // Uploads belong to a chat, so the ＋ button needs one. The home hero has no chat
  // yet either, but it mints a DRAFT id up front and passes it here (see
  // WelcomeView.vue) — the chat it opens on submit then adopts that same id, so the
  // files the user attached before there was a conversation are already in place.
  chatId: { type: String, default: '' },
});
const emit = defineEmits(['submit', 'stop']);

const text = ref('');
const area = ref(null);
const fileInput = ref(null);

// A composable returns refs, so destructuring keeps reactivity (and lets the
// template auto-unwrap them as top-level bindings).
const { items, error: uploadError, uploading, readyIds, pick, remove, clear } = useUploads(
  () => props.chatId,
);

const canAttach = computed(() => Boolean(props.chatId));
// A message may be attachments-only: a photo with no question is a real request.
// Block sending while an upload is still in flight, or its id would be missing.
const canSend = computed(
  () => (text.value.trim().length > 0 || readyIds.value.length > 0) && !uploading.value,
);

function autoGrow() {
  const el = area.value;
  if (!el) return;
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 200) + 'px';
}

function openPicker() {
  if (!canAttach.value) return;
  fileInput.value?.click();
}

async function onFiles(event) {
  await pick(event.target.files);
  event.target.value = ''; // let the same file be picked again after a remove
}

function submit() {
  if (props.busy || !canSend.value) return;
  emit('submit', {
    text: text.value.trim(),
    uploadIds: readyIds.value,
    // Display metadata for the bubble. Never a path — the browser has no path.
    attachments: items.value
      .filter((i) => i.status === 'done')
      .map((i) => ({ name: i.name, kind: i.kind, bytes: i.bytes })),
  });
  text.value = '';
  clear();
  nextTick(autoGrow);
}

// One button, two modes: it sends while idle and stops while a turn is streaming.
function onAction() {
  if (props.busy) emit('stop');
  else submit();
}

function onKeydown(e) {
  // Enter sends; Shift+Enter inserts a newline. While busy it does nothing —
  // a stray Enter must never interrupt the reply the user is waiting for.
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    submit();
  }
}
</script>

<template>
  <div class="composer-stack">
    <div v-if="items.length" class="chips">
      <span v-for="item in items" :key="item.localId" class="chip" :data-status="item.status">
        <span class="chip-icon">{{ item.kind === 'image' ? '🖼️' : '📄' }}</span>
        <span class="chip-name" :title="item.name">{{ item.name }}</span>
        <span v-if="item.status === 'uploading'" class="spin chip-spin" />
        <span v-else-if="item.status === 'error'" class="chip-err" :title="item.error">失败</span>
        <span v-else class="chip-size">{{ formatBytes(item.bytes) }}</span>
        <button class="chip-x" type="button" title="移除" @click="remove(item.localId)">✕</button>
      </span>
    </div>
    <p v-if="uploadError" class="upload-err">{{ uploadError }}</p>

    <div class="input-bar">
      <input
        ref="fileInput"
        type="file"
        multiple
        class="file-input"
        :accept="ACCEPT_ATTR"
        @change="onFiles"
      />
      <button
        class="round-btn"
        type="button"
        :disabled="!canAttach"
        :title="canAttach ? '上传文件' : '此处暂不支持上传文件'"
        @click="openPicker"
      >
        ＋
      </button>
      <textarea
        ref="area"
        v-model="text"
        class="input-area"
        rows="1"
        :placeholder="placeholder"
        @input="autoGrow"
        @keydown="onKeydown"
      />
      <ModelSelector />
      <button class="round-btn mic" title="语音（占位）" type="button" tabindex="-1">🎙️</button>
      <button
        class="round-btn send"
        :class="{ ready: canSend && !busy, stop: busy }"
        :disabled="!busy && !canSend"
        :title="busy ? '停止生成' : '发送'"
        :aria-label="busy ? '停止生成' : '发送'"
        @click="onAction"
      >
        <span v-if="busy" class="square" />
        <span v-else>↑</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.file-input {
  display: none;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 260px;
  padding: 5px 8px 5px 10px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-pill);
  font-size: 12px;
}
.chip[data-status='error'] {
  border-color: var(--danger);
}
.chip-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chip-size {
  color: var(--text-muted);
  flex-shrink: 0;
}
.chip-err {
  color: var(--danger);
  flex-shrink: 0;
}
.chip-spin {
  width: 12px;
  height: 12px;
  flex-shrink: 0;
}
.chip-x {
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  padding: 0 2px;
  font-size: 12px;
  flex-shrink: 0;
}
.chip-x:hover {
  color: var(--text-primary);
}
.upload-err {
  margin: 0 0 8px;
  color: var(--danger);
  font-size: 12px;
}
.input-bar {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 8px 10px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
}
.input-area {
  flex: 1;
  min-width: 0;
  resize: none;
  border: none;
  background: transparent;
  color: var(--text-primary);
  font-family: inherit;
  font-size: 15px;
  line-height: 1.5;
  max-height: 200px;
  padding: 8px 4px;
  outline: none;
}
.round-btn {
  flex-shrink: 0;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 18px;
  display: grid;
  place-items: center;
}
.round-btn:hover:not(:disabled) {
  background: var(--surface-3);
}
.round-btn:disabled {
  opacity: 0.4;
  cursor: default;
}
.send {
  background: var(--surface-3);
}
.send.ready {
  background: var(--accent);
  color: #202124;
}
/* Stop mode: stays enabled and stays clickable — that is the whole point. It also
   PULSES, because a grey square that merely replaced the grey arrow read as "the
   button went away", not as "you can stop this". */
.send.stop {
  background: var(--surface-3);
  color: var(--text-primary);
  cursor: pointer;
  animation: stop-pulse 1.6s ease-in-out infinite;
}
/* `animation: none`, NOT `animation-play-state: paused`: a paused animation still owns
   its properties in the animations cascade origin, which outranks any normal author
   declaration — so pausing would freeze background-color mid-pulse and this solid red
   would never paint. Cancelling the animation hands the property back. */
.send.stop:hover {
  animation: none;
  background: var(--danger, #f28b82);
  color: #202124;
}
.send.stop:hover .square {
  animation: none;
  opacity: 1;
}
/* One cycle per 1.6s ≈ 0.6Hz — far below WCAG 2.3.1's three-flashes-per-second
   threshold, and the icon never drops out entirely. A pulse, not a strobe. */
@keyframes stop-pulse {
  0%,
  100% {
    background-color: var(--surface-3);
    box-shadow: 0 0 0 0 rgba(242, 139, 130, 0.5);
  }
  50% {
    background-color: rgba(242, 139, 130, 0.45);
    box-shadow: 0 0 0 7px rgba(242, 139, 130, 0);
  }
}
.send.stop .square {
  animation: stop-blink 1.6s ease-in-out infinite;
}
@keyframes stop-blink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.7;
  }
}
.square {
  width: 12px;
  height: 12px;
  border-radius: 2px;
  background: currentColor;
}
.send:disabled {
  cursor: default;
}

@media (prefers-reduced-motion: reduce) {
  /* Static, but still unmistakably not the send button. */
  .send.stop,
  .send.stop .square {
    animation: none;
  }
  .send.stop {
    background: var(--danger, #f28b82);
    color: #202124;
  }
}
</style>
