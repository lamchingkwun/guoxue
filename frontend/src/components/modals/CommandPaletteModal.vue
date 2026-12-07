<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { playBambooClick } from '../../utils/vfx/soundscape.js';

const props = defineProps({
  open: { type: Boolean, default: false },
});

const emit = defineEmits(['close', 'start-tour']);

const store = useAgentStore();
const {
  activeView,
  theme,
  soundEnabled,
  cursorVfxEnabled,
  appProfiles,
  showSettingsModal,
  kbDocCount,
} = storeToRefs(store);

const query = ref('');
const inputEl = ref(null);
const selectedIndex = ref(0);
const kbDocs = ref([]);
const kbLoaded = ref(false);
const kbSnippets = ref([]);
const searchingSnippets = ref(false);
let searchTimer = null;

const SYSTEM_CN = {
  bazi_classics: '八字与紫微典籍',
  huangli_folklore: '黄历与民俗',
  astrology_tarot: '占星与塔罗',
};

const KB_SEARCH_SYSTEMS = ['bazi_classics', 'huangli_folklore', 'astrology_tarot'];

const BASE_NAV_ITEMS = [
  { id: 'nav-daily', group: '工作台直达', title: '今日运势 · 东方星象圣殿', sub: '3D 浑天仪、每日解印、微行动与星宿图谱', keywords: 'daily jinri yunshi 今日运势 浑天仪 刮刮卡', action: () => { activeView.value = 'daily'; } },
  { id: 'nav-chat', group: '工作台直达', title: 'AI 典籍推演对话', sub: '四节点天星推演剧场与典籍可溯源问答', keywords: 'chat ai duihua 对话 提问 咨询', action: () => { activeView.value = 'chat'; } },
  { id: 'nav-newchat', group: '工作台直达', title: '开启全新 AI 对话', sub: '清空当前上下文，重新展开一次推演', keywords: 'new chat 新对话 重开', action: () => { store.createNewChat(); } },
  { id: 'nav-natal', group: '工作台直达', title: '三盘对照工作台', sub: '八字 · 紫微斗数 · 西洋占星同屏排盘与十二时辰游标定盘', keywords: 'natal bazi ziwei astro paipan 三盘对照 排盘 八字 紫微 占星 时辰', action: () => { activeView.value = 'natal'; } },
  { id: 'nav-report', group: '工作台直达', title: '全景深度报告', sub: '图腾双面卡、八十年曲线、十二月热力图与典藏长图', keywords: 'report quanjing baogao 全景报告 深度报告 图腾', action: () => { activeView.value = 'report'; } },
  { id: 'nav-fortune', group: '工作台直达', title: '大运 · 流年 · 流月 · 流日', sub: '八十年游标尺精密巡航与四层递进推演', keywords: 'fortune dayun liunian 大运行运 流年 运势曲线', action: () => { activeView.value = 'fortune'; } },
  { id: 'nav-synastry', group: '工作台直达', title: '双人合盘对照', sub: '双星引力网、关系隐喻与非暴力沟通翻译器', keywords: 'synastry hepan 双人合盘 关系 感情 伴侣', action: () => { activeView.value = 'synastry'; } },
  { id: 'nav-almanac', group: '工作台直达', title: '黄历择日台', sub: '每日宜忌、朱砂建除印、十三时辰吉凶与冲煞核查', keywords: 'almanac huangli zeri 黄历 择日 搬家 签约 吉日', action: () => { activeView.value = 'almanac'; } },
  { id: 'nav-divination', group: '工作台直达', title: '灵感占卜馆', sub: '摇筒求签、塔罗星阵与梅花易数时间起卦', keywords: 'divination tarot qian meihua 灵感占卜 塔罗 抽签 梅花易数', action: () => { activeView.value = 'divination'; } },
  { id: 'nav-profile', group: '工作台直达', title: '个人中心与永久档案', sub: '命盘档案库、28 宿星轨馆藏与数据备份', keywords: 'profile dangan 个人中心 档案 星轨 收藏', action: () => { activeView.value = 'profile'; } },
  { id: 'nav-knowledge', group: '工作台直达', title: '典籍知识库', sub: '浏览 50 篇国学古籍注疏与原典条文', keywords: 'knowledge kb dianji 典籍 知识库 古籍 穷通宝典 滴天髓', action: () => { activeView.value = 'knowledge'; } },
];

const quickControlItems = computed(() => [
  {
    id: 'ctl-theme',
    group: '快捷偏好控制',
    title: theme.value === 'dark' ? '切换为「宣纸青玉」日间主题' : '切换为「玄夜墨玉」暗黑主题',
    sub: `当前主题：${theme.value === 'dark' ? '玄夜墨玉' : '宣纸青玉'}`,
    keywords: 'theme dark light 主题 暗黑 日间 玄夜 宣纸',
    action: () => store.toggleTheme(),
  },
  {
    id: 'ctl-sound',
    group: '快捷偏好控制',
    title: soundEnabled.value ? '关闭东方声景（古琴/磬音）' : '开启东方声景（古琴/竹签/磬音）',
    sub: `当前声景：${soundEnabled.value ? '已开启' : '静音'}`,
    keywords: 'sound audio 声音 音效 声景 静音 古琴',
    action: () => store.toggleSound(),
  },
  {
    id: 'ctl-cursor',
    group: '快捷偏好控制',
    title: cursorVfxEnabled.value ? '关闭鼠标星尘微环特效' : '开启鼠标星尘微环特效',
    sub: `当前状态：${cursorVfxEnabled.value ? '已开启' : '已关闭'}`,
    keywords: 'cursor vfx mouse 鼠标 特效 星尘',
    action: () => store.toggleCursorVfx(),
  },
  {
    id: 'ctl-settings',
    group: '快捷偏好控制',
    title: '打开偏好与模型设置',
    sub: '切换 AI 推理档位、解读语气与动效强度',
    keywords: 'settings pref model 设置 模型 语气 偏好',
    action: () => { showSettingsModal.value = true; },
  },
  {
    id: 'ctl-tour',
    group: '快捷偏好控制',
    title: '启动聚光灯功能导览',
    sub: '交互式了解核心工作台与推演流程',
    keywords: 'tour guide help 导览 教程 指南',
    action: () => emit('start-tour'),
  },
]);

const profileItems = computed(() =>
  (appProfiles.value || []).map((ap) => ({
    id: `prof-${ap.id}`,
    group: '一键切换生效命盘',
    title: `${ap.name}${ap.is_primary ? '（主档案）' : ''}`,
    sub: `${ap.birth_date || ''}${ap.birth_place ? ` · ${ap.birth_place}` : ''}${ap.bazi_summary ? ` · ${ap.bazi_summary}` : ''}`,
    keywords: `profile mingpan 命盘 切换 ${ap.name} ${ap.birth_place || ''} ${ap.bazi_summary || ''} ${ap.relation_tag || ''}`,
    action: async () => {
      await store.activateAppProfile(ap.id);
    },
  })),
);

const allItems = computed(() => {
  const kw = query.value.trim().toLowerCase();
  const list = [];

  const matchText = (item) => {
    if (!kw) return true;
    const hay = `${item.title} ${item.sub || ''} ${item.keywords || ''}`.toLowerCase();
    return kw.split(/\s+/).every((part) => hay.includes(part));
  };

  for (const item of BASE_NAV_ITEMS) {
    if (matchText(item)) list.push(item);
  }
  for (const item of profileItems.value) {
    if (matchText(item)) list.push(item);
  }
  for (const item of quickControlItems.value) {
    if (matchText(item)) list.push(item);
  }

  // Match 50 Classics catalog immediately
  const matchedDocs = kbDocs.value
    .filter((d) => {
      if (!kw) return false;
      const sysCn = SYSTEM_CN[d.system] || d.system || '';
      const hay = `${d.title || ''} ${d.filename || ''} ${d.system || ''} ${sysCn}`.toLowerCase();
      return kw.split(/\s+/).every((part) => hay.includes(part));
    })
    .slice(0, 6);

  for (const d of matchedDocs) {
    list.push({
      id: `kb-${d.system}-${d.filename}`,
      group: `典籍直达（共 ${kbDocCount.value || kbDocs.value.length} 篇）`,
      title: d.title || d.filename,
      sub: `${SYSTEM_CN[d.system] || d.system} · ${d.filename}`,
      badge: SYSTEM_CN[d.system] || d.system,
      action: () => store.openKbDocument(d.system, d.filename),
    });
  }

  // Also append semantic search chunks if found
  for (const sn of kbSnippets.value) {
    list.push({
      id: `kbsn-${sn.system}-${sn.chunk_id || sn.source_file}`,
      group: '典籍正文检索命中',
      title: sn.book && sn.chapter ? `${sn.book} · ${sn.chapter}` : sn.book || sn.chapter || sn.source_file,
      sub: String(sn.text || sn.excerpt || sn.snippet || sn.content || '').slice(0, 74),
      badge: SYSTEM_CN[sn.system] || sn.source_file,
      action: () => store.openKbDocument(sn.system || 'bazi_classics', sn.source_file || ''),
    });
  }

  return list;
});

const groupedItems = computed(() => {
  const groups = [];
  const map = new Map();
  allItems.value.forEach((item, flatIdx) => {
    if (!map.has(item.group)) {
      const g = { name: item.group, items: [] };
      map.set(item.group, g);
      groups.push(g);
    }
    map.get(item.group).items.push({ ...item, flatIdx });
  });
  return groups;
});

async function ensureKbLoaded() {
  if (kbLoaded.value) return;
  try {
    const res = await store.listKbDocs();
    kbDocs.value = res.documents || [];
    kbLoaded.value = true;
  } catch {
    /* ignore offline */
  }
}

watch(
  () => props.open,
  async (val) => {
    if (val) {
      query.value = '';
      selectedIndex.value = 0;
      kbSnippets.value = [];
      ensureKbLoaded();
      await nextTick();
      inputEl.value?.focus();
    }
  },
);

watch(query, (val) => {
  selectedIndex.value = 0;
  if (searchTimer) clearTimeout(searchTimer);
  const q = val.trim();
  if (q.length < 2) {
    kbSnippets.value = [];
    searchingSnippets.value = false;
    return;
  }
  searchTimer = setTimeout(async () => {
    searchingSnippets.value = true;
    try {
      const settled = await Promise.allSettled(
        KB_SEARCH_SYSTEMS.map((sys) =>
          store.searchKbDirect({ system: sys, query: q, top_k: 2 }).then((res) =>
            (res?.chunks || []).map((c) => ({ ...c, system: res?.system || sys })),
          ),
        ),
      );
      const merged = [];
      for (const r of settled) {
        if (r.status === 'fulfilled' && Array.isArray(r.value)) {
          merged.push(...r.value);
        }
      }
      merged.sort((a, b) => (Number(b.score) || 0) - (Number(a.score) || 0));
      kbSnippets.value = merged.slice(0, 4);
    } catch {
      kbSnippets.value = [];
    } finally {
      searchingSnippets.value = false;
    }
  }, 260);
});

async function runItem(item) {
  if (!item) return;
  playBambooClick(3);
  emit('close');
  await item.action?.();
}

function onKeydown(e) {
  const len = allItems.value.length;
  if (e.key === 'Escape') {
    e.preventDefault();
    emit('close');
  } else if (e.key === 'ArrowDown' && len > 0) {
    e.preventDefault();
    selectedIndex.value = (selectedIndex.value + 1) % len;
  } else if (e.key === 'ArrowUp' && len > 0) {
    e.preventDefault();
    selectedIndex.value = (selectedIndex.value - 1 + len) % len;
  } else if (e.key === 'Enter' && len > 0) {
    e.preventDefault();
    runItem(allItems.value[selectedIndex.value]);
  }
}

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer);
});
</script>

<template>
  <Teleport to="body">
    <Transition name="cmd-fade">
      <div
        v-if="open"
        class="cmd-scrim"
        role="dialog"
        aria-modal="true"
        aria-label="全局天枢指令面板"
        @click.self="emit('close')"
        @keydown="onKeydown"
      >
        <div class="cmd-panel">
          <div class="cmd-input-row">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.9" class="cmd-search-ic">
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-3.6-3.6" stroke-linecap="round" />
            </svg>
            <input
              ref="inputEl"
              v-model="query"
              type="text"
              class="cmd-input"
              placeholder="搜工作台、切换命盘、查 50 篇典籍（如：穷通宝典、大运、黄历、合盘）…"
              autocomplete="off"
            />
            <span v-if="searchingSnippets" class="cmd-searching">检索中…</span>
            <kbd class="cmd-esc" @click="emit('close')">ESC</kbd>
          </div>

          <div class="cmd-list">
            <div v-if="!allItems.length" class="cmd-empty">
              未找到匹配「{{ query }}」的指令或典籍，换个关键词试试。
            </div>

            <div v-for="grp in groupedItems" :key="grp.name" class="cmd-group">
              <div class="cmd-group-title">{{ grp.name }}</div>
              <button
                v-for="item in grp.items"
                :key="item.id"
                type="button"
                class="cmd-item"
                :class="{ active: item.flatIdx === selectedIndex }"
                @mouseenter="selectedIndex = item.flatIdx"
                @click="runItem(item)"
              >
                <div class="ci-main">
                  <strong>{{ item.title }}</strong>
                  <span v-if="item.sub">{{ item.sub }}</span>
                </div>
                <span v-if="item.badge" class="ci-badge">{{ item.badge }}</span>
                <svg v-else viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" class="ci-arrow">
                  <path d="M7 5l5 5-5 5" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </button>
            </div>
          </div>

          <div class="cmd-footer">
            <span><kbd>↑</kbd> <kbd>↓</kbd> 导航</span>
            <span><kbd>↵</kbd> 直达</span>
            <span><kbd>Ctrl</kbd>+<kbd>K</kbd> 随时唤起天枢指令台</span>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.cmd-scrim {
  position: fixed;
  inset: 0;
  z-index: 2100;
  background: rgba(5, 14, 13, 0.56);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: min(12vh, 96px) 16px 24px;
}

.cmd-panel {
  width: 100%;
  max-width: 600px;
  max-height: min(74vh, 560px);
  display: flex;
  flex-direction: column;
  border-radius: 18px;
  background: var(--bg-surface);
  border: 1px solid rgba(207, 169, 98, 0.34);
  box-shadow: 0 24px 64px rgba(4, 15, 13, 0.45), 0 0 0 1px rgba(59, 176, 164, 0.16);
  overflow: hidden;
}

.cmd-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-hairline);
}

.cmd-search-ic {
  color: var(--jade-700);
  flex-shrink: 0;
}

.cmd-input {
  flex: 1;
  border: none;
  background: transparent;
  color: var(--ink-900);
  font-size: 14.5px;
  outline: none;
  min-width: 0;
}

.cmd-input::placeholder {
  color: var(--ink-500);
}

.cmd-searching {
  font-size: 11.5px;
  color: var(--jade-700);
  flex-shrink: 0;
}

.cmd-esc {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 3px 7px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  color: var(--ink-500);
  background: var(--bg-subtle);
  cursor: pointer;
}

.cmd-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cmd-empty {
  padding: 28px 16px;
  text-align: center;
  font-size: 13.5px;
  color: var(--ink-500);
}

.cmd-group-title {
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--ink-500);
}

.cmd-item {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  text-align: left;
  cursor: pointer;
  color: var(--ink-900);
  transition: background 0.14s ease, border-color 0.14s ease;
}

.cmd-item.active {
  background: var(--jade-100);
  border-color: rgba(59, 176, 164, 0.3);
}

.ci-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.ci-main strong {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-900);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ci-main span {
  font-size: 12px;
  color: var(--ink-500);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ci-badge {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.16);
  color: var(--gold-500);
  flex-shrink: 0;
}

.ci-arrow {
  color: var(--ink-500);
  flex-shrink: 0;
  opacity: 0.45;
  transition: transform 0.16s ease, opacity 0.16s ease;
}

.cmd-item.active .ci-arrow {
  opacity: 1;
  color: var(--jade-700);
  transform: translateX(2px);
}

.cmd-footer {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 9px 16px;
  border-top: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  font-size: 11.5px;
  color: var(--ink-500);
}

.cmd-footer kbd {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 5px;
  border-radius: 4px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
}

.cmd-fade-enter-active,
.cmd-fade-leave-active {
  transition: opacity 0.18s ease;
}
.cmd-fade-enter-active .cmd-panel,
.cmd-fade-leave-active .cmd-panel {
  transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.18s ease;
}
.cmd-fade-enter-from,
.cmd-fade-leave-to {
  opacity: 0;
}
.cmd-fade-enter-from .cmd-panel,
.cmd-fade-leave-to .cmd-panel {
  transform: translateY(-10px) scale(0.985);
  opacity: 0;
}
</style>
