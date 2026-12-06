<script setup>
import { computed } from 'vue';
import { useConnectionStore } from '../../stores/connection.js';

const connection = useConnectionStore();

const label = computed(() => {
  if (connection.rateLimit) return '额度受限';
  return { connected: '已连接', connecting: '连接中…', disconnected: '已断开' }[
    connection.status
  ] || connection.status;
});
const state = computed(() => (connection.rateLimit ? 'limited' : connection.status));
</script>

<template>
  <div class="badge" :data-state="state" :title="connection.model ? `模型 ${connection.model}` : ''">
    <span class="dot" />
    <span class="txt">{{ label }}</span>
  </div>
</template>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  font-size: 12px;
  color: var(--text-muted);
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--text-faint);
}
.badge[data-state='connected'] .dot {
  background: var(--success);
  box-shadow: 0 0 8px var(--success);
}
.badge[data-state='connecting'] .dot {
  background: var(--accent);
  animation: pulse 1.2s ease-in-out infinite;
}
.badge[data-state='disconnected'] .dot {
  background: var(--danger);
}
.badge[data-state='limited'] .dot {
  background: #fdd663;
}
@keyframes pulse {
  50% {
    opacity: 0.3;
  }
}
</style>
