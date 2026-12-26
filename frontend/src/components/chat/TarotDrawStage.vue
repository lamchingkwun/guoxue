<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, nextTick } from 'vue';
import { storeToRefs } from 'pinia';
import gsap from 'gsap';
import { useAgentStore } from '../../stores/agent.js';
import {
  shuffledDeck,
  orientationFromTurns,
  SPREADS,
  DEFAULT_SPREAD,
  randomSeed,
  composeNaturalTarotPrompt,
} from '../../utils/tarotDeck.js';
import { getTarotCardMeaning } from '../../utils/tarotMeanings.js';
import { tarotReading } from '../../engine/divinationReading.js';
import AtroposCard from '../vfx/AtroposCard.vue';
import BorderBeam from '../vfx/BorderBeam.vue';
import ShareCardModal from '../visuals/ShareCardModal.vue';
import { burstGoldDust, hapticTap } from '../../utils/vfx/celebrate.js';
import { playCardFlip, playBronzeBell, playGuqinPluck } from '../../utils/vfx/soundscape.js';

const store = useAgentStore();
const { motionLevel } = storeToRefs(store);
const showTarotShare = ref(false);
const tarotShareData = ref(null);

const FAN_BATCH_SIZE = 39;
const FAN_ARC_DEG = 116;
const FAN_PIVOT = '50% 340px';
const REVEAL_MS = 1050;

const props = defineProps({
  initialQuestion: { type: String, default: '' },
  hasChart: { type: Boolean, default: false },
});
const emit = defineEmits(['complete', 'cancel', 'drawn']);

const reduceMotion =
  typeof window !== 'undefined' &&
  window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;

const step = ref('ask'); // 'ask' | 'draw'
const question = ref('');
const seedInput = ref('');
const showSeed = ref(false);
const deckMode = ref('full78'); // 'full78' | 'major22'
const deckHalf = ref(0); // 0 = cards 1..39, 1 = cards 40..78
const spreadKey = ref(DEFAULT_SPREAD);
const seed = ref('');
const fullShuffled = ref([]);
const picks = reactive([]);

const pending = ref(null);
const phase = ref('orienting');

const announce = ref('');
const rotateBtn = ref(null);
const fanEl = ref(null);
const pulledEl = ref(null);
let revealTimer = null;

const QUICK_QUESTIONS = [
  '换工作前还要考虑什么？',
  '下一次谈话怎么开口？',
  '哪件事可以先放下？',
  '这个月想做好哪件事？',
];

const SUIT_EL_LABEL = {
  wands: '小阿卡纳 · 权杖（火）',
  cups: '小阿卡纳 · 圣杯（水）',
  swords: '小阿卡纳 · 宝剑（风）',
  pentacles: '小阿卡纳 · 星币（土）',
};

function cardBrief(pick) {
  const id = pick.card.id || '';
  const m = getTarotCardMeaning(id, pick.reversed);
  const prefix = id.startsWith('major-') ? '大阿卡纳' : (SUIT_EL_LABEL[id.split('-')[0]] || '小阿卡纳');
  return {
    tag: `${prefix} · ${m.kw}`,
    text: m.summary,
  };
}

const fan = computed(() => {
  if (deckMode.value === 'major22') return fullShuffled.value;
  const start = deckHalf.value * FAN_BATCH_SIZE;
  return fullShuffled.value.slice(start, start + FAN_BATCH_SIZE);
});

const deckSummaryLabel = computed(() => {
  if (deckMode.value === 'major22') return '22 张大阿卡纳 · 全部展开';
  return deckHalf.value === 0
    ? '完整 78 张韦特全牌 · 上叠（1–39 张）'
    : '完整 78 张韦特全牌 · 下叠（40–78 张）';
});

const spread = computed(() => SPREADS[spreadKey.value]);
const count = computed(() => spread.value.positions.length);
const done = computed(() => picks.length === count.value);
// Compact card diagrams, in draw order. The selected spread shows the full position list.
const diagrams = {
  single: [[23,17]],
  'either-or': [[23,9],[11,25],[35,25]],
  'situation-action-outcome': [[9,23],[23,17],[37,11]],
  'past-present-future': [[9,17],[23,17],[37,17]],
  'you-other-relationship': [[9,21,-18],[37,21,18],[23,11]],
  'mind-body-spirit': [[23,17],[23,28],[23,6]],
  'cause-problem-advice': [[9,10],[23,24],[37,10]],
  cross: [[23,17],[10,17],[36,17],[23,29],[23,5]],
  celtic: [[16,17],[16,17,90],[16,29],[4,17],[16,5],[28,17],[41,29],[41,21],[41,13],[41,5]],
};
const spreadOptions = Object.entries(SPREADS).map(([key, v]) => ({
  key, name:v.nameZh.replaceAll('-', '·'), layout:diagrams[key],
}));

const pendingReversed = computed(() =>
  pending.value ? orientationFromTurns(pending.value.seedReversed, pending.value.turns) : false,
);
const pendingAngle = computed(() =>
  pending.value ? (pending.value.seedReversed ? 180 : 0) + pending.value.turns * 180 : 0,
);
const pendingOrientationZh = computed(() => (pendingReversed.value ? '逆位' : '正位'));

onMounted(() => {
  question.value = props.initialQuestion || '';
  if (typeof window !== 'undefined') {
    window.addEventListener('resize', onResizeViewport);
  }
});

onUnmounted(() => {
  clearTimeout(revealTimer);
  if (typeof window !== 'undefined') {
    window.removeEventListener('resize', onResizeViewport);
  }
});

function buildFan() {
  seed.value = seedInput.value.trim() || randomSeed();
  deckHalf.value = 0;
  fullShuffled.value = shuffledDeck(seed.value, { majorOnly: deckMode.value === 'major22' }).map(
    ({ card, reversed }) => ({ card, reversed, taken: false }),
  );
  picks.length = 0;
  clearTimeout(revealTimer);
  pending.value = null;
  phase.value = 'orienting';
}

function animateFanSpread() {
  if (motionLevel.value === 'minimal' || reduceMotion) return;
  nextTick(() => {
    const flips = fanEl.value?.querySelectorAll('button.card .flip');
    if (!flips?.length) return;
    gsap.fromTo(
      flips,
      { opacity: 0, y: 20 },
      { opacity: 1, y: 0, duration: 0.36, stagger: 0.008, ease: 'power3.out', clearProps: 'transform,opacity' },
    );
  });
}

function toggleDeckHalf() {
  if (deckMode.value !== 'full78') return;
  deckHalf.value = deckHalf.value === 0 ? 1 : 0;
  playCardFlip();
  hapticTap(10);
  animateFanSpread();
  announce.value = deckHalf.value === 0 ? '已切至完整 78 张牌组的上叠（第 1–39 张）。' : '已切至完整 78 张牌组的下叠（第 40–78 张）。';
}

function beginDraw() {
  if (!question.value.trim()) return;
  buildFan();
  step.value = 'draw';
  playCardFlip();
  hapticTap(12);
  animateFanSpread();
  announce.value = `已从${deckMode.value === 'major22' ? ' 22 张大阿卡纳' : '完整 78 张韦特牌组'}洗匀开牌，请凭直觉点选 ${count.value} 张。`;
}

function backToAsk() {
  clearTimeout(revealTimer);
  pending.value = null;
  picks.length = 0;
  step.value = 'ask';
}

async function pick(index, evt) {
  const slot = fan.value[index];
  if (pending.value || done.value || !slot || slot.taken) return;

  const from = evt?.currentTarget?.getBoundingClientRect?.() ?? null;
  slot.taken = true;
  pending.value = { index, card: slot.card, seedReversed: slot.reversed, turns: 0 };
  phase.value = 'orienting';
  playCardFlip();
  hapticTap(10);

  announce.value = `已抽出第 ${picks.length + 1} 张，背面朝上，当前方向：${pendingOrientationZh.value}。`;

  await nextTick();
  flyFromFan(from, fanAngle(index));
  rotateBtn.value?.focus();
}

function flyFromFan(from, rot) {
  const el = pulledEl.value;
  if (!el || !from || reduceMotion || motionLevel.value === 'minimal' || !el.animate) return;
  const to = el.getBoundingClientRect();
  const dx = Math.round(from.left + from.width / 2 - (to.left + to.width / 2));
  const dy = Math.round(from.top + from.height / 2 - (to.top + to.height / 2));
  const midX = Math.round(dx * 0.42);
  const midY = Math.round(dy * 0.42 - 48);
  el.animate(
    [
      { transform: `translate(${dx}px, ${dy}px) rotate(${rot}deg) scale(0.54)`, opacity: 0.72, filter: 'drop-shadow(0 0 18px rgba(232,208,148,0.85))' },
      { transform: `translate(${midX}px, ${midY}px) rotate(${Math.round(rot * 0.3)}deg) scale(0.92)`, opacity: 1, offset: 0.52 },
      { transform: 'none', opacity: 1, filter: 'none' },
    ],
    { duration: 580, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
  );
}

function animateCardIntoSlot(slotIdx) {
  if (reduceMotion || motionLevel.value === 'minimal') return;
  nextTick(() => {
    const slotEl = document.querySelectorAll('.slots .slot')[slotIdx]?.querySelector('.slot-card');
    if (!slotEl || !slotEl.animate) return;
    slotEl.animate(
      [
        { transform: 'translateY(-36px) scale(1.14)', boxShadow: '0 0 34px rgba(232,208,148,0.75)' },
        { transform: 'translateY(4px) scale(0.98)', offset: 0.72 },
        { transform: 'none', boxShadow: 'none' },
      ],
      { duration: 480, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
    );
  });
}

function rotate() {
  if (!pending.value || phase.value !== 'orienting') return;
  pending.value.turns += 1;
  playGuqinPluck(pending.value.turns + 2);
  hapticTap(8);
  announce.value = `已旋转，当前方向：${pendingOrientationZh.value}。`;
}

function confirm() {
  if (!pending.value || phase.value !== 'orienting') return;
  const { card } = pending.value;
  const reversed = pendingReversed.value;
  const turned = pending.value.turns % 2 === 1;

  phase.value = 'revealing';
  playCardFlip();
  hapticTap(14);
  burstGoldDust({
    motionLevel: motionLevel.value,
    intensity: picks.length === count.value - 1 ? 'grand' : 'soft',
    origin: { x: 0.5, y: 0.48 },
  });
  announce.value = `第 ${picks.length + 1} 张翻开：${spread.value.positions[picks.length]} ${card.nameZh} ${reversed ? '逆位' : '正位'}。`;

  revealTimer = setTimeout(
    () => {
      const targetIdx = picks.length;
      picks.push({ card, reversed, turned });
      pending.value = null;
      phase.value = 'orienting';
      animateCardIntoSlot(targetIdx);
      if (picks.length === count.value) {
        emit('drawn',tarotReading({question:question.value.trim(),spreadKey:spreadKey.value,picks}));
        playBronzeBell();
        hapticTap([14, 30, 18]);
      }
      nextTick(() => {
        if (!done.value) fanEl.value?.querySelector('button.card:not([disabled])')?.focus();
      });
    },
    reduceMotion || motionLevel.value === 'minimal' ? 0 : REVEAL_MS,
  );
}

function reset() {
  buildFan();
  playCardFlip();
  animateFanSpread();
  announce.value = '已重新洗牌。';
}

function openTarotShare() {
  if (!done.value) return;
  tarotShareData.value = {
    filename: `tarot-spread-${Date.now().toString(36)}`,
    posterTheme: 'ink-gold',
    dateLabel: `韦特 78 牌阵 · ${spread.value.nameZh}`,
    headline: '塔罗牌阵',
    subtitle: picks.map((p, i) => `${spread.value.positions[i]}：${p.card.nameZh}(${p.reversed ? '逆' : '正'})`).join(' · '),
    body: picks.map((p, i) => `${i + 1}. ${spread.value.positions[i]}「${p.card.nameZh}·${p.reversed ? '逆位' : '正位'}」：${cardBrief(p).text}`).join('\n'),
    bulletsTitle: '牌阵关键词线索',
    bullets: picks.map((p, i) => `${spread.value.positions[i]} · ${p.card.nameZh}：${cardBrief(p).tag}`),
  };
  showTarotShare.value = true;
}

function submit() {
  if (!done.value) return;
  const draw = {
    question: question.value.trim(),
    spreadKey: spreadKey.value,
    picks: picks.map((p) => ({ card: p.card, reversed: p.reversed })),
    hasChart: props.hasChart,
  };
  emit('complete', {
    text: composeNaturalTarotPrompt(draw),
    reading: tarotReading(draw),
  });
}

const viewportWidth = ref(typeof window === 'undefined' ? 1280 : window.innerWidth);
function onResizeViewport() {
  viewportWidth.value = window.innerWidth;
}
const isCompactFan = computed(() => viewportWidth.value <= 640);

function fanAngle(index) {
  const count = fan.value.length || 1;
  const arcDeg = isCompactFan.value ? 82 : FAN_ARC_DEG;
  const stepDeg = count > 1 ? arcDeg / (count - 1) : 0;
  return -arcDeg / 2 + index * stepDeg;
}

function fanStyle(index) {
  return {
    transform: `rotate(${fanAngle(index)}deg)`,
    transformOrigin: isCompactFan.value ? '50% 210px' : FAN_PIVOT,
    zIndex: index,
  };
}

function onFanKey(evt) {
  if (evt.key !== 'ArrowRight' && evt.key !== 'ArrowLeft') return;
  const buttons = Array.from(evt.currentTarget.querySelectorAll('button.card:not([disabled])'));
  const idx = buttons.indexOf(document.activeElement);
  const next = evt.key === 'ArrowRight' ? idx + 1 : idx - 1;
  if (buttons[next]) {
    evt.preventDefault();
    buttons[next].focus();
  }
}
</script>

<template>
  <div class="tarot-shell" :class="{ reduce: reduceMotion }">
    <!-- STEP 1: Refined Sanctuary Question & Visual Spread Picker -->
    <div v-if="step === 'ask'" class="ask-card">
      <div class="ask-header">
        <div class="arcana" aria-hidden="true">
          <svg v-for="n of 3" :key="n" viewBox="0 0 54 82" fill="none" stroke="currentColor" stroke-width=".8">
            <rect x="1" y="1" width="52" height="80" rx="5" fill="var(--card-ink)" />
            <rect x="4" y="4" width="46" height="74" rx="3" />
            <path d="M27 7 48 41 27 75 6 41ZM6 7l42 68M48 7 6 75" opacity=".55" />
            <circle cx="27" cy="41" r="17" fill="var(--card-ink)" />
            <circle cx="27" cy="41" r="14" stroke-dasharray="1 2" />
            <path d="m27 27 3 11 10 3-10 3-3 11-3-11-10-3 10-3Z" fill="currentColor"/>
            <circle cx="27" cy="13" r="2"/><circle cx="27" cy="69" r="2"/>
          </svg>
        </div>
        <h3>塔罗牌阵</h3>
      </div>

      <!-- Styled Textarea -->
      <div class="q-wrap">
        <label class="sec-lbl" for="tarot-q-input">你的问题</label>
        <textarea
          id="tarot-q-input" maxlength="1000"
          v-model="question"
          class="t-textarea"
          rows="2"
          placeholder="例如，换工作前还要考虑什么？"
        />
      </div>

      <!-- Quick Inspiration Chips -->
      <div class="insp-section">
        <div class="insp-chips">
          <button
            v-for="q in QUICK_QUESTIONS"
            :key="q"
            type="button"
            class="insp-chip"
            :class="{ active: question === q }"
            @click="question = q"
          >
            {{ q }}
          </button>
        </div>
      </div>

      <!-- Visual Spread Cards -->
      <div class="spread-section">
        <span class="sec-lbl">牌阵</span>
        <div class="spread-grid">
          <button
            v-for="opt in spreadOptions"
            :key="opt.key"
            type="button"
            class="spread-card"
            :class="{ active: spreadKey === opt.key }" :aria-pressed="spreadKey === opt.key"
            @click="spreadKey = opt.key"
          >
            <svg class="spread-sketch" viewBox="-2 -2 50 38" aria-hidden="true">
              <g v-for="([x,y,angle],i) in opt.layout" :key="i" :transform="'translate('+x+' '+y+') rotate('+(angle||0)+')'">
                <rect x="-4" y="-6" width="8" height="12" rx="1.6" :class="{accent:i===0}"/>
                <circle v-if="i===0" r="1.45"/>
              </g>
            </svg>
            <strong>{{ opt.name }}</strong>
          </button>
        </div>
        <div class="spread-detail" aria-live="polite">
          <b>{{count}} 张</b><span>{{ spread.positions.join('　·　') }}</span>
        </div>
      </div>

      <!-- Deck Mode Selector (Full 78 vs 22 Major Arcana) -->
      <div class="deck-mode-section">
        <div class="deck-mode-row">
          <button
            type="button"
            class="deck-mode-btn"
            :class="{ active: deckMode === 'full78' }" :aria-pressed="deckMode === 'full78'"
            @click="deckMode = 'full78'"
          >
            <strong>韦特全牌 · 78 张</strong>
          </button>
          <button
            type="button"
            class="deck-mode-btn"
            :class="{ active: deckMode === 'major22' }" :aria-pressed="deckMode === 'major22'"
            @click="deckMode = 'major22'"
          >
            <strong>大阿卡纳 · 22 张</strong>
          </button>
        </div>
      </div>

      <!-- Collapsible Optional Seed / Ritual Imprint -->
      <div class="seed-wrap">
        <button type="button" class="seed-toggle" @click="showSeed = !showSeed">
          <span>{{ showSeed ? '收起洗牌设置' : '自定洗牌顺序' }}</span>
        </button>
        <input
          v-if="showSeed"
          v-model="seedInput"
          class="t-input"
          placeholder="输入相同的文字，可复现洗牌顺序"
        />
      </div>

      <div class="ask-actions">
        <button
          class="btn-draw-primary"
          type="button"
          :disabled="!question.trim()"
          @click="beginDraw"
        >
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9">
            <rect x="6" y="3.5" width="12" height="17" rx="2" />
            <path d="M12 8.5l1.3 2.7 2.7.7-2 1.9.5 2.7-2.5-1.3-2.5 1.3.5-2.7-2-1.9 2.7-.7z" />
          </svg>
          <span>开始抽牌</span>
        </button>
      </div>
    </div>

    <!-- STEP 2: Interactive 33-Card Celestial Fan + 3D Flip + Built-In Instant Reading -->
    <div v-else class="draw-stage">
      <div class="draw-top-bar">
        <button type="button" class="back-mini-btn" @click="backToAsk">← 修改问题或牌阵</button>
        <div class="draw-prompt">
          <strong>「{{ question }}」</strong>
          <span class="dp-meta">
            {{ spread.nameZh }} · {{ deckSummaryLabel }} ·
            <template v-if="pending">旋转决定方向后点击揭晓（{{ picks.length }}/{{ count }}）</template>
            <template v-else-if="!done">请凭第一直觉点选第 {{ picks.length + 1 }} 张牌（{{ picks.length }}/{{ count }}）</template>
            <template v-else>已全部揭晓</template>
          </span>
        </div>
        <button
          v-if="!done && deckMode === 'full78'"
          type="button"
          class="cut-deck-btn"
          @click="toggleDeckHalf"
        >
          {{ deckHalf === 0 ? '切牌换下叠（40–78）' : '切回上叠（1–39）' }}
        </button>
      </div>
      <p class="sr-live" aria-live="polite">{{ announce }}</p>

      <!-- 33-Card Ornate Arc Fan (hidden cleanly once all 3 cards are drawn so reading takes focus) -->
      <div v-if="!done" ref="fanEl" class="fan" @keydown="onFanKey">
        <button
          v-for="(slot, i) in fan"
          :key="slot.card.id"
          type="button"
          class="card"
          :class="{ taken: slot.taken }"
          :style="fanStyle(i)"
          :disabled="slot.taken || done || !!pending"
          :aria-label="slot.taken ? `第 ${i + 1} 张，已抽出` : `第 ${i + 1} 张，背面，点击抽取`"
          @click="pick(i, $event)"
        >
          <span class="flip">
            <span class="side back" aria-hidden="true">
              <span class="back-frame" />
            </span>
          </span>
        </button>
      </div>

      <!-- Pulled Card Center Overlay -->
      <div v-if="pending" class="pulled-overlay">
        <div class="pulled">
          <p class="pulled-hint">
            <template v-if="phase === 'orienting'">
              第 {{ picks.length + 1 }} 张 · {{ spread.positions[picks.length] }}位 · 牌面朝下，可旋转后再揭晓
            </template>
            <template v-else>第 {{ picks.length + 1 }} 张 · 正在揭晓</template>
          </p>

          <div ref="pulledEl" class="card-wrap">
            <div v-if="phase === 'revealing'" class="reveal-starburst" aria-hidden="true" />
            <div
              class="pulled-card"
              :class="{ revealing: phase === 'revealing' }"
              :style="{ '--turn-deg': `${pendingAngle}deg` }"
            >
              <span class="flip" :class="{ show: phase === 'revealing' }">
                <span class="side back" aria-hidden="true">
                  <span class="back-frame" />
                </span>
                <span class="side front" :class="{ reversed: pendingReversed }">
                  <span class="f-glyph">{{ pending.card.glyph }}</span>
                  <span class="f-zh">{{ pending.card.nameZh }}</span>
                  <span class="f-en">{{ pending.card.nameEn }}</span>
                </span>
              </span>
            </div>

            <button
              v-if="phase === 'orienting'"
              ref="rotateBtn"
              type="button"
              class="rotate-btn"
              :aria-label="`旋转这张牌，当前方向：${pendingOrientationZh}`"
              @click="rotate"
            >
              <span class="rotate-glyph" aria-hidden="true">↻</span>
              <span class="rotate-text">{{ pendingOrientationZh }}</span>
            </button>
          </div>

          <button
            class="btn-draw-primary"
            type="button"
            :disabled="phase !== 'orienting'"
            @click="confirm"
          >
            {{ phase === 'orienting' ? `确定揭晓（${pendingOrientationZh}）` : '揭晓中…' }}
          </button>
        </div>
      </div>

      <!-- 3 Drawn 3D Holographic Card Slots -->
      <div class="slots" :data-count="count" :class="{ compactTop: done }">
        <div v-for="(position, idx) in spread.positions" :key="position" class="slot">
          <div class="slot-label">{{ idx + 1 }}. {{ position }}</div>
          <AtroposCard
            v-if="picks[idx]"
            :disabled="motionLevel === 'minimal'"
            :holo="motionLevel !== 'minimal'"
            :rotate-x-max="14"
            :rotate-y-max="14"
            :active-offset="18"
            class="slot-atropos"
          >
            <div class="slot-card filled">
              <BorderBeam :active="motionLevel === 'rich'" :duration="7" color-from="#cfa962" color-via="#3bb0a4" />
              <div class="mini-face">
                <div class="mini-art" :class="{ reversed: picks[idx].reversed }" data-atropos-offset="8">
                  <span class="mini-glyph">{{ picks[idx].card.glyph }}</span>
                </div>
                <strong class="mini-zh" data-atropos-offset="5">{{ picks[idx].card.nameZh }}</strong>
                <span class="mini-en" data-atropos-offset="3">{{ picks[idx].card.nameEn }}</span>
                <span class="mini-ori" :class="{ rev: picks[idx].reversed }" data-atropos-offset="4">
                  {{ picks[idx].reversed ? '逆位' : '正位' }}
                </span>
              </div>
            </div>
          </AtroposCard>
          <div v-else class="slot-card">
            <span class="slot-empty" aria-hidden="true">✦</span>
          </div>
        </div>
      </div>

      <!-- Built-in Instant Card Meaning Preview (appears immediately when all 3 cards drawn!) -->
      <section v-if="done" class="instant-reading">
        <div class="ir-head">
          <h4>单牌含义</h4>
        </div>
        <div class="ir-grid" :data-count="count">
          <article v-for="(p, idx) in picks" :key="p.card.id" class="ir-item">
            <div class="ir-top">
              <span class="ir-pos">{{ spread.positions[idx] }}</span>
              <strong>{{ p.card.nameZh }}（{{ p.reversed ? '逆位' : '正位' }}）</strong>
            </div>
            <span class="ir-tag">{{ cardBrief(p).tag }}</span>
            <p>{{ cardBrief(p).text }}</p>
          </article>
        </div>
      </section>

      <div class="draw-actions">
        <button class="btn-outline" type="button" :disabled="!!pending" @click="reset">重新洗牌</button>
        <button v-if="done" class="btn-outline" type="button" @click="openTarotShare">生成塔罗牌阵长图</button>
        <button
          class="btn-draw-primary"
          type="button"
          :disabled="!done || !!pending"
          @click="submit"
        >
          解读这组牌
        </button>
      </div>
    </div>

    <ShareCardModal :open="showTarotShare" :card-data="tarotShareData" @close="showTarotShare = false" />
  </div>
</template>

<style scoped>
.tarot-shell {
  position: relative;
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
}

/* STEP 1: Sanctuary Ask Card */
.ask-card {
  width: 100%;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 18px;
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  box-shadow: var(--shadow-float);
}

.ask-header {
  display:flex; align-items:center; justify-content:space-between; gap:8px;
  padding:14px clamp(12px,4vw,32px);border-radius:14px;
  background:linear-gradient(90deg,#0b1c31ed 8%,#16294350),var(--ridges) center 44%/cover;
  color:#ffebc6;
}
.ask-header h3{margin:0;font:500 clamp(19px,3vw,29px)/1.45 var(--font-serif);letter-spacing:.04em}
.arcana{--card-ink:#152b42;position:relative;width:118px;flex-shrink:0;order:2;height:96px;color:#f5d899}
.arcana svg{position:absolute;left:32px;width:54px;top:3px;transform-origin:50% 115%;transition:transform .32s cubic-bezier(.25,.8,.32,1.26)}
.arcana svg:first-child{transform:rotate(-19deg) translateX(-3px)}
.arcana svg:nth-child(2){transform:rotate(19deg) translateX(3px)}
.arcana svg:last-child{transform:translateY(-4px)}
.ask-card:is(:hover,:focus-within) .arcana svg:first-child{transform:rotate(-29deg) translateX(-6px)}
.ask-card:is(:hover,:focus-within) .arcana svg:nth-child(2){transform:rotate(29deg) translateX(6px)}
.ask-card:is(:hover,:focus-within) .arcana svg:last-child{transform:translateY(-10px)}
@media(max-width:480px){
  .arcana{width:90px;height:70px}
  .arcana svg{width:38px;left:26px}
  .ask-header{padding:12px 9px}
}
.sec-lbl {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-500);
  margin-bottom: 7px;
}

.insp-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.insp-chip {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 6px 13px;
  font-size: 12.5px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.insp-chip:hover,
.insp-chip.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
}

.t-textarea,
.t-input {
  width: 100%;
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  padding: 11px 14px;
  font-size: 14px;
  line-height: 1.6;
  background: var(--bg-canvas);
  color: var(--ink-900);
  resize: vertical;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.t-textarea:focus,
.t-input:focus {
  border-color: var(--jade-700);
  box-shadow: 0 0 0 3px rgba(27, 99, 92, 0.12);
  outline: none;
}

.spread-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.spread-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 12px;
  padding: 8px 14px;
  min-height:54px;
  text-align:left;
  cursor:pointer;
  display:flex;
  align-items:center;
  gap:12px;
  transition:border-color .16s,background .16s,transform .16s;
}
.spread-sketch{width:44px;flex-shrink:0;stroke:var(--ink-500);stroke-width:1.15;fill:var(--bg-surface)}
.spread-sketch .accent{fill:var(--jade-700);stroke:var(--jade-700)}
.spread-sketch circle{stroke:none;fill:var(--bg-surface)}
.spread-card.active .spread-sketch{stroke:var(--jade-700)}
.spread-card.active .accent{stroke:var(--amber-700);fill:var(--amber-700)}
@media(prefers-reduced-motion:no-preference){
  .spread-card:is(:hover,:focus-visible) .spread-sketch{transform:translateY(-2px)}
  .spread-card:active{scale:.98}
  .spread-sketch{transition:transform .2s ease-out}
}
.spread-detail{display:flex;align-items:baseline;gap:14px;margin-top:10px;line-height:1.65;font-size:13px;color:var(--ink-500)}
.spread-detail b{flex-shrink:0;color:var(--jade-700)}
.spread-card strong {
  font-size: 13.5px;
  color: var(--ink-900);
}

.spread-card:hover {
  border-color: var(--jade-600);
  transform: translateY(-1px);
}

.spread-card.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
  box-shadow: 0 4px 12px rgba(20, 73, 68, 0.08);
}

.spread-card.active strong {
  color: var(--jade-950);
}

.seed-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.deck-mode-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.deck-mode-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.deck-mode-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 12px;
  padding: 10px 14px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.deck-mode-btn strong {
  font-size: 13px;
  color: var(--ink-900);
}

.deck-mode-btn span {
  font-size: 11.5px;
  color: var(--ink-500);
}

.deck-mode-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.deck-mode-btn.active strong {
  color: var(--jade-950);
}

.cut-deck-btn {
  border: 1px solid var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  flex-shrink: 0;
}

.cut-deck-btn:hover {
  background: var(--jade-100);
}

.seed-toggle {
  align-self: flex-start;
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12px;
  cursor: pointer;
  padding: 0;
}

.seed-toggle:hover {
  color: var(--jade-700);
}

.ask-actions,
.draw-actions {
  display: flex;
  justify-content: center;
  gap: 12px;
  flex-wrap: wrap;
}

.btn-draw-primary {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: linear-gradient(135deg, var(--jade-900) 0%, var(--jade-700) 100%);
  color: #fff;
  border: none;
  border-radius: 12px;
  padding: 11px 24px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  box-shadow: 0 6px 18px rgba(20, 73, 68, 0.22);
  transition: transform 0.16s var(--ease-spring), box-shadow 0.16s ease, opacity 0.15s ease;
}

.btn-draw-primary:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(20, 73, 68, 0.28);
}

.btn-draw-primary:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  box-shadow: none;
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  padding: 10px 18px;
  font-size: 13.5px;
  cursor: pointer;
}

.btn-outline:hover:not(:disabled) {
  border-color: var(--jade-700);
  color: var(--jade-950);
}

/* STEP 2: Draw Stage */
.draw-stage {
  position: relative;
  width: 100%;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 18px;
  padding: 20px 24px 26px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 18px;
  overflow: hidden;
}

.draw-top-bar {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.back-mini-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  cursor: pointer;
}

.draw-prompt {
  flex: 1;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.draw-prompt strong {
  font-size: 14.5px;
  color: var(--jade-950);
}

.dp-meta {
  font-size: 12.5px;
  color: var(--ink-500);
}

.sr-live {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}

.fan {
  position: relative;
  width: min(680px, 92vw);
  height: 318px;
  margin-top: 4px;
}

.card {
  position: absolute;
  left: 50%;
  top: 44px;
  width: 74px;
  height: 122px;
  margin-left: -37px;
  padding: 0;
  border: none;
  background: none;
  cursor: pointer;
}

.card[disabled] {
  cursor: default;
}

.card:not(.taken):not([disabled]):hover .flip,
.card:not(.taken):not([disabled]):focus-visible .flip {
  transform: translateY(-30px) scale(1.08);
  filter: drop-shadow(0 16px 26px rgba(207, 169, 98, 0.48)) drop-shadow(0 0 14px rgba(76, 196, 184, 0.36));
}

.reveal-starburst {
  position: absolute;
  inset: -44px;
  border-radius: 50%;
  pointer-events: none;
  background: conic-gradient(
    from 0deg,
    transparent 0deg,
    rgba(232, 208, 148, 0.32) 18deg,
    transparent 36deg,
    transparent 72deg,
    rgba(76, 196, 184, 0.24) 90deg,
    transparent 108deg,
    transparent 144deg,
    rgba(232, 208, 148, 0.34) 162deg,
    transparent 180deg,
    transparent 216deg,
    rgba(76, 196, 184, 0.24) 234deg,
    transparent 252deg,
    transparent 288deg,
    rgba(232, 208, 148, 0.32) 306deg,
    transparent 324deg
  );
  animation: spin-slow 6s linear infinite;
  filter: blur(2px);
}

.flip {
  position: relative;
  display: block;
  width: 100%;
  height: 100%;
  transform-style: preserve-3d;
  transition: transform 0.55s var(--ease-spring);
}

.flip.show {
  transform: rotateY(180deg);
}

.side {
  position: absolute;
  inset: 0;
  border-radius: 10px;
  backface-visibility: hidden;
  display: grid;
  place-items: center;
  box-shadow: 0 8px 20px rgba(10, 28, 25, 0.2);
}

/* Luxury Neo-Chinese Celadon & Gilt-Gold Sun-Moon Filigree Tarot Back */
.side.back {
  border: 1.5px solid #cfa962;
  background:
    radial-gradient(circle at 50% 34%, rgba(232, 200, 120, 0.32), transparent 58%),
    repeating-linear-gradient(45deg, rgba(232, 200, 120, 0.06) 0 1px, transparent 1px 10px),
    repeating-linear-gradient(-45deg, rgba(232, 200, 120, 0.06) 0 1px, transparent 1px 10px),
    linear-gradient(155deg, #1b564f 0%, #0d2926 100%);
  overflow: hidden;
}

.back-frame {
  position: absolute;
  inset: 5px;
  border-radius: 6px;
  border: 1px solid rgba(232, 200, 120, 0.56);
  box-shadow: inset 0 0 12px rgba(232, 200, 120, 0.14);
  pointer-events: none;
}

.back-frame::before {
  content: '☽';
  position: absolute;
  top: 4px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 9px;
  color: rgba(238, 212, 148, 0.72);
}

.back-frame::after {
  content: '☀';
  position: absolute;
  bottom: 4px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 9px;
  color: rgba(238, 212, 148, 0.72);
}

.card .side.back::after {
  content: '✦';
  font-size: 20px;
  color: #e4c785;
  opacity: 0.9;
}

.side.front {
  transform: rotateY(180deg);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  background: linear-gradient(160deg, var(--bg-surface) 0%, var(--bg-subtle) 100%);
  border: 1.5px solid #cfa962;
  color: var(--jade-950);
  padding: 10px;
}

.side.front.reversed {
  transform: rotateY(180deg) rotate(180deg);
}

.card.taken {
  opacity: 0.14;
  pointer-events: none;
}

/* Pulled Center Overlay */
.pulled-overlay {
  position: absolute;
  inset: 0;
  z-index: 50;
  display: grid;
  place-items: center;
  background: rgba(10, 22, 20, 0.72);
  backdrop-filter: blur(5px);
}

.pulled {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 18px;
}

.pulled-hint {
  margin: 0;
  font-size: 13.5px;
  color: #e8e4d8;
}

.card-wrap {
  position: relative;
  width: 140px;
  height: 228px;
}

.pulled-card {
  width: 100%;
  height: 100%;
  transform: rotate(var(--turn-deg, 0deg));
  transition: transform 0.5s cubic-bezier(0.34, 1.2, 0.64, 1);
}

.pulled-card .side.back::after {
  content: '✦';
  position: absolute;
  top: 20px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 22px;
  color: #e6cb8e;
}

.pulled-card .f-glyph {
  font-size: 32px;
  color: #c29947;
}

.pulled-card .f-zh {
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 17px;
}

.pulled-card .f-en {
  font-size: 11px;
  color: var(--ink-500);
}

.pulled-card.revealing {
  transform: rotate(var(--turn-deg, 0deg)) scale(1.06);
}

.rotate-btn {
  position: absolute;
  left: 50%;
  top: 50%;
  z-index: 2;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 10px 14px;
  border-radius: 999px;
  border: 1.5px solid #d4b475;
  background: rgba(15, 42, 39, 0.92);
  color: #f3dfb0;
  cursor: pointer;
  transition: transform 0.15s ease;
}

.rotate-btn:hover {
  transform: translate(-50%, -50%) scale(1.08);
}

.rotate-glyph {
  font-size: 20px;
  line-height: 1;
}

.rotate-text {
  font-size: 11.5px;
  font-weight: 600;
}

/* 3 Drawn Card Slots */
.slots {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 158px));
  gap: 16px;
  justify-content: center;
  margin-top: 10px;
}

.slots.compactTop {
  margin-top: 8px;
}

.slot {
  text-align: center;
}

.slot-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--jade-700);
  margin-bottom: 7px;
}

.slot-atropos {
  border-radius: 13px;
}

.slot-card {
  position: relative;
  overflow: hidden;
  height: 186px;
  border-radius: 13px;
  border: 1.5px dashed var(--border-strong);
  display: grid;
  place-items: center;
  background: var(--bg-canvas);
  transition: all 0.25s ease;
}

.slot-card.filled {
  border-style: solid;
  border-color: #cfa962;
  background: var(--tint-bazi-bg);
  box-shadow: 0 6px 18px rgba(18, 42, 38, 0.08);
}

.slot-empty {
  color: var(--ink-400);
  font-size: 22px;
  opacity: 0.45;
}

.mini-face {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 12px 8px;
}

.mini-art {
  width: 44px;
  height: 44px;
  border-radius: 999px;
  background: var(--jade-50);
  border: 1px solid rgba(207, 169, 98, 0.5);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #b78d39;
  font-size: 22px;
}

.mini-art.reversed {
  transform: rotate(180deg);
}

.mini-zh {
  font-family: var(--font-serif);
  font-size: 15.5px;
  color: var(--jade-950);
}

.mini-en {
  font-size: 11px;
  color: var(--ink-500);
}

.mini-ori {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.mini-ori.rev {
  background: var(--amber-100);
  color: var(--amber-700);
}

/* Built-In Instant Reading Panel */
.instant-reading {
  width: 100%;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  animation: fade-rise 0.25s var(--ease-spring);
}

.ir-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.ir-head h4 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--jade-950);
}

.ir-head span {
  font-size: 12px;
  color: var(--ink-500);
}

.ir-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.ir-item {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 11px;
  padding: 12px 13px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ir-top {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--jade-950);
}

.ir-pos {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 5px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.ir-tag {
  font-size: 11.5px;
  color: var(--jade-700);
  font-weight: 600;
}

.ir-item p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-700);
  line-height: 1.6;
}

@media (max-width: 768px) {
  .ask-card,
  .draw-stage {
    padding: 16px 13px;
    overflow: hidden;
  }
  .spread-grid {gap:6px}
  .spread-card {flex-direction:column;justify-content:center;gap:3px;padding:7px 2px;text-align:center}
  .spread-card strong {font-size:clamp(11px,3vw,13px);font-weight:500}
  .spread-sketch {width:35px}
  .deck-mode-btn {padding:9px 4px;align-items:center}
  .insp-chips {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
  .insp-chip {font-size:12px;min-height:39px;padding:5px 3px}
  .t-textarea,.t-input {font-size:16px}
  .ask-card {gap:11px}
  .ask-actions button {width:100%;justify-content:center}
  .draw-topbar {
    flex-wrap: wrap;
    justify-content: center;
    gap: 8px;
  }
  .fan {
    width: 100%;
    height: 220px;
    overflow: hidden;
  }
  .card {
    top: 26px;
    width: 50px;
    height: 82px;
    margin-left: -25px;
  }
  .slots {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7px;
  }
  .slot-card {
    height: 152px;
  }
  .mini-zh {
    font-size: 13.5px;
  }
  .mini-en {
    font-size: 9.5px;
    word-break: break-word;
  }
  .draw-actions {
    flex-direction: column;
    width: 100%;
  }
  .draw-actions button {
    width: 100%;
  }
  .ir-grid {
    grid-template-columns: 1fr;
  }
}
.slots[data-count="1"] {grid-template-columns:minmax(0,158px)}
.ir-grid[data-count="1"] {grid-template-columns:1fr}
.seed-toggle {min-height:34px;color:var(--ink-500)}
@media(min-width:920px){.slots[data-count="10"],.slots[data-count="5"] {grid-template-columns:repeat(5,minmax(0,144px))}}
</style>
