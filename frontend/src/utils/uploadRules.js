// Upload rules, framework-free so they can be unit-tested without Vite.
//
// These mirror the backend allowlist in backend/src/uploads.js. Checking here is
// a COURTESY — it turns a mistake into instant feedback instead of a round-trip.
// It is never the defence: the backend re-validates extension, size, and magic
// bytes, because anything the browser enforces can be bypassed.

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024; // 10 MB
export const MAX_ATTACHMENTS = 5;

export const ACCEPT_EXTENSIONS = [
  '.png', '.jpg', '.jpeg', '.webp', '.gif',
  '.txt', '.md', '.json', '.csv', '.pdf',
];
export const ACCEPT_ATTR = ACCEPT_EXTENSIONS.join(',');

/** Human size, e.g. "1.2 MB". */
export function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

/** The lowercased extension of a filename, including the dot ('' when there is none). */
export function extensionOf(filename) {
  const name = String(filename || '');
  const dot = name.lastIndexOf('.');
  return dot <= 0 ? '' : name.slice(dot).toLowerCase();
}

/**
 * @returns {string} an error message, or '' when the file is acceptable.
 */
export function validateFile(file, currentCount = 0) {
  if (currentCount >= MAX_ATTACHMENTS) return `最多只能上传 ${MAX_ATTACHMENTS} 个文件。`;
  if (!file || !file.size) return '文件为空。';
  if (file.size > MAX_UPLOAD_BYTES) {
    return `「${file.name}」过大（上限 ${formatBytes(MAX_UPLOAD_BYTES)}）。`;
  }
  const ext = extensionOf(file.name);
  if (!ACCEPT_EXTENSIONS.includes(ext)) {
    return `不支持的文件类型：${ext || '(无扩展名)'}。`;
  }
  return '';
}
