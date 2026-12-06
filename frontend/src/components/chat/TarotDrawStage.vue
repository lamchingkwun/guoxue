<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, nextTick } from 'vue';
import {
  shuffledDeck,
  orientationFromTurns,
  THREE_CARD_SPREADS,
  DEFAULT_SPREAD,
  CARDS_PER_DRAW,
  randomSeed,
  composeTarotHandoff,
} from '../../utils/tarotDeck.js';

// Pickable backs. Each maps to a distinct card off the shuffled 78, so every
// fanned card is a real card — not decoration. Raise to 78 or drop to 22 freely.
const FAN_COUNT = 33;
const FAN_ARC_DEG = 150;
const FAN_PIVOT = '50% 340px';

// How long the revealed face stays centre-stage before it drops into its slot.
// Must outlast the 0.5s flip so the querent actually sees the card they drew.
const REVEAL_MS = 1100;

const props = defineProps({
  initialQuestion: { type: String, default: '' },
});
const emit = defineEmits(['complete', 'cancel']);

const reduceMotion =
  typeof window !== 'undefined' &&
  window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;

const step = ref('ask'); // 'ask' | 'draw'
const question = ref('');
const seedInput = ref('');
const spreadKey = ref(DEFAULT_SPREAD);
const seed = ref('');
const fan = ref([]); // [{ card, reversed (seed's initial roll), taken }]
const picks = reactive([]); // confirmed, in order: { card, reversed, turned }

// The card pulled out of the deck, lying FACE DOWN while the querent turns it.
// null between draws. `turns` counts 180° turns; orientation derives from it.
const pending = ref(null); // { index, card, seedReversed, turns, from: {x,y,rot} }
const phase = ref('orienting'); // 'orienting' | 'revealing'

const announce = ref('');
const rotateBtn = ref(null);
const fanEl = ref(null);
const pulledEl = ref(null);
let revealTimer = null;

const spread = computed(() => THREE_CARD_SPREADS[spreadKey.value]);
const done = computed(() => picks.length === CARDS_PER_DRAW);
const spreadOptions = Object.entries(THREE_CARD_SPREADS).map(([key, v]) => ({
  key,
  name: v.nameZh,
}));

// Orientation is derived, never stored: the component only counts turns.
const pendingReversed = computed(() =>
  pending.value ? orientationFromTurns(pending.value.seedReversed, pending.value.turns) : false,
);
// The animation always spins forward, so the angle accumulates while the meaning stays binary.
const pendingAngle = computed(() =>
  pending.value ? (pending.value.seedReversed ? 180 : 0) + pending.value.turns * 180 : 0,
);
const pendingOrientationZh = computed(() => (pendingReversed.value ? '逆位' : '正位'));

onMounted(() => {
  question.value = props.initialQuestion || '';
});

onUnmounted(() => {
  clearTimeout(revealTimer);
});

function buildFan() {
  seed.value = seedInput.value.trim() || randomSeed();
  fan.value = shuffledDeck(seed.value)
    .slice(0, FAN_COUNT)
    .map(({ card, reversed }) => ({ card, reversed, taken: false }));
  picks.length = 0;
  clearTimeout(revealTimer);
  pending.value = null;
  phase.value = 'orienting';
}

function beginDraw() {
  if (!question.value.trim()) return;
  buildFan();
  step.value = 'draw';
  announce.value = `请从 ${FAN_COUNT} 张牌中点选三张。`;
}

/** Pull a card out of the fan. It comes out FACE DOWN — the reveal is earned at 确定. */
async function pick(index, evt) {
  const slot = fan.value[index];
  if (pending.value || done.value || !slot || slot.taken) return;

  // FLIP: where the card sat in the fan, measured before it leaves.
  const from = evt?.currentTarget?.getBoundingClientRect?.() ?? null;

  slot.taken = true;
  pending.value = { index, card: slot.card, seedReversed: slot.reversed, turns: 0 };
  phase.value = 'orienting';

  // Deliberately does NOT name the card: it is face down, and saying it here would
  // spoil the reveal for exactly the users who depend on the live region.
  announce.value =
    `已抽出第 ${picks.length + 1} 张，背面朝上，当前方向：${pendingOrientationZh.value}。` +
    '可点「旋转」改变方向，或点「确定」翻开。';

  await nextTick();
  flyFromFan(from, fanAngle(index));
  rotateBtn.value?.focus();
}

/**
 * Animate the drawn card from where it sat in the fan to where it now rests.
 *
 * Measured rather than pre-computed: the card is already at its resting place, so we
 * only need the delta back to its origin. Only the CARD flies — the buttons around it
 * are controls, and a control that tumbles across the screen is just noise.
 */
function flyFromFan(from, rot) {
  const el = pulledEl.value;
  if (!el || !from || reduceMotion || !el.animate) return;
  const to = el.getBoundingClientRect();
  const dx = Math.round(from.left + from.width / 2 - (to.left + to.width / 2));
  const dy = Math.round(from.top + from.height / 2 - (to.top + to.height / 2));
  el.animate(
    [
      { transform: `translate(${dx}px, ${dy}px) rotate(${rot}deg) scale(0.55)`, opacity: 0.7 },
      { transform: 'none', opacity: 1 },
    ],
    { duration: 550, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
  );
}

function rotate() {
  if (!pending.value || phase.value !== 'orienting') return;
  pending.value.turns += 1;
  announce.value = `已旋转，当前方向：${pendingOrientationZh.value}。`;
}

/** Commit this card: flip it face up, hold the reveal, then drop it into its slot. */
function confirm() {
  if (!pending.value || phase.value !== 'orienting') return;
  const { card } = pending.value;
  const reversed = pendingReversed.value;
  const turned = pending.value.turns % 2 === 1;

  phase.value = 'revealing';
  announce.value =
    `第 ${picks.length + 1} 张翻开：${spread.value.positions[picks.length]} ` +
    `${card.nameZh} ${reversed ? '逆位' : '正位'}。`;

  revealTimer = setTimeout(
    () => {
      picks.push({ card, reversed, turned });
      pending.value = null;
      phase.value = 'orienting';
      announce.value = done.value
        ? '三张已抽齐，可开始解读。'
        : `还需 ${CARDS_PER_DRAW - picks.length} 张。`;
      nextTick(() => {
        if (!done.value) fanEl.value?.querySelector('button.card:not([disabled])')?.focus();
      });
    },
    reduceMotion ? 0 : REVEAL_MS,
  );
}

function reset() {
  buildFan();
  announce.value = '已重新洗牌，请重新抽三张。';
}

function submit() {
  if (!done.value) return;
  emit('complete', {
    text: composeTarotHandoff({
      question: question.value.trim(),
      spreadKey: spreadKey.value,
      picks: picks.map((p) => ({ card: p.card, reversed: p.reversed })),
      seed: seed.value,
    }),
  });
}

// Rotate each back around a low pivot so the stack opens into an arc.
function fanAngle(index) {
  const count = fan.value.length || 1;
  const stepDeg = count > 1 ? FAN_ARC_DEG / (count - 1) : 0;
  return -FAN_ARC_DEG / 2 + index * stepDeg;
}

function fanStyle(index) {
  return {
    transform: `rotate(${fanAngle(index)}deg)`,
    transformOrigin: FAN_PIVOT,
    zIndex: index,
  };
}

// Roving focus across the fan; disabled (taken) cards are skipped by :not().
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
  <div class="tarot-stage" :class="{ reduce: reduceMotion }">
    <div v-if="step === 'ask'" class="ask">
      <h2>你想问什么？</h2>
      <p class="muted">写成关于「我可以怎么做」的问题，牌阵会更有指向。</p>
      <textarea
        v-model="question"
        class="field-input q"
        rows="3"
        aria-label="占卜问题"
        placeholder="例如：面对这次换工作的机会，我该如何决定？"
      />
      <div class="ask-row">
        <label class="lbl">
          牌阵
          <select v-model="spreadKey" class="field-input">
            <option v-for="opt in spreadOptions" :key="opt.key" :value="opt.key">
              {{ opt.name }}
            </option>
          </select>
        </label>
        <label class="lbl">
          问者之触（可选 seed）
          <input v-model="seedInput" class="field-input" placeholder="一个词或数字，留空则随机" />
        </label>
      </div>
      <div class="actions">
        <button class="btn-ghost" type="button" @click="emit('cancel')">取消</button>
        <button class="btn-accent" type="button" :disabled="!question.trim()" @click="beginDraw">
          开始抽牌
        </button>
      </div>
    </div>

    <div v-else class="draw">
      <p class="prompt">
        「{{ question }}」 · {{ spread.nameZh }} ·
        <template v-if="pending">
          转到你要的方向，再点确定（{{ picks.length }}/{{ CARDS_PER_DRAW }}）
        </template>
        <template v-else-if="!done">
          点选一张牌（{{ picks.length }}/{{ CARDS_PER_DRAW }}）
        </template>
        <template v-else>三张已抽齐</template>
      </p>
      <p class="sr-live" aria-live="polite">{{ announce }}</p>

      <div ref="fanEl" class="fan" @keydown="onFanKey">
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
            <span class="side back" aria-hidden="true" />
          </span>
        </button>

      </div>

      <!-- The drawn card takes the stage: face down while it is turned, revealed only
           on 确定. The deck dims behind it, which is also what makes "the fan is locked
           right now" legible instead of merely true. -->
      <div v-if="pending" class="pulled-overlay">
        <div class="pulled">
          <p class="pulled-hint">
            <template v-if="phase === 'orienting'">
              第 {{ picks.length + 1 }} 张 · 牌面朝下 · 转到你要的方向，再点确定
            </template>
            <template v-else>第 {{ picks.length + 1 }} 张 · 揭晓</template>
          </p>

          <div ref="pulledEl" class="card-wrap">
            <div
              class="pulled-card"
              :class="{ revealing: phase === 'revealing' }"
              :style="{ '--turn-deg': `${pendingAngle}deg` }"
            >
              <span class="flip" :class="{ show: phase === 'revealing' }">
                <span class="side back" aria-hidden="true" />
                <span class="side front" :class="{ reversed: pendingReversed }">
                  <span class="f-glyph">{{ pending.card.glyph }}</span>
                  <span class="f-zh">{{ pending.card.nameZh }}</span>
                  <span class="f-en muted">{{ pending.card.nameEn }}</span>
                </span>
              </span>
            </div>

            <!-- Sits ABOVE the card, not inside it: a control must not end up upside
                 down just because the card the querent is turning is. -->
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
            class="btn-accent confirm"
            type="button"
            :disabled="phase !== 'orienting'"
            @click="confirm"
          >
            {{ phase === 'orienting' ? `确定（${pendingOrientationZh}）` : '揭晓中…' }}
          </button>
        </div>
      </div>

      <div class="slots">
        <div v-for="(position, idx) in spread.positions" :key="position" class="slot">
          <div class="slot-label">{{ position }}</div>
          <div class="slot-card" :class="{ filled: !!picks[idx] }">
            <div v-if="picks[idx]" class="mini-face" :class="{ reversed: picks[idx].reversed }">
              <span class="mini-glyph">{{ picks[idx].card.glyph }}</span>
              <span class="mini-zh">{{ picks[idx].card.nameZh }}</span>
              <span class="mini-en muted">{{ picks[idx].card.nameEn }}</span>
              <span class="mini-ori">{{ picks[idx].reversed ? '逆位' : '正位' }}</span>
            </div>
            <span v-else class="slot-empty" aria-hidden="true">?</span>
          </div>
        </div>
      </div>

      <div class="actions">
        <button class="btn-ghost" type="button" :disabled="!!pending" @click="reset">重抽</button>
        <button
          class="btn-accent"
          type="button"
          :disabled="!done || !!pending"
          @click="submit"
        >
          开始解读
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tarot-stage {
  position: relative; /* containing block for the pulled-card overlay */
  flex: 1;
  overflow-y: auto;
  padding: 32px 20px 40px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
}
.ask {
  max-width: 560px;
  width: 100%;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.ask h2 {
  margin: 0;
  font-size: 22px;
  font-weight: 500;
}
.q {
  text-align: left;
  resize: vertical;
}
.ask-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.lbl {
  flex: 1;
  min-width: 200px;
  text-align: left;
  font-size: 13px;
  color: var(--text-muted);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.actions {
  display: flex;
  gap: 10px;
  justify-content: center;
  margin-top: 8px;
}
.prompt {
  color: var(--text-muted);
  text-align: center;
  margin: 0;
}
.sr-live {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.fan {
  position: relative;
  width: min(680px, 94vw);
  height: 300px;
  margin-top: 8px;
}
.card {
  position: absolute;
  left: 50%;
  bottom: 0;
  width: 74px;
  height: 120px;
  margin-left: -37px;
  padding: 0;
  border: none;
  background: none;
  cursor: pointer;
}
.card[disabled] {
  cursor: default;
}
.card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 3px;
  border-radius: 10px;
}
.card:not(.taken):not([disabled]):hover .flip,
.card:not(.taken):not([disabled]):focus-visible .flip {
  transform: translateY(-18px);
}
.flip {
  position: relative;
  display: block;
  width: 100%;
  height: 100%;
  transform-style: preserve-3d;
  transition: transform 0.5s ease;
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
  box-shadow: var(--shadow-lg);
}
.side.back {
  border: 1px solid var(--border-strong);
  background:
    radial-gradient(circle at 50% 32%, var(--accent-dim), transparent 60%),
    linear-gradient(135deg, var(--surface-3), var(--surface-2));
}
.card .side.back::after {
  content: '✦';
  font-size: 22px;
  opacity: 0.7;
  color: var(--accent-strong);
}
.side.front {
  transform: rotateY(180deg);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  background: var(--surface-1);
  border: 1px solid var(--accent);
  color: var(--text-primary);
  font-size: 12px;
}
.side.front.reversed {
  transform: rotateY(180deg) rotate(180deg);
}
/* A spent card stays as a ghost so the fan keeps its shape — but it must stop being a
   click target, or it goes on swallowing clicks aimed at the live cards it overlaps. */
.card.taken {
  opacity: 0.18;
  pointer-events: none;
}

/* ── The pulled card: centre stage, face down, waiting to be turned ───────── */
.pulled-overlay {
  position: absolute;
  inset: 0;
  z-index: 50;
  display: grid;
  place-items: center;
  background: rgba(10, 11, 13, 0.66);
  backdrop-filter: blur(3px);
  animation: scrim-in 0.25s ease both;
}
@keyframes scrim-in {
  from {
    opacity: 0;
  }
}
.pulled {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
}
.pulled-hint {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}
.card-wrap {
  position: relative;
  width: 132px;
  height: 214px;
}
.pulled-card {
  width: 100%;
  height: 100%;
  /* Each turn adds 180°, so it always spins forward instead of snapping back. */
  transform: rotate(var(--turn-deg, 0deg));
  transition: transform 0.5s cubic-bezier(0.34, 1.2, 0.64, 1);
}
.pulled-card .side {
  box-shadow: 0 18px 50px rgba(0, 0, 0, 0.6);
}
/* A real tarot back is symmetric so the reader CANNOT read its orientation. Here the
   querent is choosing it, so the back must show which end is up — otherwise the turn
   is invisible and the choice is meaningless. */
.pulled-card .side.back::after {
  content: '✦';
  position: absolute;
  top: 16px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 20px;
  color: var(--accent-strong);
  opacity: 0.75;
}
.pulled-card .side.front {
  font-size: 14px;
  gap: 6px;
}
.pulled-card .f-glyph {
  font-size: 30px;
}
.pulled-card .f-zh {
  font-weight: 600;
  font-size: 16px;
}
.pulled-card .f-en {
  font-size: 11px;
}
/* Lift as it reveals, so the flip reads as the card being turned over, not a swap. */
.pulled-card.revealing {
  transform: rotate(var(--turn-deg, 0deg)) scale(1.06);
}

/* Centred on the card, but outside the rotating element — it stays upright at 逆位. */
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
  padding: 10px 12px;
  border-radius: 999px;
  border: 1px solid var(--accent);
  background: var(--surface-1);
  color: var(--accent-strong);
  cursor: pointer;
  transition: transform 0.15s ease, background 0.15s ease;
}
.rotate-btn:hover,
.rotate-btn:focus-visible {
  background: var(--accent-dim);
  transform: translate(-50%, -50%) scale(1.08);
}
.rotate-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 3px;
}
.rotate-glyph {
  font-size: 22px;
  line-height: 1;
}
.rotate-text {
  font-size: 11px;
  letter-spacing: 0.05em;
}
.confirm {
  white-space: nowrap;
}

/* The fan's cards pivot around a point far below themselves, so the arc's outer cards
   hang well past the .fan box and used to cover the slots — burying the position labels
   and the very cards the querent just drew. Clear the arc instead of stacking over it,
   so no fan card ends up unclickable behind a slot. */
.slots {
  display: flex;
  gap: 16px;
  justify-content: center;
  flex-wrap: wrap;
  margin-top: 96px;
}
.slot {
  width: 120px;
  text-align: center;
}
.slot-label {
  font-size: 13px;
  color: var(--accent-strong);
  margin-bottom: 6px;
}
.slot-card {
  height: 168px;
  border-radius: var(--radius-sm);
  border: 1px dashed var(--border-strong);
  display: grid;
  place-items: center;
  background: var(--surface-1);
  transition: transform 0.35s ease, opacity 0.35s ease;
}
.slot-card.filled {
  border-style: solid;
  border-color: var(--accent);
}
.slot-empty {
  color: var(--text-faint);
  font-size: 24px;
}
.mini-face {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px;
}
.mini-face.reversed {
  transform: rotate(180deg);
}
.mini-glyph {
  font-size: 22px;
}
.mini-zh {
  font-weight: 600;
}
.mini-en {
  font-size: 11px;
}
.mini-ori {
  font-size: 12px;
  color: var(--accent-strong);
}

/* Reduced motion: no flight (guarded in JS), no spin, no flip — states land instantly. */
@media (prefers-reduced-motion: reduce) {
  .flip,
  .slot-card,
  .pulled-card,
  .rotate-btn {
    transition: none;
  }
  .pulled-overlay {
    animation: none;
  }
  .card:not(.taken):not([disabled]):hover .flip,
  .card:not(.taken):not([disabled]):focus-visible .flip {
    transform: none;
  }
}
.tarot-stage.reduce .flip,
.tarot-stage.reduce .slot-card,
.tarot-stage.reduce .pulled-card {
  transition: none;
}
.tarot-stage.reduce .pulled-overlay {
  animation: none;
}

@media (max-width: 768px) {
  .fan {
    height: 260px;
  }
  .card {
    width: 60px;
    height: 98px;
    margin-left: -30px;
  }
  .card-wrap {
    width: 110px;
    height: 178px;
  }
}
</style>
