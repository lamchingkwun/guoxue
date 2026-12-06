<script setup>
import { ref, computed, onMounted } from 'vue';
import { useProvidersStore } from '../../stores/providers.js';
import { useWebSocket } from '../../composables/useWebSocket.js';

const providers = useProvidersStore();
const ws = useWebSocket();
const open = ref(false);

const current = computed(
  () => providers.list.find((p) => p.id === providers.activeId) || providers.list[0],
);

function choose(id) {
  providers.setActive(id);
  ws.setProvider(id);
  open.value = false;
}

onMounted(() => {
  if (!providers.list.length) providers.fetchProviders();
});
</script>

<template>
  <div class="model-selector" @keydown.esc="open = false">
    <button class="ms-trigger" type="button" @click="open = !open">
      <span class="ms-label">{{ current ? current.label : 'Claude Code' }}</span>
      <span class="caret">▾</span>
    </button>
    <div v-if="open" class="ms-backdrop" @click="open = false" />
    <ul v-if="open" class="ms-menu" role="listbox">
      <li
        v-for="p in providers.list"
        :key="p.id"
        class="ms-item"
        :class="{ 'is-active': p.id === providers.activeId }"
        role="option"
        @click="choose(p.id)"
      >
        <span class="ms-item-label">{{ p.label }}</span>
        <span v-if="p.kind === 'openai-compatible'" class="ms-badge">OpenAI 兼容</span>
        <span v-if="p.model" class="ms-model">{{ p.model }}</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.model-selector {
  position: relative;
}
.ms-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: var(--radius-pill);
  background: transparent;
  border: none;
  color: var(--text-muted);
  font-size: 13px;
  max-width: 180px;
}
.ms-trigger:hover {
  background: var(--surface-3);
}
.ms-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.caret {
  font-size: 10px;
}
.ms-backdrop {
  position: fixed;
  inset: 0;
  z-index: 40;
}
.ms-menu {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 0;
  z-index: 41;
  min-width: 240px;
  margin: 0;
  padding: 6px;
  list-style: none;
  background: var(--surface-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-lg);
}
.ms-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 14px;
}
.ms-item:hover {
  background: var(--surface-3);
}
.ms-item.is-active {
  color: var(--accent-strong);
}
.ms-item-label {
  flex: 1;
}
.ms-badge {
  font-size: 10px;
  padding: 2px 7px;
  border-radius: var(--radius-pill);
  background: var(--accent-dim);
  color: var(--accent-strong);
}
.ms-model {
  font-size: 11px;
  color: var(--text-faint);
}
</style>
