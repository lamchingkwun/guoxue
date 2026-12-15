<script setup>
const markUrl = import.meta.env.BASE_URL + 'assets/tianshu-mark.svg';
import { ref, nextTick, onMounted, onUnmounted, watch } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { useChatStore } from '../../stores/chat.js';
import { glyphFor } from '../../stores/skills.js';
import { useWebSocket } from '../../composables/useWebSocket.js';
import ConnectionBadge from './ConnectionBadge.vue';

const MENU_WIDTH = 148;
const MENU_GAP = 4;

const emit = defineEmits(['navigate']);
const router = useRouter();
const route = useRoute();
const chat = useChatStore();
const ws = useWebSocket();

const openMenuId = ref(null);
const menuPos = ref({ top: 0, left: 0 });
const editingId = ref(null);
const draft = ref('');
// A function ref: a plain `ref` inside `v-for` resolves to an array in Vue 3.
const inputEl = ref(null);
function setInputEl(el) {
  inputEl.value = el;
}

function go(to) {
  router.push(to);
  emit('navigate');
}

function newChat() {
  const id = chat.newSession();
  go(`/chat/${id}`);
}

function openSession(id) {
  chat.setActive(id);
  go(`/chat/${id}`);
}

function isActiveRoute(name) {
  return route.name === name;
}

function sessionGlyph(session) {
  return session.skill ? glyphFor(session.skill) : '💬';
}

// A chat that is mid-stream still owns a live backend child. Let the user delete it
// anyway — `onDelete` tells the backend to close that chat's session first.
function isStreaming(id) {
  return chat.isBusy(id);
}

// --- the ⋯ menu: one instance, teleported to body so the sidebar's
// `overflow-y: auto` cannot clip it ------------------------------------------
function toggleMenu(id, evt) {
  if (openMenuId.value === id) {
    closeMenu();
    return;
  }
  const rect = evt.currentTarget.getBoundingClientRect();
  menuPos.value = {
    top: rect.bottom + MENU_GAP,
    left: Math.max(MENU_GAP, rect.right - MENU_WIDTH),
  };
  openMenuId.value = id;
  nextTick(() => {
    const first = document.querySelector('.session-menu .menu-item');
    if (first) first.focus();
  });
}

function closeMenu() {
  openMenuId.value = null;
}

function focusTrigger(id) {
  const el = document.querySelector(`[data-menu-trigger="${id}"]`);
  if (el) el.focus();
}

function onDocPointer(evt) {
  if (!openMenuId.value) return;
  const t = evt.target;
  // Let the trigger's own click through, or it would close then immediately reopen.
  if (t.closest && (t.closest('.session-menu') || t.closest('.menu-btn'))) return;
  closeMenu();
}

function onKeydown(evt) {
  if (!openMenuId.value) return;

  if (evt.key === 'Escape') {
    const id = openMenuId.value;
    closeMenu();
    nextTick(() => focusTrigger(id));
    return;
  }

  // role="menu" implies arrow-key navigation; Tab alone would betray that contract.
  if (evt.key === 'ArrowDown' || evt.key === 'ArrowUp') {
    const items = Array.from(document.querySelectorAll('.session-menu .menu-item'));
    if (!items.length) return;
    evt.preventDefault();
    const current = items.indexOf(document.activeElement);
    const delta = evt.key === 'ArrowDown' ? 1 : -1;
    const next = (current + delta + items.length) % items.length;
    items[next].focus();
  }
}

// --- inline rename -----------------------------------------------------------
function startRename(id) {
  const session = chat.sessions.find((s) => s.id === id);
  if (!session) return;
  closeMenu();
  editingId.value = id;
  draft.value = session.title;
  nextTick(() => {
    if (inputEl.value) {
      inputEl.value.focus();
      inputEl.value.select();
    }
  });
}

function commitRename(id) {
  if (editingId.value !== id) return; // guards the Enter-then-blur double fire
  chat.renameSession(id, draft.value); // empty/whitespace → store keeps old title
  editingId.value = null;
  draft.value = '';
}

function cancelRename() {
  editingId.value = null;
  draft.value = '';
}

// --- delete ------------------------------------------------------------------
// Route explicitly: deleting the session you are viewing does not change
// `route.params.id`, so ChatView's watcher would never fire.
function onDelete(id) {
  closeMenu();
  ws.closeChat(id); // release the backend's `claude` child for this chat
  const wasViewing = route.params.id === id;
  const nextActive = chat.deleteSession(id);
  if (wasViewing) router.replace(nextActive ? `/chat/${nextActive}` : '/');
}

onMounted(() => {
  document.addEventListener('pointerdown', onDocPointer, true);
  document.addEventListener('keydown', onKeydown);
  window.addEventListener('resize', closeMenu);
});
onUnmounted(() => {
  document.removeEventListener('pointerdown', onDocPointer, true);
  document.removeEventListener('keydown', onKeydown);
  window.removeEventListener('resize', closeMenu);
});
watch(() => route.fullPath, closeMenu);
// `menuPos` is a snapshot of the trigger's rect; if the list reorders or shrinks the
// popover would float away from its row.
watch(() => chat.sessions.length, closeMenu);
</script>

<template>
  <aside class="sidebar" @scroll="closeMenu">
    <button class="brand" @click="go('/')">
      <img class="brand-icon" :src="markUrl" alt="" />
      <span class="brand-name">天枢阁</span>
    </button>

    <button class="pill new-chat" @click="newChat">
      <span class="plus">＋</span> 新对话
    </button>

    <nav class="nav">
      <button class="pill" :class="{ 'is-active': isActiveRoute('skills') }" @click="go('/skills')">
        <span class="ico">🧩</span> 技能库
      </button>
      <button class="pill" :class="{ 'is-active': isActiveRoute('settings') }" @click="go('/settings')">
        <span class="ico">⚙️</span> 设置
      </button>
    </nav>

    <div class="recent" v-if="chat.sessions.length">
      <div class="section-label">最近对话</div>
      <div
        v-for="s in chat.sessions"
        :key="s.id"
        class="row"
        :class="{ 'is-active': route.params.id === s.id }"
      >
        <input
          v-if="editingId === s.id"
          :ref="setInputEl"
          v-model="draft"
          class="rename-input"
          :maxlength="60"
          aria-label="重命名对话"
          @keydown.enter.prevent="commitRename(s.id)"
          @keydown.esc.prevent="cancelRename"
          @blur="commitRename(s.id)"
        />
        <button v-else class="pill recent-main" :title="s.title" @click="openSession(s.id)">
          <span class="ico">{{ sessionGlyph(s) }}</span>
          <span class="recent-title">{{ s.title }}</span>
          <span v-if="isStreaming(s.id)" class="spin streaming" aria-label="回答生成中" />
        </button>

        <button
          v-if="editingId !== s.id"
          class="menu-btn"
          type="button"
          :data-menu-trigger="s.id"
          aria-label="更多操作"
          aria-haspopup="menu"
          :aria-expanded="openMenuId === s.id ? 'true' : 'false'"
          @click="toggleMenu(s.id, $event)"
        >
          ⋯
        </button>
      </div>
    </div>

    <div class="spacer" />
    <div class="footer">
      <ConnectionBadge />
    </div>
  </aside>

  <Teleport to="body">
    <div
      v-if="openMenuId"
      class="session-menu"
      role="menu"
      :style="{ top: `${menuPos.top}px`, left: `${menuPos.left}px` }"
    >
      <button class="menu-item" role="menuitem" type="button" @click="startRename(openMenuId)">
        重命名
      </button>
      <button class="menu-item danger" role="menuitem" type="button" @click="onDelete(openMenuId)">
        删除
      </button>
    </div>
  </Teleport>
</template>

<style scoped>
.sidebar {
  width: var(--sidebar-w);
  flex-shrink: 0;
  height: 100%;
  background: var(--surface-1);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  padding: 14px 10px;
  gap: 6px;
  overflow-y: auto;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  background: none;
  border: none;
  padding: 8px 12px;
  margin-bottom: 6px;
}
.brand-icon {
  width: 30px;
  height: 30px;
}
.brand-name {
  font-family: var(--font-wordmark);
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.new-chat {
  justify-content: flex-start;
  border: 1px solid var(--border);
  background: var(--surface-2);
  margin-bottom: 6px;
}
.plus {
  font-size: 18px;
  line-height: 1;
}
.nav,
.recent {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.pill {
  justify-content: flex-start;
  width: 100%;
  font-size: 14px;
}
.ico {
  width: 20px;
  text-align: center;
}

/* A row owns the hover surface; the ⋯ is a sibling of the main button, never
   nested inside it (nested buttons are invalid HTML and swallow clicks). */
.row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 2px;
  border-radius: var(--radius-pill);
}
.row:hover {
  background: var(--surface-2);
}
.row.is-active,
.row.is-active:hover {
  background: var(--accent-dim);
}
.row.is-active .recent-main {
  color: var(--accent-strong);
}
.recent-main {
  flex: 1;
  min-width: 0;
  padding-top: 7px;
  padding-bottom: 7px;
}
.recent-main:hover {
  background: transparent;
}
.recent-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}
/* A chat can keep streaming while you look at another one. Show that. */
.streaming {
  flex-shrink: 0;
  margin-left: 4px;
}

.menu-btn {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  margin-right: 4px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  border-radius: var(--radius-sm);
  font-size: 18px;
  line-height: 1;
  display: grid;
  place-items: center;
  opacity: 0;
  transition: opacity 0.12s ease, background 0.12s ease;
}
/* Reveal on hover, on keyboard focus anywhere in the row, and while the menu is open. */
.row:hover .menu-btn,
.row:focus-within .menu-btn,
.menu-btn[aria-expanded='true'] {
  opacity: 1;
}
.menu-btn:hover {
  background: var(--surface-3);
}
.menu-btn:focus-visible {
  opacity: 1;
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.rename-input {
  flex: 1;
  min-width: 0;
  margin: 3px 0;
  padding: 6px 10px;
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  border: 1px solid var(--accent);
  color: var(--text-primary);
  font: inherit;
  font-size: 14px;
  outline: none;
}

.session-menu {
  position: fixed;
  z-index: 50;
  min-width: 148px;
  background: var(--surface-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-lg);
  padding: 4px;
  display: flex;
  flex-direction: column;
}
.menu-item {
  text-align: left;
  padding: 8px 12px;
  border: none;
  background: transparent;
  color: var(--text-primary);
  border-radius: 6px;
  font-size: 14px;
}
.menu-item:hover,
.menu-item:focus-visible {
  background: var(--surface-3);
  outline: none;
}
.menu-item.danger {
  color: var(--danger);
}
.menu-item:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.spacer {
  flex: 1;
}
.footer {
  padding: 8px 10px 4px;
}

@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    z-index: 30;
    transform: translateX(-100%);
    transition: transform 0.2s ease;
    box-shadow: var(--shadow-lg);
  }
  .sidebar.is-open {
    transform: translateX(0);
  }
}
</style>
