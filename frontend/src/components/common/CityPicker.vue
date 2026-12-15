<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';

const props = defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: '输入城市或省份名搜索（全国覆盖）…' },
});
const emit = defineEmits(['update:modelValue']);

const store = useAgentStore();
const { cities, cityProvinces } = storeToRefs(store);

const wrapEl = ref(null);
const open = ref(false);
const searchText = ref('');
const activeProvince = ref('热门');

const provinceTabs = computed(() => {
  const fromApi = cityProvinces.value || [];
  if (fromApi.length > 0) {
    return ['热门', ...fromApi];
  }
  const seen = [];
  for (const c of cities.value || []) {
    const p = c.province || c.group || '国内城市';
    if (!seen.includes(p)) seen.push(p);
  }
  return ['热门', ...seen];
});

const hotCities = computed(() =>
  (cities.value || []).filter((c) => c.is_hot || c.group === '热门城市'),
);

const isSearching = computed(() => searchText.value.trim().length > 0);

const displayedCities = computed(() => {
  const list = cities.value || [];
  const kw = searchText.value.trim().toLowerCase();
  if (kw) {
    const exactOrPrefix = [];
    const others = [];
    for (const c of list) {
      const name = String(c.name || '').toLowerCase();
      const disp = String(c.display_name || '').toLowerCase();
      const prov = String(c.province || '').toLowerCase();
      if (name === kw || name.startsWith(kw)) {
        exactOrPrefix.push(c);
      } else if (name.includes(kw) || disp.includes(kw) || prov.includes(kw)) {
        others.push(c);
      }
    }
    return [...exactOrPrefix, ...others];
  }

  if (activeProvince.value === '热门') {
    return hotCities.value;
  }
  return list.filter((c) => (c.province || c.group) === activeProvince.value);
});

const groupedSearchResults = computed(() => {
  const groups = new Map();
  for (const c of displayedCities.value) {
    const g = isSearching.value ? (c.province || c.group || '其他') : activeProvince.value;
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

function clearCity() {
  emit('update:modelValue', '');
  searchText.value = '';
  open.value = true;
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
  document.addEventListener('touchstart', onDocClick, { passive: true });
});

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocClick);
  document.removeEventListener('touchstart', onDocClick);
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
        v-if="modelValue"
        type="button"
        class="cp-clear-btn"
        title="清空城市"
        aria-label="清空城市"
        @click.stop="clearCity"
      >
        ×
      </button>
      <button
        type="button"
        class="cp-arrow-btn"
        title="展开全国城市列表"
        aria-label="展开全国城市列表"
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
      <!-- Top status bar -->
      <div class="cp-head-bar">
        <span v-if="isSearching" class="cp-head-txt">
          搜索「{{ searchText }}」· 命中 <strong>{{ displayedCities.length }}</strong> 座城市
        </span>
        <span v-else class="cp-head-txt">
          全国 34 省区市 + 海外 · 共 <strong>{{ cities.length }}</strong> 座城市
        </span>
        <button type="button" class="cp-close-mini" @click="open = false">收起</button>
      </div>

      <!-- Horizontal Province Filter Tabs (when not searching) -->
      <div v-if="!isSearching && provinceTabs.length" class="cp-prov-strip">
        <button
          v-for="p in provinceTabs"
          :key="p"
          type="button"
          class="cp-prov-pill"
          :class="{ active: activeProvince === p }"
          @click="activeProvince = p"
        >
          {{ p }}
        </button>
      </div>

      <!-- Hot City Quick Grid when on '热门' tab -->
      <div v-if="!isSearching && activeProvince === '热门' && hotCities.length" class="cp-hot-section">
        <div class="cp-sec-lbl">常用热门城市（左右滑动上方省份标签可查全国任意地级市）</div>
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

      <!-- Searchable / Province-filtered Scroll List -->
      <div class="cp-scroll">
        <div v-if="groupedSearchResults.length === 0" class="cp-empty">
          未在内置城市库找到「{{ searchText }}」，可直接保留自定义城市名称，或尝试输入所属地级市名
        </div>
        <div v-for="[groupName, rows] in groupedSearchResults" :key="groupName" class="cp-group">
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
  min-width: 0;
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

.cp-clear-btn {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 16px;
  line-height: 1;
  padding: 4px 6px;
  cursor: pointer;
}

.cp-clear-btn:hover {
  color: var(--ink-900);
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
  flex-shrink: 0;
}

.cp-arrow-btn:hover {
  color: var(--jade-900);
}

.cp-dropdown {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  min-width: min(340px, 100%);
  z-index: 60;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  box-shadow: var(--shadow-modal);
  overflow: hidden;
  animation: fade-rise 0.14s var(--ease-spring);
}

.cp-head-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  background: var(--bg-canvas);
  border-bottom: 1px solid var(--border-hairline);
  font-size: 11.5px;
  color: var(--ink-500);
}

.cp-head-txt strong {
  color: var(--jade-900);
}

.cp-close-mini {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 11.5px;
  cursor: pointer;
  padding: 2px 6px;
  border-radius: 5px;
}

.cp-close-mini:hover {
  background: var(--bg-surface-hover);
  color: var(--ink-900);
}

.cp-prov-strip {
  display: flex;
  flex-wrap: nowrap;
  gap: 5px;
  padding: 8px 10px;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  background: var(--bg-canvas);
  border-bottom: 1px solid var(--border-hairline);
  scrollbar-width: thin;
}

.cp-prov-pill {
  flex-shrink: 0;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-600);
  border-radius: 999px;
  padding: 4px 10px;
  font-size: 11.5px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.12s ease;
}

.cp-prov-pill:hover {
  border-color: var(--jade-700);
  color: var(--jade-900);
}

.cp-prov-pill.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
  font-weight: 600;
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
  gap: 6px;
}

.cp-hot-chip {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 7px;
  padding: 4px 10px;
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
  max-height: 250px;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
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
  padding: 7px 8px;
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
  flex-shrink: 0;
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
  line-height: 1.5;
}

@media (max-width: 768px) {
  .cp-input {
    font-size: 16px;
    padding: 9px 10px;
  }

  .cp-dropdown {
    min-width: 0;
    width: 100%;
  }

  .cp-prov-pill {
    padding: 6px 12px;
    font-size: 12.5px;
  }

  .cp-hot-chip {
    padding: 6px 11px;
    font-size: 13px;
  }

  .cp-row {
    min-height: 40px;
    padding: 8px 8px;
    font-size: 13.5px;
  }

  .cp-lon {
    font-size: 10.5px;
  }
}
</style>
