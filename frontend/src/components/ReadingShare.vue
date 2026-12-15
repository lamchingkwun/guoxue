<script setup>
import { ref, computed, watch } from 'vue';
import { readingText, meanings, languageCodes, elements } from '../utils/reading.js';
import { countEvent, readSetting, writeSetting } from '../utils/preferences.js';
import { deviceOnly, workspaceKey } from '../utils/api.js';

const props = defineProps({ element: String, language: { type: String, default: 'zh-CN' } });
const i = computed(() => Math.max(0, languageCodes.indexOf(props.language)));
const t = (...values) => values[i.value];
const dialog = ref(null);
const topic = ref('day');
const url = ref('');
const qr = ref('');
const notice = ref('');
const busy = ref(false);
const key = workspaceKey('suanmin_shares_v1');
const saved = ref([]);
try { saved.value = JSON.parse(readSetting(key, '[]')).filter(x => Date.parse(x.expires_at) > Date.now()); } catch { /* empty */ }
const copy = computed(() => readingText(props.element,topic.value,i.value));
const title = computed(() => props.element + '  ·  ' + meanings[props.element][i.value]);
watch([topic, () => props.element], () => { url.value = ''; qr.value = ''; notice.value = ''; });
async function generate() {
  busy.value = true;
  try {
    const next = new URL(location.pathname, location.origin);
    if (!deviceOnly()) {
      const res = await fetch('/api/shares', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({element:props.element,topic:topic.value}),signal:AbortSignal.timeout(10000)});
      if (!res.ok) throw new Error();
      const data = await res.json();
      saved.value.unshift({id:data.id, expires_at:data.expires_at,element:props.element});
      if (!writeSetting(key,JSON.stringify(saved.value))) notice.value = t('请在关闭窗口前撤销链接。','請在關閉視窗前撤銷連結。','Revoke before leaving this page.');
      next.hash = 'share/' + data.id;
    } else next.hash = 'card/' + elements.indexOf(props.element) + '/' + topic.value;
    url.value = next.href;
    const QR = await import('qrcode');
    qr.value = await QR.default.toDataURL(url.value,{margin:2,width:160});
    countEvent('share');
  } catch { notice.value = t('生成失败，可下载图片。','生成失敗，可下載圖片。','Could not generate a link. Save an image instead.'); }
  finally { busy.value = false; }
}
async function revoke(id) {
  try {
    const response = await fetch('/api/shares/' + encodeURIComponent(id),{method:'DELETE'});
    if (!response.ok && response.status !== 404) throw new Error();
    saved.value = saved.value.filter(x=>x.id !== id);
    writeSetting(key, JSON.stringify(saved.value));
    if (url.value.endsWith('/' + id)) { url.value = ''; qr.value = ''; }
    notice.value = t('链接已撤销。','連結已撤銷。','Link revoked.');
  } catch { notice.value = t('撤销失败，请重试。','撤銷失敗，請重試。','Unable to revoke. Retry.'); }
}
async function copyLink() {
  try { await navigator.clipboard.writeText(url.value); notice.value = t('已复制','已複製','Copied'); }
  catch { notice.value = t('请选中链接复制。','請選中連結複製。','Select and copy the link.'); }
}
function download() {
  const c = document.createElement('canvas');
  c.width = 1000; c.height = 1060;
  const g = c.getContext('2d');
  g.fillStyle = '#103f39'; g.fillRect(0,0,1000,1060);
  g.strokeStyle = '#b1a37b'; g.strokeRect(48,48,904,964);
  g.fillStyle = '#e9cf9a'; g.font = '34px Georgia'; g.fillText(t('天枢阁','天樞閣','Tianshu Pavilion') + '   /   ' + t('四柱随记','四柱隨記','Four Pillars'),115,164);
  g.font = '78px serif'; g.fillText(title.value,115,336);
  g.font = '42px sans-serif'; g.fillStyle = '#fffcef';
  let line = '', y = 490;
  for (const word of copy.value.split(i.value===2 ? /(?<= )/ : '')) {
    if (g.measureText(line + word).width > 760) { g.fillText(line,115,y); line=''; y+=72; }
    line+=word;
  }
  g.fillText(line,115,y);
  g.font = '28px sans-serif'; g.fillStyle = '#c9d7cc';
  g.fillText(t('传统文化研习 · 仅供反思','傳統文化研習 · 僅供反思','For reflection, not prediction'),115,915);
  const a = document.createElement('a');
  a.download='suanmin-card.png'; a.href=c.toDataURL(); a.click();
  countEvent('share');
}
</script>
<template>
  <button v-if="elements.includes(element)" type="button" class="share-trigger" @click="dialog.showModal()">{{ t('分享卡片','分享卡片','Share card') }}</button>
  <dialog ref="dialog" aria-labelledby="share-heading" class="share-sheet">
    <header><h2 id="share-heading">{{ t('分享预览','分享預覽','Share preview') }}</h2><button @click="dialog.close()">{{ t('关闭','關閉','Close') }}</button></header>
    <select v-model="topic" :disabled="busy" aria-label="Card type"><option value="day">{{ t('反思问题','反思問題','Reflection') }}</option><option value="study">{{ t('学习笔记','學習筆記','Study note') }}</option></select>
    <section><h2>{{ title }}</h2>{{ copy }}</section>
    <p>{{ deviceOnly() ? t('链接只含五行与主题，无法撤销。','連結只含五行與主題，無法撤銷。','Only the element and topic are shared. Static links cannot be revoked.') : t('仅发布五行和主题，链接七天后失效。','僅發布五行和主題，連結七天後失效。','Only the element and topic will be published for seven days.') }}</p>
    <button @click="download">{{ t('下载图片','下載圖片','Save image') }}</button>
    <button v-if="!url" :disabled="busy" @click="generate">{{ t('生成链接和二维码','產生連結和二維碼','Create link and QR') }}</button>
    <template v-else>
      <button @click="copyLink">{{ t('复制链接','複製連結','Copy link') }}</button>
      <input readonly :value="url" aria-label="Share link" @focus="$event.target.select()" />
      <img v-if="qr" :src="qr" alt="QR" />
    </template>
    <p role="status">{{ notice }}</p>
    <div v-for="item in saved" :key="item.id">{{ item.element }} · {{ item.expires_at?.slice(0,10) }} <button @click="revoke(item.id)">{{ t('撤销链接','撤銷連結','Revoke') }}</button></div>
  </dialog>
</template>
<style scoped>
.share-sheet {width:min(420px,92vw);border:0;background:var(--surface);color:var(--ink-900);padding:24px;border-radius:18px;max-height:85dvh}
.share-sheet::backdrop {background:#07272091}
.share-sheet header {display:flex;align-items:center;justify-content:space-between}
.share-sheet section {margin:16px 0;padding:24px;background:#103f39;color:#fffcef;font:18px/1.65 var(--font-serif);border-radius:12px}
.share-sheet h2 {font:600 22px var(--font-serif);margin:0 0 12px}
.share-sheet img,.share-sheet input {display:block;margin:12px auto}
.share-sheet input {width:100%}
.share-sheet button,.share-trigger,.share-sheet select {min-height:44px;border:1px solid var(--border-strong);border-radius:9px;background:transparent;color:inherit;padding:0 12px;cursor:pointer}
.share-sheet button + button {margin-left:8px}
</style>
