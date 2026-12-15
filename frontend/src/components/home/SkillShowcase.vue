<script setup>
// Card copy is static, not derived from /api/skills: the home page must paint
// before that request resolves, and a SKILL.md `description` is a long
// auto-trigger paragraph, not a one-line tagline.
import skillExamples from '../../data/skillExamples.json';
import { useConversation } from '../../composables/useConversation.js';

const TAROT_SKILL = 'tarot-astrology';

const { startSkill, startTarotDraw } = useConversation();

const cards = skillExamples.order.map((name) => ({ name, ...skillExamples.cards[name] }));

function pick(name, text) {
  // Tarot opens the draw stage first; its turn is composed from the drawn cards.
  if (name === TAROT_SKILL) {
    startTarotDraw(text);
    return;
  }
  startSkill(name, text, text);
}
</script>

<template>
  <section class="showcase">
    <h2 class="showcase-title">诸术同参 · 各擅其道</h2>
    <div class="grid">
      <article v-for="card in cards" :key="card.name" class="card">
        <header class="card-head">
          <span class="glyph" aria-hidden="true">{{ card.glyph }}</span>
          <div class="head-text">
            <h3 class="name">{{ card.displayName }}</h3>
            <p class="tagline muted">{{ card.tagline }}</p>
          </div>
        </header>
        <ul class="examples">
          <li v-for="example in card.examples" :key="example">
            <button class="example" type="button" @click="pick(card.name, example)">
              {{ example }}
            </button>
          </li>
        </ul>
      </article>
    </div>
  </section>
</template>

<style scoped>
.showcase {
  max-width: 960px;
  margin: 0 auto;
  width: 100%;
}
.showcase-title {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-muted);
  text-align: center;
  margin: 0 0 16px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 14px;
}
.card {
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 16px 18px;
  text-align: left;
  transition: border-color 0.15s ease;
}
.card:hover {
  border-color: var(--border-strong);
}
.card-head {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  margin-bottom: 12px;
}
.glyph {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  font-size: 22px;
  background: var(--accent-dim);
  border-radius: 12px;
}
.head-text {
  min-width: 0;
}
.name {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}
.tagline {
  margin: 2px 0 0;
  font-size: 12px;
  line-height: 1.4;
}
.examples {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.example {
  width: 100%;
  text-align: left;
  padding: 8px 12px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  color: var(--text-primary);
  font-size: 13px;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.example:hover {
  background: var(--surface-3);
  border-color: var(--border-strong);
}
.example:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

@media (max-width: 768px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
