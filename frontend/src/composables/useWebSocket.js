// Single WebSocket client for the app. Connects (with auto-reconnect + heartbeat),
// dispatches incoming events into the Pinia stores, and exposes the semantic
// sends (turn / start-skill / set-provider). Instantiated once, shared everywhere.
import { useConnectionStore } from '../stores/connection.js';
import { useChatStore } from '../stores/chat.js';

const HEARTBEAT_MS = 25000;
const RECONNECT_MIN_MS = 800;
const RECONNECT_MAX_MS = 8000;

function resolveWsUrl() {
  const fromEnv = import.meta.env.VITE_WS_URL;
  if (fromEnv) return fromEnv;
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${window.location.host}/ws`;
}

function createClient() {
  const connection = useConnectionStore();
  const chat = useChatStore();

  let ws = null;
  let heartbeat = null;
  let reconnectTimer = null;
  let reconnectDelay = RECONNECT_MIN_MS;
  let closedByUser = false;
  let hasConnectedBefore = false;
  const outbox = []; // messages queued while disconnected

  function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(obj));
    } else {
      outbox.push(obj);
    }
  }

  function flushOutbox() {
    while (outbox.length && ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(outbox.shift()));
    }
  }

  // Every chat-scoped event carries the chat that owns it. Never fall back to
  // "whatever is on screen" — the user may have navigated away mid-turn.
  function dispatch(msg) {
    const chatId = msg.chatId;

    // A deleted chat's child can still flush a trailing event. Dropping it here
    // stops `messagesFor()` from resurrecting an orphan message bucket.
    if (chatId && !chat.sessions.some((s) => s.id === chatId)) return;

    switch (msg.type) {
      case 'session':
        connection.setSession(msg);
        break;
      case 'status':
        chat.setStatus(msg.phase, chatId);
        if (msg.phase === 'thinking' || msg.phase === 'reconnecting') chat.setBusy(true, chatId);
        break;
      case 'assistant_delta':
        connection.clearRateLimit();
        chat.appendDelta(msg.text, chatId);
        break;
      case 'tool_use':
        chat.addToolUse(msg, chatId);
        break;
      case 'tool_result':
        chat.resolveTool(msg, chatId);
        break;
      case 'assistant_done':
        // Finalization is driven by turn_result; nothing to do here.
        break;
      case 'aborted':
        // Always followed by turn_result, which clears busy and records the cost.
        chat.markAborted(chatId);
        break;
      case 'turn_result':
        chat.finishTurn({ costUsd: msg.costUsd, numTurns: msg.numTurns }, chatId);
        break;
      case 'rate_limit':
        connection.setRateLimit({ status: msg.status, resetsAt: msg.resetsAt });
        chat.setBusy(false, chatId);
        break;
      case 'error':
        chat.addErrorMessage(msg.message, chatId);
        break;
      case 'pong':
        break;
      default:
        // eslint-disable-next-line no-console
        console.warn('[ws] unhandled message type:', msg.type);
        break;
    }
  }

  function startHeartbeat() {
    stopHeartbeat();
    heartbeat = setInterval(() => send({ type: 'ping' }), HEARTBEAT_MS);
  }
  function stopHeartbeat() {
    if (heartbeat) clearInterval(heartbeat);
    heartbeat = null;
  }

  function scheduleReconnect() {
    if (closedByUser || reconnectTimer) return;
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connect();
    }, reconnectDelay);
    reconnectDelay = Math.min(reconnectDelay * 1.7, RECONNECT_MAX_MS);
  }

  function connect() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;
    connection.setStatus('connecting');
    try {
      ws = new WebSocket(resolveWsUrl());
    } catch (err) {
      // eslint-disable-next-line no-console
      console.error('[ws] failed to construct WebSocket:', err);
      connection.setStatus('disconnected');
      scheduleReconnect();
      return;
    }
    ws.onopen = () => {
      connection.setStatus('connected');
      reconnectDelay = RECONNECT_MIN_MS;
      // The backend keeps its `claude` children per connection, so a reconnect has
      // dropped every chat's context. The transcripts remain, the model's memory
      // does not — say so rather than let the next reply quietly lose the thread.
      if (hasConnectedBefore) chat.noteContextReset();
      hasConnectedBefore = true;
      flushOutbox();
      startHeartbeat();
    };
    ws.onmessage = (evt) => {
      let msg;
      try {
        msg = JSON.parse(evt.data);
      } catch (err) {
        // eslint-disable-next-line no-console
        console.warn('[ws] dropped unparsable frame:', String(evt.data).slice(0, 200), err);
        return;
      }
      dispatch(msg);
    };
    ws.onclose = () => {
      stopHeartbeat();
      connection.setStatus('disconnected');
      // A turn was in flight: tell the user instead of spinning forever with a
      // permanently disabled composer.
      chat.failInFlightTurns('连接已断开，请重试。');
      scheduleReconnect();
    };
    ws.onerror = () => {
      try {
        ws.close(); // triggers onclose, which surfaces the failure
      } catch (err) {
        // eslint-disable-next-line no-console
        console.warn('[ws] close after error failed:', err);
      }
    };
  }

  return {
    connect,

    // --- semantic sends ----------------------------------------------------
    // Each send binds to the chat that owns it at call time, so a later navigation
    // cannot re-route the turn or its events.
    /**
     * @param {{uploadIds?: string[], attachments?: object[]}} [files]
     *   `uploadIds` are the opaque ids the backend handed back; it resolves them
     *   to paths itself. `attachments` is display metadata for the bubble only.
     */
    sendTurn(text, chatId = chat.activeSessionId, files = {}) {
      const t = (text || '').trim();
      const uploadIds = files.uploadIds || [];
      // An attachments-only message is a real message (a photo with no question).
      if ((!t && uploadIds.length === 0) || !chatId) return;
      chat.addUserMessage(t, chatId, files.attachments || []);
      chat.setBusy(true, chatId);
      chat.setStatus('thinking', chatId);
      send({ type: 'user_turn', chatId, text: t, uploadIds });
    },

    startSkill({ skill, initialText = '', providerId = 'claude-cli', chatId = chat.activeSessionId }) {
      if (!chatId) return;
      const t = (initialText || '').trim();
      if (t) chat.addUserMessage(t, chatId);
      chat.setBusy(true, chatId);
      chat.setStatus('thinking', chatId);
      send({ type: 'start_skill', chatId, skill, initialText: t, providerId });
    },

    /**
     * Interrupt the in-flight turn on `chatId`. The backend session — and the
     * context it holds — survives, so the conversation can simply continue.
     */
    stopTurn(chatId = chat.activeSessionId) {
      if (!chatId || !chat.isBusy(chatId)) return;
      chat.setStatus('stopping', chatId);
      send({ type: 'stop_turn', chatId });
    },

    /** Release the backend child that belongs to a deleted chat. */
    closeChat(chatId) {
      if (chatId) send({ type: 'close_chat', chatId });
    },

    setProvider(providerId) {
      send({ type: 'set_provider', providerId: providerId || 'claude-cli' });
    },
  };
}

let client = null;
export function useWebSocket() {
  if (!client) client = createClient();
  return client;
}
