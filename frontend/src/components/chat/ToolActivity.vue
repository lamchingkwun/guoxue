<script setup>
import { computed } from 'vue';
import { storeToRefs } from 'pinia';
import { useChatStore } from '../../stores/chat.js';
import { friendlyToolLabel, STATUS_TEXT } from '../../utils/toolLabel.js';

const props = defineProps({
  block: { type: Object, required: true },
});

const chat = useChatStore();
const { selectedToolUseId } = storeToRefs(chat);

const label = computed(() => friendlyToolLabel(props.block));
const stateText = computed(() => STATUS_TEXT[props.block.status] || '');
const selected = computed(() => selectedToolUseId.value === props.block.toolUseId);

function toggle() {
  if (selected.value) chat.clearToolSelection();
  else chat.selectTool(props.block.toolUseId);
}
</script>

<template>
  <button
    type="button"
    class="tool"
    :class="{ selected }"
    :data-status="block.status"
    :aria-expanded="selected"
    aria-controls="tool-detail-panel"
    @click="toggle"
  >
    <span v-if="block.status === 'running'" class="spin" />
    <span v-else-if="block.status === 'done'" class="tick">✓</span>
    <span v-else class="tick err">✕</span>
    <span class="tool-label">{{ label }}</span>
    <span class="tool-state">{{ stateText }}</span>
    <span class="chev" aria-hidden="true">›</span>
  </button>
</template>

<style scoped>
.tool {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 6px 0;
  padding: 6px 12px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  border: 1px solid var(--border);
  font-size: 13px;
  color: var(--text-muted);
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.tool:hover {
  background: var(--surface-3);
}
.tool:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.tool[data-status='done'] {
  border-color: rgba(129, 201, 149, 0.3);
}
.tool[data-status='error'] {
  border-color: rgba(242, 139, 130, 0.4);
}
.tool.selected {
  border-color: var(--accent);
  background: var(--accent-dim);
  color: var(--accent-strong);
}
.tick {
  color: var(--success);
  font-weight: 700;
}
.tick.err {
  color: var(--danger);
}
.tool-state {
  color: var(--text-faint);
  font-size: 11px;
}
.chev {
  margin-left: 2px;
  color: var(--text-faint);
  transition: transform 0.15s ease;
}
.tool.selected .chev {
  transform: rotate(90deg);
}
</style>
