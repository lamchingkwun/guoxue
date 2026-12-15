<script setup>
const props = defineProps({
  skill: { type: Object, required: true },
});
const emit = defineEmits(['invoke']);
</script>

<template>
  <div class="skill-card" :class="{ featured: skill.featured }">
    <div class="avatar" :style="{ background: skill.color + '22', color: skill.color }">
      {{ skill.glyph }}
    </div>
    <div class="body">
      <div class="name-row">
        <span class="name">{{ skill.name }}</span>
        <span v-if="skill.featured" class="star">★</span>
      </div>
      <p class="desc">{{ skill.description }}</p>
    </div>
    <button class="btn-accent invoke" @click="emit('invoke', skill)">
      {{ skill.featured ? '解梦' : '调用' }}
    </button>
  </div>
</template>

<style scoped>
.skill-card {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  padding: 16px;
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  transition: border-color 0.15s ease, transform 0.15s ease;
}
.skill-card:hover {
  border-color: var(--border-strong);
}
.skill-card.featured {
  border-color: rgba(138, 180, 248, 0.4);
  background: linear-gradient(180deg, var(--accent-dim), var(--surface-1));
}
.avatar {
  flex-shrink: 0;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  font-size: 20px;
  font-weight: 600;
}
.body {
  flex: 1;
  min-width: 0;
}
.name-row {
  display: flex;
  align-items: center;
  gap: 6px;
}
.name {
  font-weight: 600;
  word-break: break-word;
}
.star {
  color: var(--accent);
  font-size: 13px;
}
.desc {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.invoke {
  flex-shrink: 0;
  align-self: center;
  padding: 8px 16px;
  font-size: 13px;
}
</style>
