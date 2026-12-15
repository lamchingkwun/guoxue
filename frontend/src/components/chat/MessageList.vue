<script setup>
import { ref, watch, nextTick, onMounted } from 'vue';
import MessageBubble from './MessageBubble.vue';

const props = defineProps({
  messages: { type: Array, default: () => [] },
  busy: { type: Boolean, default: false },
});

const scroller = ref(null);
let pinnedToBottom = true;

function nearBottom() {
  const el = scroller.value;
  if (!el) return true;
  return el.scrollHeight - el.scrollTop - el.clientHeight < 120;
}

function onScroll() {
  pinnedToBottom = nearBottom();
}

async function scrollToBottom(force = false) {
  if (!force && !pinnedToBottom) return;
  await nextTick();
  const el = scroller.value;
  if (el) el.scrollTop = el.scrollHeight;
}

// Deep watch so streamed text growth (not just new messages) keeps us pinned.
watch(
  () => props.messages,
  () => scrollToBottom(),
  { deep: true },
);
watch(
  () => props.messages.length,
  () => {
    pinnedToBottom = true;
    scrollToBottom(true);
  },
);

onMounted(() => scrollToBottom(true));
</script>

<template>
  <div ref="scroller" class="list" @scroll="onScroll">
    <div class="inner">
      <MessageBubble v-for="m in messages" :key="m.id" :message="m" />
    </div>
  </div>
</template>

<style scoped>
.list {
  flex: 1;
  overflow-y: auto;
  padding: 16px 0 8px;
}
.inner {
  max-width: 860px;
  margin: 0 auto;
  padding: 0 24px;
}
@media (max-width: 768px) {
  .inner {
    padding: 0 14px;
  }
}
</style>
