<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue';
import { storeToRefs } from 'pinia';
import gsap from 'gsap';
import { useAgentStore } from '../../stores/agent.js';
import TarotDrawStage from '../chat/TarotDrawStage.vue';
import { meihuaReading, oracleReading } from '../../engine/divinationReading.js';
import ShareCardModal from '../visuals/ShareCardModal.vue';
import AtroposCard from '../vfx/AtroposCard.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import DecryptedText from '../vfx/DecryptedText.vue';
import SpotlightCard from '../vfx/SpotlightCard.vue';
import CelestialOrbWebGL from '../vfx/CelestialOrbWebGL.vue';
import BambooLotShaker from '../vfx/BambooLotShaker.vue';
import {
  loadDivinationJournal,
  appendDivinationEntry,
  verifyDivinationEntry,
  deleteDivinationEntry,
  getSevenDayCallbackCandidate,
} from '../../utils/divinationJournal.js';
import { burstGoldDust, hapticTap } from '../../utils/vfx/celebrate.js';
import { playBambooClick, playBronzeBell, playGuqinPluck } from '../../utils/vfx/soundscape.js';

const emit = defineEmits(['open-chat', 'tarot-complete']);
const store = useAgentStore();
const { motionLevel, theme } = storeToRefs(store);
const holdOrbEl = ref(null);
const hexTrioEl = ref(null);
let shakeTween = null;
let lastClickStep = -1;

const activeTab = ref('tarot'); // 'tarot' | 'meihua' | 'oracle' | 'journal'
const journal = ref(loadDivinationJournal());
const callbackInfo = computed(() => getSevenDayCallbackCandidate(journal.value));

function onVerifyJournal(id, outcome) {
  journal.value = verifyDivinationEntry(id, outcome);
  playGuqinPluck(4);
}

function onDeleteJournal(id) {
  if (!window.confirm('删除这条占卜记录？删除后无法恢复。')) return;
  journal.value = deleteDivinationEntry(id);
}

function onTarotDone(payload) {
  const { question, cards, spread } = payload.reading;
  journal.value = appendDivinationEntry({
    kind: 'tarot',
    title: spread,
    subtitle: '塔罗三牌',
    question,
    summary: cards.map(c => c.position + ' · ' + c.name + '（' + c.orientation + '）').join('，'),
  });
  emit('tarot-complete', payload);
}

// Meihua Yishu state
const mhMode = ref('time'); // 'time' | 'number' | 'text'
const mhQuestion = ref('');
const mhNumA = ref(38);
const mhNumB = ref(64);
const mhText = ref('前路何向');
const mhLoading = ref(false);
const mhResult = ref(null);
const mhError = ref('');
let mhSeq = 0;

// Book of Classical Answers (Shaking Bamboo Lot Cylinder OR WebGL Orb Hold)
const oracleQuestion = ref('');
const oracleRitualMode = ref('shaker'); // 'shaker' | 'orb'
const holding = ref(false);
const holdProgress = ref(0); // 0..100
const oracleCard = ref(null);
const oracleError = ref('');
const oracleLoading = ref(false);
let oracleSeq = 0;
let holdRaf = null;
let holdStart = 0;
const HOLD_DURATION_MS = 2200;

// Share modal
const showShare = ref(false);
const shareData = ref(null);

async function runMeihua() {
  if (store.deviceMode || mhLoading.value || store.activeView !== 'divination') return;
  const seq = ++mhSeq;
  mhResult.value = null;
  mhError.value = '';
  mhLoading.value = true;
  try {
    const data = await store.castMeihuaDirect({
      mode: mhMode.value,
      num_a: mhMode.value === 'number' ? Number(mhNumA.value) : null,
      num_b: mhMode.value === 'number' ? Number(mhNumB.value) : null,
      text: mhMode.value === 'text' ? mhText.value : null,
      question: mhQuestion.value,
    });
    if (seq !== mhSeq) return;
    mhResult.value = data;
    if (mhResult.value?.ben_gua) {
      journal.value = appendDivinationEntry({
        kind: 'meihua',
        title: `${mhResult.value.ben_gua.name} → ${mhResult.value.bian_gua?.name || ''}`,
        subtitle: `梅花易数 · 第 ${mhResult.value.moving_yao} 爻动`,
        question: mhQuestion.value,
        summary: `${mhResult.value.ti_yong?.ben?.verdict || ''} → ${mhResult.value.ti_yong?.bian?.verdict || ''}`,
      });
    }
    playGuqinPluck(2);
    hapticTap(16);
    if (motionLevel.value === 'rich') {
      await nextTick();
      const rows = hexTrioEl.value?.querySelectorAll('.yao-row');
      if (rows?.length) {
        gsap.fromTo(
          rows,
          { scaleX: 0.12, opacity: 0 },
          { scaleX: 1, opacity: 1, duration: 0.42, stagger: 0.045, ease: 'power3.out' },
        );
      }
    }
  } catch (err) {
    if (seq === mhSeq) mhError.value = err.message || '起卦失败，请检查输入。';
  } finally {
    if (seq === mhSeq) mhLoading.value = false;
  }
}

function askAiMeihua() {
  if (!mhResult.value || store.busy) return;
  const r = mhResult.value;
  const q = r.question ? `所问之事：「${r.question}」。` : '';
  emit(
    'open-chat',
    `我刚通过梅花易数（${r.method}）起得一卦：本卦「${r.ben_gua.name}」（上${r.upper_trigram.name}下${r.lower_trigram.name}），互卦「${r.hu_gua.name}」，变卦「${r.bian_gua.name}」，第 ${r.moving_yao} 爻动，体卦${r.ti_yong.ti.trigram}(${r.ti_yong.ti.wuxing})、用卦${r.ti_yong.yong.trigram}(${r.ti_yong.yong.wuxing})，初势「${r.ti_yong.ben.relation}·${r.ti_yong.ben.verdict}」，终局「${r.ti_yong.bian.relation}·${r.ti_yong.bian.verdict}」。${q}请结合卦象解释这件事可以怎么做。`,
    meihuaReading(r),
  );
}

// Book of Answers Press-and-Hold Ritual (with bamboo rattle + GSAP tremor + haptic)
function startHold() {
  if (store.deviceMode || holding.value || oracleLoading.value || store.activeView !== 'divination') return;
  holding.value = true;
  holdProgress.value = 0;
  lastClickStep = -1;
  holdStart = performance.now();
  hapticTap(12);
  playBambooClick(0);

  if (holdOrbEl.value && motionLevel.value === 'rich') {
    shakeTween?.kill();
    shakeTween = gsap.to(holdOrbEl.value, {
      x: 2.5,
      rotation: 1.6,
      duration: 0.075,
      repeat: -1,
      yoyo: true,
      ease: 'sine.inOut',
    });
  }

  const tick = (now) => {
    if (!holding.value) return;
    const pct = Math.min(100, ((now - holdStart) / HOLD_DURATION_MS) * 100);
    holdProgress.value = pct;
    const step = Math.floor(pct / 22);
    if (step > lastClickStep && step < 5) {
      lastClickStep = step;
      playBambooClick(step);
      hapticTap(8);
    }
    if (pct >= 100) {
      holding.value = false;
      shakeTween?.kill();
      if (holdOrbEl.value) gsap.set(holdOrbEl.value, { x: 0, rotation: 0 });
      revealOracle();
      return;
    }
    holdRaf = requestAnimationFrame(tick);
  };
  holdRaf = requestAnimationFrame(tick);
}

function cancelHold() {
  if (!holding.value) return;
  holding.value = false;
  shakeTween?.kill();
  if (holdOrbEl.value) gsap.set(holdOrbEl.value, { x: 0, rotation: 0 });
  if (holdRaf) cancelAnimationFrame(holdRaf);
  holdProgress.value = 0;
}

async function revealOracle() {
  if (store.deviceMode || oracleLoading.value || activeTab.value !== 'oracle' || store.activeView !== 'divination') return;
  const seq = ++oracleSeq;
  oracleError.value = '';
  oracleLoading.value = true;
  try {
    const data = await store.drawOracleDirect({
      question: oracleQuestion.value,
      ...(oracleCard.value?.card_no ? { exclude_no: oracleCard.value.card_no } : {}),
    });
    if (seq !== oracleSeq) return;
    oracleCard.value = data;
  } catch (error) {
    if (seq === oracleSeq) oracleError.value = error.message || '抽签失败，请重试。';
    return;
  } finally {
    if (seq === oracleSeq) {
      oracleLoading.value = false;
      holdProgress.value = 0;
    }
  }
  if (oracleCard.value) {
    journal.value = appendDivinationEntry({
      kind: 'oracle',
      title: `第 ${oracleCard.value.card_no} 签 · ${oracleCard.value.theme}`,
      subtitle: oracleCard.value.source || '国学百签',
      question: oracleQuestion.value,
      summary: oracleCard.value.quote || oracleCard.value.hint || '',
    });
  }
  holdProgress.value = 0;
  playBronzeBell();
  hapticTap([14, 40, 22]);
  const grade = String(oracleCard.value?.grade || '');
  if (motionLevel.value === 'rich' && (grade.includes('上') || grade.includes('吉'))) {
    burstGoldDust({
      motionLevel: motionLevel.value,
      intensity: grade.includes('上上') ? 'grand' : 'soft',
      origin: { x: 0.5, y: 0.55 },
    });
  }
}

function openOracleShare() {
  if (!oracleCard.value) return;
  const c = oracleCard.value;
  shareData.value = {
    filename: `oracle-card-${c.card_no}`,
    dateLabel: `典籍答案之书 · 第 ${c.card_no} 签`,
    headline: c.theme,
    subtitle: '出处 · ' + c.source,
    body: `「${c.quote}」`,
    isQuote: true,
    bulletsTitle: '当下觉察与行动提示',
    bullets: [c.hint, `抽签时刻：${c.drawn_at}`],
  };
  showShare.value = true;
}

function askAiOracle() {
  if (!oracleCard.value || store.busy) return;
  const c = oracleCard.value;
  const q = c.question ? `我心中所问是「${c.question}」，` : '';
  emit(
    'open-chat',
    `${q}刚才在典籍答案之书抽到 ${c.source} 的「${c.quote}」（主题：${c.theme}）。请结合原句解释我可以怎么做。`,
    oracleReading(c),
  );
}

watch([mhMode, mhQuestion, mhNumA, mhNumB, mhText], () => {
  ++mhSeq;
  mhLoading.value = false;
  mhError.value = '';
  mhResult.value = null;
});

watch(oracleRitualMode, cancelHold);
watch(oracleQuestion, () => {
  ++oracleSeq;
  cancelHold();
  oracleCard.value = null;
  oracleLoading.value = false;
  oracleError.value = '';
  showShare.value = false;
});

function resetPending() {
  ++mhSeq;
  ++oracleSeq;
  mhLoading.value = oracleLoading.value = false;
  cancelHold();
}

watch([activeTab, () => store.activeView, () => store.selectedId], (values, previous) => {
  resetPending();
  showShare.value = false;
  if (values[2] !== previous[2]) {
    mhResult.value = oracleCard.value = null;
    mhQuestion.value = oracleQuestion.value = '';
  }
});

onBeforeUnmount(() => {
  resetPending();
  if (holdRaf) cancelAnimationFrame(holdRaf);
  shakeTween?.kill();
});

const HOLD_CIRC = 2 * Math.PI * 58;
</script>

<template>
  <div class="div-page">
    <div class="div-inner">
      <header class="div-head">
        <div>
          <h2>灵感占卜</h2>
        </div>
        <div class="hub-tabs" role="group" aria-label="选择占卜方式">
          <button type="button" :aria-pressed="activeTab === 'tarot'" :class="{ active: activeTab === 'tarot' }" @click="activeTab = 'tarot'">
            塔罗三牌
          </button>
          <button type="button" :aria-pressed="activeTab === 'meihua'" :class="{ active: activeTab === 'meihua' }" @click="activeTab = 'meihua'">
            梅花易数<span v-if="store.deviceMode"> · 需连接</span>
          </button>
          <button type="button" :aria-pressed="activeTab === 'oracle'" :class="{ active: activeTab === 'oracle' }" @click="activeTab = 'oracle'">
            典籍抽签<span v-if="store.deviceMode"> · 需连接</span>
          </button>
          <button type="button" :aria-pressed="activeTab === 'journal'" :class="{ active: activeTab === 'journal' }" @click="activeTab = 'journal'">
            占卜档案 ({{ journal.length }})
          </button>
        </div>
      </header>

      <!-- 7-Day / Past-Day Divination Verification Callback Capsule -->
      <section v-if="callbackInfo && activeTab === 'journal'" class="div-callback-banner">
        <div class="dcb-text">
          <span class="dcb-badge">{{ callbackInfo.isSevenDay ? '七日回顾' : '过往起卦回看' }}</span>
          <span>
            {{ callbackInfo.entry.dateStr }} 你曾求得「<strong>{{ callbackInfo.entry.title }}</strong>」<template v-if="callbackInfo.entry.question">（所问：{{ callbackInfo.entry.question }}）</template>，如今实际情况如何？
          </span>
        </div>
        <div class="dcb-btns">
          <button type="button" class="dcb-btn" @click="onVerifyJournal(callbackInfo.entry.id, '高度应验')">高度应验</button>
          <button type="button" class="dcb-btn" @click="onVerifyJournal(callbackInfo.entry.id, '部分吻合')">部分吻合</button>
          <button type="button" class="dcb-btn" @click="onVerifyJournal(callbackInfo.entry.id, '另有转机')">另有转机</button>
        </div>
      </section>

      <!-- TAB 1: Tarot Draw Stage -->
      <div v-if="activeTab === 'tarot'" class="tarot-embed">
        <TarotDrawStage
          :key="store.selectedId || store.activeChatId"
          :has-chart="Boolean(store.sessionSummary?.has_profile)"
          @complete="onTarotDone"
          @cancel="activeTab = 'journal'"
        />
      </div>

      <!-- TAB 4: Persistent Divination History & Verification Journal -->
      <section v-else-if="activeTab === 'journal'" class="panel-card div-journal-panel">
        <div class="dj-head">
          <h3>历史记录</h3>
          <span>抽牌与起卦记录保存在当前设备</span>
        </div>
        <div v-if="!journal.length" class="dj-empty">
          暂无占卜档案。完成任意一次塔罗抽牌、梅花起卦或摇签后将自动收录于此。
        </div>
        <div v-else class="dj-list">
          <article v-for="entry in journal" :key="entry.id" class="dj-row">
            <div class="dj-top">
              <div class="dj-title-wrap">
                <span class="dj-kind">{{ entry.kind === 'tarot' ? '塔罗' : entry.kind === 'meihua' ? '梅花' : '百签' }}</span>
                <strong>{{ entry.title }}</strong>
                <span v-if="entry.subtitle" class="dj-sub">{{ entry.subtitle }}</span>
              </div>
              <div class="dj-meta">
                <span>{{ entry.dateStr }}</span>
                <button type="button" class="dj-del" :aria-label="'删除记录 ' + entry.title" @click="onDeleteJournal(entry.id)">×</button>
              </div>
            </div>
            <p v-if="entry.question" class="dj-q">所问：{{ entry.question }}</p>
            <p v-if="entry.summary" class="dj-sum">{{ entry.summary }}</p>
            <div class="dj-verify-row">
              <span v-if="entry.verifiedOutcome" class="dj-verified">已复盘：{{ entry.verifiedOutcome }} ✓</span>
              <template v-else>
                <span class="dj-vlbl">记录应验：</span>
                <button type="button" class="dcb-btn" @click="onVerifyJournal(entry.id, '高度应验')">高度应验</button>
                <button type="button" class="dcb-btn" @click="onVerifyJournal(entry.id, '部分吻合')">部分吻合</button>
                <button type="button" class="dcb-btn" @click="onVerifyJournal(entry.id, '另有转机')">另有转机</button>
              </template>
            </div>
          </article>
        </div>
      </section>

      <section v-else-if="store.deviceMode" class="panel-card service-required">
        <h3>{{ activeTab === 'meihua' ? '梅花易数起卦' : '典籍抽签' }}需要完整服务</h3>
        <div class="action-bar">
          <button type="button" class="btn-solid" @click="store.showSettingsModal = true">打开连接设置</button>
          <button type="button" class="btn-outline" @click="activeTab = 'tarot'">本地抽牌</button>
        </div>
      </section>

      <!-- TAB 2: Meihua Yishu Custom Cast -->
      <div v-else-if="activeTab === 'meihua'" class="meihua-stage">
        <form class="panel-card" @submit.prevent="runMeihua">
          <div class="mh-modes">
            <button type="button" class="mode-pill" :aria-pressed="mhMode === 'time'" :class="{ active: mhMode === 'time' }" @click="mhMode = 'time'">
              当前时间起卦
            </button>
            <button type="button" class="mode-pill" :aria-pressed="mhMode === 'number'" :class="{ active: mhMode === 'number' }" @click="mhMode = 'number'">
              心念双数起卦
            </button>
            <button type="button" class="mode-pill" :aria-pressed="mhMode === 'text'" :class="{ active: mhMode === 'text' }" @click="mhMode = 'text'">
              所念汉字起卦
            </button>
          </div>

          <div class="mh-inputs">
            <div class="field span-full">
              <label for="mh-question">问题（可选）</label>
              <input
                id="mh-question"
                v-model="mhQuestion"
                class="ctrl-input"
                placeholder="例如：近期是否适合推进新项目合作？"
              />
            </div>

            <template v-if="mhMode === 'number'">
              <div class="field">
                <label for="mhNumA">上卦之数（1–9999）</label>
                <input id="mhNumA" v-model.number="mhNumA" type="number" min="1" max="9999" class="ctrl-input" required />
              </div>
              <div class="field">
                <label for="mhNumB">下卦之数（1–9999）</label>
                <input id="mhNumB" v-model.number="mhNumB" type="number" min="1" max="9999" class="ctrl-input" required />
              </div>
            </template>

            <div v-else-if="mhMode === 'text'" class="field span-full">
              <label for="mh-text">起卦文字（2–12 字）</label>
              <input id="mh-text" minlength="2" maxlength="12" v-model="mhText" class="ctrl-input" placeholder="如：云开见月" required />
            </div>
          </div>

          <div v-if="mhError" role="alert" class="err-box">{{ mhError }}</div>

          <div>
            <button type="submit" class="btn-solid" :disabled="mhLoading">
              {{ mhLoading ? '正在演卦…' : '诚心起卦' }}
            </button>
          </div>
        </form>

        <!-- Hexagram Visual Result -->
        <section v-if="mhResult" aria-live="polite" class="panel-card hex-result">
          <div class="hex-meta-bar">
            <span>{{ mhResult.method }}</span>
            <span class="mov-badge">第 {{ mhResult.moving_yao }} 爻动（{{ mhResult.moving_in }}）</span>
          </div>

          <!-- 3 Hexagrams with Yao SVG Bars -->
          <div ref="hexTrioEl" class="hex-trio">
            <SpotlightCard
              v-for="hx in [
                { role: '本卦 · 事之初', gua: mhResult.ben_gua, lines: mhResult.ben_lines, showMoving: true },
                { role: '互卦 · 事之中', gua: mhResult.hu_gua, lines: mhResult.hu_lines, showMoving: false },
                { role: '变卦 · 事之末', gua: mhResult.bian_gua, lines: mhResult.bian_lines, showMoving: false },
              ]"
              :key="hx.role"
              tag="div"
              tone="gold"
              :disabled="motionLevel !== 'rich'"
              class="hex-card"
            >
              <span class="hex-role">{{ hx.role }}</span>
              <strong class="hex-name">{{ hx.gua?.name }}</strong>
              <!-- Render 6 Yao lines top (yao 6) to bottom (yao 1) -->
              <div class="yao-stack">
                <div
                  v-for="idx in [5, 4, 3, 2, 1, 0]"
                  :key="idx"
                  class="yao-row"
                  :class="{ moving: hx.showMoving && mhResult.moving_yao === idx + 1 }"
                >
                  <div v-if="hx.lines?.[idx] === 1" class="yao-yang" />
                  <div v-else class="yao-yin">
                    <span /><span />
                  </div>
                </div>
              </div>
              <span class="hex-sub">上{{ hx.gua?.upper }} / 下{{ hx.gua?.lower }}</span>
            </SpotlightCard>
          </div>

          <div class="tiyong-summary">
            <span>体卦：<strong>{{ mhResult.ti_yong.ti.trigram }}（{{ mhResult.ti_yong.ti.wuxing }}）</strong></span>
            <span>用卦：<strong>{{ mhResult.ti_yong.yong.trigram }}（{{ mhResult.ti_yong.yong.wuxing }}）</strong></span>
            <span>初势：<strong>{{ mhResult.ti_yong.ben.relation }} · {{ mhResult.ti_yong.ben.verdict }}</strong></span>
            <span>终局：<strong>{{ mhResult.ti_yong.bian.relation }} · {{ mhResult.ti_yong.bian.verdict }}</strong></span>
          </div>

          <div class="action-bar">
            <button type="button" class="btn-solid" :disabled="store.busy" @click="askAiMeihua">{{ store.busy ? '正在回答上一条问题' : '解读这一卦' }}</button>
          </div>
        </section>
      </div>

      <!-- TAB 3: Book of Classical Answers (Tactile Hold Ritual) -->
      <section v-else class="panel-card oracle-stage">
        <div class="oracle-intro">
          <h3>典籍抽签</h3>
        </div>

        <input
          aria-label="抽签问题（可选）"
          v-model="oracleQuestion"
          class="oracle-input"
          placeholder="可选：写下你此刻想问的问题…"
        />

        <!-- Ritual Stage: Shaking Bamboo Lot Cylinder OR WebGL Plasma Orb -->
        <p v-if="oracleError" role="alert" class="err-box">{{ oracleError }}</p>
        <p v-if="oracleLoading" role="status">抽签中…</p>
        <div v-else-if="!oracleCard" class="hold-stage">
          <div class="oracle-mode-seg">
            <button
              type="button"
              class="om-btn"
              :aria-pressed="oracleRitualMode === 'shaker'" :class="{ active: oracleRitualMode === 'shaker' }"
              @click="oracleRitualMode = 'shaker'"
            >
              摇动签筒出签
            </button>
            <button
              type="button"
              class="om-btn"
              :aria-pressed="oracleRitualMode === 'orb'" :class="{ active: oracleRitualMode === 'orb' }"
              @click="oracleRitualMode = 'orb'"
            >
              法球长按聚气
            </button>
          </div>

          <BambooLotShaker
            v-if="oracleRitualMode === 'shaker' && store.activeView === 'divination'"
            :motion-level="motionLevel"
            @drawn="revealOracle"
          />

          <template v-else-if="store.activeView === 'divination'">
            <button
              ref="holdOrbEl"
              type="button"
              class="hold-orb hold-orb-webgl"
              :class="{ holding }"
              aria-label="按住抽签或按回车直接抽签"
              @keydown.enter.prevent="revealOracle"
              @keydown.space.prevent="revealOracle"
              @pointerdown="startHold"
              @pointerup="cancelHold"
              @pointerleave="cancelHold"
              @pointercancel="cancelHold"
            >
              <CelestialOrbWebGL :size="214" :energized="holding" :theme="theme" :motion-level="motionLevel">
                <svg viewBox="0 0 132 132" width="144" height="144" class="hold-svg">
                  <circle cx="66" cy="66" r="58" fill="none" stroke="rgba(207, 169, 98, 0.28)" stroke-width="4" />
                  <circle
                    cx="66"
                    cy="66"
                    r="58"
                    fill="none"
                    stroke="#e2bd6a"
                    stroke-width="5"
                    stroke-linecap="round"
                    :stroke-dasharray="HOLD_CIRC"
                    :stroke-dashoffset="HOLD_CIRC * (1 - holdProgress / 100)"
                    transform="rotate(-90 66 66)"
                  />
                </svg>
                <div class="hold-inner">
                  <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="1.7">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M12 3a4.5 4.5 0 0 1 0 9 4.5 4.5 0 0 0 0 9" />
                    <circle cx="12" cy="7.5" r="1.1" fill="currentColor" stroke="none" />
                    <circle cx="12" cy="16.5" r="1.1" fill="currentColor" stroke="none" />
                  </svg>
                  <span>{{ holding ? '凝神聚气…' : '长按开启百签' }}</span>
                </div>
              </CelestialOrbWebGL>
            </button>
          </template>
          <button type="button" class="quick-draw-link" @click="revealOracle">直接抽签</button>
        </div>

        <!-- Revealed 3D Holographic Classical Oracle Card -->
        <div v-else class="oracle-result">
          <AtroposCard
            :disabled="motionLevel !== 'rich'"
            :holo="motionLevel === 'rich'"
            :rotate-x-max="9"
            :rotate-y-max="9"
            :active-offset="20"
            class="oracle-atropos-wrap"
          >
            <div class="oracle-card-face">
              <BorderBeam :active="motionLevel === 'rich'" :duration="6.5" color-from="#cfa962" color-via="#3bb0a4" />
              <div class="oc-top" data-atropos-offset="3">
                <div class="oc-badges">
                  <span class="oc-theme">{{ oracleCard.theme }}</span>
                  <span
                    v-if="oracleCard.grade"
                    class="oc-grade"
                    :class="{ 'vfx-gilt-pill': String(oracleCard.grade).includes('上上') }"
                  >
                    {{ oracleCard.grade }}
                  </span>
                  <span v-if="oracleCard.category" class="oc-cat">{{ oracleCard.category }}</span>
                </div>
                <span class="oc-no">国学百签 · 第 {{ oracleCard.card_no }} / {{ oracleCard.total_cards }} 签</span>
              </div>
              <blockquote class="oc-quote" data-atropos-offset="6">
                「<DecryptedText :text="oracleCard.quote" :disabled="motionLevel !== 'rich'" />」
              </blockquote>
              <div class="oc-source" data-atropos-offset="4">—— {{ oracleCard.source }}</div>
              <p class="oc-hint" data-atropos-offset="2">{{ oracleCard.hint }}</p>
            </div>
          </AtroposCard>
          <div class="action-bar" style="justify-content: center">
            <button type="button" class="btn-solid" :disabled="store.busy" @click="askAiOracle">{{ store.busy ? '正在回答上一条问题' : '解读这支签' }}</button>
            <button type="button" class="btn-outline" @click="openOracleShare">生成签文长图</button>
            <button type="button" class="btn-outline" @click="oracleCard = null">再求一签</button>
          </div>
        </div>
      </section>
    </div>

    <ShareCardModal :open="showShare" :card-data="shareData" @close="showShare = false" />
  </div>
</template>

<style scoped>
.div-page {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px 40px;
}

.div-inner {
  max-width: 980px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.div-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.div-head h2 {
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 22px;
  color: var(--jade-950);
}

.div-head p {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-500);
}

.hub-tabs {
  display: inline-flex;
  background: var(--bg-sidebar);
  padding: 4px;
  border-radius: 12px;
  border: 1px solid var(--border-hairline);
}

.hub-tabs button {
  border: none;
  background: transparent;
  padding: 7px 15px;
  border-radius: 9px;
  font-size: 13px;
  color: var(--ink-500);
  cursor: pointer;
  transition: all 0.14s ease;
}

.hub-tabs button.active {
  background: var(--bg-surface);
  color: var(--jade-950);
  font-weight: 600;
  box-shadow: 0 2px 6px rgba(18, 42, 38, 0.08);
}

.panel-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.meihua-stage {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.mh-modes {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.mode-pill {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 13px;
  cursor: pointer;
}

.mode-pill.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.mh-inputs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.field.span-full {
  grid-column: span 2;
}

.field label {
  font-size: 12.5px;
  color: var(--ink-500);
}

.ctrl-input,
.oracle-input {
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-900);
  font-size: 13.5px;
}

.err-box {
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

/* Hexagram Yao Visualization */
.hex-result {
  animation: fade-rise 0.24s var(--ease-spring);
}

.hex-meta-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--ink-500);
  flex-wrap: wrap;
}

.mov-badge {
  background: var(--red-100);
  color: var(--red-700);
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.hex-trio {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.hex-card {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 16px 14px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.hex-role {
  font-size: 11.5px;
  color: var(--ink-400);
}

.hex-name {
  font-family: var(--font-serif);
  font-size: 18px;
  color: var(--jade-950);
}

.yao-stack {
  width: 108px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px 0;
}

.yao-row {
  height: 8px;
  display: flex;
  align-items: center;
}

.yao-yang {
  width: 100%;
  height: 7px;
  border-radius: 3px;
  background: var(--jade-900);
}

.yao-yin {
  width: 100%;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.yao-yin span {
  height: 7px;
  border-radius: 3px;
  background: var(--jade-900);
}

.yao-row.moving .yao-yang,
.yao-row.moving .yao-yin span {
  background: #c44933;
  box-shadow: 0 0 8px rgba(196, 73, 51, 0.35);
}

.hex-sub {
  font-size: 12px;
  color: var(--ink-500);
}

.tiyong-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 22px;
  padding: 12px 16px;
  border-radius: 11px;
  background: var(--jade-50);
  border: 1px solid rgba(27, 99, 92, 0.25);
  font-size: 13.5px;
  color: var(--ink-700);
}

/* Oracle Ritual */
.oracle-stage {
  align-items: center;
  text-align: center;
  padding: 32px 24px 36px;
}

.oracle-intro h3 {
  margin: 0 0 6px;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--jade-950);
}

.oracle-intro p {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-500);
  max-width: 520px;
}

.oracle-input {
  width: 100%;
  max-width: 460px;
  text-align: center;
}

.hold-stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  padding: 8px 0 6px;
}

.oracle-mode-seg {
  display: inline-flex;
  padding: 3px;
  border-radius: 999px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  gap: 2px;
}

.om-btn {
  border: none;
  background: transparent;
  padding: 5px 14px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--ink-500);
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.om-btn.active {
  background: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.hold-orb {
  position: relative;
  width: 214px;
  height: 214px;
  border-radius: 999px;
  border: none;
  background: transparent;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  user-select: none;
  touch-action: none;
  transition: transform 0.22s var(--ease-spring), filter 0.25s ease;
}

.hold-orb:hover {
  transform: scale(1.04);
  filter: drop-shadow(0 0 24px rgba(207, 169, 98, 0.35));
}

.hold-orb.holding {
  transform: scale(0.95);
  filter: drop-shadow(0 0 36px rgba(232, 208, 148, 0.65));
}

.hold-svg {
  position: absolute;
}

.hold-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  color: var(--jade-900);
  font-size: 12.5px;
  font-weight: 600;
}

.quick-draw-link {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12px;
  cursor: pointer;
}

.quick-draw-link:hover {
  color: var(--jade-700);
  text-decoration: underline;
}

.oracle-result {
  width: 100%;
  max-width: 560px;
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  animation: fade-rise 0.3s var(--ease-spring);
}

.oracle-atropos-wrap {
  border-radius: 18px;
}

.oracle-card-face {
  position: relative;
  overflow: hidden;
  padding: 28px 28px 24px;
  border-radius: 18px;
  background: var(--tint-bazi-bg);
  border: 1px solid var(--tint-bazi-border);
  box-shadow: 0 10px 30px rgba(20, 73, 68, 0.07);
}

.oc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.oc-badges {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.oc-grade {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--amber-700);
  background: var(--amber-100);
  padding: 2px 9px;
  border-radius: 999px;
}

.oc-cat {
  font-size: 11.5px;
  color: var(--ink-500);
  background: var(--bg-subtle);
  padding: 2px 9px;
  border-radius: 999px;
}

.oc-theme {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--jade-900);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  padding: 3px 12px;
  border-radius: 999px;
}

.oc-no {
  font-size: 12px;
  color: var(--ink-400);
}

.oc-quote {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 24px;
  line-height: 1.55;
  color: var(--jade-950);
  font-weight: 700;
}

.oc-source {
  margin-top: 10px;
  font-size: 13.5px;
  color: var(--ink-500);
}

.oc-hint {
  margin: 16px 0 0;
  padding-top: 14px;
  border-top: 1px solid var(--border-hairline);
  font-size: 14px;
  line-height: 1.7;
  color: var(--ink-700);
}

.action-bar {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.btn-solid {
  background: var(--jade-900);
  color: #fff;
  border: none;
  border-radius: 10px;
  padding: 9px 18px;
  font-size: 13.5px;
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
  padding: 9px 16px;
  font-size: 13.5px;
  cursor: pointer;
}

@media (max-width: 780px) {
  .div-page {
    padding: 12px 12px 88px;
  }
  .div-head {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
  }
  .div-head h2 {
    font-size: 19px;
  }
  .hub-tabs {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    width: 100%;
  }
  .hub-tabs button {
    padding: 7px 6px;
    font-size: 12.5px;
  }
  .panel-card {
    padding: 15px 13px;
    border-radius: 14px;
  }
  .oracle-stage {
    padding: 20px 14px 24px;
  }
  .oracle-card-face {
    padding: 20px 15px;
  }
  .oc-quote {
    font-size: 20px;
  }
  .action-bar {
    justify-content: center;
  }
  .hex-trio,
  .mh-inputs {
    grid-template-columns: 1fr;
  }
  .field.span-full {
    grid-column: span 1;
  }
}

/* Divination Journal & 7-Day Verification Loop */
.div-callback-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 15px;
  border-radius: 13px;
  background: linear-gradient(135deg, rgba(27, 99, 92, 0.14), rgba(207, 169, 98, 0.14));
  border: 1px solid rgba(207, 169, 98, 0.44);
}

.dcb-text {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ink-700);
}

.dcb-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--jade-900);
  color: #f3e0ae;
}

.dcb-btns {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.dcb-btn {
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--jade-900);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.dcb-btn:hover {
  border-color: var(--gold-500);
  background: var(--jade-100);
}

.div-journal-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.dj-head h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
}

.dj-head span {
  font-size: 12px;
  color: var(--ink-500);
}

.dj-empty {
  padding: 28px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--ink-500);
}

.dj-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dj-row {
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.dj-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.dj-title-wrap {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.dj-kind {
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.dj-sub {
  font-size: 11.5px;
  color: var(--ink-500);
}

.dj-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
  color: var(--ink-500);
}

.dj-del {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 15px;
  cursor: pointer;
}

.dj-q,
.dj-sum {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-700);
  line-height: 1.55;
}

.dj-verify-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding-top: 4px;
}

.dj-vlbl {
  font-size: 11.5px;
  color: var(--ink-500);
}

.dj-verified {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade-700);
}
.div-page :is(input,button):focus-visible { outline: 2px solid var(--jade-700); outline-offset: 3px; }
.service-required h3 { margin: 0 0 14px; }
.service-required .action-bar { flex-wrap: wrap; }
.div-page :is(.hub-tabs, .mh-modes, .oracle-mode-seg) button { min-height: 40px; }
@media (max-width: 600px) {
  .mh-modes, .action-bar, .oracle-mode-seg { flex-wrap: wrap; }
  .mh-modes .mode-pill { flex: 1; min-width: 76px; padding-inline: 4px; }
  .div-inner, .div-inner .field, .div-inner .panel-card { min-width: 0; max-width: 100%; }
  .div-inner :is(input,select) { min-height: 42px; width: 100%; min-width: 0; }
  .dj-title-wrap, .dj-top { flex-wrap: wrap; overflow-wrap: anywhere; }
}
</style>
