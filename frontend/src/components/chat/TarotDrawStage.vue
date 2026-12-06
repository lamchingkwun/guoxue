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

const FAN_COUNT = 33;
const FAN_ARC_DEG = 116;
const FAN_PIVOT = '50% 340px';
const REVEAL_MS = 1050;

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
const showSeed = ref(false);
const spreadKey = ref(DEFAULT_SPREAD);
const seed = ref('');
const fan = ref([]);
const picks = reactive([]);

const pending = ref(null);
const phase = ref('orienting');

const announce = ref('');
const rotateBtn = ref(null);
const fanEl = ref(null);
const pulledEl = ref(null);
let revealTimer = null;

const QUICK_QUESTIONS = [
  '面对近期的工作或学业抉择，我该如何迈出下一步？',
  '这段重要关系目前卡在哪里，我可以怎样沟通？',
  '如何打破当下的内耗与倦怠，找回行动力？',
  '未来三个月，我最值得聚焦投入的事情是什么？',
];

const MAJOR_MEANINGS = {
  'major-00': { kw: '全新启程 · 轻装探索', up: '放下过度预设，以开放好奇的心态勇敢尝试新可能。', rev: '留意冲动盲目或过度担忧，先做好最小风险试错。' },
  'major-01': { kw: '资源就位 · 主动显化', up: '你手头已具备所需能力与条件，现在正是集中意志落地执行之时。', rev: '谨防能量分散、迟疑观望或忽略基础细节。' },
  'major-02': { kw: '静心直觉 · 洞察未显', up: '答案藏在安静倾听与敏锐直觉里，不必急着对外表态。', rev: '别压抑真实感受或被表面噪音带偏，留出独处消化空间。' },
  'major-03': { kw: '丰盛滋养 · 创造生长', up: '利于滋养身心、打磨作品与营造温润的人际氛围。', rev: '注意避免过度照顾他人而透支自己，或陷入拖延享乐。' },
  'major-04': { kw: '秩序架构 · 稳健掌舵', up: '建立清晰规则、边界与长期规划，用结构化执行稳住大局。', rev: '警惕控制欲过强或固执僵化，适当留出弹性空间。' },
  'major-05': { kw: '典籍传承 · 经验借力', up: '向资深前辈、规范体系或经典方法请教能少走弯路。', rev: '敢于跳出陈旧框框，检验那些已不再适配当下的旧习惯。' },
  'major-06': { kw: '价值抉择 · 真诚共振', up: '面对选择时忠于内心真实价值观，关系重在彼此坦诚。', rev: '觉察摇摆回避或讨好妥协，先厘清自己真正想要什么。' },
  'major-07': { kw: '聚焦推进 · 破浪前行', up: '把分散的精力收束到一个清晰目标上，果断推进即可突破。', rev: '先校准方向再加速，避免情绪硬冲导致方向偏离。' },
  'major-08': { kw: '以柔克刚 · 内在定力', up: '真正的影响力来自温和而坚定的耐心，而非强硬对抗。', rev: '先接纳当下的疲惫与自我怀疑，重拾对自身韧性的信任。' },
  'major-09': { kw: '沉淀独行 · 复盘寻光', up: '放慢脚步向内复盘，一段高质量的安静思考比盲目社交更有用。', rev: '避免过度封闭孤立，梳理清楚后适时向信任的人敞开交流。' },
  'major-10': { kw: '周期流转 · 顺势借力', up: '外部节点正在转动，敏锐接住变化中的新机遇。', rev: '遇阻时不必硬扛周期波动，顺势微调节奏静待回暖。' },
  'major-11': { kw: '客观权衡 · 因果明晰', up: '用事实与公平原则做判断，权责分明最能保护彼此。', rev: '留意主观偏见或逃避现实账单，如实面对问题即解局之始。' },
  'major-12': { kw: '换位停顿 · 视角翻转', up: '暂时的停滞并非倒退，换个角度看待反而能豁然开朗。', rev: '不再无谓消耗等待，是时候结束僵局、主动选择松手或转向。' },
  'major-13': { kw: '辞旧迎新 · 深度蜕变', up: '主动结束不再滋养你的旧阶段，为新生长腾出空间。', rev: '察觉对旧习惯或旧关系的执念，温柔允许变化发生。' },
  'major-14': { kw: '中庸调和 · 细水长流', up: '兼顾多方需求、保持生活与工作节律平衡，循序渐进最稳妥。', rev: '注意急躁失衡或用力过猛，先找回日常作息与情绪稳态。' },
  'major-15': { kw: '觉察束缚 · 看清执念', up: '直面让你焦虑上瘾或感到被绑架的条件，看清就已松绑一半。', rev: '正在挣脱旧有束缚或不当依赖，重夺自主选择权。' },
  'major-16': { kw: '破除幻象 · 推倒重建', up: '突发变化往往是在震碎原本就不稳固的旧结构，之后反而更轻盈。', rev: '与其被动拖到临界点，不如主动有序地做局部重构。' },
  'major-17': { kw: '微光希望 · 身心疗愈', up: '经历波折后的清朗回暖期，保持真诚信念与长远耐心。', rev: '别因短期疲惫怀疑长远愿景，先从小小的日常滋养做起。' },
  'major-18': { kw: '拨云见月 · 穿越迷雾', up: '信息尚未完全明朗，先收集事实、觉察潜意识焦虑，不必仓促下结论。', rev: '迷雾正在散开，隐藏的细节浮出水面，直面真相即得安心。' },
  'major-19': { kw: '明朗坦荡 · 喜悦绽放', up: '能量充沛清晰，适合大方展示成果、坦诚交流与享受当下。', rev: '别因过度挑剔忽略已有收获，允许自己轻松一点。' },
  'major-20': { kw: '阶段觉醒 · 响亮回应', up: '迎来重要复盘与跃升节点，放下过往包袱迈向更高阶自我。', rev: '别陷入反复自责，宽容过去才能听见内心的召唤。' },
  'major-21': { kw: '圆满收官 · 步入新章', up: '一段周期趋于成熟整合，庆祝完成并稳步开启下一程。', rev: '距圆满只差最后收尾，补齐关键一环再宣告结案。' },
};

const SUIT_MEANINGS = {
  wands: { el: '火元素 · 行动与热忱', up: '代表主动推进、创意表达与破局冲劲，适合大胆行动并把想法点燃。', rev: '提醒校准节奏，避免精力过耗、三分钟热度或急躁冲突。' },
  cups: { el: '水元素 · 情感与共鸣', up: '指向情绪流动、真诚连接、审美滋养与内在直觉的回应。', rev: '提醒关照自身情绪边界，别压抑委屈或过度沉溺情绪想象。' },
  swords: { el: '风元素 · 思辨与决断', up: '代表清晰逻辑、果断沟通与切中要害的洞察力，宜理性梳理。', rev: '留意过度脑内反刍、言辞锋利或因顾虑太多而迟疑。' },
  pentacles: { el: '土元素 · 务实与沉淀', up: '关注现实落地、技能积累、财务秩序与看得见的长期复利。', rev: '提醒核对现实资源与投入产出比，避免僵化守旧或忽视身心基础。' },
};

function cardBrief(pick) {
  const id = pick.card.id || '';
  if (MAJOR_MEANINGS[id]) {
    const m = MAJOR_MEANINGS[id];
    return {
      tag: `大阿卡纳 · ${m.kw}`,
      text: pick.reversed ? m.rev : m.up,
    };
  }
  const suitKey = id.split('-')[0];
  const s = SUIT_MEANINGS[suitKey] || SUIT_MEANINGS.wands;
  return {
    tag: `小阿卡纳 · ${s.el}`,
    text: pick.reversed ? s.rev : s.up,
  };
}

const spread = computed(() => THREE_CARD_SPREADS[spreadKey.value]);
const done = computed(() => picks.length === CARDS_PER_DRAW);
const spreadOptions = Object.entries(THREE_CARD_SPREADS).map(([key, v]) => ({
  key,
  name: v.nameZh,
  positions: v.positions || [],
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
  announce.value = `请从 ${FAN_COUNT} 张牌中凭直觉点选三张。`;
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

  announce.value = `已抽出第 ${picks.length + 1} 张，背面朝上，当前方向：${pendingOrientationZh.value}。`;

  await nextTick();
  flyFromFan(from, fanAngle(index));
  rotateBtn.value?.focus();
}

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
    { duration: 520, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
  );
}

function rotate() {
  if (!pending.value || phase.value !== 'orienting') return;
  pending.value.turns += 1;
  announce.value = `已旋转，当前方向：${pendingOrientationZh.value}。`;
}

function confirm() {
  if (!pending.value || phase.value !== 'orienting') return;
  const { card } = pending.value;
  const reversed = pendingReversed.value;
  const turned = pending.value.turns % 2 === 1;

  phase.value = 'revealing';
  announce.value = `第 ${picks.length + 1} 张翻开：${spread.value.positions[picks.length]} ${card.nameZh} ${reversed ? '逆位' : '正位'}。`;

  revealTimer = setTimeout(
    () => {
      picks.push({ card, reversed, turned });
      pending.value = null;
      phase.value = 'orienting';
      nextTick(() => {
        if (!done.value) fanEl.value?.querySelector('button.card:not([disabled])')?.focus();
      });
    },
    reduceMotion ? 0 : REVEAL_MS,
  );
}

function reset() {
  buildFan();
  announce.value = '已重新洗牌，请凭直觉重新抽三张。';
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
        <div class="celestial-emblem" aria-hidden="true">
          <svg viewBox="0 0 36 36" width="28" height="28" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="M21 6.5A11.5 11.5 0 1 0 29.5 22 9.5 9.5 0 0 1 21 6.5z" />
            <path d="M25 8v4M23 10h4M28.5 14v2.6M27.2 15.3h2.6" stroke-linecap="round" />
          </svg>
        </div>
        <h3>静心定问 · 开启三牌阵</h3>
        <p>把问题写成「我可以怎么做 / 现状的关键是什么」，塔罗象征与黄金黎明占星对应会更有启发。</p>
      </div>

      <!-- Quick Inspiration Chips -->
      <div class="insp-section">
        <span class="sec-lbl">灵感提问（点击快速填入）</span>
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

      <!-- Styled Textarea -->
      <div class="q-wrap">
        <label class="sec-lbl" for="tarot-q-input">心中所问</label>
        <textarea
          id="tarot-q-input"
          v-model="question"
          class="t-textarea"
          rows="3"
          placeholder="写下你此刻真正困惑的问题，例如：面对这次跨界转型机会，我该如何评估并行动？"
        />
      </div>

      <!-- Visual Spread Cards -->
      <div class="spread-section">
        <span class="sec-lbl">选择三牌阵结构</span>
        <div class="spread-grid">
          <button
            v-for="opt in spreadOptions"
            :key="opt.key"
            type="button"
            class="spread-card"
            :class="{ active: spreadKey === opt.key }"
            @click="spreadKey = opt.key"
          >
            <strong>{{ opt.name }}</strong>
            <div class="sp-pos-row">
              <span v-for="(pos, pi) in opt.positions" :key="pi" class="sp-pos-pill">{{ pos }}</span>
            </div>
          </button>
        </div>
      </div>

      <!-- Collapsible Optional Seed / Ritual Imprint -->
      <div class="seed-wrap">
        <button type="button" class="seed-toggle" @click="showSeed = !showSeed">
          <span>{{ showSeed ? '收起静心印记' : '添加静心印记（可选，用于复现同一洗牌序列）' }}</span>
        </button>
        <input
          v-if="showSeed"
          v-model="seedInput"
          class="t-input"
          placeholder="输入一个词、日期或幸运数字，留空则自动随机洗牌"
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
          <span>静心洗牌 · 开始抽牌</span>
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
            {{ spread.nameZh }} ·
            <template v-if="pending">旋转决定方向后点击揭晓（{{ picks.length }}/{{ CARDS_PER_DRAW }}）</template>
            <template v-else-if="!done">请凭第一直觉点选第 {{ picks.length + 1 }} 张牌（{{ picks.length }}/{{ CARDS_PER_DRAW }}）</template>
            <template v-else>三张牌已全部揭晓</template>
          </span>
        </div>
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

      <!-- 3 Drawn Card Slots -->
      <div class="slots" :class="{ compactTop: done }">
        <div v-for="(position, idx) in spread.positions" :key="position" class="slot">
          <div class="slot-label">{{ idx + 1 }}. {{ position }}</div>
          <div class="slot-card" :class="{ filled: !!picks[idx] }">
            <div v-if="picks[idx]" class="mini-face">
              <div class="mini-art" :class="{ reversed: picks[idx].reversed }">
                <span class="mini-glyph">{{ picks[idx].card.glyph }}</span>
              </div>
              <strong class="mini-zh">{{ picks[idx].card.nameZh }}</strong>
              <span class="mini-en">{{ picks[idx].card.nameEn }}</span>
              <span class="mini-ori" :class="{ rev: picks[idx].reversed }">
                {{ picks[idx].reversed ? '逆位' : '正位' }}
              </span>
            </div>
            <span v-else class="slot-empty" aria-hidden="true">✦</span>
          </div>
        </div>
      </div>

      <!-- Built-in Instant Card Meaning Preview (appears immediately when all 3 cards drawn!) -->
      <section v-if="done" class="instant-reading">
        <div class="ir-head">
          <h4>牌阵初读 · 牌义速览</h4>
          <span>三牌已落定，可先浏览单牌要点，再让 AI 结合你的本命星盘做综合推演</span>
        </div>
        <div class="ir-grid">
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
        <button class="btn-outline" type="button" :disabled="!!pending" @click="reset">重新洗牌抽三张</button>
        <button
          class="btn-draw-primary"
          type="button"
          :disabled="!done || !!pending"
          @click="submit"
        >
          AI 结合本命星盘深度解牌 →
        </button>
      </div>
    </div>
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
  padding: 26px 28px 24px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  box-shadow: var(--shadow-float);
}

.ask-header {
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.celestial-emblem {
  width: 52px;
  height: 52px;
  border-radius: 16px;
  background: linear-gradient(145deg, #174944 0%, #0f302d 100%);
  color: #e6cb8e;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6px 18px rgba(15, 48, 45, 0.22);
  margin-bottom: 4px;
}

.ask-header h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--jade-950);
}

.ask-header p {
  margin: 0;
  font-size: 13px;
  color: var(--ink-500);
  max-width: 520px;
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
  grid-template-columns: repeat(auto-fit, minmax(168px, 1fr));
  gap: 10px;
}

.spread-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 12px;
  padding: 11px 12px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 7px;
  transition: all 0.15s var(--ease-spring);
}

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

.sp-pos-row {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}

.sp-pos-pill {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 6px;
  background: var(--bg-surface);
  color: var(--ink-500);
  border: 1px solid var(--border-hairline);
}

.seed-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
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
  transform: translateY(-20px);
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

/* Luxury Neo-Chinese Celadon & Gilt-Gold Tarot Back */
.side.back {
  border: 1.5px solid #cfa962;
  background:
    radial-gradient(circle at 50% 35%, rgba(212, 180, 117, 0.25), transparent 62%),
    linear-gradient(155deg, #194d47 0%, #0e2c29 100%);
  overflow: hidden;
}

.back-frame {
  position: absolute;
  inset: 5px;
  border-radius: 6px;
  border: 1px solid rgba(218, 186, 122, 0.45);
  pointer-events: none;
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

.slot-card {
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
    padding: 18px 16px;
  }
  .fan {
    height: 250px;
  }
  .card {
    width: 60px;
    height: 98px;
    margin-left: -30px;
  }
  .slots {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }
  .ir-grid {
    grid-template-columns: 1fr;
  }
}
</style>
