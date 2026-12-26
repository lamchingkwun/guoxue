<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { renderMarkdown, slugifyHeading } from '../../composables/useMarkdown.js';
import SpotlightCard from '../vfx/SpotlightCard.vue';

const props = defineProps({
  editable: { type: Boolean, default: false },
  adminToken: { type: String, default: '' },
});

const emit=defineEmits(['open-chat']);
function discussChunk(c) {
  const source={...c,source:currentDoc.value.source,system:activeSystem.value,source_file:currentDoc.value.filename,excerpt:c.excerpt.slice(0,2400)};
  emit('open-chat','这段话用白话怎么理解？',{title:c.book+' · '+c.chapter,facts:[c.book+' · '+c.chapter+' · '+(source.source?.edition || '版本未注明')],sources:[source],task:'依据 K1 解释原段，区分整理稿和古籍原文。'});
}
const store = useAgentStore();
const { motionLevel } = storeToRefs(store);

const SYSTEMS = [
  { key: 'bazi_classics', label: '八字典籍', desc: '穷通、三命、滴天髓、子平真诠等经典原典与法则' },
  { key: 'huangli_folklore', label: '黄历民俗', desc: '传统择日宜忌、建除十二神、神煞与民俗汇编' },
  { key: 'astrology_tarot', label: '占星塔罗', desc: '西洋占星行星宫位相位与塔罗大小阿卡纳牌义' },
];

const loadingList = ref(false);
const loadingDoc = ref(false);
const saving = ref(false);
const reindexing = ref(false);
const searching = ref(false);

const activeSystem = ref('bazi_classics');
const filterText = ref('');
const kbOverview = ref({
  systems: {},
  total_docs: 0,
  total_chunks: 0,
  documents: [],
});

const selectedFilename = ref('');
const currentDoc = ref(null);
const editorTab = ref('preview'); // 'preview' | 'edit' | 'chunks'
const editBuffer = ref('');
const confirmDeleteMode = ref(false);
const previewBodyEl = ref(null);
const chunksBodyEl = ref(null);
let suppressSystemWatch = false;

// Feedback banner
const noticeText = ref('');
const noticeType = ref('success'); // 'success' | 'error'
let noticeTimer = null;

// Live search panel
const showSearchPanel = ref(false);
const searchQuery = ref('');
const searchResult = ref(null);

// Create / Import modal
const showCreateModal = ref(false);
const createForm = ref({
  system: 'bazi_classics',
  filename: '',
  content: '',
});
const createError = ref('');
const fileInputEl = ref(null);

const filteredDocs = computed(() => {
  const docs = (kbOverview.value.documents || []).filter((d) => d.system === activeSystem.value);
  const kw = filterText.value.trim().toLowerCase();
  if (!kw) return docs;
  return docs.filter(
    (d) =>
      String(d.title || '').toLowerCase().includes(kw) ||
      String(d.filename || '').toLowerCase().includes(kw),
  );
});

const isDirty = computed(() => {
  if (!currentDoc.value) return false;
  return editBuffer.value.trim() !== String(currentDoc.value.content || '').trim();
});

function showNotice(text, type = 'success') {
  noticeText.value = text;
  noticeType.value = type;
  if (noticeTimer) clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => {
    noticeText.value = '';
  }, 4200);
}

function formatBytes(bytes) {
  if (!bytes || bytes < 1024) return `${bytes || 0} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

function formatDate(iso) {
  if (!iso) return '';
  try {
    const d = new Date(iso);
    const pad = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  } catch {
    return '';
  }
}

async function loadOverview(preferredFilename = '') {
  loadingList.value = true;
  try {
    const data = await store.listKbDocs();
    kbOverview.value = data;
    const docsInSys = (data.documents || []).filter((d) => d.system === activeSystem.value);
    const targetName =
      (preferredFilename && docsInSys.some((d) => d.filename === preferredFilename) && preferredFilename) ||
      (selectedFilename.value && docsInSys.some((d) => d.filename === selectedFilename.value) && selectedFilename.value) ||
      docsInSys[0]?.filename ||
      '';
    if (targetName) {
      await openDocument(targetName);
    } else {
      selectedFilename.value = '';
      currentDoc.value = null;
      editBuffer.value = '';
    }
  } catch (err) {
    showNotice(err.message || '加载知识库列表失败', 'error');
  } finally {
    loadingList.value = false;
  }
}

let documentRequest = 0;
async function openDocument(filename, switchTab = '', targetSystem = '') {
  if (!filename) return;
  const request = ++documentRequest;
  const sys = targetSystem || activeSystem.value;
  selectedFilename.value = filename;
  confirmDeleteMode.value = false;
  loadingDoc.value = true;
  try {
    const doc = await store.readKbDoc(sys, filename);
    if (request !== documentRequest) return;
    currentDoc.value = doc;
    editBuffer.value = doc.content || '';
    if (switchTab) editorTab.value = switchTab;
  } catch (err) {
    if (request === documentRequest) {
      currentDoc.value = null;
      showNotice('读取文档失败，请重试。', 'error');
    }
  } finally {
    if (request === documentRequest) loadingDoc.value = false;
  }
}

function flashElement(el) {
  if (!el) return;
  el.classList.remove('anchor-flash');
  // Force reflow so repeated clicks re-trigger the animation
  void el.offsetWidth;
  el.classList.add('anchor-flash');
  setTimeout(() => el.classList.remove('anchor-flash'), 1700);
}

function scrollToPreviewAnchor(rawHash) {
  const container = previewBodyEl.value;
  if (!container) return false;
  const targetSlug = slugifyHeading(rawHash);
  if (!targetSlug) return false;
  const headings = Array.from(container.querySelectorAll('h1, h2, h3, h4'));
  const hit =
    headings.find((h) => h.id === targetSlug) ||
    headings.find((h) => slugifyHeading(h.textContent) === targetSlug) ||
    headings.find((h) => slugifyHeading(h.textContent).includes(targetSlug)) ||
    headings.find((h) => targetSlug.includes(slugifyHeading(h.textContent)) && slugifyHeading(h.textContent).length >= 2);
  if (!hit) return false;
  hit.scrollIntoView({ behavior: 'smooth', block: 'start' });
  flashElement(hit);
  return true;
}

function scrollToChunkAnchor(rawHash) {
  const container = chunksBodyEl.value;
  const chunks = currentDoc.value?.chunks || [];
  if (!container || !chunks.length) return false;
  const targetSlug = slugifyHeading(rawHash);
  if (!targetSlug) return false;

  const findIdx = () => {
    if (/^(BZ|HL|AT)-[A-Z0-9]+-\d+$/.test(rawHash)) return chunks.findIndex((c) => c.chunk_id === rawHash);
    // 1. Exact chapter match
    let idx = chunks.findIndex((c) => slugifyHeading(c.chapter) === targetSlug);
    if (idx !== -1) return idx;
    // 2. Any slash-delimited heading segment exact match
    idx = chunks.findIndex((c) =>
      String(c.chapter || '')
        .split('/')
        .some((seg) => slugifyHeading(seg) === targetSlug),
    );
    if (idx !== -1) return idx;
    // 3. Chapter contains anchor slug
    idx = chunks.findIndex((c) => slugifyHeading(c.chapter).includes(targetSlug));
    if (idx !== -1) return idx;
    // 4. Book title or excerpt contains anchor
    idx = chunks.findIndex(
      (c) => slugifyHeading(c.book).includes(targetSlug) || slugifyHeading(c.excerpt).includes(targetSlug),
    );
    return idx;
  };

  const matchIdx = findIdx();
  if (matchIdx === -1) return false;
  const card = container.querySelector(`[data-chunk-idx="${matchIdx}"]`);
  if (!card) return false;
  card.scrollIntoView({ behavior: 'smooth', block: 'start' });
  flashElement(card);
  return true;
}

async function onMarkdownLinkClick(e, sourceMode = 'preview') {
  const link = e.target?.closest?.('a');
  if (!link) return;
  const rawHref = (link.getAttribute('href') || '').trim();
  if (!rawHref || /^https?:\/\//i.test(rawHref)) return;

  e.preventDefault();

  // Case 1: In-page #anchor link
  if (rawHref.startsWith('#')) {
    const decoded = decodeURIComponent(rawHref.slice(1));
    if (sourceMode === 'chunks') {
      if (scrollToChunkAnchor(decoded)) return;
      editorTab.value = 'preview';
      await nextTick();
      scrollToPreviewAnchor(decoded);
      return;
    }
    if (!scrollToPreviewAnchor(decoded)) {
      showNotice(`当前文档未找到章节「${decoded}」`, 'error');
    }
    return;
  }

  // Case 2: Cross-document .md link (with optional #section)
  const [filePartRaw, hashPartRaw = ''] = rawHref.split('#');
  const filePart = decodeURIComponent(filePartRaw).replace(/^\.\//, '');
  const hashPart = hashPartRaw ? decodeURIComponent(hashPartRaw) : '';
  const allDocs = kbOverview.value.documents || [];
  const baseName = filePart.split('/').pop();
  const targetDoc =
    allDocs.find((d) => d.system === activeSystem.value && (d.filename === filePart || d.basename === baseName)) ||
    allDocs.find((d) => d.filename === filePart || d.basename === baseName);

  if (!targetDoc) {
    showNotice(`未在知识库中找到目标文档「${filePart}」`, 'error');
    return;
  }

  if (targetDoc.system !== activeSystem.value) {
    suppressSystemWatch = true;
    activeSystem.value = targetDoc.system;
    await nextTick();
    suppressSystemWatch = false;
  }
  await openDocument(targetDoc.filename, 'preview', targetDoc.system);
  await nextTick();
  if (hashPart) {
    scrollToPreviewAnchor(hashPart);
  } else if (previewBodyEl.value) {
    previewBodyEl.value.scrollTop = 0;
  }
  showNotice(`已跳转至「${targetDoc.title}」（${targetDoc.filename}）`);
}

watch(activeSystem, async () => {
  if (suppressSystemWatch) return;
  filterText.value = '';
  searchRequest++;
  searching.value = false;
  confirmDeleteMode.value = false;
  searchResult.value = null;
  const docsInSys = (kbOverview.value.documents || []).filter((d) => d.system === activeSystem.value);
  if (docsInSys.length > 0) {
    await openDocument(docsInSys[0].filename, 'preview');
  } else {
    selectedFilename.value = '';
    currentDoc.value = null;
    editBuffer.value = '';
  }
});

async function onSaveEdit() {
  if (!props.editable || !currentDoc.value || saving.value) return;
  saving.value = true;
  try {
    const res = await store.updateKbDoc(
      currentDoc.value.system,
      currentDoc.value.filename,
      editBuffer.value,
      props.adminToken,
    );
    currentDoc.value = res.document;
    editBuffer.value = res.document.content || '';
    await loadOverview(res.document.filename);
    editorTab.value = 'preview';
    showNotice(`已保存「${res.document.filename}」并同步更新索引（${res.document.chunk_count} 条切片）`);
  } catch (err) {
    showNotice(err.message || '保存文档失败', 'error');
  } finally {
    saving.value = false;
  }
}

function resetEditBuffer() {
  if (currentDoc.value) {
    editBuffer.value = currentDoc.value.content || '';
  }
}

async function onConfirmDelete() {
  if (!props.editable || !currentDoc.value || saving.value) return;
  saving.value = true;
  const deletedName = currentDoc.value.filename;
  try {
    await store.deleteKbDoc(currentDoc.value.system, deletedName, props.adminToken);
    confirmDeleteMode.value = false;
    selectedFilename.value = '';
    currentDoc.value = null;
    editBuffer.value = '';
    await loadOverview();
    showNotice(`已删除「${deletedName}」并重建检索索引`);
  } catch (err) {
    showNotice(err.message || '删除文档失败', 'error');
  } finally {
    saving.value = false;
  }
}

function openCreateModal() {
  if (!props.editable) return;
  createError.value = '';
  createForm.value = {
    system: activeSystem.value,
    filename: '',
    content: '',
  };
  showCreateModal.value = true;
}

function fillTemplate() {
  const sysLabel = SYSTEMS.find((s) => s.key === createForm.value.system)?.label || '国学典籍';
  if (!createForm.value.filename) {
    createForm.value.filename = 'custom-notes.md';
  }
  createForm.value.content = `# ${sysLabel}自定义札记\n\n## 核心条文与释义\n在此录入需要纳入智能体检索依据的典籍原文、口诀或白话注疏。建议按二级标题分节，便于系统精准切片与溯源引用。\n\n## 实务参详要点\n- 条目一：说明适用条件与背景语境。\n- 条目二：注明传统流派差异与现代理性参考视角。`;
}

function triggerFileImport() {
  if (!props.editable) return;
  fileInputEl.value?.click();
}

function onFileSelected(e) {
  if (!props.editable) return;
  const file = e.target?.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const rawName = file.name.replace(/\.txt$/i, '.md');
    const safeName = rawName.endsWith('.md') ? rawName : `${rawName}.md`;
    createError.value = '';
    createForm.value = {
      system: activeSystem.value,
      filename: safeName.replace(/[^\u4e00-\u9fa5a-zA-Z0-9._-]/g, '-'),
      content: String(reader.result || ''),
    };
    showCreateModal.value = true;
  };
  reader.readAsText(file, 'utf-8');
  e.target.value = '';
}

async function onSubmitCreate() {
  if (!props.editable) return;
  createError.value = '';
  const fname = createForm.value.filename.trim();
  const body = createForm.value.content.trim();
  if (!fname) {
    createError.value = '请填写文档文件名。';
    return;
  }
  if (body.length < 10) {
    createError.value = '文档内容至少需要 10 个字符。';
    return;
  }
  saving.value = true;
  try {
    const res = await store.createKbDoc(
      {
        system: createForm.value.system,
        filename: fname,
        content: body,
        overwrite: false,
      },
      props.adminToken,
    );
    showCreateModal.value = false;
    activeSystem.value = res.document.system;
    await loadOverview(res.document.filename);
    editorTab.value = 'preview';
    showNotice(`已新增「${res.document.filename}」并入库（新增 ${res.document.chunk_count} 条可检索切片）`);
  } catch (err) {
    createError.value = err.message || '新增文档失败';
  } finally {
    saving.value = false;
  }
}

async function onReindex() {
  if (!props.editable || reindexing.value) return;
  reindexing.value = true;
  try {
    const res = await store.reindexKb(props.adminToken);
    await loadOverview(selectedFilename.value);
    showNotice(`检索索引已全量重建 · 当前共 ${res.total_chunks} 条典籍切片`);
  } catch (err) {
    showNotice(err.message || '重建索引失败', 'error');
  } finally {
    reindexing.value = false;
  }
}

let searchRequest = 0;
async function onRunSearch() {
  const q = searchQuery.value.trim();
  if (!q || searching.value) return;
  const request = ++searchRequest;
  searching.value = true;
  try {
    const result = await store.searchKbDirect({
      system: activeSystem.value,
      query: q,
      top_k: 4,
    });
    if (request === searchRequest) searchResult.value = result;
  } catch {
    if (request === searchRequest) showNotice('无法检索资料，请重试。', 'error');
  } finally {
    if (request === searchRequest) searching.value = false;
  }
}

async function jumpToChunkSource(chunk) {
  if (!chunk?.source_file) return;
  const path = chunk.source?.path;
  const system = path?.split('/')[0] || chunk.system;
  const filename = path?.split('/').slice(1).join('/') || chunk.source_file;
  await applyJumpTarget({ system, filename, hash: chunk.chunk_id });
}

async function applyJumpTarget(target) {
  if (!target) return;
  const allDocs = kbOverview.value.documents || [];
  const baseName = String(target.filename || '').split('/').pop();
  const matched =
    allDocs.find((d) => (!target.system || d.system === target.system) && d.filename === target.filename) ||
    allDocs.find((d) => (!target.system || d.system === target.system) && d.basename === baseName) ||
    allDocs.find((d) => d.filename === target.filename || d.basename === baseName);
  if (!matched) return;
  if (matched.system !== activeSystem.value) {
    suppressSystemWatch = true;
    activeSystem.value = matched.system;
    await nextTick();
    suppressSystemWatch = false;
  }
  const hasId = /^(BZ|HL|AT)-[A-Z0-9]+-\d+$/.test(target.hash || '');
  await openDocument(matched.filename, hasId ? 'chunks' : 'preview', matched.system);
  await nextTick();
  if (hasId) {
    if (!scrollToChunkAnchor(target.hash)) showNotice('当前版本未找到该片段，请核对文档版本。', 'error');
  } else if (target.hash) {
    scrollToPreviewAnchor(target.hash);
  }
  store.kbJumpTarget = null;
}

watch(
  () => store.kbJumpTarget,
  async (val) => {
    if (val && kbOverview.value.documents?.length) {
      await applyJumpTarget(val);
    }
  },
);

onMounted(async () => {
  await loadOverview();
  if (store.kbJumpTarget) {
    await applyJumpTarget(store.kbJumpTarget);
  }
});
</script>

<template>
  <div class="kb-studio">
    <div class="kb-inner">
      <!-- Studio Header -->
      <header class="kb-header">
        <div>
          <h2 class="kb-title">{{ editable ? '典籍知识库管理（管理员模式）' : '典籍知识库' }}</h2>
          <p class="kb-sub">
            <strong>{{ kbOverview.total_docs }}</strong> 篇整理稿 · <strong>{{ kbOverview.total_chunks }}</strong> 条资料
          </p>
        </div>
        <div class="kb-actions">
          <button
            type="button"
            class="btn-outline"
            :class="{ active: showSearchPanel }"
            :aria-expanded="showSearchPanel"
            @click="showSearchPanel = !showSearchPanel"
          >
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-3.5-3.5" stroke-linecap="round" />
            </svg>
            <span>{{ editable ? '检索测试' : '典籍检索' }}</span>
          </button>
          <template v-if="editable">
            <button type="button" class="btn-outline" :disabled="reindexing" @click="onReindex">
              <svg
                viewBox="0 0 24 24"
                width="15"
                height="15"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                :class="{ spinning: reindexing }"
              >
                <path d="M20 12a8 8 0 1 1-2.3-5.6L20 9" stroke-linecap="round" stroke-linejoin="round" />
                <path d="M20 4v5h-5" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
              <span>{{ reindexing ? '重建中…' : '重建索引' }}</span>
            </button>
            <button type="button" class="btn-outline" @click="triggerFileImport">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8">
                <path d="M12 15V4m0 0l-4 4m4-4l4 4" stroke-linecap="round" stroke-linejoin="round" />
                <path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" stroke-linecap="round" />
              </svg>
              <span>导入文件</span>
            </button>
            <input
              ref="fileInputEl"
              type="file"
              accept=".md,.markdown,.txt"
              style="display: none"
              @change="onFileSelected"
            />
            <button type="button" class="btn-primary" @click="openCreateModal">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 5v14M5 12h14" stroke-linecap="round" />
              </svg>
              <span>新建文档</span>
            </button>
          </template>
        </div>
      </header>

      <!-- Feedback Toast Banner -->
      <div v-if="noticeText" class="kb-notice" :class="noticeType">
        <span>{{ noticeText }}</span>
        <button type="button" class="notice-close" @click="noticeText = ''">×</button>
      </div>

      <!-- Three Domain Libraries Switcher -->
      <div class="system-tabs">
        <SpotlightCard
          v-for="sys in SYSTEMS"
          :key="sys.key"
          tag="button"
          type="button"
          tone="jade"
          :disabled="motionLevel === 'minimal'"
          class="sys-card"
          :aria-pressed="activeSystem === sys.key"
          :class="{ active: activeSystem === sys.key }"
          @click="activeSystem = sys.key"
        >
          <div class="sys-card-top">
            <span class="sys-name">{{ sys.label }}</span>
            <span class="sys-stat">
              {{ kbOverview.systems?.[sys.key]?.docs ?? 0 }} 篇 · {{ kbOverview.systems?.[sys.key]?.chunks ?? 0 }} 条资料
            </span>
          </div>
          <div class="sys-desc">{{ sys.desc }}</div>
        </SpotlightCard>
      </div>

      <!-- Expandable Live Hybrid Search Tester -->
      <section v-if="showSearchPanel" class="search-panel">
        <div class="search-bar-row">
          <input
            v-model="searchQuery"
            type="text"
            class="search-input" aria-label="检索词"
            :placeholder="`在「${SYSTEMS.find((s) => s.key === activeSystem)?.label}」中测试检索，例如：甲木酉月调候、搬家忌讳、愚者正位…`"
            @keydown.enter="onRunSearch"
          />
          <button type="button" class="btn-primary" :disabled="searching || !searchQuery.trim()" @click="onRunSearch">
            {{ searching ? '检索中…' : '立即检索' }}
          </button>
        </div>

        <div v-if="searchResult" class="search-results">
          <div class="search-summary">
            <span class="search-badge" :class="searchResult.insufficient_evidence ? 'warn' : 'ok'">
              {{ searchResult.insufficient_evidence ? '未找到足够依据' : `命中 ${searchResult.hit_count} 处典籍依据` }}
            </span>
            <span class="search-meta">检索范围：{{ SYSTEMS.find((s) => s.key === searchResult.system)?.label }}</span>
          </div>
          <div v-if="!searchResult.chunks?.length" class="search-empty">
            未在该领域库中检索到匹配段落，可尝试切换上方典籍分库或扩充文档内容。
          </div>
          <div v-else class="search-hit-list">
            <article v-for="(chunk, idx) in searchResult.chunks" :key="chunk.chunk_id" class="search-hit-card">
              <div class="hit-head">
                <div class="hit-title-row">
                  <span class="hit-rank">{{ idx + 1 }}</span>
                  <strong class="hit-book">{{ chunk.book }}</strong>
                  <span class="hit-chap">{{ chunk.chapter }}</span>
                </div>
                <button type="button" class="hit-jump-btn" @click="jumpToChunkSource(chunk)">查看出处</button>
              </div>
              <div
                class="hit-excerpt md-body"
                v-html="renderMarkdown(chunk.excerpt)"
                @click="onMarkdownLinkClick($event, 'search')"
              />
            </article>
          </div>
        </div>
      </section>

      <!-- Main Split Workspace: Left Doc List + Right Reader/Editor -->
      <div class="kb-workspace">
        <!-- Left Sidebar: Document List -->
        <aside class="doc-list-pane">
          <div class="doc-filter-wrap">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8">
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-3.5-3.5" stroke-linecap="round" />
            </svg>
            <input v-model="filterText" type="search" class="doc-filter-input" aria-label="筛选标题或文件名" placeholder="筛选标题或文件名…" />
          </div>

          <div v-if="loadingList" class="pane-empty">正在读取文档列表…</div>
          <div v-else-if="filteredDocs.length === 0" class="pane-empty">当前分库暂无匹配文档。</div>
          <div v-else class="doc-list">
            <button
              v-for="doc in filteredDocs"
              :key="doc.filename"
              type="button"
              class="doc-item"
              :aria-current="selectedFilename === doc.filename ? 'true' : undefined"
              :class="{ active: selectedFilename === doc.filename }"
              @click="openDocument(doc.filename)"
            >
              <div class="doc-item-title">{{ doc.title }}</div>
              <div class="doc-item-meta">
                <span v-if="editable" class="doc-fname" :title="doc.filename">{{ doc.filename }}</span>
                <span class="doc-stat-brief">{{ doc.chunk_count }} 条资料</span>
              </div>
            </button>
          </div>
        </aside>

        <!-- Right Pane: Preview / Edit / Chunks -->
        <section class="doc-detail-pane">
          <div v-if="loadingDoc" class="pane-empty">正在加载典籍内容…</div>
          <div v-else-if="!currentDoc" class="pane-empty">
            {{ editable ? '选择一篇文档或新建文档。' : '选择一篇典籍，查看全文和出处。' }}
          </div>
          <template v-else>
            <div class="detail-header">
              <div class="detail-title-group">
                <h3 class="detail-filename" :title="currentDoc.filename">{{ editable ? currentDoc.filename : currentDoc.title || currentDoc.source?.title || currentDoc.filename }}</h3>
                <div v-if="editable" class="detail-meta">
                  <span>{{ currentDoc.system_label }}</span>
                  <span>·</span>
                  <span>{{ currentDoc.chunk_count }} 条切片</span>
                  <span>·</span>
                  <span>{{ formatBytes(currentDoc.bytes) }}</span>
                  <span v-if="currentDoc.updated_at">· 更新于 {{ formatDate(currentDoc.updated_at) }}</span>
                </div>
              </div>

              <div class="detail-controls">
                <div class="mode-switch">
                  <button
                    type="button"
                    :class="{ active: editorTab === 'preview' }"
                    @click="editorTab = 'preview'"
                  >
                    阅读预览
                  </button>
                  <button
                    v-if="editable"
                    type="button"
                    :class="{ active: editorTab === 'edit' }"
                    @click="editorTab = 'edit'"
                  >
                    编辑内容
                  </button>
                  <button
                    type="button"
                    :class="{ active: editorTab === 'chunks' }"
                    @click="editorTab = 'chunks'"
                  >
                    分段阅读 ({{ currentDoc.chunk_count }})
                  </button>
                </div>

                <template v-if="editable">
                  <div v-if="!confirmDeleteMode" class="delete-wrap">
                    <button type="button" class="btn-danger-ghost" @click="confirmDeleteMode = true">
                      删除
                    </button>
                  </div>
                  <div v-else class="delete-confirm-inline">
                    <span class="del-warn-text">确认删除？</span>
                    <button type="button" class="btn-danger-solid" :disabled="saving" @click="onConfirmDelete">
                      确认
                    </button>
                    <button type="button" class="btn-outline sm" @click="confirmDeleteMode = false">取消</button>
                  </div>
                </template>
              </div>
            </div>

            <details v-if="currentDoc.source" class="source-info">
              <summary>来源与版本 · {{ currentDoc.source.review_status === 'reviewed' ? '已人工审核' : '待人工审核' }}</summary>
              <div>文内所引作者 {{ currentDoc.source.author || '未注明' }} · 年代 {{ currentDoc.source.period || '未注明' }}</div>
              <div>参考版本 {{ currentDoc.source.edition || '未注明' }}</div>
              <div>版权 {{ currentDoc.source.rights_note || '整理稿授权待核实' }}</div>
              <div>本地整理稿 SHA-256 <code>{{ currentDoc.source.sha256 }}</code></div>
              <div v-if="currentDoc.source.links?.length">
                文中链接（未经核实）
                <a v-for="(url, i) in currentDoc.source.links" :key="url" :href="url" target="_blank" rel="noopener noreferrer">{{ i + 1 }}</a>
              </div>
              <div v-else>文中未列出可用链接</div>
            </details>

            <!-- Tab 1: Formatted Markdown Preview -->
            <div
              v-if="editorTab === 'preview'"
              ref="previewBodyEl"
              class="detail-body preview-body"
              @click="onMarkdownLinkClick($event, 'preview')"
            >
              <div class="md-body kb-md-wide" v-html="renderMarkdown(currentDoc.content)" />
            </div>

            <!-- Tab 2: Markdown Editor (Admin Only) -->
            <div v-else-if="editable && editorTab === 'edit'" class="detail-body edit-body">
              <div class="editor-toolbar">
                <span class="editor-hint">
                  使用 Markdown 标题（`#` / `##`）组织章节，保存后自动重新切片并同步到检索引擎。
                </span>
                <div class="editor-actions">
                  <span v-if="isDirty" class="dirty-pill">有未保存修改</span>
                  <button type="button" class="btn-outline sm" :disabled="!isDirty || saving" @click="resetEditBuffer">
                    还原
                  </button>
                  <button type="button" class="btn-primary sm" :disabled="!isDirty || saving" @click="onSaveEdit">
                    {{ saving ? '保存并更新索引…' : '保存并更新索引' }}
                  </button>
                </div>
              </div>
              <textarea
                v-model="editBuffer"
                class="md-editor-area"
                spellcheck="false"
                placeholder="在此编辑典籍 Markdown 内容…"
              />
            </div>

            <!-- Tab 3: Indexed Chunks Breakdown -->
            <div
              v-else
              ref="chunksBodyEl"
              class="detail-body chunks-body"
              @click="onMarkdownLinkClick($event, 'chunks')"
            >
              <div v-if="!currentDoc.chunks?.length" class="pane-empty">该文档尚未生成可检索切片。</div>
              <div v-else class="chunk-list">
                <article
                  v-for="(ck, i) in currentDoc.chunks"
                  :key="ck.chunk_id"
                  :data-chunk-idx="i"
                  class="chunk-card"
                >
                  <div class="chunk-head">
                    <span class="chunk-seq">{{ ck.chunk_id }}<template v-if="ck.section_line"> · 章节始于第 {{ ck.section_line }} 行</template></span>
                    <span class="chunk-book">{{ ck.book }}</span>
                    <span class="chunk-chap">{{ ck.chapter }}</span>
                  </div>
                  <button v-if="!editable" type="button" class="btn-outline sm" @click="discussChunk(ck)">解读此段</button>
                  <div class="chunk-excerpt md-body kb-md-wide" v-html="renderMarkdown(ck.excerpt)" />
                </article>
              </div>
            </div>
          </template>
        </section>
      </div>
    </div>

    <!-- Modal: Create / Import Document (Admin Only) -->
    <div v-if="editable && showCreateModal" class="modal-scrim" @click.self="showCreateModal = false">
      <div class="create-modal">
        <div class="modal-head">
          <h3>新增知识库文档</h3>
          <button type="button" class="close-btn" @click="showCreateModal = false">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
            </svg>
          </button>
        </div>

        <div class="modal-form">
          <div class="form-row-2">
            <div class="field">
              <label>所属典籍分库</label>
              <select v-model="createForm.system" class="field-input">
                <option v-for="sys in SYSTEMS" :key="sys.key" :value="sys.key">{{ sys.label }}</option>
              </select>
            </div>
            <div class="field">
              <label>文档文件名（自动补全 .md）</label>
              <input
                v-model="createForm.filename"
                type="text"
                class="field-input"
                placeholder="例如：my-bazi-notes.md"
              />
            </div>
          </div>

          <div class="field">
            <div class="field-label-row">
              <label>文档正文（Markdown 格式）</label>
              <button type="button" class="link-btn" @click="fillTemplate">填充示例模板</button>
            </div>
            <textarea
              v-model="createForm.content"
              rows="12"
              class="field-textarea"
              placeholder="# 典籍或笔记标题&#10;&#10;## 条文与释义&#10;输入需要入库的典籍原文或知识条目…"
            />
          </div>

          <div v-if="createError" class="modal-error">{{ createError }}</div>

          <div class="modal-footer">
            <button type="button" class="btn-outline" @click="showCreateModal = false">取消</button>
            <button type="button" class="btn-primary" :disabled="saving" @click="onSubmitCreate">
              {{ saving ? '正在入库并重建索引…' : '保存并入库' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.source-info {
  padding: 8px 16px;
  font-size: 12px;
  line-height: 1.7;
  overflow-wrap: anywhere;
  border-bottom: 1px solid var(--border-subtle);
}
.source-info summary { cursor: pointer; }
.source-info a { margin-inline: 5px; color: inherit; text-decoration: underline; }

.kb-studio {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px 36px;
}

.kb-inner {
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.kb-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.kb-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 23px;
  font-weight: 700;
  color: var(--ink-900);
  letter-spacing: 0.02em;
}

.kb-sub {
  margin: 4px 0 0;
  font-size: 13.5px;
  color: var(--ink-500);
}

.kb-sub strong {
  color: var(--jade-900);
  font-weight: 600;
}

.kb-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.btn-primary,
.btn-outline,
.btn-danger-ghost,
.btn-danger-solid {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}

.btn-primary {
  background: var(--jade-900);
  border: 1px solid var(--jade-900);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
  background: var(--jade-700);
  border-color: var(--jade-700);
}

.btn-primary:disabled,
.btn-outline:disabled,
.btn-danger-solid:disabled {
  opacity: 0.52;
  cursor: not-allowed;
}

.btn-outline {
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  color: var(--ink-700);
}

.btn-outline:hover:not(:disabled),
.btn-outline.active {
  background: var(--jade-50);
  border-color: rgba(27, 99, 92, 0.35);
  color: var(--jade-900);
}

.btn-danger-ghost {
  background: transparent;
  border: 1px solid transparent;
  color: var(--red-700);
  padding: 6px 10px;
}

.btn-danger-ghost:hover {
  background: var(--red-100);
}

.btn-danger-solid {
  background: var(--red-700);
  border: 1px solid var(--red-700);
  color: #fff;
  padding: 5px 11px;
  font-size: 12.5px;
}

.btn-primary.sm,
.btn-outline.sm {
  padding: 5px 11px;
  font-size: 12.5px;
}

.spinning {
  animation: spin-slow 0.9s linear infinite;
}

.kb-notice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 13px;
  animation: fade-rise 0.18s ease;
}

.kb-notice.success {
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.25);
  color: var(--jade-900);
}

.kb-notice.error {
  background: var(--red-100);
  border: 1px solid rgba(173, 57, 51, 0.25);
  color: var(--red-700);
}

.notice-close {
  border: none;
  background: transparent;
  color: inherit;
  font-size: 16px;
  cursor: pointer;
  padding: 0 4px;
}

/* System Tabs */
.system-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.sys-card {
  text-align: left;
  padding: 13px 16px;
  border-radius: 13px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  cursor: pointer;
  transition: border-color 0.14s ease, background 0.14s ease, box-shadow 0.14s ease;
}

.sys-card:hover {
  border-color: var(--border-strong);
}

.sys-card.active {
  background: var(--jade-50);
  border-color: rgba(27, 99, 92, 0.42);
  box-shadow: 0 4px 14px rgba(20, 73, 68, 0.06);
}

.sys-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sys-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-900);
}

.sys-card.active .sys-name {
  color: var(--jade-950);
}

.sys-stat {
  font-size: 12px;
  color: var(--jade-700);
  background: rgba(27, 99, 92, 0.08);
  padding: 2px 8px;
  border-radius: 999px;
}

.sys-desc {
  margin-top: 5px;
  font-size: 12.5px;
  color: var(--ink-500);
  line-height: 1.45;
}

/* Live Search Panel */
.search-panel {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  animation: fade-rise 0.18s ease;
}

.search-bar-row {
  display: flex;
  gap: 10px;
}

.search-input {
  flex: 1;
  padding: 9px 13px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  font-size: 13.5px;
  color: var(--ink-900);
}

.search-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.search-badge {
  font-size: 12.5px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 999px;
}

.search-badge.ok {
  background: var(--jade-100);
  color: var(--jade-900);
}

.search-badge.warn {
  background: var(--amber-100);
  color: var(--amber-700);
}

.search-meta {
  font-size: 12px;
  color: var(--ink-400);
}

.search-empty {
  font-size: 13px;
  color: var(--ink-500);
  padding: 12px;
  background: var(--bg-subtle);
  border-radius: 10px;
}

.search-hit-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.search-hit-card {
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 12px 14px;
  background: var(--bg-canvas);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.hit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.hit-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  flex-wrap: wrap;
}

.hit-rank {
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--jade-900);
  color: #fff;
  font-size: 11.5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.hit-book {
  font-size: 13px;
  color: var(--ink-900);
}

.hit-chap {
  font-size: 12px;
  color: var(--ink-500);
}

.hit-jump-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-900);
  border-radius: 7px;
  padding: 3px 9px;
  font-size: 12px;
  cursor: pointer;
  flex-shrink: 0;
}

.hit-jump-btn:hover {
  background: var(--jade-50);
  border-color: rgba(27, 99, 92, 0.35);
}

.hit-excerpt {
  font-size: 13px;
  max-height: 168px;
  overflow-y: auto;
  padding-right: 4px;
  color: var(--ink-700);
  -webkit-mask-image: linear-gradient(180deg, #000 84%, transparent 100%);
  mask-image: linear-gradient(180deg, #000 84%, transparent 100%);
}

/* Split Workspace */
.kb-workspace {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 16px;
  min-height: 540px;
  align-items: stretch;
}

.doc-list-pane,
.doc-detail-pane {
  min-width: 0;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  display: flex;
  flex-direction: column;
  min-height: 540px;
  max-height: 68vh;
  overflow: hidden;
}

.doc-filter-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 13px;
  border-bottom: 1px solid var(--border-hairline);
  color: var(--ink-400);
}

.doc-filter-input {
  min-width: 0;
  flex: 1;
  border: none;
  background: transparent;
  font-size: 13px;
  color: var(--ink-900);
  outline: none;
}

.doc-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.doc-item {
  flex: 0 0 auto;
  width: 100%;
  text-align: left;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  transition: background 0.12s ease, border-color 0.12s ease;
}

.doc-item:hover {
  background: var(--bg-subtle);
}

.doc-item.active {
  background: var(--jade-50);
  border-color: rgba(27, 99, 92, 0.28);
}

.doc-item-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-900);
  line-height: 1.4;
  word-break: break-word;
}

.doc-item.active .doc-item-title {
  color: var(--jade-950);
}

.doc-item-meta {
  margin-top: 4px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  color: var(--ink-400);
}

.doc-fname {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-stat-brief {
  flex-shrink: 0;
  white-space: nowrap;
}

.pane-empty {
  padding: 36px 20px;
  text-align: center;
  font-size: 13.5px;
  color: var(--ink-400);
}

/* Right Detail Pane */
.detail-header {
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.detail-filename {
  margin: 0;
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink-900);
}

.detail-meta {
  margin-top: 3px;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-500);
}

.detail-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.mode-switch {
  display: inline-flex;
  background: var(--bg-subtle);
  padding: 3px;
  border-radius: 9px;
  border: 1px solid var(--border-hairline);
}

.mode-switch button {
  border: none;
  background: transparent;
  padding: 5px 11px;
  border-radius: 7px;
  font-size: 12.5px;
  color: var(--ink-500);
  cursor: pointer;
}

.mode-switch button.active {
  background: var(--bg-surface);
  color: var(--jade-950);
  font-weight: 600;
  box-shadow: 0 1px 4px rgba(18, 42, 38, 0.08);
}

.delete-confirm-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.del-warn-text {
  font-size: 12.5px;
  color: var(--red-700);
  font-weight: 500;
}

.detail-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.preview-body {
  padding: 20px 24px 28px;
}

.kb-md-wide {
  max-width: 100%;
}

.edit-body {
  display: flex;
  flex-direction: column;
  padding: 14px 18px 18px;
  gap: 10px;
  overflow: hidden;
}

.editor-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.editor-hint {
  font-size: 12.5px;
  color: var(--ink-500);
}

.editor-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dirty-pill {
  font-size: 11.5px;
  color: var(--amber-700);
  background: var(--amber-100);
  padding: 2px 8px;
  border-radius: 999px;
}

.md-editor-area {
  flex: 1;
  min-height: 360px;
  width: 100%;
  resize: none;
  padding: 14px 16px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-900);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "PingFang SC", monospace;
  font-size: 13.5px;
  line-height: 1.65;
}

.chunks-body {
  padding: 16px 18px 24px;
}

.chunk-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.chunk-card {
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 12px 15px;
  background: var(--bg-canvas);
}

.chunk-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.chunk-seq {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade-900);
  background: var(--jade-100);
  padding: 1px 7px;
  border-radius: 999px;
}

.chunk-book {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-900);
}

.chunk-chap {
  font-size: 12px;
  color: var(--ink-500);
}

.chunk-excerpt {
  font-size: 13.5px;
}

/* Create Modal */
.modal-scrim {
  position: fixed;
  inset: 0;
  background: rgba(15, 35, 32, 0.36);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  z-index: 60;
}

.create-modal {
  width: 100%;
  max-width: 640px;
  background: var(--bg-surface);
  border-radius: 16px;
  border: 1px solid var(--border-hairline);
  box-shadow: var(--shadow-modal);
  overflow: hidden;
}

.modal-head {
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.modal-head h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 17px;
  color: var(--ink-900);
}

.close-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  cursor: pointer;
  padding: 4px;
  border-radius: 8px;
}

.close-btn:hover {
  background: var(--bg-hover);
  color: var(--ink-900);
}

.modal-form {
  padding: 18px 20px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-row-2 {
  display: grid;
  grid-template-columns: 200px minmax(0, 1fr);
  gap: 12px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-700);
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.link-btn {
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12.5px;
  cursor: pointer;
  padding: 0;
}

.link-btn:hover {
  text-decoration: underline;
}

.field-input,
.field-textarea {
  width: 100%;
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-900);
  font-size: 13.5px;
}

.field-textarea {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "PingFang SC", monospace;
  line-height: 1.6;
  resize: vertical;
}

.modal-error {
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

@media (max-width: 960px) {
  .kb-studio { padding: 16px 12px max(24px, env(safe-area-inset-bottom)); }
  .kb-header { align-items: center; gap: 8px; }
  .kb-inner { gap: 12px; }
  .system-tabs { gap: 6px; }
  .sys-card { padding: 10px 3px; border-radius: 10px; }
  .sys-card-top { flex-direction: column; gap: 4px; }
  .sys-name { font-size: 14px; overflow-wrap: anywhere; }
  .kb-sub strong { color: var(--jade-700); }
  .sys-stat, .sys-desc { display: none; }
  .kb-workspace {
    grid-template-columns: minmax(0, 1fr);
    min-height: 0;
    gap: 12px;
  }
  .doc-list-pane { min-height: 0; height: clamp(195px, 29dvh, 315px); }
  .doc-detail-pane { min-height: 340px; height: 65dvh; max-height: none; }
  .doc-item { display: flex; gap: 12px; align-items: center; padding: 8px; }
  .doc-item-title { flex: 1; min-width: 0; }
  .doc-item-meta { margin: 0; }
  .doc-fname { display: none; }
  .preview-body { padding: 12px 14px 20px; }
  .preview-body :deep(h1) { font-size: 21px; text-wrap: balance; }
  .detail-title-group { min-width: 0; overflow-wrap: anywhere; }
  .detail-controls, .mode-switch { max-width: 100%; }
  .search-input { min-width: 0; }
  .search-panel { padding: 10px; }
  .search-bar-row button { flex-shrink: 0; }
  .search-hit-list {
    grid-template-columns: 1fr;
  }
  .form-row-2 {
    grid-template-columns: 1fr;
  }
  .detail-header {
    padding: 10px 14px;
    gap: 6px;
  }
  .mode-switch {
    flex-wrap: wrap;
  }
}
</style>
