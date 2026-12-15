const schema = 'suanmin_encrypted_v1';
const max = 16 * 1024 * 1024;
const encoder = new TextEncoder();

function encode(bytes) {
  const parts = [];
  for (let start = 0; start < bytes.length; start += 8192)
    parts.push(String.fromCharCode(...bytes.subarray(start,start+8192)));
  return btoa(parts.join(''));
}
function decode(value) {
  if (typeof value !== 'string' || value.length > max * 1.34) throw new Error('备份文件格式不正确。');
  return Uint8Array.from(atob(value), x => x.charCodeAt(0));
}
async function derive(password, salt) {
  if (!globalThis.crypto?.subtle) throw new Error('请使用 HTTPS 或本机页面打开加密功能。');
  if (password.trim().length < 10) throw new Error('请设置至少 10 个字符的独立备份口令。');
  const raw = await crypto.subtle.importKey('raw', encoder.encode(password), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',iterations:600000,salt}, raw,
    {name:'AES-GCM',length:256}, false, ['encrypt','decrypt']);
}

export function newCode() {
  return encode(crypto.getRandomValues(new Uint8Array(32))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/, '');
}

export async function encryptBackup(data, password) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plain = encoder.encode(JSON.stringify(data));
  if (plain.length > max - 16) throw new Error('备份超过 16 MiB，请先导出本地 JSON。');
  const key = await derive(password, salt);
  const encrypted = await crypto.subtle.encrypt({name:'AES-GCM',iv}, key, plain);
  return {schema, salt:encode(salt), iv:encode(iv), ciphertext:encode(new Uint8Array(encrypted))};
}

export async function decryptBackup(blob, password) {
  if (blob?.schema !== schema) throw new Error('无法识别加密版本。');
  try {
    const iv = decode(blob.iv);
    const salt = decode(blob.salt);
    const bytes = decode(blob.ciphertext);
    if (iv.length !== 12 || salt.length !== 16 || bytes.length > max) throw new Error();
    const key = await derive(password, salt);
    const plain = await crypto.subtle.decrypt({name:'AES-GCM',iv}, key, bytes);
    return JSON.parse(new TextDecoder().decode(plain));
  } catch { throw new Error('无法解密，请核对口令和文件。'); }
}

export async function syncRequest(method, code, version, vault) {
  if (!globalThis.isSecureContext) throw new Error('同步需要 HTTPS 或本机环境。');
  if (!/^[A-Za-z0-9_-]{43}$/.test(code)) throw new Error('请先生成或粘贴 43 位同步码。');
  const res = await fetch('/api/sync/vault' + (method === 'DELETE' ? '?version=' + version : ''), {
    method, signal:AbortSignal.timeout(30000), cache:'no-store', redirect:'error',
    headers:{ 'X-Sync-Key':code, 'Content-Type':'application/json' },
    body:method === 'PUT' ? JSON.stringify({version,vault}) : undefined,
  });
  if (res.status === 409) throw new Error('远端版本已变化，请先下载并核对再更新。');
  if (res.status === 404) throw new Error('同步码无对应备份，或服务未开启同步。');
  if (!res.ok) throw new Error('操作未完成，请检查服务和备份大小。');
  return res.json();
}
