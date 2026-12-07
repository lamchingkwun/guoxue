<script setup>
import { ref, onMounted } from 'vue';
import { storeToRefs } from 'pinia';
import { useAgentStore } from '../../stores/agent.js';
import { charStyle } from '../../utils/wuxing.js';
import ChineseBirthPicker from '../common/ChineseBirthPicker.vue';
import CityPicker from '../common/CityPicker.vue';
import SpotlightCard from '../vfx/SpotlightCard.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import ConstellationGallery from '../vfx/ConstellationGallery.vue';
import {
  loadDivinationJournal,
  verifyDivinationEntry,
  deleteDivinationEntry,
} from '../../utils/divinationJournal.js';

const emit = defineEmits(['open-report', 'open-daily']);
const store = useAgentStore();
const { appProfiles, savedReports, bookmarks, mockDb, moods, conversations, motionLevel } = storeToRefs(store);

const activeTab = ref('profiles'); // 'profiles' | 'constellation' | 'journal' | 'reports' | 'bookmarks' | 'records' | 'backup'
const divJournal = ref(loadDivinationJournal());

function onVerifyDiv(id, outcome) {
  divJournal.value = verifyDivinationEntry(id, outcome);
  showTip(`已记录占卜应验：「${outcome}」`);
}

function onDeleteDiv(id) {
  divJournal.value = deleteDivinationEntry(id);
}
const recordSubTab = ref('profiles'); // 'profiles' | 'divination_records' | 'almanac_reminders'
const showEditor = ref(false);
const saving = ref(false);
const notice = ref('');
const importFileEl = ref(null);

const RELATIONS = ['自己', '伴侣', '家人', '朋友', '合作伙伴'];

const form = ref({
  id: null,
  name: '',
  relation_tag: '自己',
  is_primary: false,
  calendar: 'solar',
  birth_date: '1998-05-12',
  is_leap_month: false,
  birth_time: '08:30',
  time_unknown: false,
  gender: 'male',
  birth_place: '广州',
  use_true_solar_time: false,
  late_zi_mode: 'same_day',
  dst_adjust: false,
  notes: '',
});

function showTip(txt) {
  notice.value = txt;
  setTimeout(() => {
    if (notice.value === txt) notice.value = '';
  }, 3500);
}

function openCreate() {
  form.value = {
    id: null,
    name: '',
    relation_tag: appProfiles.value.length ? '伴侣' : '自己',
    is_primary: appProfiles.value.length === 0,
    calendar: 'solar',
    birth_date: '1998-05-12',
    is_leap_month: false,
    birth_time: '08:30',
    time_unknown: false,
    gender: 'male',
    birth_place: '广州',
    use_true_solar_time: false,
    late_zi_mode: 'same_day',
    dst_adjust: false,
    notes: '',
  };
  showEditor.value = true;
}

function openEdit(p) {
  form.value = {
    id: p.id,
    name: p.name,
    relation_tag: p.relation_tag || '自己',
    is_primary: Boolean(p.is_primary),
    calendar: p.calendar || 'solar',
    birth_date: p.birth_date,
    is_leap_month: Boolean(p.is_leap_month),
    birth_time: p.birth_time || '08:30',
    time_unknown: !p.birth_time,
    gender: p.gender === 'female' ? 'female' : 'male',
    birth_place: p.birth_place || '',
    use_true_solar_time: Boolean(p.use_true_solar_time),
    late_zi_mode: p.late_zi_mode || 'same_day',
    dst_adjust: Boolean(p.dst_adjust),
    notes: p.notes || '',
  };
  showEditor.value = true;
}

async function onSaveProfile() {
  if (!form.value.name.trim()) {
    showTip('请填写档案称呼');
    return;
  }
  saving.value = true;
  try {
    const saved = await store.saveAppProfile({
      ...form.value,
      birth_time: form.value.time_unknown ? null : form.value.birth_time,
    });
    showEditor.value = false;
    if (saved?.is_primary) {
      await store.activateAppProfile(saved.id);
    }
    showTip(`已永久保存档案「${saved.name}」`);
  } catch (err) {
    showTip(err.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function onActivate(p) {
  await store.activateAppProfile(p.id);
  showTip(`已切换当前全站命盘为「${p.name}」`);
}

async function onSetPrimary(p) {
  await store.setPrimaryAppProfile(p.id);
  await store.activateAppProfile(p.id);
  showTip(`已将「${p.name}」设为主档案并生效`);
}

async function onExportBackup() {
  const data = await store.exportAppBackup();
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `suanmin-backup-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
  showTip('已导出本机全量 JSON 备份文件');
}

async function onImportSelected(e) {
  const file = e.target?.files?.[0];
  if (!file) return;
  try {
    const raw = await file.text();
    const res = await store.importAppBackup(JSON.parse(raw));
    showTip(`导入完成：档案 ${res.imported.profiles} 份、对话 ${res.imported.conversations} 组、报告 ${res.imported.reports} 份`);
  } catch (err) {
    showTip(err.message || '导入备份失败');
  } finally {
    e.target.value = '';
  }
}

function splitSummaryPillars(summary) {
  return String(summary || '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 4);
}

async function onActivateMockProfile(id) {
  await store.activateProfile(id, false);
  showTip('已将该命盘导入为当前会话生效命盘');
}

onMounted(() => {
  divJournal.value = loadDivinationJournal();
  store.refreshAppData();
  store.refreshMockDb();
});
</script>

<template>
  <div class="pc-page">
    <div class="pc-inner">
      <header class="pc-head">
        <div>
          <h2>个人中心 · 永久档案与数据管理</h2>
          <p>已开启「本地数据库 + 浏览器防丢保险箱」双写自动同步：应用更新或云端重启后自动恢复，亦支持跨设备 JSON 导出导入。</p>
        </div>
        <button type="button" class="btn-solid" @click="openCreate">+ 新增个人 / 亲友档案</button>
      </header>

      <div v-if="notice" class="pc-notice">{{ notice }}</div>

      <!-- Footprint Statistics Strip -->
      <div class="footprint-strip">
        <div class="fp-item">
          <strong>{{ appProfiles.length }}</strong>
          <span>永久命盘</span>
        </div>
        <div class="fp-item">
          <strong>{{ savedReports.length }}</strong>
          <span>全景报告</span>
        </div>
        <div class="fp-item">
          <strong>{{ moods.length }}</strong>
          <span>觉察打卡</span>
        </div>
        <div class="fp-item">
          <strong>{{ conversations.filter((c) => c.messages?.length).length }}</strong>
          <span>典籍对话</span>
        </div>
      </div>

      <div class="pc-tabs">
        <button type="button" :class="{ active: activeTab === 'profiles' }" @click="activeTab = 'profiles'">
          个人命盘档案 ({{ appProfiles.length }})
        </button>
        <button type="button" :class="{ active: activeTab === 'constellation' }" @click="activeTab = 'constellation'">
          ✦ 星轨与觉察馆
        </button>
        <button type="button" :class="{ active: activeTab === 'journal' }" @click="activeTab = 'journal'">
          占卜应验录 ({{ divJournal.length }})
        </button>
        <button type="button" :class="{ active: activeTab === 'reports' }" @click="activeTab = 'reports'">
          全景报告库 ({{ savedReports.length }})
        </button>
        <button type="button" :class="{ active: activeTab === 'bookmarks' }" @click="activeTab = 'bookmarks'">
          收藏回答 ({{ bookmarks.length }})
        </button>
        <button type="button" :class="{ active: activeTab === 'records' }" @click="activeTab = 'records'">
          推演与提醒记录 ({{ (mockDb.counts?.profiles || 0) + (mockDb.counts?.divination_records || 0) + (mockDb.counts?.almanac_reminders || 0) }})
        </button>
        <button type="button" :class="{ active: activeTab === 'backup' }" @click="activeTab = 'backup'">
          备份与隐私
        </button>
      </div>

      <!-- TAB 1B: 28-Mansion Constellation Gallery & 30-Day Mood Heatmap -->
      <ConstellationGallery v-if="activeTab === 'constellation'" :moods="moods" />

      <!-- TAB 1C: Persistent Divination History & 7-Day Verification Log -->
      <section v-else-if="activeTab === 'journal'" class="pc-journal-box">
        <div v-if="!divJournal.length" class="empty-box">
          <p>暂无占卜归档。前往「灵感占卜」完成塔罗抽牌、国学百签或梅花易数起卦后，系统将自动收录并支持 7 日应验复盘。</p>
        </div>
        <div v-else class="pcj-list">
          <article v-for="item in divJournal" :key="item.id" class="pcj-card">
            <div class="pcj-top">
              <div class="pcj-title">
                <span class="rel-chip">{{ item.kind === 'tarot' ? '塔罗' : item.kind === 'meihua' ? '梅花' : '百签' }}</span>
                <strong>{{ item.title }}</strong>
                <span v-if="item.subtitle" class="pcj-sub">{{ item.subtitle }}</span>
              </div>
              <div class="pcj-meta">
                <span>{{ item.dateStr }}</span>
                <button type="button" class="link-btn danger" @click="onDeleteDiv(item.id)">删除</button>
              </div>
            </div>
            <p v-if="item.question" class="pcj-txt">所问：{{ item.question }}</p>
            <p v-if="item.summary" class="pcj-txt muted">{{ item.summary }}</p>
            <div class="pcj-verify">
              <span v-if="item.verifiedOutcome" class="pri-chip">已复盘：{{ item.verifiedOutcome }} ✓</span>
              <template v-else>
                <span class="pcj-sub">记录现实应验：</span>
                <button type="button" class="pcj-vbtn" @click="onVerifyDiv(item.id, '高度应验')">高度应验</button>
                <button type="button" class="pcj-vbtn" @click="onVerifyDiv(item.id, '部分吻合')">部分吻合</button>
                <button type="button" class="pcj-vbtn" @click="onVerifyDiv(item.id, '另有转机')">另有转机</button>
              </template>
            </div>
          </article>
        </div>
      </section>

      <!-- TAB 1: Persistent Multi-Profiles -->
      <div v-else-if="activeTab === 'profiles'" class="prof-grid">
        <div v-if="!appProfiles.length" class="empty-box">
          <p>还没有建立长期档案。点击右上角「+ 新增个人 / 亲友档案」，全站所有工作台将自动同步你的专属命盘。</p>
          <button type="button" class="btn-solid" @click="openCreate">立即建立我的主档案</button>
        </div>

        <SpotlightCard
          v-for="p in appProfiles"
          :key="p.id"
          tag="article"
          tone="jade"
          :disabled="motionLevel === 'minimal'"
          class="prof-card"
          :class="{ primary: p.is_primary }"
        >
          <template #overlay>
            <BorderBeam :active="p.is_primary && motionLevel !== 'minimal'" :duration="8.5" />
          </template>
          <div class="pf-top">
            <div class="pf-title-row">
              <strong>{{ p.name }}</strong>
              <span class="rel-chip">{{ p.relation_tag }}</span>
              <span v-if="p.is_primary" class="pri-chip">主档案</span>
            </div>
            <div class="pf-mini-acts">
              <button type="button" class="link-btn" @click="openEdit(p)">编辑</button>
              <button type="button" class="link-btn danger" @click="store.deleteAppProfile(p.id)">删除</button>
            </div>
          </div>

          <div class="pf-meta">
            <span>{{ p.calendar === 'lunar' ? '农历' : '公历' }} {{ p.birth_date }}</span>
            <span>{{ p.birth_time || '时辰未知' }}</span>
            <span v-if="p.gender">{{ p.gender === 'male' ? '男' : '女' }}</span>
            <span v-if="p.birth_place">{{ p.birth_place }}</span>
          </div>

          <!-- Color-coded Mini Four Pillars -->
          <div v-if="p.bazi_summary" class="pf-pillars">
            <div v-for="(gz, idx) in splitSummaryPillars(p.bazi_summary)" :key="idx" class="pf-pil">
              <template v-if="gz !== '未知'">
                <span :style="charStyle(gz[0])" class="pf-ch">{{ gz[0] }}</span>
                <span :style="charStyle(gz[1])" class="pf-ch">{{ gz[1] }}</span>
              </template>
              <span v-else class="pf-unk">未知</span>
            </div>
          </div>

          <div v-if="p.astro_summary" class="pf-sub">{{ p.astro_summary }}</div>
          <div v-if="p.ziwei_summary" class="pf-sub">{{ p.ziwei_summary }}</div>
          <div v-if="p.notes" class="pf-note">备注：{{ p.notes }}</div>

          <div class="pf-actions">
            <button type="button" class="btn-solid sm" @click="onActivate(p)">设为当前生效</button>
            <button v-if="!p.is_primary" type="button" class="btn-outline sm" @click="onSetPrimary(p)">设为主档案</button>
            <button type="button" class="btn-outline sm" @click="onActivate(p); emit('open-report', p)">全景报告</button>
          </div>
        </SpotlightCard>
      </div>

      <!-- TAB 2: Archived Panoramic Reports -->
      <div v-else-if="activeTab === 'reports'" class="list-stack">
        <div v-if="!savedReports.length" class="empty-box">
          <p>暂无已生成的全景报告，可前往「全景报告」工作台一键生成并永久归档。</p>
          <button type="button" class="btn-solid" @click="emit('open-report', null)">前往全景报告</button>
        </div>
        <div v-for="r in savedReports" :key="r.id" class="row-card">
          <div>
            <strong>{{ r.title }}</strong>
            <div class="row-sub">{{ r.headline }} · 建档于 {{ r.created_at?.slice(0, 10) }}</div>
          </div>
          <div class="row-btns">
            <button type="button" class="btn-solid sm" @click="emit('open-report', { reportId: r.id })">阅读报告</button>
            <button type="button" class="btn-outline sm" @click="store.deleteAppReport(r.id)">删除</button>
          </div>
        </div>
      </div>

      <!-- TAB 3: Bookmarked AI Replies -->
      <div v-else-if="activeTab === 'bookmarks'" class="list-stack">
        <div v-if="!bookmarks.length" class="empty-box">
          <p>在 AI 对话中点击回答底部的「收藏」，即可将高价值解读收入此处随时重温。</p>
        </div>
        <article v-for="b in bookmarks" :key="b.id" class="bm-card">
          <div class="bm-head">
            <strong>{{ b.conv_title || '对话收藏' }}</strong>
            <button type="button" class="link-btn danger" @click="store.toggleBookmark(b.id, false)">取消收藏</button>
          </div>
          <p class="bm-body">{{ b.content.slice(0, 280) }}{{ b.content.length > 280 ? '…' : '' }}</p>
        </article>
      </div>

      <!-- TAB 4: Confirmed Session Records (Profiles / Divination / Reminders) -->
      <div v-else-if="activeTab === 'records'" class="list-stack">
        <div class="rec-subbar">
          <div class="rec-pills">
            <button type="button" :class="{ active: recordSubTab === 'profiles' }" @click="recordSubTab = 'profiles'">
              对话确认命盘 ({{ mockDb.counts?.profiles || 0 }})
            </button>
            <button type="button" :class="{ active: recordSubTab === 'divination_records' }" @click="recordSubTab = 'divination_records'">
              占卜记录 ({{ mockDb.counts?.divination_records || 0 }})
            </button>
            <button type="button" :class="{ active: recordSubTab === 'almanac_reminders' }" @click="recordSubTab = 'almanac_reminders'">
              择日提醒 ({{ mockDb.counts?.almanac_reminders || 0 }})
            </button>
          </div>
          <button
            v-if="(mockDb[recordSubTab] || []).length"
            type="button"
            class="btn-outline sm"
            @click="store.resetMockDb()"
          >
            清空全部记录
          </button>
        </div>

        <div v-if="!(mockDb[recordSubTab] || []).length" class="empty-box">
          <p>暂无此类记录。在 AI 对话或黄历择日工作台中经您确认保存的命盘、占卜或日程提醒会归档在此处。</p>
        </div>
        <div v-for="row in mockDb[recordSubTab] || []" :key="row.id" class="row-card">
          <div>
            <strong>{{ row.label || row.title || `${row.target_date} ${row.activity}` }}</strong>
            <div class="row-sub">
              <span v-if="row.bazi_summary">四柱：{{ row.bazi_summary }} · </span>
              <span v-if="row.verdict">倾向：{{ row.verdict }} · </span>
              <span v-if="row.conflict_note">{{ row.conflict_note }} · </span>
              <span v-if="row.summary">{{ row.summary }}</span>
            </div>
          </div>
          <div class="row-btns">
            <button
              v-if="recordSubTab === 'profiles'"
              type="button"
              class="btn-solid sm"
              @click="onActivateMockProfile(row.id)"
            >
              导入当前会话
            </button>
            <button type="button" class="btn-outline sm" @click="store.deleteMockDbItem(recordSubTab, row.id)">删除</button>
          </div>
        </div>
      </div>

      <!-- TAB 5: Local Privacy & JSON Backup -->
      <section v-else class="backup-card">
        <h3>本机隐私与全量数据备份</h3>
        <p>
          您的个人生辰、亲友档案、历史对话与全景报告全部保存在本机 SQLite 数据库中，不强制注册账号、不上传第三方云端档案。您可以随时导出完整 JSON 备份，或在新设备上一键恢复。
        </p>
        <div class="backup-actions">
          <button type="button" class="btn-solid" @click="onExportBackup">导出 JSON 全量备份</button>
          <button type="button" class="btn-outline" @click="importFileEl?.click()">导入恢复备份 (.json)</button>
          <input ref="importFileEl" type="file" accept=".json" style="display: none" @change="onImportSelected" />
        </div>
      </section>
    </div>

    <!-- Profile Create / Edit Modal -->
    <div v-if="showEditor" class="modal-scrim" @click.self="showEditor = false">
      <div class="editor-modal">
        <div class="em-head">
          <h3>{{ form.id ? '编辑档案' : '新增个人 / 亲友档案' }}</h3>
          <button type="button" class="close-x" @click="showEditor = false">×</button>
        </div>
        <div class="em-body">
          <div class="em-row2">
            <div class="field">
              <label>档案称呼</label>
              <input v-model="form.name" class="ctrl-input" placeholder="如：林清 / 伴侣 / 妈妈" />
            </div>
            <div class="field">
              <label>关系分组</label>
              <select v-model="form.relation_tag" class="ctrl-input">
                <option v-for="r in RELATIONS" :key="r" :value="r">{{ r }}</option>
              </select>
            </div>
          </div>

          <div class="em-row2">
            <div class="field">
              <label>性别</label>
              <select v-model="form.gender" class="ctrl-input">
                <option value="male">男 · 乾造</option>
                <option value="female">女 · 坤造</option>
              </select>
            </div>
            <div class="field">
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
            compact
          />

          <div class="field">
            <label>备注（可选）</label>
            <input v-model="form.notes" class="ctrl-input" placeholder="如：出生医院核实时间、关注事业转型等" />
          </div>

          <label class="pri-chk">
            <input v-model="form.is_primary" type="checkbox" />
            <span>设为我的主档案（打开软件时自动加载到「今日运势」）</span>
          </label>
        </div>
        <div class="em-foot">
          <button type="button" class="btn-outline" @click="showEditor = false">取消</button>
          <button type="button" class="btn-solid" :disabled="saving" @click="onSaveProfile">
            {{ saving ? '保存中…' : '保存并同步三盘' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pc-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px 40px;
}

.pc-inner {
  max-width: 1020px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.pc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.pc-head h2 {
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 22px;
  color: var(--jade-950);
}

.pc-head p {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-500);
}

.pc-notice {
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.25);
  color: var(--jade-900);
  font-size: 13px;
}

.footprint-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.fp-item {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 11px 14px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.fp-item strong {
  font-family: var(--font-serif);
  font-size: 20px;
  color: var(--jade-950);
  font-variant-numeric: tabular-nums;
}

.fp-item span {
  font-size: 11.5px;
  color: var(--ink-500);
}

.pc-tabs {
  display: flex;
  gap: 8px;
  border-bottom: 1px solid var(--border-hairline);
  padding-bottom: 10px;
  flex-wrap: wrap;
}

.pc-tabs button {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 13px;
  cursor: pointer;
}

.pc-tabs button.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.prof-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.prof-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.prof-card.primary {
  border-color: rgba(27, 99, 92, 0.45);
  background: linear-gradient(160deg, #ffffff 0%, #f5faf9 100%);
}

.pf-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.pf-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 7px;
  font-size: 15.5px;
  min-width: 0;
}

.rel-chip {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--ink-700);
  white-space: nowrap;
  flex-shrink: 0;
}

.pri-chip {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.pf-mini-acts {
  display: flex;
  gap: 10px;
  flex-shrink: 0;
  white-space: nowrap;
}

.link-btn {
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12.5px;
  cursor: pointer;
  padding: 0;
}

.link-btn.danger {
  color: var(--red-700);
}

.pf-meta {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ink-500);
}

.pf-pillars {
  display: flex;
  gap: 8px;
}

.pf-pil {
  display: inline-flex;
  gap: 2px;
  padding: 4px 6px;
  border-radius: 9px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}

.pf-ch {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
}

.pf-unk {
  font-size: 12px;
  color: var(--ink-400);
  padding: 2px 6px;
}

.pf-sub,
.pf-note {
  font-size: 12.5px;
  color: var(--ink-700);
}

.pf-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 2px;
}

.list-stack {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.row-card,
.bm-card,
.backup-card,
.empty-box {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 16px 18px;
}

.row-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.row-sub {
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--ink-500);
}

.row-btns {
  display: flex;
  gap: 8px;
}

.bm-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.bm-body {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-700);
  line-height: 1.65;
}

.empty-box {
  grid-column: 1 / -1;
  text-align: center;
  padding: 36px 20px;
  color: var(--ink-500);
}

.backup-card h3 {
  margin: 0 0 8px;
  color: var(--jade-950);
}

.backup-card p {
  margin: 0 0 16px;
  font-size: 13.5px;
  color: var(--ink-700);
  line-height: 1.65;
}

.backup-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.rec-subbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.rec-pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.rec-pills button {
  border: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  color: var(--ink-700);
  padding: 5px 12px;
  border-radius: 8px;
  font-size: 12.5px;
  cursor: pointer;
}

.rec-pills button.active {
  background: var(--jade-100);
  border-color: var(--jade-700);
  color: var(--jade-950);
  font-weight: 600;
}

.modal-scrim {
  position: fixed;
  inset: 0;
  background: rgba(15, 35, 32, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  z-index: 85;
}

.editor-modal {
  width: 100%;
  max-width: 560px;
  background: var(--bg-surface);
  border-radius: 18px;
  border: 1px solid var(--border-hairline);
  box-shadow: var(--shadow-modal);
  overflow: visible;
}

.em-head {
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.em-head h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 17px;
}

.close-x {
  border: none;
  background: transparent;
  font-size: 20px;
  color: var(--ink-500);
  cursor: pointer;
}

.em-body {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.em-row2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.field label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-500);
}

.ctrl-input {
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  font-size: 13px;
}

.pri-chk {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
  color: var(--ink-700);
  cursor: pointer;
}

.em-foot {
  padding: 14px 20px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  justify-content: flex-end;
  gap: 8px;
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

.btn-solid.sm,
.btn-outline.sm {
  padding: 5px 11px;
  font-size: 12px;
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

@media (max-width: 780px) {
  .pc-page {
    padding: 12px 12px 88px;
  }
  .pc-head {
    flex-direction: column;
    align-items: stretch;
  }
  .pc-head h2 {
    font-size: 19px;
  }
  .pc-tabs {
    overflow-x: auto;
    flex-wrap: nowrap;
    -webkit-overflow-scrolling: touch;
    padding-bottom: 8px;
  }
  .pc-tabs button {
    flex-shrink: 0;
    white-space: nowrap;
  }
  .prof-card {
    padding: 14px 13px;
  }
  .pf-pillars {
    flex-wrap: wrap;
    gap: 5px;
  }
  .modal-scrim {
    padding: 10px;
    align-items: flex-start;
    overflow-y: auto;
  }
  .editor-modal {
    margin: 12px 0 80px;
    border-radius: 15px;
  }
  .em-head,
  .em-body,
  .em-foot {
    padding-left: 14px;
    padding-right: 14px;
  }
  .prof-grid,
  .em-row2 {
    grid-template-columns: 1fr;
  }
  .footprint-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.pcj-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pcj-card {
  padding: 14px 16px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pcj-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.pcj-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.pcj-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: var(--ink-500);
}

.pcj-sub {
  font-size: 12px;
  color: var(--ink-500);
}

.pcj-txt {
  margin: 0;
  font-size: 13px;
  color: var(--ink-800);
  line-height: 1.55;
}

.pcj-txt.muted {
  color: var(--ink-600);
}

.pcj-verify {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding-top: 4px;
}

.pcj-vbtn {
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-subtle);
  color: var(--jade-900);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.pcj-vbtn:hover {
  border-color: var(--gold-500);
  background: var(--jade-100);
}
</style>
