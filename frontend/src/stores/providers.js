import { defineStore } from 'pinia';
import { ref } from 'vue';

const API = import.meta.env.VITE_API_URL || '/api';

// Provider list (desensitized — never holds apiKey) + the currently selected one.
export const useProvidersStore = defineStore('providers', () => {
  const list = ref([]);
  const activeId = ref('claude-cli');
  const loading = ref(false);
  const error = ref(null);

  async function fetchProviders() {
    loading.value = true;
    error.value = null;
    try {
      const res = await fetch(`${API}/settings`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      list.value = data.providers || [];
      if (!list.value.some((p) => p.id === activeId.value)) {
        activeId.value = data.defaultProviderId || 'claude-cli';
      }
    } catch (err) {
      error.value = err.message;
    } finally {
      loading.value = false;
    }
  }

  // payload: { id?, label, baseUrl, model, apiKey? }  (apiKey sent to server only)
  async function saveProvider(payload) {
    const res = await fetch(`${API}/settings/providers`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.error || `HTTP ${res.status}`);
    }
    await fetchProviders();
    return res.json().catch(() => ({}));
  }

  async function removeProvider(id) {
    const res = await fetch(`${API}/settings/providers/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.error || `HTTP ${res.status}`);
    }
    if (activeId.value === id) activeId.value = 'claude-cli';
    await fetchProviders();
  }

  /**
   * Probe a configured endpoint. Returns `{ok}` or `{ok:false, error}` — a bad
   * baseUrl or a dead key should surface here, not halfway through a reading.
   */
  async function testProvider(id) {
    const res = await fetch(`${API}/settings/providers/${encodeURIComponent(id)}/test`, {
      method: 'POST',
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) return { ok: false, error: body.error || `HTTP ${res.status}` };
    return body;
  }

  function setActive(id) {
    activeId.value = id || 'claude-cli';
  }

  return {
    list,
    activeId,
    loading,
    error,
    fetchProviders,
    saveProvider,
    removeProvider,
    testProvider,
    setActive,
  };
});
