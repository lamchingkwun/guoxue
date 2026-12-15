<script setup>
import { onMounted, ref } from 'vue';
import ProviderForm from './ProviderForm.vue';
import { useProvidersStore } from '../../stores/providers.js';

const providers = useProvidersStore();

// id -> { state: 'testing'|'ok'|'fail', message }
const probes = ref({});
const testing = ref('');

async function remove(id) {
  try {
    await providers.removeProvider(id);
  } catch (err) {
    // eslint-disable-next-line no-alert
    alert(err.message);
  }
}

async function test(id) {
  testing.value = id;
  probes.value = { ...probes.value, [id]: { state: 'testing', message: '连接中…' } };
  try {
    const result = await providers.testProvider(id);
    probes.value = {
      ...probes.value,
      [id]: result.ok
        ? { state: 'ok', message: `连接正常（${result.model || '模型已就绪'}）` }
        : { state: 'fail', message: result.error || '连接失败' },
    };
  } catch (err) {
    probes.value = { ...probes.value, [id]: { state: 'fail', message: err.message } };
  } finally {
    testing.value = '';
  }
}

onMounted(() => providers.fetchProviders());
</script>

<template>
  <div class="settings">
    <header class="head">
      <h1>设置 · 模型通路</h1>
      <p class="muted">
        「Claude Code（本机）」用 OAuth 驱动技能。OpenAI 兼容通路也能跑同样的技能：
        后端会把 SKILL.md 作为系统提示注入，并把技能脚本作为工具在本地执行。
      </p>
    </header>

    <section class="list">
      <div v-for="p in providers.list" :key="p.id" class="provider-row">
        <div class="p-main">
          <span class="p-label">{{ p.label }}</span>
          <span class="p-kind" :data-builtin="p.builtin">
            {{ p.builtin ? '本机 · OAuth' : 'OpenAI 兼容' }}
          </span>
        </div>
        <div class="p-meta muted">
          <span v-if="p.model">模型 {{ p.model }}</span>
          <span v-if="!p.builtin">· {{ p.hasApiKey ? '已配置密钥' : '未配置密钥' }}</span>
        </div>
        <div v-if="probes[p.id]" class="probe" :data-state="probes[p.id].state">
          {{ probes[p.id].message }}
        </div>

        <div class="actions">
          <button
            v-if="!p.builtin"
            class="btn-ghost"
            :disabled="testing === p.id"
            @click="test(p.id)"
          >
            {{ testing === p.id ? '测试中…' : '测试连接' }}
          </button>
          <button v-if="!p.builtin" class="btn-ghost del" @click="remove(p.id)">移除</button>
          <span v-if="p.builtin" class="lock muted">内置 · 不可移除</span>
        </div>
      </div>
    </section>

    <section class="form-wrap">
      <ProviderForm />
    </section>
  </div>
</template>

<style scoped>
.settings {
  flex: 1;
  overflow-y: auto;
  padding: 32px 24px 40px;
}
.head,
.list,
.form-wrap {
  max-width: 720px;
  margin: 0 auto;
}
.head h1 {
  margin: 0;
  font-size: 26px;
  font-weight: 600;
}
.head .muted {
  margin: 6px 0 20px;
}
.list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 24px;
}
.provider-row {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: 4px 12px;
  padding: 14px 16px;
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}
.p-main {
  display: flex;
  align-items: center;
  gap: 10px;
}
.p-label {
  font-weight: 600;
}
.p-kind {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  color: var(--text-muted);
}
.p-kind[data-builtin='true'] {
  background: var(--accent-dim);
  color: var(--accent-strong);
}
.p-meta {
  grid-column: 1;
  font-size: 12px;
}
.actions {
  grid-column: 2;
  grid-row: 1 / span 2;
  align-self: center;
  display: flex;
  align-items: center;
  gap: 8px;
}
.lock {
  font-size: 12px;
}
.probe {
  grid-column: 1 / -1;
  font-size: 12px;
  margin-top: 4px;
  word-break: break-word;
}
.probe[data-state='ok'] {
  color: var(--accent-strong, #81c995);
}
.probe[data-state='fail'] {
  color: var(--danger);
}
.probe[data-state='testing'] {
  color: var(--text-muted);
}
</style>
