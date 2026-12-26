<script setup>
import { ref, watch } from 'vue';
import { useAgentStore } from '../../stores/agent.js';
import { counters, readMetrics, readSetting, writeSetting } from '../../utils/preferences.js';
import { recoveryRecords, validateBackup } from '../../engine/records.js';
import { decryptBackup, encryptBackup, newCode, syncRequest } from '../../engine/vault.js';
import { getApiBase, isStaticPagesWithoutBackend, workspaceKey } from '../../utils/api.js';

import { jobs, entries, notebookReady, restorePages, validatePages, wipePages } from '../../engine/notebook.js';
async function backup() {
  await notebookReady;
  return {...await store.exportAppBackup(), notebook:validatePages(entries.value)};
}
const store = useAgentStore();
const chosen = ref(null);
const password = ref('');
const code = ref('');
const revision = ref(0);
const status = ref('');
const pending = ref(false);
const metrics = ref(readSetting('suanmin_metrics_consent') === '1');
const counts = ref(readMetrics());
const labels = ['访问','查看示例','排盘','保存档案','提问','查出处','生成报告','分享','异常','跨日回访'];
const showSync = !isStaticPagesWithoutBackend() && (store.deviceMode || store.health?.sync_enabled);
watch(code, () => { revision.value = 0; }, {flush:'sync'});
function toggleMetrics() {
  writeSetting('suanmin_metrics_consent', metrics.value ? '1':'0');
  if (!metrics.value) { writeSetting('suanmin_metrics_v1',null); counts.value = {}; }
}
async function run(action) {
  pending.value = true;
  status.value = '处理中…';
  try { status.value = await action() || ''; }
  catch (err) { status.value = err.name === 'Error' ? err.message : '未完成，请检查文件、口令与服务连接。'; }
  finally { pending.value = false; }
}
async function download(encrypted, snapshot) {
  if (!encrypted && !confirm('明文备份可能包含生辰、对话、心情、手记和报告。确认导出到当前设备？')) return;
  const data = snapshot || await backup();
  const blob = encrypted ? await encryptBackup(data,password.value) : data;
  const url = URL.createObjectURL(new Blob([JSON.stringify(blob)],{type:'application/json'}));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'suanmin-' + Date.now() + (encrypted ? '.encrypted' : '') + '.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
  return '已生成备份文件。';
}
function readCached() {
  const snapshot = store.cachedBackup();
  return ['profiles', 'reports', 'conversations', 'moods'].some(k => snapshot?.[k]?.length);
}
function actOnCached(action) {
  const snapshot = store.cachedBackup();
  if (!snapshot) throw new Error('当前浏览器没有可用快照。');
  return action(snapshot);
}
async function restore(raw) {
  const {notebook:rawPages = [], ...data} = validateBackup(raw);
  const notebook = validatePages(rawPages);
  if (notebook.some(p => jobs.has(p.id))) throw new Error('请等待解读完成再恢复这份手记。');
  if (store.deviceMode && data.profiles.some(p=>p.use_true_solar_time || p.dst_adjust)) {
    throw new Error('备份含校时档案，请在完整服务模式导入以保留计算方式。');
  }
  const where = store.deviceMode ? '此浏览器' : '当前应用服务';
  if (!confirm('导入到' + where + '？共 ' + data.profiles.length + ' 份档案、' +
    data.reports.length + ' 份报告和 ' + data.conversations.length + ' 个对话。另有 ' + notebook.length + ' 条手记仅在本机恢复。相同编号的数据可能被覆盖。')) return;
  await store.importAppBackup(data);
  await restorePages(notebook);
  return '已恢复，请到对应档案或对话查看。';
}
async function restoreCached(raw) {
  const data = recoveryRecords(validateBackup(raw), await store.exportAppBackup());
  if (!['profiles', 'reports', 'conversations', 'moods'].some(key => data[key].length)) {
    return '服务端已有这些记录，无需恢复。';
  }
  return restore(data);
}
function uploadFile(event) {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file) return;
  run(async () => {
    if (file.size > 24*1024*1024) throw new Error('备份文件过大。');
    const json = JSON.parse(await file.text());
    return restore(json?.schema === 'suanmin_encrypted_v1' ? await decryptBackup(json,password.value) : json);
  });
}
async function remote(method) {
  const server = getApiBase() || location.origin;
  if (method === 'PUT') {
    if (!confirm('将加密快照保存到 ' + server + '？请单独保管同步码和口令。更新会替换上一个版本。')) return;
    const encrypted = await encryptBackup(await backup(),password.value);
    const result = await syncRequest(method,code.value,revision.value,encrypted);
    revision.value = result.version;
    return '已上传加密快照，版本 ' + result.version;
  }
  if (method === 'GET') {
    const data = await syncRequest(method, code.value);
    const decrypted = await decryptBackup(data.vault,password.value);
    const message = await restore(decrypted);
    if (message) revision.value = data.version;
    return message;
  }
  if (!confirm('从 ' + server + ' 删除这份远端加密快照？无法恢复。')) return;
  await syncRequest(method,code.value,revision.value);
  revision.value = 0;
  return '已删除远端加密快照。';
}
async function clearService() {
  if (store.deviceMode || store.busy || !confirm('删除此浏览器在当前服务的档案、报告、对话、推演记录和心情，并撤销分享链接？操作不可撤销。本机手记、独立同步快照、下载文件与其他存储模式不受影响。')) return;
  const res = await fetch('/api/app/personal-records', { method: 'DELETE', headers: { 'X-Confirm-Erase':'personal-records' } });
  if (!res.ok) throw new Error('服务未完成清除，请稍后重试。');
  for (const name of ['vault','chats','active_profile','natal_history','shares']) {
    writeSetting(workspaceKey('suanmin_' + name + '_v1'), null);
  }
  history.replaceState(null,'',location.pathname + '#start');
  location.reload();
}
async function clearLocal() {
  if (!confirm('清除此浏览器所有模式的本地记录、直连配置与密钥？保留应用服务地址和访客标识，服务端记录仍可重新载入。')) return;
  await wipePages(true);
  for (const storage of [localStorage, sessionStorage]) {
    for (const key of Object.keys(storage)) {
      if (key.startsWith('suanmin_') && !['suanmin_client_id_v1','suanmin_device_only','suanmin_api_base_v1'].includes(key)) storage.removeItem(key);
    }
  }
  history.replaceState(null,'',location.pathname + '#start');
  location.reload();
}
</script>
<template>
  <section class="data-panel">
    <h3>备份与隐私</h3>
    <p>备份包含档案、对话、收藏、报告、心情和手记。模型密钥与设备偏好不随备份导出。请单独保管口令，遗失后无法找回。</p>
    <fieldset :disabled="pending">
      <label>备份口令 <input type="password" autocomplete="new-password" v-model="password" placeholder="至少 10 个字符" /></label>
      <div class="row">
        <button class="btn-solid" @click="run(()=>download(true))">导出加密备份</button>
        <button class="btn-outline" @click="chosen.click()">导入备份</button>
        <button class="btn-outline" @click="run(()=>download(false))">导出明文 JSON</button>
        <input type="file" hidden ref="chosen" accept=".json" @change="uploadFile"/>
        <template v-if="!store.deviceMode && readCached()">
          <button class="btn-outline" @click="run(()=>actOnCached(restoreCached))">恢复浏览器快照</button>
          <button class="btn-outline" @click="run(()=>actOnCached(s=>download(true,s)))">导出浏览器快照</button>
        </template>
      </div>
      <details v-if="showSync">
        <summary>跨设备加密同步</summary>
        <p>仅手动同步。新设备需连接同一服务并输入同步码和口令。拥有同步码的人可以删除或覆盖快照。</p>
        <label>同步码 <input type="password" v-model.trim="code" autocomplete="off"/></label>
        <div class="row">
          <button class="btn-outline" @click="code=newCode()">生成同步码</button>
          <button class="btn-outline" v-if="code" @click="run(async()=>{ await navigator.clipboard.writeText(code); return '已复制同步码，请妥善保管。' })">复制同步码</button>
          <button class="btn-outline" @click="run(()=>remote('PUT'))">上传快照</button>
          <button class="btn-outline" @click="run(()=>remote('GET'))">下载并恢复</button>
          <button class="btn-outline" v-if="revision" @click="run(()=>remote('DELETE'))">删除远端快照</button>
        </div>
      </details>
    </fieldset>
    <p role="status">{{ status }}</p>
    <label><input type="checkbox" v-model="metrics" @change="toggleMetrics" /> 本机使用统计（关闭后清空，不上传）</label>
    <p v-if="metrics"><span v-for="(name,idx) in counters" :key="name">{{ labels[idx] }} {{ counts[name] || 0 }}　</span></p>
    <div class="row"><a href="./privacy/" target="_blank" rel="noopener">数据与隐私说明</a>
      <button v-if="!store.deviceMode" class="btn-outline" :disabled="pending || store.busy" @click="run(clearService)">删除当前服务中的个人记录</button>
      <button class="btn-outline" :disabled="pending || store.busy" @click="run(clearLocal)">清除浏览器中的记录</button>
    </div>
  </section>
</template>
<style scoped>
.data-panel{max-width:820px;padding:22px;background:var(--bg-surface);border:1px solid var(--border-hairline);border-radius:var(--radius-lg)}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:16px 0}
fieldset{min-width:0;margin:0;border:0;padding:0}
input[type=password]{background:var(--surface);border:1px solid var(--border-strong);padding:10px;border-radius:8px;font-size:16px;color:inherit;max-width:100%}
summary,.row a{cursor:pointer;color:var(--jade-700);padding:12px 0}
p{line-height:1.75}
</style>
