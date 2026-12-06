<script setup>
import { onUnmounted } from 'vue';
import BrandIcon from './BrandIcon.vue';
import SkillShowcase from './SkillShowcase.vue';
import InputBar from '../chat/InputBar.vue';
import { useConversation } from '../../composables/useConversation.js';
import { useWebSocket } from '../../composables/useWebSocket.js';
import { useChatStore } from '../../stores/chat.js';
import { newChatId } from '../../utils/chatId.js';

// Tarot must go through the draw stage, or the user never gets to pick their cards
// and the model silently shuffles for them. Everything else is dispatched by the
// model from the user's own words — forcing one skill would misread
//「这周六适合搬家吗」as a dream.
const TAROT_HINTS = ['塔罗', '抽牌', '抽三张', '抽一张', '牌阵', '正逆位', 'tarot'];
// 「梦见塔罗牌」is a dream about tarot, not a request to draw. Dreams win.
const DREAM_HINTS = ['梦见', '梦到', '做了个梦', '做梦'];

const { startChat, startTarotDraw } = useConversation();
const ws = useWebSocket();
const chat = useChatStore();

// An upload has to be filed under the chat that owns it, but on the home page no chat
// exists yet — which is why the ＋ button used to be dead here. So mint the id up front
// and hand it to the composer: uploads land in the right place, and the chat that is
// eventually created ADOPTS this same id. Only the id is minted, not a session, so an
// idle visit to the home page never litters 最近对话.
const draftChatId = newChatId();

function wantsTarot(text) {
  const lower = text.toLowerCase();
  if (DREAM_HINTS.some((hint) => lower.includes(hint))) return false;
  return TAROT_HINTS.some((hint) => lower.includes(hint));
}

function onSubmit({ text, uploadIds = [], attachments = [] } = {}) {
  const trimmed = (text || '').trim();
  // An attachments-only message is a real message: a photo of a house with no words is
  // a 风水 question. But it must never take the tarot path — the draw stage withholds
  // the first turn until three cards are picked, which would strand the files.
  if (!trimmed && uploadIds.length === 0) return;

  if (uploadIds.length === 0 && wantsTarot(trimmed)) {
    // Opens its OWN chat id, so the draft stays unadopted and is cleaned up below.
    startTarotDraw(trimmed);
    return;
  }
  startChat(trimmed, { chatId: draftChatId, uploadIds, attachments });
}

// The visitor attached a file and then left without sending it (or sent it into a chat
// that took a different id — the tarot path and the showcase cards both do). Those bytes
// are already on the server, filed under a chat that will now never exist, so release
// them. Ask the STORE whether the draft was adopted rather than tracking a local flag:
// a flag has to be updated by hand in every branch, and the branch that forgets is
// exactly the one that leaks. Safe to send when in doubt — `close_chat` is a no-op for a
// chat the backend never saw. It also collects a file whose chip the user removed
// client-side, since removing a chip drops the chip, not the bytes.
onUnmounted(() => {
  const adopted = chat.sessions.some((s) => s.id === draftChatId);
  if (!adopted) ws.closeChat(draftChatId);
});
</script>

<template>
  <div class="welcome">
    <div class="hero">
      <BrandIcon />
      <h1 class="greeting">今日，你想问天什么？</h1>
      <p class="subtitle muted">
        八字 · 解梦 · 择日 · 起名 · 风水 · 塔罗占星，诸术同参
      </p>

      <div class="home-input">
        <InputBar
          :chat-id="draftChatId"
          placeholder="写下你想问的事，如「梦见水里的蛇」…"
          @submit="onSubmit"
        />
      </div>
    </div>

    <div class="showcase-wrap">
      <SkillShowcase />
    </div>
  </div>
</template>

<style scoped>
.welcome {
  flex: 1;
  overflow-y: auto;
  padding: 48px 24px 40px;
  display: flex;
  flex-direction: column;
  gap: 40px;
  /* Positioned, but deliberately WITHOUT a z-index: it keeps the content above the
     meteor sky (both are positioned, so tree order decides — the sky is rendered first
     in App.vue) while creating no stacking context of its own. */
  position: relative;
}
.hero {
  max-width: 760px;
  margin: 0 auto;
  width: 100%;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.greeting {
  font-size: 32px;
  font-weight: 500;
  margin: 4px 0 0;
  background: linear-gradient(90deg, var(--accent-strong), #c58af9);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.subtitle {
  margin: 0;
  font-size: 15px;
}
.home-input {
  max-width: 720px;
  width: 100%;
  margin: 8px auto 4px;
}
.showcase-wrap {
  width: 100%;
}

@media (max-width: 768px) {
  .welcome {
    padding: 64px 16px 32px;
  }
  .greeting {
    font-size: 26px;
  }
}
</style>
