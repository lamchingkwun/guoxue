<script setup>
import MarkdownMessage from './MarkdownMessage.vue';
import ToolActivity from './ToolActivity.vue';

const props = defineProps({
  message: { type: Object, required: true },
});

// A stable key per block. Tool blocks key on their unique tool_use id; text blocks
// key on their position, which is stable because blocks are only ever appended.
function blockKey(block, index) {
  return block.type === 'tool' ? `tool:${block.toolUseId}` : `${props.message.id}:text:${index}`;
}
</script>

<template>
  <div class="row" :class="message.role">
    <div v-if="message.role === 'assistant'" class="avatar">✦</div>
    <div class="bubble" :class="{ err: message.isError }">
      <div v-if="message.attachments?.length" class="attachments">
        <span v-for="(file, i) in message.attachments" :key="`${message.id}:file:${i}`" class="att">
          <span>{{ file.kind === 'image' ? '🖼️' : '📄' }}</span>
          <span class="att-name">{{ file.name }}</span>
        </span>
      </div>
      <template v-for="(block, i) in message.blocks" :key="blockKey(block, i)">
        <ToolActivity v-if="block.type === 'tool'" :block="block" />
        <MarkdownMessage v-else-if="message.role === 'assistant'" :text="block.text" />
        <p v-else class="user-text">{{ block.text }}</p>
      </template>
      <span v-if="message.streaming" class="cursor" />
      <div v-if="message.aborted" class="aborted-tag">已中断</div>
    </div>
  </div>
</template>

<style scoped>
.row {
  display: flex;
  gap: 12px;
  margin: 18px 0;
  align-items: flex-start;
}
.row.user {
  justify-content: flex-end;
}
.avatar {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--surface-2);
  border: 1px solid var(--border);
}
.bubble {
  max-width: min(760px, 100%);
  min-width: 0;
}
.row.user .bubble {
  background: var(--surface-2);
  border: 1px solid var(--border);
  padding: 10px 16px;
  border-radius: var(--radius-lg) var(--radius-lg) 6px var(--radius-lg);
}
.bubble.err {
  color: var(--danger);
}
/* A stopped reply is not a failed one: muted, not red. */
.aborted-tag {
  display: inline-block;
  margin-top: 6px;
  padding: 2px 8px;
  border: 1px solid var(--border);
  border-radius: 999px;
  color: var(--text-muted);
  font-size: 12px;
}
.user-text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
}
/* Attachments the user sent. Name only — a server path is never rendered. */
.attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}
.att {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 220px;
  padding: 3px 9px;
  background: var(--surface-3);
  border-radius: var(--radius-pill);
  font-size: 12px;
}
.att-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cursor {
  display: inline-block;
  width: 8px;
  height: 16px;
  vertical-align: text-bottom;
  background: var(--accent);
  margin-left: 2px;
  animation: blink 1s steps(2) infinite;
}
@keyframes blink {
  50% {
    opacity: 0;
  }
}
</style>
