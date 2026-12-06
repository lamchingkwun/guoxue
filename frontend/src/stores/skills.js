import { defineStore } from 'pinia';
import { ref, computed } from 'vue';

const API = import.meta.env.VITE_API_URL || '/api';

// A stable palette; a skill's category color is derived from a hash of its name.
const CATEGORY_COLORS = [
  '#8ab4f8', '#c58af9', '#81c995', '#f28b82',
  '#fdd663', '#78d9ec', '#ff8bcb', '#f6a15b',
];

function hashColor(name) {
  let h = 0;
  for (let i = 0; i < name.length; i += 1) h = (h * 31 + name.charCodeAt(i)) >>> 0;
  return CATEGORY_COLORS[h % CATEGORY_COLORS.length];
}

// One distinct glyph per skill in the 命数天问 library; unknown skills fall back
// to their initial. Exported so the sidebar can label sessions with the same mark.
const GLYPHS = {
  bazi: '📜',
  'zhougong-dream-interpretation': '🌙',
  'zhanshi-jixiong': '📅',
  'tarot-astrology': '🔮',
  qiming: '🍼',
  'fengshui-kanyu': '🧭',
};
export function glyphFor(name) {
  if (GLYPHS[name]) return GLYPHS[name];
  const first = name.replace(/^ecc[:-]/, '').charAt(0);
  return first ? first.toUpperCase() : '✦';
}

export const useSkillsStore = defineStore('skills', () => {
  const list = ref([]);
  const query = ref('');
  const loading = ref(false);
  const error = ref(null);

  // 命数天问 spans several disciplines; the backend no longer marks one as featured.
  const featured = computed(() => list.value.find((s) => s.featured) || null);

  const filtered = computed(() => {
    const q = query.value.trim().toLowerCase();
    if (!q) return list.value;
    return list.value.filter(
      (s) =>
        s.name.toLowerCase().includes(q) ||
        (s.description || '').toLowerCase().includes(q),
    );
  });

  async function fetchSkills() {
    loading.value = true;
    error.value = null;
    try {
      const res = await fetch(`${API}/skills`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      list.value = data.map((s) => ({
        ...s,
        color: hashColor(s.name),
        glyph: glyphFor(s.name),
      }));
    } catch (err) {
      error.value = err.message;
      list.value = [];
    } finally {
      loading.value = false;
    }
  }

  return { list, query, loading, error, featured, filtered, fetchSkills };
});
