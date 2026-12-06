// Chat ids are minted in the browser, but the server turns one into a directory name
// (`<uploadsDir>/<chatId>/`). It validates them itself — see `assertSafeChatId` in
// backend/src/uploads.js — and this regex is a deliberate mirror of that one. Keep the
// two in step: an id this side accepts but the server rejects is a silent upload
// failure with no obvious cause.
const SAFE_CHAT_ID = /^[\w-]{1,128}$/;

/** @returns {boolean} true if the backend will accept `value` as a chat id. */
export function isSafeChatId(value) {
  return typeof value === 'string' && SAFE_CHAT_ID.test(value);
}

/**
 * A fresh chat id. `crypto.randomUUID()` is hyphen-and-hex only, so it satisfies
 * SAFE_CHAT_ID. The fallback must too — hence `Math.floor`, without which
 * `Math.random()` contributes a `.` and the server would reject the id.
 */
export function newChatId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `id-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
}
