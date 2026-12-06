import { defineStore } from 'pinia';
import { ref } from 'vue';

// WebSocket connection health + backend session metadata + rate-limit state.
export const useConnectionStore = defineStore('connection', () => {
  const status = ref('connecting'); // 'connecting' | 'connected' | 'disconnected'
  const backendSessionId = ref(null);
  const model = ref(null);
  const cwd = ref(null);
  const rateLimit = ref(null); // { status, resetsAt } | null

  function setStatus(next) {
    status.value = next;
  }
  function setSession({ sessionId, model: m, cwd: c }) {
    backendSessionId.value = sessionId ?? backendSessionId.value;
    if (m) model.value = m;
    if (c) cwd.value = c;
  }
  function setRateLimit(info) {
    rateLimit.value = info;
  }
  function clearRateLimit() {
    rateLimit.value = null;
  }

  return {
    status,
    backendSessionId,
    model,
    cwd,
    rateLimit,
    setStatus,
    setSession,
    setRateLimit,
    clearRateLimit,
  };
});
