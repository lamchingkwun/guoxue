<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import { storeToRefs } from 'pinia';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { useAgentStore } from '../../stores/agent.js';
import { charStyle } from '../../utils/wuxing.js';
import ChineseBirthPicker from '../common/ChineseBirthPicker.vue';
import CityPicker from '../common/CityPicker.vue';
import ShareCardModal from '../visuals/ShareCardModal.vue';
import ArchetypeTotemCard from '../vfx/ArchetypeTotemCard.vue';
import CelestialMotion from '../vfx/CelestialMotion.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import MagneticActionBtn from '../vfx/MagneticActionBtn.vue';

gsap.registerPlugin(ScrollTrigger);

const props = defineProps({
  pendingTarget: { type: Object, default: null },
});

const emit = defineEmits(['open-chat']);
const store = useAgentStore();
const { appProfiles, savedReports, sessionSummary, motionLevel } = storeToRefs(store);

const loading = ref(false);
const errorText = ref('');
const showCustomForm = ref(false);
const report = ref(null);
const selectedProfileId = ref('');
const selectedArchiveId = ref('');
const activeDecadeIdx = ref(0);
const activeMonthNo = ref(null);
const expandedCitations = ref({});
const showShare = ref(false);
const shareData = ref(null);
const repPageEl = ref(null);
const reportArticleEl = ref(null);
let gsapCtx = null;
let version = 0;
watch(savedReports, list => {
  if (report.value && !list.some(r => r.id === report.value.id)) {
    report.value = null;
    selectedArchiveId.value = '';
  }
});
watch(() => store.selectedId, id => {
  if (loading.value) return;
  const p = appProfiles.value.find(row => row.id === id);
  if (p) {
    syncFormFromProfile(p);
    selectedProfileId.value = id;
    if (report.value && report.value.profile_name !== p.name) {
      report.value = null;
      selectedArchiveId.value = '';
    }
  }
});

async function initScrollChoreography() {
  if (gsapCtx) {
    gsapCtx.revert();
    gsapCtx = null;
  }
  await nextTick();
  if (!report.value || !repPageEl.value || !reportArticleEl.value) return;
  if (motionLevel.value === 'minimal') return;
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    return;
  }
  // Per gsap-skills discipline: scoped gsap.context() + GPU-only y/opacity + explicit .rep-page scroller + revert on unmount
  gsapCtx = gsap.context(() => {
    const sections = reportArticleEl.value.querySelectorAll('.charts-row, .heatmap-card, .chapter-card');
    sections.forEach((sec) => {
      gsap.from(sec, {
        y: 22,
        opacity: 0,
        duration: 0.54,
        ease: 'power3.out',
        immediateRender: false,
        clearProps: 'transform,opacity',
        scrollTrigger: {
          trigger: sec,
          scroller: repPageEl.value,
          start: 'top 92%',
          once: true,
        },
      });
    });
  }, reportArticleEl.value);
  ScrollTrigger.refresh();
}

watch(
  [() => report.value?.id || report.value?.headline || '', motionLevel],
  () => {
    initScrollChoreography();
  },
);

onBeforeUnmount(() => {
  if (gsapCtx) {
    gsapCtx.revert();
    gsapCtx = null;
  }
});

const currentYear = new Date().getFullYear();
const YEAR_OPTIONS = [currentYear - 1, currentYear, currentYear + 1, currentYear + 2];

const form = ref({
  profile_name: '示例命盘',
  calendar: 'solar',
  birth_date: '1998-05-12',
  is_leap_month: false,
  birth_time: '08:30',
  time_unknown: false,
  gender: 'male',
  birth_place: '广州',
  target_year: currentYear,
  use_true_solar_time: false,
  late_zi_mode: 'same_day',
  dst_adjust: false,
});

const WX_COLORS = {
  木: '#2d7a5e',
  火: '#c4513f',
  土: '#a87d39',
  金: '#7a8288',
  水: '#2f6b8f',
};

function syncFormFromProfile(p) {
  if (!p) return;
  form.value = {
    ...form.value,
    profile_name: p.name || p.label || '我的命盘',
    calendar: p.calendar || 'solar',
    birth_date: p.birth_date || '1998-05-12',
    is_leap_month: Boolean(p.is_leap_month),
    birth_time: p.birth_time || '08:30',
    time_unknown: !p.birth_time,
    gender: p.gender ? (p.gender === 'female' || p.gender === '女' ? 'female' : 'male') : null,
    birth_place: p.birth_place || '',
    use_true_solar_time: Boolean(p.use_true_solar_time),
    late_zi_mode: p.late_zi_mode || 'same_day',
    dst_adjust: Boolean(p.dst_adjust),
  };
}

function onSelectProfileChange() {
  if (!selectedProfileId.value) return;
  const prof = appProfiles.value.find((p) => p.id === selectedProfileId.value);
  if (prof) syncFormFromProfile(prof);
}

async function onSelectArchiveChange() {
  if (!selectedArchiveId.value) return;
  await loadArchivedReport(selectedArchiveId.value);
}

async function loadArchivedReport(reportId) {
  const request = ++version;
  loading.value = true;
  errorText.value = '';
  try {
    const loaded = await store.loadAppReport(reportId);
    if (loaded && request === version) {
      applyLoadedReport(loaded);
    }
  } catch (err) {
    if (request === version) errorText.value = err.message || '加载已存档报告失败。';
  } finally {
    if (request === version) loading.value = false;
  }
}

function applyLoadedReport(rep) {
  report.value = rep;
  selectedArchiveId.value = rep?.id || '';
  expandedCitations.value = {};
  const curve = rep?.dayun_curve || [];
  const currIdx = curve.findIndex((d) => d.is_current);
  activeDecadeIdx.value = currIdx >= 0 ? currIdx : 0;
  const months = rep?.monthly_heatmap || [];
  if (months.length) {
    const best = [...months].sort((a, b) => b.score - a.score)[0];
    activeMonthNo.value = best?.month_no || 1;
  }
}

async function runGenerateReport() {
  const request = ++version;
  errorText.value = '';
  loading.value = true;
  try {
    const rep = await store.generateReportDirect({
      profile_name: form.value.profile_name.trim() || '我的命盘',
      calendar: form.value.calendar,
      birth_date: form.value.birth_date,
      is_leap_month: form.value.calendar === 'lunar' ? form.value.is_leap_month : false,
      birth_time: form.value.time_unknown ? null : form.value.birth_time || null,
      gender: form.value.gender,
      birth_place: form.value.birth_place.trim() || null,
      target_year: Number(form.value.target_year) || currentYear,
      use_true_solar_time: form.value.use_true_solar_time,
      late_zi_mode: form.value.late_zi_mode,
      dst_adjust: form.value.dst_adjust,
    });
    if (request !== version) return;
    applyLoadedReport(rep);
    showCustomForm.value = false;
  } catch (err) {
    if (request === version) errorText.value = err.message || '报告生成失败，请核对出生信息。';
  } finally {
    if (request === version) loading.value = false;
  }
}

// 5-Element Pentagon Radar Geometry
const radarSvg = computed(() => {
  const items = report.value?.radar || [];
  if (items.length !== 5) return null;
  const cx = 130;
  const cy = 126;
  const maxR = 84;
  const ptAt = (idx, ratio) => {
    const angle = (-90 + idx * 72) * (Math.PI / 180);
    return {
      x: cx + Math.cos(angle) * maxR * ratio,
      y: cy + Math.sin(angle) * maxR * ratio,
    };
  };
  const rings = [0.34, 0.67, 1].map((r) =>
    items
      .map((_, i) => {
        const p = ptAt(i, r);
        return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
      })
      .join(' '),
  );
  const axes = items.map((item, i) => {
    const outer = ptAt(i, 1);
    const labelPos = ptAt(i, 1.24);
    const valPos = ptAt(i, Math.max(0.18, (item.score || 20) / 100));
    return {
      ...item,
      color: WX_COLORS[item.element] || '#1b635c',
      outer,
      labelPos,
      valPos,
    };
  });
  const dataPoly = axes.map((a) => `${a.valPos.x.toFixed(1)},${a.valPos.y.toFixed(1)}`).join(' ');
  return { cx, cy, rings, axes, dataPoly };
});

// 80-Year Life Dayun Spline Geometry
const dayunSvg = computed(() => {
  const list = report.value?.dayun_curve || [];
  if (!list.length) return { pts: [], path: '', area: '' };
  const W = 540;
  const H = 196;
  const padX = 34;
  const padTop = 26;
  const padBot = 36;
  const stepX = list.length > 1 ? (W - padX * 2) / (list.length - 1) : 0;
  const pts = list.map((d, i) => {
    const x = padX + i * stepX;
    const norm = Math.max(0, Math.min(1, (d.score - 50) / 50));
    const y = padTop + (1 - norm) * (H - padTop - padBot);
    return { ...d, idx: i, x, y };
  });
  let path = `M ${pts[0].x} ${pts[0].y}`;
  for (let i = 1; i < pts.length; i++) {
    const prev = pts[i - 1];
    const curr = pts[i];
    const mx = (prev.x + curr.x) / 2;
    path += ` C ${mx} ${prev.y}, ${mx} ${curr.y}, ${curr.x} ${curr.y}`;
  }
  const area = `${path} L ${pts[pts.length - 1].x} ${H - padBot} L ${pts[0].x} ${H - padBot} Z`;
  return { pts, path, area };
});

const selectedDecade = computed(() => {
  const list = report.value?.dayun_curve || [];
  return list[activeDecadeIdx.value] || list[0] || null;
});

const selectedMonth = computed(() => {
  const list = report.value?.monthly_heatmap || [];
  return list.find((m) => m.month_no === activeMonthNo.value) || list[0] || null;
});

function plainExcerpt(raw) {
  return String(raw || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/^#{1,6}\s*/gm, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/[*_`~>-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 125);
}

function toggleChapterCite(chId) {
  expandedCitations.value = {
    ...expandedCitations.value,
    [chId]: !expandedCitations.value[chId],
  };
}

function jumpToChapter(chId) {
  const el = document.getElementById(`rep-ch-${chId}`);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function printReport() {
  window.print();
}

function openReportShare() {
  if (!report.value) return;
  const r = report.value;
  shareData.value = {
    filename: `panoramic-report-${r.target_year}`,
    dateLabel: String(r.target_year) + ' 年',
    headline: r.headline || '四柱随记',
    subtitle: `${(r.tags || []).join(' · ')} · ${r.meta?.ziwei_bureau || ''}`,
    score: r.monthly_heatmap?.length
      ? Math.round(r.monthly_heatmap.reduce((acc, m) => acc + m.score, 0) / r.monthly_heatmap.length)
      : undefined,
    body: r.chapters?.[0]?.plain_summary || '',
    bulletsTitle: `${r.target_year} 年度核心行动提示`,
    bullets: (r.chapters?.[3]?.actions || []).slice(0, 3),
  };
  showShare.value = true;
}

function shareChapter(ch) {
  shareData.value = {
    filename: 'suanmin-chapter', dateLabel: '文化随记',
    headline: ch.title, body: ch.plain_summary, bullets: (ch.actions || []).slice(0,3),
  };
  showShare.value = true;
}

function readReport(chapters,title){
  const r=report.value;
  const sources=chapters.flatMap(ch=>ch.citations||[]).filter(c=>c.book && c.excerpt).slice(0,4)
    .map(c=>({...c,excerpt:c.excerpt.slice(0,500)}));
  emit('open-chat','请解释「'+title+'」的依据，以及日常可以做的调整。',{
    title, sources, facts:[r.headline,...chapters.map(ch=>ch.title+' · '+ch.plain_summary+' '+(ch.insights||[]).join(' '))].filter(Boolean).slice(0,30).map(x=>x.slice(0,360)),
    task:'区分报告中的规则和推断，解释这一章，不补写其他章节。'});
}
function askChapterAi(ch){readReport([ch],ch.title)}
function askWholeReportAi(){readReport(report.value.chapters,'全景报告')}
async function handlePendingTarget(target) {
  if (!target) return;
  if (target.reportId) {
    await loadArchivedReport(target.reportId);
  } else if (target.birth_date) {
    syncFormFromProfile(target);
    selectedProfileId.value = target.id || '';
    await runGenerateReport();
  }
}

watch(
  () => props.pendingTarget,
  (val) => {
    if (val) handlePendingTarget(val);
  },
);

onMounted(async () => {
  await store.refreshAppData();
  if (props.pendingTarget) {
    await handlePendingTarget(props.pendingTarget);
    return;
  }
  // Pre-fill from primary app profile or active session profile
  const primary = appProfiles.value.find(p => p.id === store.selectedId) || appProfiles.value.find((p) => p.is_primary) || appProfiles.value[0];
  if (primary) {
    selectedProfileId.value = primary.id;
    syncFormFromProfile(primary);
  } else if (sessionSummary.value?.has_profile && sessionSummary.value?.profile) {
    syncFormFromProfile(sessionSummary.value.profile);
  }
  // Auto-open the most recent archived report if available
  if (!report.value && savedReports.value.length > 0) {
    const recent = savedReports.value.find(r => !primary || r.profile_name === primary.name);
    if (recent) await loadArchivedReport(recent.id);
  }
});
</script>

<template>
  <div ref="repPageEl" class="rep-page">
    <div class="rep-inner">
      <!-- Top Control Bar (hidden on print) -->
      <section class="rep-toolbar-card no-print">
        <div class="rep-head-row">
          <div>
            <h2>{{ store.deviceMode ? '四柱与流年笔记' : '全景报告' }}</h2>
            <p>{{ store.deviceMode ? '简版报告保存在本机' : '生成后自动保存到应用服务' }}</p>
          </div>
          <button
            type="button"
            class="btn-outline sm"
            @click="showCustomForm = !showCustomForm"
          >
            {{ showCustomForm ? '收起生辰' : '编辑生辰' }}
          </button>
        </div>

        <div class="rep-quick-bar">
          <div class="qb-field">
            <label>选择命盘档案</label>
            <select v-model="selectedProfileId" aria-label="选择档案" class="qb-select" @change="onSelectProfileChange">
              <option value="">{{ form.profile_name }}（{{ form.birth_date }} {{ form.time_unknown ? '时辰未知' : form.birth_time }}）</option>
              <option v-for="p in appProfiles" :key="p.id" :value="p.id">
                {{ p.name }} · {{ p.relation_tag }}（{{ p.birth_date }}）
              </option>
            </select>
          </div>

          <div class="qb-field year">
            <label>推演年份</label>
            <select v-model="form.target_year" aria-label="年份" class="qb-select">
              <option v-for="yr in YEAR_OPTIONS" :key="yr" :value="yr">{{ yr }} 年</option>
            </select>
          </div>

          <div v-if="savedReports.length" class="qb-field">
            <label>已存档报告 ({{ savedReports.length }})</label>
            <select v-model="selectedArchiveId" aria-label="切换报告" class="qb-select" @change="onSelectArchiveChange">
              <option value="" disabled>切换历史报告…</option>
              <option v-for="r in savedReports" :key="r.id" :value="r.id">
                {{ r.title }}
              </option>
            </select>
          </div>

          <MagneticActionBtn
            variant="gold"
            :state="loading ? 'loading' : 'idle'"
            loading-text="正在生成报告…"
            :disabled="loading"
            :magnetic="motionLevel !== 'minimal'"
            class="gen-btn"
            @click="runGenerateReport"
          >
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 3v3M12 18v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M3 12h3M18 12h3M4.9 19.1L7 17M17 7l2.1-2.1" stroke-linecap="round" />
            </svg>
            <span>生成报告</span>
          </MagneticActionBtn>
        </div>

        <!-- Expandable Custom Birth Form -->
        <div v-if="showCustomForm" class="custom-form-box">
          <div class="cf-row3">
            <div class="qb-field">
              <label>报告称呼</label>
              <input v-model="form.profile_name" class="qb-select" placeholder="如：林清 / 我的命盘" />
            </div>
            <div class="qb-field">
              <label>性别（影响大运顺逆）</label>
              <select v-model="form.gender" class="qb-select" aria-label="性别">
                <option :value="null">未提供</option>
                <option value="male">男 · 乾造</option>
                <option value="female">女 · 坤造</option>
              </select>
            </div>
            <div class="qb-field">
              <label>出生城市</label>
              <CityPicker v-model="form.birth_place" placeholder="选择出生城市" />
            </div>
          </div>

          <ChineseBirthPicker
            v-model:calendar="form.calendar"
            v-model:birth-date="form.birth_date"
            v-model:is-leap-month="form.is_leap_month"
            v-model:birth-time="form.birth_time"
            v-model:time-unknown="form.time_unknown"
          />
        </div>

        <div v-if="errorText" class="err-box">{{ errorText }}</div>
      </section>

      <!-- Empty Welcome State -->
      <section v-if="!report && !loading" class="empty-hero">
        <CelestialMotion v-if="motionLevel==='rich'" />
        <h3>{{ form.target_year }} 年度笔记</h3>
        <p>{{ store.deviceMode ? '把四柱、五行计数和当年干支整理成一页，可以保存或打印。' : '从四柱读到每月变化，按章节回看引用和行动建议。' }}</p>
      </section>

      <!-- Loading Skeleton -->
      <section v-else-if="loading && !report" class="rep-skeleton">
        <div class="sk-bar h-lg w-60" />
        <div class="sk-bar w-90" />
        <div class="sk-grid2">
          <div class="sk-card" />
          <div class="sk-card" />
        </div>
      </section>

      <!-- Full Editorial Magazine Report -->
      <article v-else-if="report?.report_type === 'local_bazi'" class="report-article">
        <section class="chapter-card">
          <h2>{{ report.title }}</h2><p class="ch-lead">{{ report.headline }}</p>
          <button class="btn-outline no-print" @click="printReport">打印或另存 PDF</button>
        </section>
        <section class="chapter-card" v-for="c of report.chapters" :key="c.title">
          <h3>{{ c.title }}</h3><p>{{ c.plain_summary }}</p><button class="btn-outline sm" @click="askChapterAi(c)">解读本章</button>
          <button v-if="c.title.includes('传统解读')" class="btn-outline no-print" @click="shareChapter(c)">分享本节</button>
        </section>
      </article>
      <article v-else-if="report" ref="reportArticleEl" class="report-article">
        <section class="chapter-card">
          <h2>先看排盘结果</h2>
          <p>四柱 · {{ Object.values(report.meta?.bazi || {}).filter(Boolean).join(' · ') }}　{{ report.meta?.birth_time === '时辰未知' ? '时辰未知，省略时柱和紫微宫位。' : '' }}</p>
          <p>以下为传统文化解读。图表分数用于比较规则，不代表现实概率。</p>
        </section>
        <!-- 1. 3D Double-Sided Collectible Holographic Soul Archetype Totem Card -->
        <ArchetypeTotemCard
          :report="report"
          :motion-level="motionLevel"
          @share="openReportShare"
          @print="printReport"
          @ask-ai="askWholeReportAi"
        />

        <!-- 2. Visual Analytics Row: 5-Element Radar + 80-Year Life Curve -->
        <section class="charts-row">
          <!-- Pentagon Radar Chart -->
          <div class="viz-card">
            <div class="vc-head">
              <h3>五行能量分布雷达</h3>
              <span class="vc-pill">偏旺：{{ report.strongest_wx }} · 宜补：{{ report.weakest_wx }}</span>
            </div>

            <div v-if="radarSvg" class="radar-wrap">
              <svg viewBox="0 0 260 248" class="radar-svg">
                <polygon
                  v-for="(pts, idx) in radarSvg.rings"
                  :key="idx"
                  :points="pts"
                  fill="none"
                  stroke="var(--border-hairline)"
                  stroke-width="1"
                />
                <line
                  v-for="ax in radarSvg.axes"
                  :key="'l-' + ax.element"
                  :x1="radarSvg.cx"
                  :y1="radarSvg.cy"
                  :x2="ax.outer.x"
                  :y2="ax.outer.y"
                  stroke="var(--border-hairline)"
                  stroke-width="1"
                />
                <polygon
                  :points="radarSvg.dataPoly"
                  fill="rgba(27, 99, 92, 0.2)"
                  stroke="#144944"
                  stroke-width="2.2"
                  stroke-linejoin="round"
                />
                <g v-for="ax in radarSvg.axes" :key="'p-' + ax.element">
                  <circle :cx="ax.valPos.x" :cy="ax.valPos.y" r="4.5" :fill="ax.color" stroke="#fff" stroke-width="1.8" />
                  <text
                    :x="ax.labelPos.x"
                    :y="ax.labelPos.y"
                    text-anchor="middle"
                    dominant-baseline="middle"
                    class="radar-lbl"
                    :fill="ax.color"
                  >
                    {{ ax.element }} {{ ax.score }}
                  </text>
                </g>
              </svg>
            </div>
            <p class="vc-foot">
              「{{ report.strongest_wx }}」代表你最顺手的天赋长板；日常适度引入「{{ report.weakest_wx }}」对应的节奏与环境有助于身心平衡。
            </p>
          </div>

          <!-- 80-Year Life Dayun Curve -->
          <div class="viz-card">
            <div class="vc-head">
              <h3>大运评分曲线</h3>
            </div>

            <div v-if="dayunSvg.pts.length" class="curve-wrap">
              <svg viewBox="0 0 540 196" class="curve-svg">
                <defs>
                  <linearGradient id="dyAreaGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#1b635c" stop-opacity="0.24" />
                    <stop offset="100%" stop-color="#1b635c" stop-opacity="0.02" />
                  </linearGradient>
                </defs>
                <line x1="28" y1="62" x2="512" y2="62" stroke="var(--border-hairline)" stroke-dasharray="3 4" />
                <line x1="28" y1="112" x2="512" y2="112" stroke="var(--border-hairline)" stroke-dasharray="3 4" />
                <path :d="dayunSvg.area" fill="url(#dyAreaGrad)" />
                <path :d="dayunSvg.path" fill="none" stroke="#1b635c" stroke-width="2.5" stroke-linecap="round" />
                <g
                  v-for="pt in dayunSvg.pts"
                  :key="pt.index"
                  class="curve-node"
                  @click="activeDecadeIdx = pt.idx"
                >
                  <circle
                    v-if="pt.idx === activeDecadeIdx || pt.is_current"
                    :cx="pt.x"
                    :cy="pt.y"
                    r="10"
                    :fill="pt.idx === activeDecadeIdx ? 'rgba(20, 73, 68, 0.14)' : 'rgba(147, 102, 33, 0.14)'"
                  />
                  <circle
                    :cx="pt.x"
                    :cy="pt.y"
                    :r="pt.idx === activeDecadeIdx ? 5.5 : 4.2"
                    :fill="pt.idx === activeDecadeIdx ? '#144944' : '#ffffff'"
                    stroke="#144944"
                    stroke-width="2"
                  />
                  <text :x="pt.x" :y="pt.y - 11" text-anchor="middle" class="cv-score">{{ pt.score }}</text>
                  <text :x="pt.x" :y="174" text-anchor="middle" class="cv-gz">{{ pt.ganzhi }}</text>
                  <text :x="pt.x" :y="189" text-anchor="middle" class="cv-age">{{ pt.start_age }}岁</text>
                </g>
              </svg>

              <div v-if="selectedDecade" class="decade-inspector">
                <div class="di-top">
                  <strong>{{ selectedDecade.ganzhi }} 大运 · {{ selectedDecade.theme }}</strong>
                  <span class="di-span">
                    {{ selectedDecade.start_age }}–{{ selectedDecade.end_age }} 岁（{{ selectedDecade.start_year }}–{{ selectedDecade.end_year }}）· {{ selectedDecade.ten_god }}
                  </span>
                </div>
                <p>{{ selectedDecade.desc }}</p>
              </div>
            </div>
            <p v-else class="vc-foot">需提供出生时间与性别才能计算大运。</p>
          </div>
        </section>

        <!-- 3. 12-Month Annual Energy Heatmap -->
        <section v-if="report.monthly_heatmap?.length" class="heatmap-card">
          <div class="vc-head">
            <h3>{{ report.target_year }} 年度十二月能量热力图</h3>
            <span class="vc-pill">绿色=高能发力 · 暖米=稳步推进 · 淡琥珀=蓄力放缓</span>
          </div>

          <div class="hm-grid">
            <button
              v-for="m in report.monthly_heatmap"
              :key="m.month_no"
              type="button"
              class="hm-tile"
              :class="[m.level, { selected: selectedMonth?.month_no === m.month_no }]"
              @click="activeMonthNo = m.month_no"
            >
              <span class="hm-lbl">{{ m.label }}</span>
              <strong class="hm-gz">{{ m.ganzhi }}</strong>
              <span class="hm-focus">{{ m.focus }}</span>
              <span class="hm-score">{{ m.score }}分</span>
            </button>
          </div>

          <div v-if="selectedMonth" class="hm-detail">
            <strong>{{ selectedMonth.label }}（{{ selectedMonth.ganzhi }} · {{ selectedMonth.ten_god }}）</strong>
            <span>
              能量指数 <b>{{ selectedMonth.score }} 分</b>，月度关键词为「{{ selectedMonth.focus }}」。
              {{
                selectedMonth.level === 'high'
                  ? '本月五行助力充沛，适合主动争取关键机会、推进重要签约或公开发表。'
                  : selectedMonth.level === 'low'
                    ? '本月节奏偏紧，建议优先打磨内功、预留时间与预算缓冲，避免冲动拍板。'
                    : '本月走势平稳有序，适合按既定计划稳扎稳打、持续交付积累。'
              }}
            </span>
          </div>
        </section>

        <!-- 4. Magazine Two-Column Chapters -->
        <section class="mag-body-grid">
          <aside class="mag-toc no-print">
            <div class="toc-title">报告章节</div>
            <button
              v-for="ch in report.chapters || []"
              :key="ch.id"
              type="button"
              class="toc-link"
              @click="jumpToChapter(ch.id)"
            >
              <span class="toc-badge">{{ ch.badge }}</span>
              <span>{{ ch.title }}</span>
            </button>
          </aside>

          <div class="mag-chapters">
            <section
              v-for="ch in report.chapters || []"
              :id="'rep-ch-' + ch.id"
              :key="ch.id"
              class="chapter-card"
            >
              <div class="ch-head">
                <div>
                  <span class="ch-badge">{{ ch.badge }}</span>
                  <h3>{{ ch.title }}</h3>
                </div>
                <button type="button" class="ch-ask-btn no-print" @click="shareChapter(ch)">分享本节</button>
                <button type="button" class="ch-ask-btn no-print" @click="askChapterAi(ch)">
                  针对本节向 AI 追问 →
                </button>
              </div>

              <p class="ch-lead">{{ ch.plain_summary }}</p>

              <div v-if="ch.insights?.length" class="ch-sub">
                <div class="ch-sub-lbl">核心洞察</div>
                <ul class="ch-list">
                  <li v-for="(ins, idx) in ch.insights" :key="idx">{{ ins }}</li>
                </ul>
              </div>

              <div v-if="ch.actions?.length" class="ch-sub actions">
                <div class="ch-sub-lbl">现实行动建议</div>
                <ul class="ch-list">
                  <li v-for="(act, idx) in ch.actions" :key="idx">{{ act }}</li>
                </ul>
              </div>

              <!-- Collapsible Verifiable RAG Citations -->
              <div v-if="ch.citations?.length" class="ch-cite-wrap">
                <button type="button" class="cite-toggle" @click="toggleChapterCite(ch.id)">
                  <span>{{ expandedCitations[ch.id] ? '收起典籍依据' : `展开典籍依据（${ch.citations.length} 处可溯源）` }}</span>
                  <svg
                    viewBox="0 0 20 20"
                    width="13"
                    height="13"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    :style="{ transform: expandedCitations[ch.id] ? 'rotate(180deg)' : 'none', transition: 'transform 0.16s ease' }"
                  >
                    <path d="M5 7.5l5 5 5-5" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                </button>
                <div v-if="expandedCitations[ch.id]" class="cite-list">
                  <button
                    v-for="c in ch.citations"
                    :key="c.chunk_id"
                    type="button"
                    class="cite-item"
                    @click="store.inspectCitation(c.chunk_id)"
                  >
                    <strong>{{ c.book }} · {{ c.chapter }}</strong>
                    <span>{{ plainExcerpt(c.excerpt) }}…</span>
                  </button>
                </div>
              </div>
            </section>
          </div>
        </section>
      </article>
    </div>

    <ShareCardModal :open="showShare" :card-data="shareData" @close="showShare = false" />
  </div>
</template>

<style scoped>
.rep-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 22px 28px 48px;
}

.rep-inner {
  max-width: 1080px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.rep-toolbar-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.rep-head-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.rep-head-row h2 {
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--jade-950);
}

.rep-head-row p {
  margin: 0;
  font-size: 13px;
  color: var(--ink-500);
}

.rep-quick-bar {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}

.qb-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  flex: 1;
  min-width: 170px;
}

.qb-field.year {
  flex: 0 0 116px;
  min-width: 110px;
}

.qb-field label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-500);
}

.qb-select {
  border: 1px solid var(--border-strong);
  border-radius: 9px;
  padding: 0 10px;
  height: 37px;
  font-size: 13px;
  background: var(--bg-surface);
  color: var(--ink-900);
  width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.gen-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  height: 37px;
}

.custom-form-box {
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cf-row3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.err-box {
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

/* Empty & Skeleton */
.empty-hero {
  background: linear-gradient(155deg, #ffffff 0%, #f5f9f8 100%);
  border: 1px solid var(--border-hairline);
  border-radius: 20px;
  padding: 46px 28px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.eh-emblem {
  width: 58px;
  height: 58px;
  border-radius: 16px;
  background: var(--jade-50);
  color: var(--jade-900);
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.empty-hero h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 20px;
  color: var(--jade-950);
}

.empty-hero p {
  margin: 0;
  max-width: 560px;
  font-size: 13.5px;
  color: var(--ink-500);
  line-height: 1.75;
}

.rep-skeleton {
  background: var(--bg-surface);
  border-radius: 18px;
  padding: 28px;
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sk-bar {
  height: 14px;
  border-radius: 8px;
  background: linear-gradient(90deg, #eeece5 25%, #f7f5ef 50%, #eeece5 75%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.5s infinite linear;
}

.sk-bar.h-lg {
  height: 28px;
}
.sk-bar.w-60 {
  width: 60%;
}
.sk-bar.w-90 {
  width: 90%;
}

.sk-grid2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.sk-card {
  height: 200px;
  border-radius: 14px;
  background: linear-gradient(90deg, #eeece5 25%, #f7f5ef 50%, #eeece5 75%);
  background-size: 200% 100%;
  animation: shimmer-slide 1.5s infinite linear;
}

/* Report Magazine Article */
.report-article {
  display: flex;
  flex-direction: column;
  gap: 18px;
  animation: fade-rise 0.25s var(--ease-spring);
}

.mag-hero-shell {
  position: relative;
}

.mh-actions-float {
  position: absolute;
  top: 22px;
  right: 24px;
  z-index: 20;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.mag-hero-atropos {
  border-radius: 20px;
}

.mag-hero {
  position: relative;
  overflow: hidden;
  background: linear-gradient(155deg, #ffffff 0%, #f4f9f8 58%, #fbf7ef 100%);
  border: 1px solid rgba(27, 99, 92, 0.2);
  border-radius: 20px;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mh-kicker-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding-right: 360px;
}

@media (max-width: 1020px) {
  .mh-actions-float {
    position: static;
    margin-bottom: 10px;
    justify-content: flex-end;
  }
  .mh-kicker-row {
    padding-right: 0;
  }
}

.rarity-badge {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 999px;
}

.mh-top-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.mh-kicker {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade-700);
  letter-spacing: 0.04em;
}

.mh-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.mh-headline {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 28px;
  line-height: 1.3;
  color: var(--jade-950);
  letter-spacing: 0.02em;
}

.mh-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.mh-tag {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 11px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.mh-meta-inline {
  font-size: 12.5px;
  color: var(--ink-500);
}

.tri-strip {
  margin-top: 4px;
  display: grid;
  grid-template-columns: 1.15fr 1fr 1fr;
  gap: 10px;
}

.tri-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.tri-lbl {
  font-size: 11px;
  color: var(--ink-400);
  font-weight: 600;
}

.tri-val {
  font-size: 13px;
  color: var(--ink-900);
  font-weight: 600;
}

.tri-pillars {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.tp-pair {
  display: inline-flex;
  gap: 2px;
}

.tp-ch {
  width: 22px;
  height: 22px;
  border-radius: 5px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
}

.tp-unk {
  font-size: 12px;
  color: var(--ink-400);
}

/* Charts Row */
.charts-row {
  display: grid;
  grid-template-columns: 0.85fr 1.35fr;
  gap: 16px;
}

.viz-card,
.heatmap-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.vc-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.vc-head h3 {
  margin: 0;
  font-size: 15.5px;
  color: var(--jade-950);
}

.vc-pill {
  font-size: 11.5px;
  color: var(--ink-500);
  background: var(--bg-subtle);
  padding: 2px 9px;
  border-radius: 999px;
}

.radar-wrap {
  display: flex;
  justify-content: center;
}

.radar-svg {
  width: 100%;
  max-width: 260px;
  height: auto;
}

.radar-lbl {
  font-size: 11.5px;
  font-weight: 700;
}

.vc-foot {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-500);
  line-height: 1.55;
}

.curve-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.curve-svg {
  width: 100%;
  height: auto;
}

.curve-node {
  cursor: pointer;
}

.cv-score {
  font-size: 11px;
  font-weight: 700;
  fill: var(--jade-900);
}

.cv-gz {
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 700;
  fill: var(--ink-900);
}

.cv-age {
  font-size: 10px;
  fill: var(--ink-400);
}

.decade-inspector {
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.2);
  border-radius: 11px;
  padding: 10px 14px;
}

.di-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 4px;
  font-size: 13px;
  color: var(--jade-950);
}

.di-span {
  font-size: 11.5px;
  color: var(--ink-500);
}

.decade-inspector p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-700);
}

/* 12-Month Heatmap */
.hm-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 8px;
}

.hm-tile {
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  cursor: pointer;
  transition: transform 0.14s var(--ease-spring), border-color 0.14s ease, box-shadow 0.14s ease;
}

.hm-tile.high {
  background: #edf7f4;
  border-color: #bfe0d6;
}

.hm-tile.mid {
  background: #faf8f2;
  border-color: #e7e1d4;
}

.hm-tile.low {
  background: #fdf4ea;
  border-color: #edd7bc;
}

.hm-tile:hover,
.hm-tile.selected {
  transform: translateY(-2px);
  border-color: var(--jade-700);
  box-shadow: 0 4px 12px rgba(20, 73, 68, 0.08);
}

.hm-lbl {
  font-size: 11px;
  color: var(--ink-500);
}

.hm-gz {
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--ink-900);
}

.hm-focus {
  font-size: 11px;
  color: var(--ink-700);
}

.hm-score {
  font-size: 11px;
  font-weight: 700;
  color: var(--jade-900);
  font-variant-numeric: tabular-nums;
}

.hm-detail {
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  font-size: 13px;
  color: var(--ink-700);
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: baseline;
}

/* Magazine Chapters */
.mag-body-grid {
  display: grid;
  grid-template-columns: 210px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.mag-toc {
  position: sticky;
  top: 12px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 14px 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.toc-title {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink-400);
  padding: 0 6px 4px;
}

.toc-link {
  border: none;
  background: transparent;
  text-align: left;
  padding: 7px 8px;
  border-radius: 8px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12.5px;
  color: var(--ink-700);
}

.toc-link:hover {
  background: var(--jade-50);
  color: var(--jade-950);
}

.toc-badge {
  font-size: 10.5px;
  color: var(--jade-700);
  font-weight: 600;
}

.mag-chapters {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.chapter-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.ch-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  flex-wrap: wrap;
}

.ch-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  color: var(--jade-700);
  background: var(--jade-50);
  padding: 2px 9px;
  border-radius: 999px;
  margin-bottom: 5px;
}

.ch-head h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 19px;
  color: var(--jade-950);
}

.ch-ask-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--jade-900);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.ch-ask-btn:hover {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.ch-lead {
  margin: 0;
  font-size: 14.5px;
  line-height: 1.8;
  color: var(--ink-900);
  padding: 12px 14px;
  border-radius: 11px;
  background: #faf9f5;
  border-left: 3px solid var(--jade-700);
}

.ch-sub {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ch-sub.actions {
  background: var(--jade-50);
  padding: 12px 14px;
  border-radius: 11px;
}

.ch-sub-lbl {
  font-size: 12px;
  font-weight: 700;
  color: var(--jade-900);
}

.ch-list {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 13.5px;
  color: var(--ink-700);
  line-height: 1.65;
}

.ch-cite-wrap {
  border-top: 1px solid var(--border-hairline);
  padding-top: 10px;
}

.cite-toggle {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 12px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 0;
}

.cite-toggle:hover {
  color: var(--jade-900);
}

.cite-list {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.cite-item {
  text-align: left;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 9px;
  padding: 9px 12px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.cite-item:hover {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.cite-item strong {
  font-size: 12.5px;
  color: var(--jade-900);
}

.cite-item span {
  font-size: 12px;
  color: var(--ink-500);
  line-height: 1.5;
}

.btn-solid {
  background: var(--jade-900);
  color: #fff;
  border: none;
  border-radius: 10px;
  padding: 8px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-solid:hover:not(:disabled) {
  background: var(--jade-700);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-outline:hover {
  background: var(--bg-subtle);
}

.btn-solid.sm,
.btn-outline.sm {
  padding: 5px 11px;
  font-size: 12px;
}

@media (max-width: 900px) {
  .charts-row,
  .tri-strip,
  .cf-row3,
  .mag-body-grid {
    grid-template-columns: 1fr;
  }
  .mag-toc {
    position: static;
    flex-direction: row;
    flex-wrap: wrap;
  }
  .hm-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .rep-page {
    padding: 14px 14px 80px;
  }
  .rep-quick-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .qb-field,
  .qb-select {
    width: 100%;
    max-width: 100%;
    min-width: 0;
  }
  .hm-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media print {
  .no-print {
    display: none !important;
  }
  .rep-page {
    overflow: visible !important;
    padding: 0 !important;
  }
  .mag-body-grid {
    grid-template-columns: 1fr !important;
  }
  .chapter-card,
  .viz-card,
  .heatmap-card,
  .mag-hero {
    break-inside: avoid;
    box-shadow: none !important;
  }
}
</style>
