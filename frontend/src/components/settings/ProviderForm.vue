<script setup>
import { ref } from 'vue';
import { useProvidersStore } from '../../stores/providers.js';

const providers = useProvidersStore();

const label = ref('');
const baseUrl = ref('');
const model = ref('');
const apiKey = ref('');
const saving = ref(false);
const error = ref('');
const ok = ref('');

async function submit() {
  error.value = '';
  ok.value = '';
  saving.value = true;
  try {
    // apiKey is sent to the backend only; it is never returned to the client.
    await providers.saveProvider({
      label: label.value,
      baseUrl: baseUrl.value,
      model: model.value,
      apiKey: apiKey.value,
    });
    ok.value = '已保存';
    label.value = baseUrl.value = model.value = apiKey.value = '';
  } catch (err) {
    error.value = err.message;
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <form class="provider-form" @submit.prevent="submit">
    <h3>添加 OpenAI 兼容通路</h3>
    <p class="muted hint">
      保存后可在输入条选中，直接用它跑本站的技能（脚本仍在本机执行）。
      Base URL 填到 <code>/v1</code> 之前即可。api_key 仅存于后端，绝不下发前端。
    </p>

    <label class="fld">
      <span>名称</span>
      <input v-model="label" class="field-input" placeholder="如 DeepSeek" required />
    </label>
    <label class="fld">
      <span>Base URL</span>
      <input v-model="baseUrl" class="field-input" placeholder="https://api.deepseek.com" required />
    </label>
    <label class="fld">
      <span>模型</span>
      <input v-model="model" class="field-input" placeholder="deepseek-chat" required />
    </label>
    <label class="fld">
      <span>API Key</span>
      <input v-model="apiKey" class="field-input" type="password" placeholder="sk-…" autocomplete="off" />
    </label>

    <div class="actions">
      <button class="btn-accent" type="submit" :disabled="saving">
        <span v-if="saving" class="spin" /> 保存
      </button>
      <span v-if="ok" class="ok">{{ ok }}</span>
      <span v-if="error" class="err">{{ error }}</span>
    </div>
  </form>
</template>

<style scoped>
.provider-form {
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 20px;
}
.provider-form h3 {
  margin: 0 0 6px;
}
.hint {
  font-size: 13px;
  margin: 0 0 16px;
}
.fld {
  display: block;
  margin-bottom: 12px;
}
.fld span {
  display: block;
  font-size: 13px;
  color: var(--text-muted);
  margin-bottom: 5px;
}
.actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 6px;
}
.ok {
  color: var(--success);
  font-size: 13px;
}
.err {
  color: var(--danger);
  font-size: 13px;
}
</style>
