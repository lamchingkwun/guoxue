// Shared "start a conversation" actions used by the home, skills, and chat views.
import { useRouter } from 'vue-router';
import { useChatStore } from '../stores/chat.js';
import { useProvidersStore } from '../stores/providers.js';
import { useWebSocket } from './useWebSocket.js';

const TAROT_SKILL = 'tarot-astrology';

export function useConversation() {
  const router = useRouter();
  const chat = useChatStore();
  const providers = useProvidersStore();
  const ws = useWebSocket();

  /** Open a fresh, empty chat (no skill). */
  function startNewChat() {
    const id = chat.newSession({ providerId: providers.activeId });
    router.push(`/chat/${id}`);
  }

  /**
   * Open a chat and send `text` as a plain turn — the model picks the skill.
   *
   * `chatId` adopts an id the caller already minted (the home composer mints one so it
   * can accept attachments before the chat exists); `uploadIds` are the opaque ids the
   * backend handed back for those attachments, and `attachments` is the bubble's
   * display metadata. A turn may be attachments-only — a photo is a real question.
   */
  function startChat(initialText = '', { chatId = '', uploadIds = [], attachments = [] } = {}) {
    const id = chat.newSession({ providerId: providers.activeId, id: chatId });
    router.push(`/chat/${id}`);
    const text = (initialText || '').trim();
    if (text || uploadIds.length > 0) ws.sendTurn(text, id, { uploadIds, attachments });
    return id;
  }

  /** Open a new chat that explicitly invokes `skill`, optionally seeding text. */
  function startSkill(skill, initialText = '', title) {
    const id = chat.newSession({
      title: title || initialText || skill,
      skill,
      providerId: providers.activeId,
    });
    router.push(`/chat/${id}`);
    ws.startSkill({ skill, initialText, providerId: providers.activeId, chatId: id });
    return id;
  }

  /**
   * Tarot: create the session and route, but send NOTHING yet. The draw stage in
   * ChatView collects the question, lets the user pick three cards, and only then
   * sends a turn composed from the cards they actually drew.
   */
  function startTarotDraw(question = '') {
    const id = chat.newSession({
      title: question || '塔罗占卜',
      skill: TAROT_SKILL,
      providerId: providers.activeId,
      pendingQuestion: question,
    });
    router.push(`/chat/${id}`);
    return id;
  }

  return { startNewChat, startChat, startSkill, startTarotDraw };
}
