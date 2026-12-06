<script setup>
import { computed, watch } from 'vue';
import { storeToRefs } from 'pinia';
import { useRouter } from 'vue-router';
import MessageList from './MessageList.vue';
import InputBar from './InputBar.vue';
import ToolDetailPanel from './ToolDetailPanel.vue';
import TarotDrawStage from './TarotDrawStage.vue';
import { useChatStore } from '../../stores/chat.js';
import { useConnectionStore } from '../../stores/connection.js';
import { useProvidersStore } from '../../stores/providers.js';
import { useWebSocket } from '../../composables/useWebSocket.js';

const TAROT_SKILL = 'tarot-astrology';

const props = defineProps({ id: { type: String, required: true } });
const router = useRouter();
const chat = useChatStore();
const connection = useConnectionStore();
const providers = useProvidersStore();
const ws = useWebSocket();
const { selectedToolUseId } = storeToRefs(chat);

function syncActive(id) {
  const exists = chat.sessions.some((s) => s.id === id);
  if (exists) chat.setActive(id); // also clears any open tool-detail selection
  else router.replace('/'); // stale deep link (state is in-memory only)
}

watch(() => props.id, syncActive, { immediate: true });

const messages = computed(() => chat.messagesBySession[props.id] || []);
const session = computed(() => chat.sessions.find((s) => s.id === props.id) || null);
const busy = computed(() => chat.isBusy(props.id));

// The tarot reading must be about the cards the user actually drew, so the first
// turn is withheld until the draw stage composes it.
const showTarotDraw = computed(
  () => session.value?.skill === TAROT_SKILL && messages.value.length === 0,
);

const phaseLabel = computed(
  () =>
    ({ thinking: '推演中…', reconnecting: '重连中…', stopping: '停止中…' }[chat.statusPhase] || ''),
);
const cost = computed(() =>
  chat.lastTurn && chat.lastTurn.costUsd != null
    ? `本轮 $${chat.lastTurn.costUsd.toFixed(4)}`
    : '',
);

// Bind every send to THIS chat, never to whatever is globally "active".
function onSubmit({ text, uploadIds, attachments }) {
  ws.sendTurn(text, props.id, { uploadIds, attachments });
}

function onStop() {
  ws.stopTurn(props.id);
}

function onTarotComplete({ text }) {
  ws.startSkill({
    skill: TAROT_SKILL,
    initialText: text,
    providerId: session.value?.providerId || providers.activeId,
    chatId: props.id,
  });
}

function onTarotCancel() {
  router.replace('/');
}
</script>

<template>
  <div class="chat-layout">
    <div class="chat">
      <TarotDrawStage
        v-if="showTarotDraw"
        :initial-question="session?.pendingQuestion || ''"
        @complete="onTarotComplete"
        @cancel="onTarotCancel"
      />

      <template v-else>
        <MessageList :messages="messages" :busy="busy" />

        <div class="composer">
          <div v-if="connection.rateLimit" class="rate-note">
            ⚠️ 额度受限{{ connection.rateLimit.resetsAt ? `（${connection.rateLimit.resetsAt} 后恢复）` : '' }}，请稍后再试。
          </div>
          <div class="composer-inner">
            <InputBar :busy="busy" :chat-id="id" @submit="onSubmit" @stop="onStop" />
            <div class="meta">
              <span class="phase">{{ phaseLabel }}</span>
              <span class="cost muted">{{ cost }}</span>
            </div>
          </div>
        </div>
      </template>
    </div>

    <ToolDetailPanel v-if="selectedToolUseId" :session-id="id" />
    <div v-if="selectedToolUseId" class="panel-scrim" @click="chat.clearToolSelection()" />
  </div>
</template>

<style scoped>
.chat-layout {
  flex: 1;
  display: flex;
  min-height: 0;
}
.chat {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
}
.composer {
  border-top: 1px solid var(--border);
  padding: 12px 24px 16px;
  background: linear-gradient(to top, var(--surface-0), transparent);
}
.composer-inner {
  max-width: 860px;
  margin: 0 auto;
}
.rate-note {
  max-width: 860px;
  margin: 0 auto 10px;
  color: #fdd663;
  font-size: 13px;
  text-align: center;
}
.meta {
  display: flex;
  justify-content: space-between;
  padding: 6px 12px 0;
  font-size: 12px;
  min-height: 18px;
}
.phase {
  color: var(--accent);
}

/* Desktop: the panel is a sibling column. Mobile: it becomes a drawer over a scrim
   (see ToolDetailPanel), so the chat column is never squeezed. */
.panel-scrim {
  display: none;
}
@media (max-width: 768px) {
  .composer {
    padding: 10px 14px 14px;
  }
  .panel-scrim {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.5);
    z-index: 35;
  }
}
</style>
