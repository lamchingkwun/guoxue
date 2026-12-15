<script setup>
import { onMounted } from 'vue';
import SkillCard from './SkillCard.vue';
import { useSkillsStore } from '../../stores/skills.js';
import { useConversation } from '../../composables/useConversation.js';

const TAROT_SKILL = 'tarot-astrology';

const skills = useSkillsStore();
const { startSkill, startTarotDraw } = useConversation();

function invoke(skill) {
  // Tarot opens the draw stage first; every other skill seeds nothing, letting
  // its own opening question guide the user.
  if (skill.name === TAROT_SKILL) {
    startTarotDraw();
    return;
  }
  startSkill(skill.name, '', skill.name);
}

onMounted(() => {
  if (!skills.list.length) skills.fetchSkills();
});
</script>

<template>
  <div class="browser">
    <header class="head">
      <h1>技能库</h1>
      <p class="muted">共 {{ skills.list.length }} 个技能 · 点击「调用」即可开启对话</p>
      <input
        v-model="skills.query"
        class="field-input search"
        type="search"
        placeholder="搜索技能名称或描述…"
      />
    </header>

    <div v-if="skills.loading" class="state"><span class="spin" /> 加载中…</div>
    <div v-else-if="skills.error" class="state err">加载失败：{{ skills.error }}</div>
    <div v-else-if="!skills.filtered.length" class="state">没有匹配的技能。</div>

    <div v-else class="grid">
      <SkillCard
        v-for="s in skills.filtered"
        :key="s.name"
        :skill="s"
        @invoke="invoke"
      />
    </div>
  </div>
</template>

<style scoped>
.browser {
  flex: 1;
  overflow-y: auto;
  padding: 32px 24px 40px;
}
.head {
  max-width: 1040px;
  margin: 0 auto 20px;
}
.head h1 {
  margin: 0;
  font-size: 26px;
  font-weight: 600;
}
.head .muted {
  margin: 4px 0 14px;
}
.search {
  max-width: 420px;
}
.grid {
  max-width: 1040px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 14px;
}
.state {
  text-align: center;
  color: var(--text-muted);
  padding: 40px;
}
.state.err {
  color: var(--danger);
}
@media (max-width: 768px) {
  .browser {
    padding: 60px 14px 32px;
  }
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
