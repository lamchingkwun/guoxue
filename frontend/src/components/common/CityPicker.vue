<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';

const props = defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: '搜索或选择出生城市…' },
});
const emit = defineEmits(['update:modelValue']);

const store = useAgentStore();
const { cities } = storeToRefs(store);

const wrapEl = ref(null);
const open = ref(false);
const searchText = ref('');

const hotCities = computed(() => (cities.value || []).filter((c) => c.group === '热门城市'));

const filteredCities = computed(() => {
  const kw = searchText.value.trim().toLowerCase();
  const list = cities.value || [];
  if (!kw) return list;
  return list.filter(
    (c) =>
      String(c.name || '').toLowerCase().includes(kw) ||
      String(c.display_name || '').toLowerCase().includes(kw),
  );
});

const groupedFiltered = computed(() => {
  const groups = new Map();
  for (const c of filteredCities.value) {
    const g = c.group || '其他城市';
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(c);
  }
  return Array.from(groups.entries());
});

function toggleDropdown() {
  open.value = !open.value;
  if (open.value) {
    searchText.value = '';
    if (!cities.value.length) store.refreshCities();
  }
}

function openDropdown() {
  if (!open.value) {
    open.value = true;
    searchText.value = '';
    if (!cities.value.length) store.refreshCities();
  }
}

function selectCity(name) {
  emit('update:modelValue', name);
  searchText.value = '';
  open.value = false;
}

function onInput(e) {
  const v = e.target.value;
  emit('update:modelValue', v);
  searchText.value = v;
  if (!open.value) open.value = true;
}

function onDocClick(e) {
  if (wrapEl.value && !wrapEl.value.contains(e.target)) {
    open.value = false;
  }
}

onMounted(() => {
  if (!cities.value.length) store.refreshCities();
  document.addEventListener('mousedown', onDocClick);
});

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocClick);
});
</script>

<template>
  <div ref="wrapEl" class="city-picker">
    <div class="cp-input-shell" :class="{ focused: open }">
      <input
        :value="modelValue"
        type="text"
        class="cp-input"
        :placeholder="placeholder"
        autocomplete="off"
        @focus="openDropdown"
        @click="openDropdown"
        @input="onInput"
      />
      <button
        type="button"
        class="cp-arrow-btn"
        title="展开城市列表"
        @click.stop="toggleDropdown"
      >
        <svg
          viewBox="0 0 20 20"
          width="15"
          height="15"
          fill="none"
          stroke="currentColor"
          stroke-width="1.9"
          :style="{ transform: open ? 'rotate(180deg)' : 'none', transition: 'transform 0.16s ease' }"
        >
          <path d="M5 7.5l5 5 5-5" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>
    </div>

    <div v-if="open" class="cp-dropdown">
      <!-- Hot City Quick Chips (when not actively filtering) -->
      <div v-if="!searchText.trim() && hotCities.length" class="cp-hot-section">
        <div class="cp-sec-lbl">热门城市</div>
        <div class="cp-hot-grid">
          <button
            v-for="c in hotCities"
            :key="c.name"
            type="button"
            class="cp-hot-chip"
            :class="{ active: modelValue === c.name }"
            @click="selectCity(c.name)"
          >
            {{ c.name }}
          </button>
        </div>
      </div>

      <!-- Full Searchable Scroll List -->
      <div class="cp-scroll">
        <div v-if="groupedFiltered.length === 0" class="cp-empty">
          未在内置城市库找到「{{ searchText }}」，可直接回车保留自定义输入
        </div>
        <div v-for="[groupName, rows] in groupedFiltered" :key="groupName" class="cp-group">
          <div class="cp-sec-lbl">{{ groupName }}（{{ rows.length }}）</div>
          <button
            v-for="c in rows"
            :key="c.name"
            type="button"
            class="cp-row"
            :class="{ active: modelValue === c.name }"
            @click="selectCity(c.name)"
          >
            <div class="cp-row-left">
              <strong>{{ c.name }}</strong>
              <span class="cp-disp">{{ c.display_name }}</span>
            </div>
            <span class="cp-lon">
              {{ c.lon >= 0 ? `东经 ${c.lon}°` : `西经 ${Math.abs(c.lon)}°` }}
              <template v-if="c.offset_min !== null"> ({{ c.offset_min >= 0 ? `+${c.offset_min}` : c.offset_min }}分)</template>
            </span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.city-picker {
  position: relative;
  width: 100%;
}

.cp-input-shell {
  display: flex;
  align-items: center;
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  background: var(--bg-surface);
  transition: border-color 0.14s ease, box-shadow 0.14s ease;
}

.cp-input-shell.focused {
  border-color: var(--jade-700);
  box-shadow: 0 0 0 3px rgba(27, 99, 92, 0.1);
}

.cp-input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  padding: 7px 10px;
  font-size: 13px;
  color: var(--ink-900);
  outline: none;
}

.cp-arrow-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  padding: 6px 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.cp-arrow-btn:hover {
  color: var(--jade-900);
}

.cp-dropdown {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  min-width: 310px;
  z-index: 45;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  box-shadow: var(--shadow-modal);
  overflow: hidden;
  animation: fade-rise 0.14s var(--ease-spring);
}

.cp-hot-section {
  padding: 10px 12px;
  background: var(--bg-canvas);
  border-bottom: 1px solid var(--border-hairline);
}

.cp-sec-lbl {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-400);
  margin-bottom: 6px;
}

.cp-hot-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.cp-hot-chip {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 7px;
  padding: 3px 9px;
  font-size: 12px;
  cursor: pointer;
}

.cp-hot-chip:hover,
.cp-hot-chip.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  color: var(--jade-950);
  font-weight: 600;
}

.cp-scroll {
  max-height: 240px;
  overflow-y: auto;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cp-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.cp-row {
  border: none;
  background: transparent;
  width: 100%;
  padding: 6px 8px;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  cursor: pointer;
  text-align: left;
  font-size: 12.5px;
}

.cp-row:hover,
.cp-row.active {
  background: var(--jade-50);
}

.cp-row-left {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.cp-row-left strong {
  color: var(--ink-900);
}

.cp-disp {
  font-size: 11.5px;
  color: var(--ink-400);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cp-lon {
  font-size: 11px;
  color: var(--ink-500);
  white-space: nowrap;
  flex-shrink: 0;
}

.cp-empty {
  padding: 16px 8px;
  text-align: center;
  font-size: 12.5px;
  color: var(--ink-400);
}
</style>
