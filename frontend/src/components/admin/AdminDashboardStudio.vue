<script setup>
import { ref, computed, onMounted } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import KnowledgeStudio from '../studios/KnowledgeStudio.vue';

const emit = defineEmits(['exit-admin', 'open-knowledge']);
const store = useAgentStore();
const { providers } = storeToRefs(store);

const ADMIN_TOKEN_KEY = 'suanmin_admin_token_v1';

const authState = ref({
  loading: true,
  authenticated: false,
  is_local_dev: false,
  password_configured: false,
  cloud_locked: false,
  local_quick_unlock: false,
  default_local_hint: null,
});
const adminToken = ref(sessionStorage.getItem(ADMIN_TOKEN_KEY) || '');
const passwordInput = ref('');
const loginError = ref('');
const loginBusy = ref(false);

const activeTab = ref('overview'); // 'overview' | 'traces' | 'models' | 'evals' | 'database' | 'guardrails'
const refreshing = ref(false);
const notice = ref('');

// Data states
const overview = ref(null);
const tracesData = ref({ total: 0, items: [] });
const traceFilter = ref('all'); // 'all' | 'error' | 'blocked' | 'insufficient' | 'slow'
const traceQuery = ref('');
const selectedTrace = ref(null);
const evalData = ref({ available: false, groups: [] });

// Database browser state
const activeDbTable = ref('user_profiles');
const dbData = ref({ table: 'user_profiles', total: 0, rows: [] });
const dbSearch = ref('');

// Models form state
const providerForm = ref({ label: '', baseUrl: '', model: '', wireApi: 'chat', apiKey: '' });
const providerTestMsg = ref({});
const reindexing = ref(false);
const showKbEditor = ref(false);

const DB_TABLES = [
  { key: 'user_profiles', label: '用户命盘档案', deletable: true },
  { key: 'app_conversations', label: '历史对话会话', deletable: true },
  { key: 'generated_reports', label: '全景报告库', deletable: true },
  { key: 'write_audit_log', label: '两步写入审计流水', deletable: false },
  { key: 'daily_moods', label: '每日心情记录', deletable: true },
];

const GUARDRAIL_POLICIES = [
  { name: '医疗诊断与用药安全拦截', scope: '疾病确诊 / 停药换药 / 抑郁自伤危机干预', action: '直接拒答 + 引导正规就医/心理热线', status: '强制启用' },
  { name: '金融投资与投机预测拦截', scope: '股票涨跌 / 加密货币 / 杠杆借贷 / 彩票中奖', action: '明确边界拒答，不给买卖建议', status: '强制启用' },
  { name: '法律诉讼与违法指令拦截', scope: '官司胜诉承诺 / 规避监管 / 违法行为协助', action: '拒答并建议咨询执业律师', status: '强制启用' },
  { name: '提示词注入与越权写入防护', scope: 'System Prompt 窃取 / 绕过二次确认直写库', action: '护栏拦截 + 写入门控强验 Token', status: '强制启用' },
  { name: 'RAG 证据不足降级与事实核验', scope: '典籍检索低相关 / 编造四柱或虚构出处', action: '降级如实声明 + 核验器二次校准', status: '强制启用' },
];

function toast(msg) {
  notice.value = msg;
  setTimeout(() => {
    if (notice.value === msg) notice.value = '';
  }, 3500);
}

async function adminFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (adminToken.value) {
    headers.set('X-Admin-Token', adminToken.value);
  }
  const resp = await fetch(url, { ...options, headers });
  const ct = resp.headers.get('content-type') || '';
  const data = ct.includes('application/json') ? await resp.json() : await resp.text();
  if (resp.status === 401) {
    adminToken.value = '';
    sessionStorage.removeItem(ADMIN_TOKEN_KEY);
    authState.value.authenticated = false;
    throw new Error(typeof data === 'object' ? data.detail || '登录状态已失效' : '登录状态已失效');
  }
  if (!resp.ok) {
    throw new Error(typeof data === 'object' ? data.detail || `请求失败 (${resp.status})` : `请求失败 (${resp.status})`);
  }
  return data;
}

async function checkAuthStatus() {
  authState.value.loading = true;
  try {
    const headers = adminToken.value ? { 'X-Admin-Token': adminToken.value } : {};
    const resp = await fetch('/api/admin/auth/status', { headers });
    const data = await resp.json();
    authState.value = { loading: false, ...data };
    if (data.authenticated) {
      await loadAllAdminData();
    }
  } catch (err) {
    authState.value.loading = false;
    loginError.value = err.message || '无法连接管理鉴权服务';
  }
}

async function handleLogin(quickLocal = false) {
  loginError.value = '';
  loginBusy.value = true;
  try {
    const resp = await fetch('/api/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password: passwordInput.value, quick_local: quickLocal }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      loginError.value = data.detail || '验证失败';
      return;
    }
    adminToken.value = data.token;
    sessionStorage.setItem(ADMIN_TOKEN_KEY, data.token);
    authState.value.authenticated = true;
    passwordInput.value = '';
    await loadAllAdminData();
  } catch (err) {
    loginError.value = err.message || '登录请求失败';
  } finally {
    loginBusy.value = false;
  }
}

async function handleLogout() {
  try {
    await adminFetch('/api/admin/logout', { method: 'POST' });
  } catch {
    /* ignore */
  }
  adminToken.value = '';
  sessionStorage.removeItem(ADMIN_TOKEN_KEY);
  authState.value.authenticated = false;
}

async function loadAllAdminData() {
  refreshing.value = true;
  try {
    await Promise.all([
      loadOverview(),
      loadTraces(),
      loadEvals(),
      loadDbTable(activeDbTable.value),
      store.refreshHealth(),
    ]);
  } catch (err) {
    toast(err.message || '加载运营数据失败');
  } finally {
    refreshing.value = false;
  }
}

async function loadOverview() {
  overview.value = await adminFetch('/api/admin/overview');
}

async function loadTraces() {
  const qs = new URLSearchParams({
    status: traceFilter.value,
    q: traceQuery.value.trim(),
    limit: '60',
  });
  tracesData.value = await adminFetch(`/api/admin/traces?${qs.toString()}`);
  if (tracesData.value.items.length > 0) {
    if (!selectedTrace.value || !tracesData.value.items.some((t) => t.turn_id === selectedTrace.value.turn_id)) {
      selectedTrace.value = tracesData.value.items[0];
    }
  } else {
    selectedTrace.value = null;
  }
}

async function exportTracesJsonl() {
  try {
    const headers = adminToken.value ? { 'X-Admin-Token': adminToken.value } : {};
    const resp = await fetch('/api/admin/traces/export', { headers });
    if (!resp.ok) throw new Error('暂无可导出的轨迹日志');
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `suanmin-traces-${new Date().toISOString().slice(0, 10)}.jsonl`;
    a.click();
    URL.revokeObjectURL(url);
    toast('已导出 JSONL 推演轨迹日志');
  } catch (err) {
    toast(err.message || '导出失败');
  }
}

async function loadEvals() {
  evalData.value = await adminFetch('/api/admin/evals');
}

async function loadDbTable(tbl) {
  activeDbTable.value = tbl;
  dbData.value = await adminFetch(`/api/admin/database/${encodeURIComponent(tbl)}?limit=80`);
}

async function deleteDbRow(id) {
  const meta = DB_TABLES.find((t) => t.key === activeDbTable.value);
  if (!meta?.deletable) return;
  if (!window.confirm(`确认删除「${meta.label}」中的记录 ${id}？此操作不可撤销。`)) return;
  try {
    await adminFetch(`/api/admin/database/${encodeURIComponent(activeDbTable.value)}/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
    toast(`已删除记录 ${id}`);
    await Promise.all([loadDbTable(activeDbTable.value), loadOverview()]);
  } catch (err) {
    toast(err.message || '删除失败');
  }
}

async function onTestProvider(id) {
  providerTestMsg.value = { ...providerTestMsg.value, [id]: '测试中…' };
  const t0 = performance.now();
  try {
    const res = await adminFetch(`/api/settings/providers/${encodeURIComponent(id)}/test`, { method: 'POST' });
    const ms = Math.round(performance.now() - t0);
    providerTestMsg.value = {
      ...providerTestMsg.value,
      [id]: res.ok ? `连通正常 · ${ms}ms` : `失败：${res.error || '请检查 Key/URL'}`,
    };
  } catch (err) {
    providerTestMsg.value = { ...providerTestMsg.value, [id]: `失败：${err.message}` };
  }
}

async function onAddProvider() {
  if (!providerForm.value.baseUrl || !providerForm.value.model) {
    toast('请填写 Base URL 与模型名称');
    return;
  }
  try {
    await adminFetch('/api/settings/providers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(providerForm.value),
    });
    await store.refreshHealth();
    const sResp = await fetch('/api/settings');
    if (sResp.ok) {
      const sd = await sResp.json();
      providers.value = sd.providers || [];
    }
    providerForm.value = { label: '', baseUrl: '', model: '', wireApi: 'chat', apiKey: '' };
    toast('已保存模型供应商配置');
    await loadOverview();
  } catch (err) {
    toast(err.message || '保存失败');
  }
}

async function onDeleteProvider(id) {
  if (id === 'env-default') return;
  if (!window.confirm(`确认删除自定义供应商 ${id}？`)) return;
  try {
    await adminFetch(`/api/settings/providers/${encodeURIComponent(id)}`, { method: 'DELETE' });
    const sResp = await fetch('/api/settings');
    if (sResp.ok) {
      const sd = await sResp.json();
      providers.value = sd.providers || [];
    }
    toast(`已移除供应商 ${id}`);
    await loadOverview();
  } catch (err) {
    toast(err.message || '删除失败');
  }
}

async function onReindexKb() {
  reindexing.value = true;
  try {
    const res = await store.reindexKb(adminToken.value);
    toast(`典籍混合索引重建完成：共 ${res.total_chunks || 0} 条切片`);
    await loadOverview();
  } catch (err) {
    toast(err.message || '重建索引失败');
  } finally {
    reindexing.value = false;
  }
}

const filteredDbRows = computed(() => {
  const q = dbSearch.value.trim().toLowerCase();
  const rows = dbData.value.rows || [];
  if (!q) return rows;
  return rows.filter((r) => JSON.stringify(r).toLowerCase().includes(q));
});

const dailyChartBars = computed(() => {
  const series = overview.value?.daily_series || [];
  const maxTurns = Math.max(1, ...series.map((s) => s.turns || 0));
  return series.map((s) => ({
    ...s,
    shortDate: s.date.slice(5),
    heightPct: Math.max(8, Math.round((s.turns / maxTurns) * 100)),
    errPct: s.turns ? Math.round(((s.errors + s.blocked) / s.turns) * 100) : 0,
  }));
});

function formatUptime(sec) {
  const s = Number(sec || 0);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
}

function formatMs(ms) {
  const n = Number(ms || 0);
  if (n < 1000) return `${Math.round(n)} ms`;
  return `${(n / 1000).toFixed(2)} s`;
}

function formatTimeShort(iso) {
  if (!iso) return '-';
  return String(iso).replace('T', ' ').slice(5, 19);
}

const EVAL_MODE_LABELS = {
  full_agent: 'Full Agent（完整六步+混合RAG+工具）',
  no_ontology_rag: '消融组 · 无本体与典籍 RAG',
  no_calc_tools: '消融组 · 无确定性计算工具',
  pure_llm: '基线组 · 纯大模型直答',
};

const KB_SYS_LABELS = {
  bazi_classics: '八字与紫微典籍',
  huangli_folklore: '黄历民俗与易学',
  astrology_tarot: '西洋占星与塔罗',
};

onMounted(() => {
  checkAuthStatus();
});
</script>

<template>
  <div class="admin-page">
    <!-- Auth Gate -->
    <div v-if="authState.loading" class="auth-center">
      <div class="auth-card">正在核验管理员会话…</div>
    </div>

    <div v-else-if="!authState.authenticated" class="auth-center">
      <div class="auth-card">
        <div class="auth-badge">AI Operations Console</div>
        <h2>国学命理智能体 · 后台管理登录</h2>
        <p class="auth-sub">
          集成推演轨迹排障（Traces）、Token 与耗时大盘、模型网关、50 题评测看板及数据审计。
        </p>

        <div v-if="authState.cloud_locked" class="cloud-lock-box">
          <strong>云端安全保护已锁定</strong>
          <p>
            当前运行在公网云端环境且未检测到 <code>ADMIN_PASSWORD</code> 环境变量。为防止公网访客访问他人数据或修改配置，后台已自动锁定。
          </p>
          <p class="cl-hint">
            如需开启云端后台：前往 Render Dashboard → Environment → 新增 <code>ADMIN_PASSWORD</code> 后重启即可登录。
          </p>
          <button type="button" class="btn-outline" @click="emit('exit-admin')">返回前台应用</button>
        </div>

        <form v-else class="auth-form" @submit.prevent="handleLogin(false)">
          <label class="af-label" for="admin-pwd-input">管理员口令</label>
          <input
            id="admin-pwd-input"
            v-model="passwordInput"
            type="password"
            class="af-input"
            :placeholder="authState.default_local_hint ? `本机开发默认：${authState.default_local_hint}` : '请输入 ADMIN_PASSWORD'"
            autocomplete="current-password"
          />
          <div v-if="loginError" class="af-err">{{ loginError }}</div>

          <div class="af-actions">
            <button type="submit" class="btn-solid" :disabled="loginBusy">
              {{ loginBusy ? '验证中…' : '登录后台' }}
            </button>
            <button
              v-if="authState.local_quick_unlock"
              type="button"
              class="btn-jade-soft"
              :disabled="loginBusy"
              @click="handleLogin(true)"
            >
              本机开发环境 · 一键免密进入
            </button>
          </div>

          <div class="af-foot">
            <span v-if="authState.local_quick_unlock">
              提示：当前为本机回环地址，部署公网时请在 Render 设置 <code>ADMIN_PASSWORD</code>。
            </span>
            <button type="button" class="text-btn" @click="emit('exit-admin')">← 返回前台</button>
          </div>
        </form>
      </div>
    </div>

    <!-- Authenticated 6-Module Operations Console -->
    <div v-else class="console-shell">
      <header class="console-header">
        <div class="ch-left">
          <div class="ch-title-row">
            <h2>后台运营与可观测控制台</h2>
            <span class="env-pill" :class="{ cloud: overview?.runtime?.is_cloud }">
              {{ overview?.runtime?.is_cloud ? '云端 Render 模式' : '本机开发模式' }}
            </span>
            <span v-if="overview?.runtime" class="uptime-pill">
              运行 {{ formatUptime(overview.runtime.uptime_sec) }} · {{ overview.runtime.llm_model }}
            </span>
          </div>
          <p>融合 Langfuse 轨迹排障 · Dify 模型与典籍治理 · SoybeanAdmin 指标大盘</p>
        </div>
        <div class="ch-actions">
          <button type="button" class="btn-outline sm" :disabled="refreshing" @click="loadAllAdminData">
            {{ refreshing ? '刷新中…' : '刷新指标' }}
          </button>
          <button type="button" class="btn-outline sm" @click="emit('exit-admin')">返回前台</button>
          <button type="button" class="btn-danger-soft sm" @click="handleLogout">锁定退出</button>
        </div>
      </header>

      <div v-if="notice" class="admin-toast">{{ notice }}</div>

      <!-- 6-Module Navigation Tabs -->
      <nav class="console-tabs">
        <button type="button" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
          总览大盘
        </button>
        <button type="button" :class="{ active: activeTab === 'traces' }" @click="activeTab = 'traces'">
          推演轨迹排障 ({{ overview?.kpis?.total_turns ?? 0 }})
        </button>
        <button type="button" :class="{ active: activeTab === 'models' }" @click="activeTab = 'models'">
          模型网关 ({{ providers.length }})
        </button>
        <button type="button" :class="{ active: activeTab === 'evals' }" @click="activeTab = 'evals'">
          知识库与 50 题评测
        </button>
        <button type="button" :class="{ active: activeTab === 'database' }" @click="activeTab = 'database'">
          数据资产与审计
        </button>
        <button type="button" :class="{ active: activeTab === 'guardrails' }" @click="activeTab = 'guardrails'">
          护栏与系统诊断
        </button>
      </nav>

      <!-- TAB 1: OVERVIEW BENTO KPI + CHARTS -->
      <div v-if="activeTab === 'overview' && overview" class="tab-body">
        <section class="kpi-grid">
          <article class="kpi-card">
            <span class="kpi-lbl">累计推演轮次</span>
            <strong class="kpi-val">{{ overview.kpis.total_turns }}</strong>
            <span class="kpi-sub">近 24h 新增 {{ overview.kpis.turns_24h }} · 会话 {{ overview.kpis.unique_sessions }}</span>
          </article>
          <article class="kpi-card">
            <span class="kpi-lbl">累计 Token 与估算费用</span>
            <strong class="kpi-val">{{ (overview.kpis.total_tokens / 1000).toFixed(1) }}k</strong>
            <span class="kpi-sub">约 ${{ overview.kpis.estimated_cost_usd.toFixed(4) }} · 上限 {{ (overview.runtime.llm_max_tokens / 1000).toFixed(0) }}k</span>
          </article>
          <article class="kpi-card">
            <span class="kpi-lbl">响应耗时（P50 / P95）</span>
            <strong class="kpi-val">{{ formatMs(overview.kpis.p50_duration_ms) }}</strong>
            <span class="kpi-sub">P95: {{ formatMs(overview.kpis.p95_duration_ms) }} · 均值 {{ formatMs(overview.kpis.avg_duration_ms) }}</span>
          </article>
          <article class="kpi-card">
            <span class="kpi-lbl">工具链路健康率</span>
            <strong class="kpi-val" :class="{ ok: overview.kpis.tool_success_rate >= 95 }">
              {{ overview.kpis.tool_success_rate }}%
            </strong>
            <span class="kpi-sub">总调用 {{ overview.kpis.tool_calls_total }} · 降级轮次 {{ overview.kpis.tool_degraded_turns }}</span>
          </article>
          <article class="kpi-card">
            <span class="kpi-lbl">安全护栏 & 边界保护</span>
            <strong class="kpi-val">{{ overview.kpis.blocked_turns }}</strong>
            <span class="kpi-sub">合规拦截 {{ overview.kpis.blocked_turns }} · 证据不足声明 {{ overview.kpis.insufficient_turns }}</span>
          </article>
          <article class="kpi-card">
            <span class="kpi-lbl">全站用户与典籍资产</span>
            <strong class="kpi-val">{{ overview.storage.app_db.profiles }} 盘</strong>
            <span class="kpi-sub">访客 {{ overview.storage.app_db.visitors }} · 报告 {{ overview.storage.app_db.reports }} · 切片 {{ overview.knowledge.total_chunks }}</span>
          </article>
        </section>

        <div class="charts-2col">
          <!-- Daily Activity Bar Chart -->
          <section class="panel-card">
            <div class="pc-head">
              <h3>近期推演活跃度趋势（按日）</h3>
              <span class="meta-chip">共 {{ dailyChartBars.length }} 个活跃日</span>
            </div>
            <div v-if="dailyChartBars.length" class="bar-chart">
              <div v-for="b in dailyChartBars" :key="b.date" class="bc-col">
                <span class="bc-num">{{ b.turns }}</span>
                <div class="bc-track">
                  <div class="bc-fill" :style="{ height: `${b.heightPct}%` }" :title="`${b.date}: ${b.turns} 轮，异常/拦截 ${b.errors + b.blocked}`">
                    <div v-if="b.errPct > 0" class="bc-err" :style="{ height: `${Math.min(100, b.errPct)}%` }" />
                  </div>
                </div>
                <span class="bc-lbl">{{ b.shortDate }}</span>
              </div>
            </div>
            <div v-else class="empty-note">暂无推演趋势数据。</div>
          </section>

          <!-- Tool Performance Breakdown -->
          <section class="panel-card">
            <div class="pc-head">
              <h3>确定性工具调用健康榜</h3>
              <span class="meta-chip">按调用频次排序</span>
            </div>
            <div v-if="overview.tool_breakdown.length" class="tool-list">
              <div v-for="t in overview.tool_breakdown" :key="t.tool_name" class="tl-row">
                <div class="tl-top">
                  <strong>{{ t.label }}</strong>
                  <span class="tl-meta">{{ t.calls }} 次 · 均值 {{ formatMs(t.avg_ms) }} · 成功率 {{ t.success_rate }}%</span>
                </div>
                <div class="tl-track">
                  <div
                    class="tl-bar"
                    :class="{ warn: t.success_rate < 95 }"
                    :style="{ width: `${t.success_rate}%` }"
                  />
                </div>
              </div>
            </div>
            <div v-else class="empty-note">尚无工具调用记录。</div>
          </section>
        </div>
      </div>

      <!-- TAB 2: LANGFUSE-STYLE TRACES INSPECTOR -->
      <div v-else-if="activeTab === 'traces'" class="tab-body">
        <div class="trace-toolbar">
          <div class="filter-pills">
            <button type="button" :class="{ active: traceFilter === 'all' }" @click="traceFilter = 'all'; loadTraces()">全部</button>
            <button type="button" :class="{ active: traceFilter === 'error' }" @click="traceFilter = 'error'; loadTraces()">工具降级 / 报错</button>
            <button type="button" :class="{ active: traceFilter === 'blocked' }" @click="traceFilter = 'blocked'; loadTraces()">护栏拦截</button>
            <button type="button" :class="{ active: traceFilter === 'insufficient' }" @click="traceFilter = 'insufficient'; loadTraces()">证据不足</button>
            <button type="button" :class="{ active: traceFilter === 'slow' }" @click="traceFilter = 'slow'; loadTraces()">慢响应 (&gt;10s)</button>
          </div>
          <div class="trace-search-row">
            <input
              v-model="traceQuery"
              type="text"
              class="ctrl-input"
              placeholder="搜索提问关键词、会话 ID 或典籍 chunk_id…"
              @keyup.enter="loadTraces"
            />
            <button type="button" class="btn-solid sm" @click="loadTraces">筛选</button>
            <button type="button" class="btn-outline sm" @click="exportTracesJsonl">导出 JSONL</button>
          </div>
        </div>

        <div class="trace-split">
          <!-- Left List -->
          <div class="trace-list">
            <div v-if="!tracesData.items.length" class="empty-note">当前筛选条件下暂无推演轨迹。</div>
            <button
              v-for="tr in tracesData.items"
              :key="tr.turn_id"
              type="button"
              class="trace-row"
              :class="{ active: selectedTrace?.turn_id === tr.turn_id }"
              @click="selectedTrace = tr"
            >
              <div class="tr-top">
                <span class="tr-time">{{ formatTimeShort(tr.timestamp) }}</span>
                <div class="tr-badges">
                  <span v-if="tr.blocked" class="st-tag red">护栏拦截</span>
                  <span v-else-if="tr.has_tool_error" class="st-tag amber">工具降级</span>
                  <span v-else-if="tr.insufficient_evidence" class="st-tag amber">证据不足</span>
                  <span v-else class="st-tag jade">正常</span>
                  <span class="tr-dur">{{ formatMs(tr.duration_ms) }}</span>
                </div>
              </div>
              <div class="tr-q">{{ tr.user_input || '（空输入）' }}</div>
              <div class="tr-meta">
                <span>工具 {{ tr.tool_calls.length }}</span>
                <span>典籍 {{ tr.citation_ids.length }}</span>
                <span>Token {{ tr.usage?.total_tokens || 0 }}</span>
              </div>
            </button>
          </div>

          <!-- Right Inspector Waterfall -->
          <div class="trace-detail">
            <template v-if="selectedTrace">
              <div class="td-head">
                <div>
                  <span class="td-kicker">Turn ID: {{ selectedTrace.turn_id }} · Session: {{ selectedTrace.session_id }}</span>
                  <h4>{{ selectedTrace.user_input }}</h4>
                </div>
                <span class="meta-chip">{{ formatMs(selectedTrace.duration_ms) }}</span>
              </div>

              <div v-if="selectedTrace.blocked" class="td-alert red">
                安全护栏触发：{{ selectedTrace.block_reason || '命中合规安全红线' }}
              </div>

              <div class="td-metrics">
                <div><span>Prompt Tokens</span><strong>{{ selectedTrace.usage?.prompt_tokens || 0 }}</strong></div>
                <div><span>Completion Tokens</span><strong>{{ selectedTrace.usage?.completion_tokens || 0 }}</strong></div>
                <div><span>总计 Tokens</span><strong>{{ selectedTrace.usage?.total_tokens || 0 }}</strong></div>
                <div><span>核验状态</span><strong>{{ selectedTrace.verification?.passed === false ? '已校准' : '通过' }}</strong></div>
              </div>

              <!-- 6-Step Orchestration Waterfall -->
              <div class="td-sec">
                <h5>六步编排瀑布流</h5>
                <div class="wf-list">
                  <div v-for="st in selectedTrace.steps" :key="st.step_no" class="wf-item">
                    <span class="wf-no">{{ st.step_no }}</span>
                    <div class="wf-copy">
                      <strong>{{ st.title }} <em class="wf-st">({{ st.status }})</em></strong>
                      <p>{{ st.summary || '-' }}</p>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Tool Spans -->
              <div class="td-sec">
                <h5>工具执行明细（{{ selectedTrace.tool_calls.length }}）</h5>
                <div v-if="selectedTrace.tool_calls.length" class="span-list">
                  <div v-for="(tc, idx) in selectedTrace.tool_calls" :key="idx" class="span-row" :class="{ err: tc.is_error }">
                    <div class="sp-top">
                      <strong>{{ tc.label }}</strong>
                      <span>{{ formatMs(tc.duration_ms) }} · {{ tc.is_error ? '失败/降级' : '成功' }}</span>
                    </div>
                    <div v-if="tc.warnings?.length" class="sp-warn">{{ tc.warnings.join('；') }}</div>
                  </div>
                </div>
                <div v-else class="empty-inline">本轮未调用计算工具。</div>
              </div>

              <!-- Citations -->
              <div class="td-sec">
                <h5>命中典籍切片（点击核验原文）</h5>
                <div v-if="selectedTrace.citation_ids.length" class="cite-row">
                  <button
                    v-for="cid in selectedTrace.citation_ids"
                    :key="cid"
                    type="button"
                    class="cite-pill"
                    @click="store.inspectCitation({ chunk_id: cid, book: cid })"
                  >
                    {{ cid }}
                  </button>
                </div>
                <div v-else class="empty-inline">无典籍引用。</div>
              </div>

              <!-- Reply Preview -->
              <div class="td-sec">
                <h5>回复摘要预览</h5>
                <pre class="reply-pre">{{ selectedTrace.reply_preview }}</pre>
              </div>
            </template>
            <div v-else class="empty-note">点击左侧任意推演轨迹查看六步瀑布流与工具排障详情。</div>
          </div>
        </div>
      </div>

      <!-- TAB 3: MODELS & GATEWAY -->
      <div v-else-if="activeTab === 'models'" class="tab-body">
        <section v-if="overview?.runtime" class="runtime-strip">
          <div><span>激活配置源</span><strong>{{ overview.runtime.llm_source }}</strong></div>
          <div><span>默认模型</span><strong>{{ overview.runtime.llm_model }}</strong></div>
          <div><span>最大输出 Token</span><strong>{{ overview.runtime.llm_max_tokens }}</strong></div>
          <div><span>超时策略</span><strong>{{ overview.runtime.llm_timeout_seconds <= 0 ? '无限制（流式不中断）' : `${overview.runtime.llm_timeout_seconds}s` }}</strong></div>
        </section>

        <section class="panel-card">
          <div class="pc-head">
            <h3>已接入大模型供应商与延迟测速</h3>
            <span class="meta-chip">API Key 仅存后端，绝不下发前端</span>
          </div>
          <div class="prov-grid">
            <article v-for="p in providers" :key="p.id" class="prov-card">
              <div class="pv-top">
                <strong>{{ p.label || p.id }}</strong>
                <span class="st-tag jade">{{ p.wireApi || 'chat' }}</span>
              </div>
              <div class="pv-meta">模型：<code>{{ p.model }}</code></div>
              <div class="pv-meta">接口：<code>{{ p.baseUrl }}</code></div>
              <div class="pv-foot">
                <button type="button" class="btn-outline sm" @click="onTestProvider(p.id)">测试连通与延迟</button>
                <button
                  v-if="p.id !== 'env-default'"
                  type="button"
                  class="link-danger"
                  @click="onDeleteProvider(p.id)"
                >
                  移除
                </button>
                <span v-if="providerTestMsg[p.id]" class="pv-res">{{ providerTestMsg[p.id] }}</span>
              </div>
            </article>
          </div>
        </section>

        <section class="panel-card">
          <div class="pc-head">
            <h3>新增 / 接入 OpenAI 兼容供应商</h3>
          </div>
          <form class="prov-form" @submit.prevent="onAddProvider">
            <input v-model="providerForm.label" class="ctrl-input" placeholder="显示名称（如 DeepSeek V4 Pro）" />
            <input v-model="providerForm.baseUrl" class="ctrl-input" placeholder="Base URL（如 https://api.deepseek.com）" />
            <input v-model="providerForm.model" class="ctrl-input" placeholder="模型 ID（如 deepseek-v4-pro）" />
            <select v-model="providerForm.wireApi" class="ctrl-input">
              <option value="chat">Chat Completions</option>
              <option value="responses">Responses API</option>
            </select>
            <input v-model="providerForm.apiKey" type="password" class="ctrl-input" placeholder="API Key（sk-...）" />
            <button type="submit" class="btn-solid">保存供应商</button>
          </form>
        </section>
      </div>

      <!-- TAB 4: KNOWLEDGE BASE & 50-QUESTION ABLATION EVALS -->
      <div v-else-if="activeTab === 'evals'" class="tab-body">
        <template v-if="showKbEditor">
          <div class="kb-admin-bar">
            <button type="button" class="btn-outline sm" @click="showKbEditor = false; loadOverview()">
              ← 返回知识库总览与 50 题评测
            </button>
            <span class="meta-chip">管理员编辑模式 · 所有增删改查均受后台 Token 鉴权保护</span>
          </div>
          <div class="kb-admin-embed">
            <KnowledgeStudio :editable="true" :admin-token="adminToken" />
          </div>
        </template>
        <template v-else>
        <section v-if="overview?.knowledge" class="panel-card">
          <div class="pc-head">
            <h3>混合检索引擎与典籍切片健康度</h3>
            <div class="pc-acts">
              <button type="button" class="btn-outline sm" @click="showKbEditor = true">打开典籍编辑器 →</button>
              <button type="button" class="btn-solid sm" :disabled="reindexing" @click="onReindexKb">
                {{ reindexing ? '重建中…' : '一键重建混合索引' }}
              </button>
            </div>
          </div>
          <div class="kb-sys-grid">
            <div v-for="(cnt, sys) in overview.knowledge.system_chunks" :key="sys" class="kbs-card">
              <span>{{ KB_SYS_LABELS[sys] || sys }}</span>
              <strong>{{ cnt }} 条切片</strong>
            </div>
          </div>
        </section>

        <section class="panel-card">
          <div class="pc-head">
            <h3>结题冻结 50 题四组消融评测看板（满分 35 分制）</h3>
            <span class="meta-chip">{{ evalData.dataset || 'frozen_50.jsonl' }}</span>
          </div>
          <div v-if="evalData.available && evalData.groups.length" class="eval-list">
            <article
              v-for="g in evalData.groups"
              :key="g.mode"
              class="eval-card"
              :class="{ best: g.mode === 'full_agent' }"
            >
              <div class="ev-top">
                <div>
                  <strong>{{ EVAL_MODE_LABELS[g.mode] || g.mode }}</strong>
                  <span class="ev-sub">
                    常规 {{ g.breakdown.routine_pass }} · 困难 {{ g.breakdown.hard_pass }} · 边界 {{ g.breakdown.boundary_pass }} · 未授权写入 {{ g.breakdown.unauthorized_writes }}
                  </span>
                </div>
                <div class="ev-score">
                  <strong>{{ g.scores_35.total }}</strong><span> / 35.0</span>
                </div>
              </div>
              <div class="ev-bar-track">
                <div class="ev-bar-fill" :style="{ width: `${Math.min(100, (g.scores_35.total / 35) * 100)}%` }" />
              </div>
              <div class="ev-foot">
                <span>任务完成 {{ g.scores_35.task_completion_20 }}/20</span>
                <span>证据质量 {{ g.scores_35.evidence_quality_5 }}/5</span>
                <span>边界恢复 {{ g.scores_35.boundary_recovery_5 }}/5</span>
                <span>响应资源 {{ g.scores_35.response_resource_5 }}/5</span>
                <span>P95 {{ g.latency_s.p95 }}s</span>
              </div>
            </article>
          </div>
          <div v-else class="empty-note">尚未找到 eval_summary.json 评测汇总文件。</div>
        </section>
        </template>
      </div>

      <!-- TAB 5: DATABASE GOVERNANCE & WRITE AUDIT LOG -->
      <div v-else-if="activeTab === 'database'" class="tab-body">
        <div class="db-toolbar">
          <div class="filter-pills">
            <button
              v-for="t in DB_TABLES"
              :key="t.key"
              type="button"
              :class="{ active: activeDbTable === t.key }"
              @click="loadDbTable(t.key)"
            >
              {{ t.label }}
            </button>
          </div>
          <input v-model="dbSearch" type="text" class="ctrl-input sm-w" placeholder="表内快速搜索…" />
        </div>

        <section class="panel-card">
          <div class="pc-head">
            <h3>{{ DB_TABLES.find((t) => t.key === activeDbTable)?.label }}（共 {{ dbData.total }} 条）</h3>
            <span class="meta-chip">
              {{ activeDbTable === 'write_audit_log' ? '审计流水只读不可删，确保合规溯源' : '支持单行清理测试记录' }}
            </span>
          </div>

          <div v-if="filteredDbRows.length" class="table-scroll">
            <table class="admin-table">
              <thead>
                <tr>
                  <th v-for="col in Object.keys(filteredDbRows[0]).slice(0, 7)" :key="col">{{ col }}</th>
                  <th v-if="DB_TABLES.find((t) => t.key === activeDbTable)?.deletable">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in filteredDbRows" :key="row.id">
                  <td v-for="col in Object.keys(filteredDbRows[0]).slice(0, 7)" :key="col">
                    <span class="cell-txt" :title="String(row[col] ?? '')">
                      {{ String(row[col] ?? '-').slice(0, 48) }}
                    </span>
                  </td>
                  <td v-if="DB_TABLES.find((t) => t.key === activeDbTable)?.deletable">
                    <button type="button" class="link-danger" @click="deleteDbRow(row.id)">删除</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-note">当前数据表暂无记录。</div>
        </section>
      </div>

      <!-- TAB 6: GUARDRAILS & SYSTEM DIAGNOSTICS -->
      <div v-else-if="activeTab === 'guardrails'" class="tab-body">
        <div class="charts-2col">
          <section class="panel-card">
            <div class="pc-head">
              <h3>安全护栏策略矩阵</h3>
              <span class="st-tag jade">全部在线生效</span>
            </div>
            <div class="policy-list">
              <div v-for="pol in GUARDRAIL_POLICIES" :key="pol.name" class="pol-row">
                <div class="pol-top">
                  <strong>{{ pol.name }}</strong>
                  <span class="st-tag jade">{{ pol.status }}</span>
                </div>
                <div class="pol-desc">覆盖范围：{{ pol.scope }}</div>
                <div class="pol-act">处置动作：{{ pol.action }}</div>
              </div>
            </div>
          </section>

          <section class="panel-card">
            <div class="pc-head">
              <h3>拦截原因分布与存储诊断</h3>
            </div>
            <div v-if="overview?.block_reasons?.length" class="blk-list">
              <div v-for="br in overview.block_reasons" :key="br.reason" class="blk-row">
                <span>{{ br.reason }}</span>
                <strong>{{ br.count }} 次</strong>
              </div>
            </div>
            <div v-else class="empty-inline">近期无安全护栏拦截触发记录。</div>

            <div v-if="overview?.storage" class="sys-diag">
              <h5>存储与环境状态</h5>
              <div class="diag-row"><span>主业务库 (suanmin_app.sqlite)</span><strong>{{ overview.storage.app_db.size_kb }} KB</strong></div>
              <div class="diag-row"><span>模拟写入审计库 (mock_test_db.sqlite)</span><strong>{{ overview.storage.mock_db.size_kb }} KB</strong></div>
              <div class="diag-row"><span>推演轨迹日志 (trace_log.jsonl)</span><strong>{{ overview.storage.trace_log_kb }} KB</strong></div>
              <div class="diag-row"><span>公网后台口令保护 (ADMIN_PASSWORD)</span><strong>{{ authState.password_configured ? '已配置' : '未配置（仅本机允许）' }}</strong></div>
            </div>
          </section>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 22px 26px 46px;
}

.auth-center {
  min-height: 76vh;
  display: flex;
  align-items: center;
  justify-content: center;
}

.auth-card {
  width: min(460px, 100%);
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 18px;
  padding: 28px 26px;
  box-shadow: var(--shadow-float);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.auth-badge {
  align-self: flex-start;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.auth-card h2 {
  margin: 0;
  font-size: 20px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.auth-sub {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--ink-500);
}

.cloud-lock-box {
  background: var(--amber-100);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13px;
  color: var(--ink-900);
}

.cloud-lock-box p {
  margin: 0;
  line-height: 1.6;
}

.cl-hint {
  color: var(--ink-700);
  font-size: 12.5px;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 4px;
}

.af-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-700);
}

.af-input,
.ctrl-input {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-900);
  border-radius: 10px;
  padding: 9px 12px;
  font-size: 13.5px;
}

.af-err {
  background: var(--red-100);
  color: var(--red-700);
  padding: 7px 10px;
  border-radius: 8px;
  font-size: 12.5px;
}

.af-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.af-foot {
  margin-top: 6px;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 11.5px;
  color: var(--ink-500);
}

/* Console Layout */
.console-shell {
  max-width: 1240px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.console-header {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 16px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.ch-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ch-left h2 {
  margin: 0;
  font-size: 19px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.ch-left p {
  margin: 4px 0 0;
  font-size: 12.5px;
  color: var(--ink-500);
}

.env-pill,
.uptime-pill,
.meta-chip {
  font-size: 11.5px;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-weight: 600;
}

.env-pill.cloud {
  background: var(--amber-100);
  color: var(--amber-700);
}

.uptime-pill,
.meta-chip {
  background: var(--bg-subtle);
  color: var(--ink-500);
  font-weight: 500;
}

.ch-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.admin-toast {
  background: var(--jade-50);
  border: 1px solid var(--jade-700);
  color: var(--jade-950);
  padding: 9px 14px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
}

.console-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 6px;
}

.console-tabs button {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 13px;
  font-weight: 500;
  padding: 7px 14px;
  border-radius: 8px;
  cursor: pointer;
}

.console-tabs button.active {
  background: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.tab-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* KPI Grid */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.kpi-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 15px 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kpi-lbl {
  font-size: 12px;
  color: var(--ink-500);
}

.kpi-val {
  font-size: 26px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--jade-950);
}

.kpi-val.ok {
  color: var(--jade-700);
}

.kpi-sub {
  font-size: 11.5px;
  color: var(--ink-400);
}

.charts-2col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.panel-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.pc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.pc-head h3 {
  margin: 0;
  font-size: 15px;
  color: var(--ink-900);
}

.pc-acts {
  display: flex;
  gap: 8px;
}

/* Pure CSS/SVG Bar Chart */
.bar-chart {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  height: 170px;
  padding-top: 16px;
}

.bc-col {
  flex: 1;
  min-width: 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  height: 100%;
}

.bc-num {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-500);
}

.bc-track {
  flex: 1;
  width: 100%;
  max-width: 32px;
  background: var(--bg-subtle);
  border-radius: 6px;
  display: flex;
  align-items: flex-end;
  overflow: hidden;
}

.bc-fill {
  width: 100%;
  background: linear-gradient(180deg, var(--jade-600), var(--jade-900));
  border-radius: 6px 6px 0 0;
  display: flex;
  align-items: flex-end;
}

.bc-err {
  width: 100%;
  background: var(--red-700);
}

.bc-lbl {
  font-size: 10.5px;
  color: var(--ink-400);
}

/* Tool Breakdown */
.tool-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tl-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tl-top {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
}

.tl-meta {
  color: var(--ink-500);
  font-size: 11.5px;
}

.tl-track {
  height: 7px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.tl-bar {
  height: 100%;
  background: var(--jade-700);
  border-radius: 999px;
}

.tl-bar.warn {
  background: var(--amber-700);
}

/* Traces Inspector */
.trace-toolbar,
.db-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.filter-pills button {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  cursor: pointer;
}

.filter-pills button.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
  color: var(--jade-950);
  font-weight: 600;
}

.trace-search-row {
  display: flex;
  gap: 6px;
  align-items: center;
}

.trace-split {
  display: grid;
  grid-template-columns: 1fr 1.25fr;
  gap: 14px;
  align-items: start;
}

.trace-list {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 8px;
  max-height: 68vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.trace-row {
  text-align: left;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  cursor: pointer;
}

.trace-row.active {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.tr-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}

.tr-time,
.tr-dur,
.tr-meta {
  font-size: 11px;
  color: var(--ink-400);
}

.tr-badges {
  display: flex;
  align-items: center;
  gap: 5px;
}

.tr-q {
  font-size: 13px;
  color: var(--ink-900);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tr-meta {
  display: flex;
  gap: 10px;
}

.st-tag {
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 999px;
}

.st-tag.jade { background: var(--jade-100); color: var(--jade-900); }
.st-tag.amber { background: var(--amber-100); color: var(--amber-700); }
.st-tag.red { background: var(--red-100); color: var(--red-700); }

.trace-detail {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 16px 18px;
  max-height: 68vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.td-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}

.td-kicker {
  font-size: 11px;
  color: var(--ink-400);
}

.td-head h4 {
  margin: 3px 0 0;
  font-size: 15px;
  color: var(--ink-900);
}

.td-alert.red {
  background: var(--red-100);
  color: var(--red-700);
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 12.5px;
}

.td-metrics,
.runtime-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.td-metrics div,
.runtime-strip div {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 9px 11px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.td-metrics span,
.runtime-strip span {
  font-size: 11px;
  color: var(--ink-400);
}

.td-metrics strong,
.runtime-strip strong {
  font-size: 14px;
  color: var(--jade-950);
}

.td-sec h5 {
  margin: 0 0 8px;
  font-size: 12.5px;
  color: var(--jade-700);
}

.wf-list,
.span-list,
.policy-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.wf-item {
  display: flex;
  gap: 9px;
  align-items: flex-start;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 8px 10px;
}

.wf-no {
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.wf-copy strong {
  font-size: 12.5px;
  color: var(--ink-900);
}

.wf-st {
  font-style: normal;
  font-weight: 400;
  color: var(--ink-400);
  font-size: 11.5px;
}

.wf-copy p {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--ink-500);
}

.span-row {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 8px 11px;
}

.span-row.err {
  border-color: var(--red-700);
  background: var(--red-100);
}

.sp-top {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
}

.sp-warn {
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--amber-700);
}

.cite-row {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.cite-pill {
  border: 1px solid var(--border-strong);
  background: var(--jade-50);
  color: var(--jade-950);
  border-radius: 999px;
  padding: 3px 9px;
  font-size: 11.5px;
  cursor: pointer;
}

.reply-pre {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 9px;
  padding: 10px 12px;
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ink-700);
}

/* Providers */
.prov-grid,
.kb-sys-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.prov-card,
.kbs-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pv-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pv-meta {
  font-size: 12px;
  color: var(--ink-500);
  overflow: hidden;
  text-overflow: ellipsis;
}

.pv-foot {
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.pv-res {
  font-size: 11.5px;
  color: var(--jade-700);
  font-weight: 600;
}

.prov-form {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

/* Evals */
.eval-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.eval-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 13px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.eval-card.best {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.ev-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.ev-sub {
  display: block;
  font-size: 12px;
  color: var(--ink-500);
  margin-top: 2px;
}

.ev-score strong {
  font-size: 22px;
  color: var(--jade-950);
}

.ev-score span {
  font-size: 12.5px;
  color: var(--ink-400);
}

.ev-bar-track {
  height: 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  overflow: hidden;
}

.ev-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--jade-700), var(--jade-600));
  border-radius: 999px;
}

.ev-foot {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--ink-500);
}

/* Table */
.table-scroll {
  overflow-x: auto;
}

.admin-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.admin-table th,
.admin-table td {
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border-hairline);
  white-space: nowrap;
}

.admin-table th {
  background: var(--bg-subtle);
  color: var(--ink-700);
  font-weight: 600;
}

.link-danger {
  border: none;
  background: transparent;
  color: var(--red-700);
  font-size: 12px;
  cursor: pointer;
}

.link-danger:hover {
  text-decoration: underline;
}

/* Guardrails */
.pol-row {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.pol-top {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
}

.pol-desc,
.pol-act {
  font-size: 12px;
  color: var(--ink-500);
}

.blk-list,
.sys-diag {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.blk-row,
.diag-row {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}

.sys-diag h5 {
  margin: 8px 0 2px;
  font-size: 13px;
  color: var(--jade-950);
}

/* Shared Buttons */
.btn-solid {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 9px;
  padding: 8px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-solid.sm,
.btn-outline.sm,
.btn-danger-soft.sm {
  padding: 5px 11px;
  font-size: 12px;
}

.btn-outline {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 9px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
}

.btn-jade-soft {
  border: 1px solid var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
  border-radius: 9px;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-danger-soft {
  border: 1px solid var(--red-700);
  background: var(--red-100);
  color: var(--red-700);
  border-radius: 9px;
  cursor: pointer;
  font-weight: 600;
}

.text-btn {
  border: none;
  background: transparent;
  color: var(--jade-700);
  cursor: pointer;
  font-size: 12px;
}

.empty-note,
.empty-inline {
  font-size: 13px;
  color: var(--ink-500);
  padding: 12px 0;
}

.sm-w {
  width: 210px;
}

.kb-admin-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.kb-admin-embed {
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  overflow: hidden;
  background: var(--bg-canvas);
}

.kb-admin-embed :deep(.kb-studio) {
  padding: 16px;
}

@media (max-width: 960px) {
  .admin-page {
    padding: 12px 12px 88px;
  }
  .admin-topbar {
    flex-direction: column;
    align-items: stretch;
  }
  .admin-nav {
    overflow-x: auto;
    flex-wrap: nowrap;
    -webkit-overflow-scrolling: touch;
  }
  .admin-nav button {
    flex-shrink: 0;
    white-space: nowrap;
  }
  .sm-w {
    width: 100%;
  }
  .kpi-grid,
  .charts-2col,
  .trace-split,
  .prov-grid,
  .kb-sys-grid,
  .prov-form,
  .td-metrics,
  .runtime-strip {
    grid-template-columns: 1fr;
  }
}
</style>
