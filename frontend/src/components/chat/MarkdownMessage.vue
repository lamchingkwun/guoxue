<script setup>
import { computed } from 'vue';
import { renderMarkdown } from '../../composables/useMarkdown.js';

const props = defineProps({
  text: { type: String, default: '' },
});

// Re-renders reactively as streamed deltas grow `text` — tables/headings form live.
const html = computed(() => renderMarkdown(props.text));
</script>

<template>
  <div class="md" v-html="html" />
</template>
