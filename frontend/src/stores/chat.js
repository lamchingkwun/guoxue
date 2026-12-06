import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import { newChatId, isSafeChatId } from '../utils/chatId.js';

const DEFAULT_TITLE = '新对话';
const TITLE_MAX = 60;
const AUTO_TITLE_MAX = 24;

// Chat state. Each message is { id, role, blocks, streaming, isError }.
// A block is either { type:'text', text } or
// { type:'tool', toolUseId, name, input, status:'running'|'done'|'error', preview }.
export const useChatStore = defineStore('chat', () => {
  const sessions = ref([]); // { id, title, skill, providerId, createdAt }
  const activeSessionId = ref(null);
  const messagesBySession = ref({}); // id -> message[]
  // Keyed by session id, never global: a turn keeps streaming into its own chat
  // after the user navigates away, and must not touch whichever chat is on screen.
  const busyBySession = ref({}); // id -> true
  const phaseBySession = ref({}); // id -> 'thinking' | 'reconnecting' | ''
  const turnBySession = ref({}); // id -> { costUsd, numTurns }
  const selectedToolUseId = ref(null); // tool block shown in the detail panel

  const busy = computed(() => Boolean(busyBySession.value[activeSessionId.value]));
  const statusPhase = computed(() => phaseBySession.value[activeSessionId.value] || '');
  const lastTurn = computed(() => turnBySession.value[activeSessionId.value] || null);

  function isBusy(id) {
    return Boolean(busyBySession.value[id]);
  }

  const activeMessages = computed(() =>
    activeSessionId.value ? messagesBySession.value[activeSessionId.value] || [] : [],
  );
  const activeSession = computed(() =>
    sessions.value.find((s) => s.id === activeSessionId.value) || null,
  );

  const uid = newChatId;

  /**
   * `id` lets a caller ADOPT an id it already minted. The home page needs this: its
   * composer must be able to attach a file before any chat exists, and an upload has
   * to be filed under the chat that will own it. A supplied id is used only if it is
   * well-formed (the server will reject anything else) and not already taken.
   */
  function newSession({
    title = DEFAULT_TITLE,
    skill = null,
    providerId = 'claude-cli',
    pendingQuestion = '',
    id: requestedId = '',
  } = {}) {
    const canAdopt =
      isSafeChatId(requestedId) && !sessions.value.some((s) => s.id === requestedId);
    const id = canAdopt ? requestedId : uid();
    // `pendingQuestion` seeds the tarot draw stage; it is not a sent turn.
    sessions.value.unshift({
      id,
      title,
      skill,
      providerId,
      pendingQuestion,
      createdAt: Date.now(),
    });
    messagesBySession.value[id] = [];
    activeSessionId.value = id;
    selectedToolUseId.value = null;
    return id;
  }

  function setActive(id) {
    activeSessionId.value = id;
    selectedToolUseId.value = null; // the panel must not leak across sessions
  }

  function selectTool(toolUseId) {
    selectedToolUseId.value = toolUseId;
  }

  function clearToolSelection() {
    selectedToolUseId.value = null;
  }

  function renameSession(id, title) {
    const next = (title || '').trim();
    if (!next) return false; // empty/whitespace → caller keeps the old title
    const session = sessions.value.find((s) => s.id === id);
    if (!session) return false;
    session.title = next.slice(0, TITLE_MAX);
    return true;
  }

  /**
   * Remove a session and its messages.
   * @returns {string|null} the id that should become active next, so the caller
   *   can route. Deleting a non-active session leaves the active one untouched.
   */
  function deleteSession(id) {
    const idx = sessions.value.findIndex((s) => s.id === id);
    if (idx === -1) return activeSessionId.value;

    sessions.value.splice(idx, 1);

    if (messagesBySession.value[id]) {
      const next = { ...messagesBySession.value };
      delete next[id];
      messagesBySession.value = next;
    }
    setBusy(false, id);
    setStatus('', id);
    if (turnBySession.value[id]) {
      const next = { ...turnBySession.value };
      delete next[id];
      turnBySession.value = next;
    }

    if (activeSessionId.value === id) {
      // Prefer the session that slid into this slot, else the one above it.
      const neighbour = sessions.value[idx] || sessions.value[idx - 1] || null;
      activeSessionId.value = neighbour ? neighbour.id : null;
      selectedToolUseId.value = null;
    }
    return activeSessionId.value;
  }

  function messagesFor(id) {
    if (!messagesBySession.value[id]) messagesBySession.value[id] = [];
    return messagesBySession.value[id];
  }

  // Only ever overwrites the placeholder, so a user-set title is never clobbered.
  function setTitleIfDefault(id, text) {
    const s = sessions.value.find((x) => x.id === id);
    if (s && s.title === DEFAULT_TITLE && text) {
      s.title = text.slice(0, AUTO_TITLE_MAX);
    }
  }

  // `attachments` is display metadata only ({name, kind, bytes}) — never a path.
  function addUserMessage(text, sessionId = activeSessionId.value, attachments = []) {
    if (!sessionId) return;
    if (!messagesBySession.value[sessionId]) messagesBySession.value[sessionId] = [];
    messagesFor(sessionId).push({
      id: uid(),
      role: 'user',
      blocks: text ? [{ type: 'text', text }] : [],
      attachments,
      streaming: false,
    });
    // An attachments-only turn still deserves a title.
    setTitleIfDefault(sessionId, text || attachments[0]?.name || '');
  }

  // Return the current streaming assistant message, creating one if needed.
  function ensureAssistant(sessionId = activeSessionId.value) {
    if (!sessionId) return null;
    const msgs = messagesFor(sessionId);
    const last = msgs[msgs.length - 1];
    if (last && last.role === 'assistant' && last.streaming) return last;
    const msg = {
      id: uid(),
      role: 'assistant',
      blocks: [],
      streaming: true,
      isError: false,
      aborted: false,
    };
    msgs.push(msg);
    return msg;
  }

  function appendDelta(text, sessionId = activeSessionId.value) {
    const msg = ensureAssistant(sessionId);
    if (!msg) return;
    const last = msg.blocks[msg.blocks.length - 1];
    if (last && last.type === 'text') last.text += text;
    else msg.blocks.push({ type: 'text', text });
  }

  function addToolUse({ id, name, input }, sessionId = activeSessionId.value) {
    const msg = ensureAssistant(sessionId);
    if (!msg) return;
    msg.blocks.push({
      type: 'tool',
      toolUseId: id,
      name,
      input: input || {},
      status: 'running',
      preview: '',
    });
  }

  // Mutates the block in place; the detail panel resolves blocks by id (never a
  // snapshot) so a late `detail` shows up without a re-click.
  function resolveTool(
    { toolUseId, isError, preview, detail, truncated },
    sessionId = activeSessionId.value,
  ) {
    const msgs = messagesFor(sessionId);
    for (let i = msgs.length - 1; i >= 0; i -= 1) {
      const block = msgs[i].blocks.find(
        (b) => b.type === 'tool' && b.toolUseId === toolUseId && b.status === 'running',
      );
      if (block) {
        block.status = isError ? 'error' : 'done';
        block.preview = preview || '';
        if (detail !== undefined) block.detail = detail; // older backends omit it
        block.truncated = Boolean(truncated);
        return;
      }
    }
    // No running block matched: the pill would spin forever. Make it visible.
    // eslint-disable-next-line no-console
    console.warn(`[chat] tool_result for unknown toolUseId ${toolUseId} in session ${sessionId}`);
  }

  function addErrorMessage(message, sessionId = activeSessionId.value) {
    if (!sessionId) return;
    const msg = ensureAssistant(sessionId);
    if (msg) {
      msg.streaming = false;
      msg.isError = true;
      msg.blocks.push({ type: 'text', text: `⚠️ ${message}` });
    }
    setBusy(false, sessionId);
    setStatus('', sessionId);
  }

  /**
   * The user stopped the turn. Keep everything that already streamed in and mark
   * it cancelled — this is not an error, so it must not render as one.
   */
  function markAborted(sessionId = activeSessionId.value) {
    if (!sessionId) return;
    const msgs = messagesFor(sessionId);
    const last = msgs[msgs.length - 1];
    // No assistant message yet (stopped before the first delta) → nothing to mark;
    // the `done` that follows still clears busy.
    if (last && last.role === 'assistant') {
      last.streaming = false;
      last.aborted = true;
    }
    setBusy(false, sessionId);
    setStatus('', sessionId);
  }

  function finishTurn({ costUsd, numTurns } = {}, sessionId = activeSessionId.value) {
    if (!sessionId) return;
    const msgs = messagesFor(sessionId);
    const last = msgs[msgs.length - 1];
    if (last && last.role === 'assistant') last.streaming = false;
    setBusy(false, sessionId);
    setStatus('', sessionId);
    turnBySession.value = { ...turnBySession.value, [sessionId]: { costUsd, numTurns } };
  }

  function setBusy(value, sessionId = activeSessionId.value) {
    if (!sessionId) return;
    const next = { ...busyBySession.value };
    if (value) next[sessionId] = true;
    else delete next[sessionId];
    busyBySession.value = next;
  }

  function setStatus(phase, sessionId = activeSessionId.value) {
    if (!sessionId) return;
    const next = { ...phaseBySession.value };
    if (phase) next[sessionId] = phase;
    else delete next[sessionId];
    phaseBySession.value = next;
  }

  /** The socket dropped: every streaming turn is dead. Say so, don't hang. */
  function failInFlightTurns(message) {
    // Object.keys snapshots before addErrorMessage reassigns busyBySession.
    for (const sessionId of Object.keys(busyBySession.value)) {
      addErrorMessage(message, sessionId);
    }
  }

  /**
   * A reconnect gave every chat a fresh backend child. Transcripts survived; the
   * model's memory did not. Tell each chat that already has history.
   */
  function noteContextReset() {
    for (const session of sessions.value) {
      const msgs = messagesBySession.value[session.id];
      if (!msgs || msgs.length === 0) continue;
      // A chat that was mid-turn already got "连接已断开" from failInFlightTurns;
      // don't stack a second bubble on top of it.
      if (msgs[msgs.length - 1]?.isError) continue;
      msgs.push({
        id: uid(),
        role: 'assistant',
        blocks: [{ type: 'text', text: '⚠️ 连接已重建，此前的对话上下文已重置。若需接续，请简要重述背景。' }],
        streaming: false,
        isError: true,
      });
    }
  }

  return {
    sessions,
    activeSessionId,
    messagesBySession,
    busy,
    statusPhase,
    lastTurn,
    isBusy,
    failInFlightTurns,
    noteContextReset,
    selectedToolUseId,
    activeMessages,
    activeSession,
    newSession,
    setActive,
    renameSession,
    deleteSession,
    selectTool,
    clearToolSelection,
    addUserMessage,
    ensureAssistant,
    appendDelta,
    addToolUse,
    resolveTool,
    addErrorMessage,
    markAborted,
    finishTurn,
    setBusy,
    setStatus,
  };
});
