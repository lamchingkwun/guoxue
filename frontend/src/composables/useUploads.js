// Attachment list for one composer. Uploads the bytes, keeps only the opaque ids
// the backend hands back — the browser never sees (or sends) a server path.
import { ref, computed } from 'vue';
import { validateFile } from '../utils/uploadRules.js';

const API = import.meta.env.VITE_API_URL || '/api';

export function useUploads(getChatId) {
  // { localId, name, bytes, status: 'uploading'|'done'|'error', id?, kind?, error? }
  const items = ref([]);
  const error = ref('');

  const uploading = computed(() => items.value.some((i) => i.status === 'uploading'));
  const readyIds = computed(() =>
    items.value.filter((i) => i.status === 'done' && i.id).map((i) => i.id),
  );

  function localId() {
    return typeof crypto !== 'undefined' && crypto.randomUUID
      ? crypto.randomUUID()
      : `u-${Date.now()}-${Math.random()}`;
  }

  function patch(key, changes) {
    items.value = items.value.map((i) => (i.localId === key ? { ...i, ...changes } : i));
  }

  async function uploadOne(file) {
    const chatId = getChatId();
    if (!chatId) {
      error.value = '请先进入一个对话再上传文件。';
      return;
    }

    const invalid = validateFile(file, items.value.length);
    if (invalid) {
      error.value = invalid;
      return;
    }

    const key = localId();
    items.value = [...items.value, { localId: key, name: file.name, bytes: file.size, status: 'uploading' }];

    try {
      const url = `${API}/upload?chatId=${encodeURIComponent(chatId)}&name=${encodeURIComponent(file.name)}`;
      const res = await fetch(url, {
        method: 'POST',
        // Raw bytes — the backend has no multipart parser (and needs none).
        headers: { 'content-type': 'application/octet-stream' },
        body: file,
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
      patch(key, { status: 'done', id: body.id, kind: body.kind, bytes: body.bytes });
    } catch (err) {
      // Keep the chip so the failure is visible; don't silently drop the file.
      patch(key, { status: 'error', error: err.message });
      error.value = `「${file.name}」上传失败：${err.message}`;
    }
  }

  async function pick(fileList) {
    error.value = '';
    for (const file of Array.from(fileList || [])) {
      // Sequential: `items.length` gates the count, so parallel uploads would
      // race past MAX_ATTACHMENTS.
      // eslint-disable-next-line no-await-in-loop
      await uploadOne(file);
    }
  }

  function remove(key) {
    items.value = items.value.filter((i) => i.localId !== key);
    error.value = '';
  }

  function clear() {
    items.value = [];
    error.value = '';
  }

  return { items, error, uploading, readyIds, pick, remove, clear };
}
