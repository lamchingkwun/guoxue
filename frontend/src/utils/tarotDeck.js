// A mirror of the tarot-astrology skill's canonical 78-card deck
// (.claude/skills/tarot-astrology/scripts/_tarot_common.py), so the cards the user
// physically draws here are the same cards the skill then reasons about.
//
// Why the UI shuffles at all: the skill's shuffle runs through Python's Mersenne
// Twister, which JS cannot reproduce. Rather than animate cosmetic cards and let the
// skill secretly draw different ones, we shuffle here and hand the drawn cards to
// `draw_cards.py --cards … --orientations …` (its `lay_fixed`, which does NOT reshuffle).
// The reading is then about the cards the user actually picked.
//
// The seed decides the card ORDER and each card's *initial* orientation. It does not
// decide the final orientation: the querent turns the card face-down at the draw stage
// and can overrule that initial roll. See `orientationFromTurns` and the provenance
// footer in `composeTarotHandoff` — both must stay honest about which is which.

const MAJOR = [
  ['愚者', 'The Fool'], ['魔术师', 'The Magician'], ['女祭司', 'The High Priestess'],
  ['皇后', 'The Empress'], ['皇帝', 'The Emperor'], ['教皇', 'The Hierophant'],
  ['恋人', 'The Lovers'], ['战车', 'The Chariot'], ['力量', 'Strength'],
  ['隐者', 'The Hermit'], ['命运之轮', 'Wheel of Fortune'], ['正义', 'Justice'],
  ['倒吊人', 'The Hanged Man'], ['死神', 'Death'], ['节制', 'Temperance'],
  ['恶魔', 'The Devil'], ['高塔', 'The Tower'], ['星星', 'The Star'],
  ['月亮', 'The Moon'], ['太阳', 'The Sun'], ['审判', 'Judgement'], ['世界', 'The World'],
];

const SUITS = [
  ['wands', '权杖', 'Wands', '火', '♦'],
  ['cups', '圣杯', 'Cups', '水', '♥'],
  ['swords', '宝剑', 'Swords', '风', '♠'],
  ['pentacles', '星币', 'Pentacles', '土', '♣'],
];

const RANKS = [
  ['ace', '王牌', 'Ace'], ['02', '二', 'Two'], ['03', '三', 'Three'], ['04', '四', 'Four'],
  ['05', '五', 'Five'], ['06', '六', 'Six'], ['07', '七', 'Seven'], ['08', '八', 'Eight'],
  ['09', '九', 'Nine'], ['10', '十', 'Ten'],
  ['page', '侍从', 'Page'], ['knight', '骑士', 'Knight'],
  ['queen', '皇后', 'Queen'], ['king', '国王', 'King'],
];

export function buildDeck() {
  const cards = MAJOR.map(([zh, en], n) => ({
    id: `major-${String(n).padStart(2, '0')}`,
    nameZh: zh,
    nameEn: en,
    glyph: '✦',
  }));
  for (const [suit, suitZh, suitEn, , glyph] of SUITS) {
    for (const [rank, rankZh, rankEn] of RANKS) {
      cards.push({
        id: `${suit}-${rank}`,
        nameZh: `${suitZh}${rankZh}`,
        nameEn: `${rankEn} of ${suitEn}`,
        glyph,
      });
    }
  }
  return cards; // 78
}

// The UI's own deterministic PRNG (xmur3 seed hash + mulberry32). Deliberately NOT
// a port of Python's RNG — parity is unnecessary because the drawn cards are handed
// to the skill by name, not regenerated from the seed.
function xmur3(str) {
  let h = 1779033703 ^ str.length;
  for (let i = 0; i < str.length; i += 1) {
    h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  return () => {
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    h ^= h >>> 16;
    return h >>> 0;
  };
}

function mulberry32(a) {
  let s = a;
  return () => {
    s |= 0;
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function randomSeed() {
  const buf = new Uint32Array(2);
  if (globalThis.crypto?.getRandomValues) {
    globalThis.crypto.getRandomValues(buf);
    return `${buf[0]}${buf[1]}`;
  }
  return String(Date.now());
}

/**
 * Final orientation of a card the querent turned `turns` times at the draw stage.
 *
 * The seed rolls an initial orientation; each turn of the (face-down) card flips it.
 * Kept as a pure function so the component holds no orientation logic of its own —
 * it only counts turns, and the animation can keep spinning forward (180° per turn)
 * while the meaning stays two-valued.
 */
export function orientationFromTurns(seedReversed, turns) {
  return Boolean(seedReversed) !== (turns % 2 === 1);
}

/** Shuffle all 78 deterministically from `seed`, rolling an INITIAL upright/reversed per card. */
export function shuffledDeck(seed) {
  const rng = mulberry32(xmur3(String(seed))());
  const deck = buildDeck();
  for (let i = deck.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    [deck[i], deck[j]] = [deck[j], deck[i]];
  }
  return deck.map((card) => ({ card, reversed: rng() < 0.5 }));
}

export const THREE_CARD_SPREADS = {
  'situation-action-outcome': { nameZh: '情境-行动-结果', positions: ['情境', '行动', '结果'] },
  'past-present-future': { nameZh: '过去-现在-未来', positions: ['过去', '现在', '未来'] },
  'you-other-relationship': { nameZh: '你-对方-关系', positions: ['你', '对方', '关系'] },
  'mind-body-spirit': { nameZh: '身-心-灵', positions: ['身', '心', '灵'] },
  'cause-problem-advice': { nameZh: '原因-问题-建议', positions: ['原因', '问题', '建议'] },
};

// Matches the skill's own DEFAULT_SPREAD, whose note reads「最适合『我该怎么做』
// 这类可行动的提问」— exactly this skill's trigger surface.
export const DEFAULT_SPREAD = 'situation-action-outcome';
export const CARDS_PER_DRAW = 3;

/** The turn text handed to the skill: the drawn cards, named, plus provenance. */
export function composeTarotHandoff({ question, spreadKey, picks, seed }) {
  const spread = THREE_CARD_SPREADS[spreadKey] || THREE_CARD_SPREADS[DEFAULT_SPREAD];
  const lines = picks.map((pick, i) => {
    const zh = pick.reversed ? '逆位' : '正位';
    const en = pick.reversed ? 'reversed' : 'upright';
    return `${i + 1}. ${spread.positions[i]} — ${pick.card.nameZh} ${zh} (${pick.card.nameEn}, ${en})`;
  });
  const ids = picks.map((p) => p.card.id).join(', ');
  const orientations = picks.map((p) => (p.reversed ? 'reversed' : 'upright')).join(', ');

  // The footer line is the contract the vendored SKILL.md keys on (阶段二 1a): the
  // `抽牌参数（前端洗牌，供核对）` prefix and the `card_ids:` / `orientations:` tokens are
  // what make the skill lay THESE cards via `draw_cards.py --cards …` instead of
  // reshuffling. Do not rename them.
  //
  // The seed is explicitly scoped to the card ORDER. It used to imply it reproduced the
  // whole draw, which stopped being true the moment the querent could turn a card: the
  // orientations below are the ones they settled on by hand, not the ones the seed rolled.
  return [
    `我想用塔罗牌占卜一件事：${question}`,
    '',
    '（我已在抽牌台亲手抽出下面三张牌，并亲手转定了每张牌的正逆。）',
    `牌阵：${spread.nameZh}（${spreadKey}）`,
    ...lines,
    '',
    `抽牌参数（前端洗牌，供核对）：spread=${spreadKey}；seed="${seed}"（仅决定牌序）；` +
      `card_ids: ${ids}；orientations: ${orientations}。`,
    '（方向初值由 seed 掷出，问者已在抽牌台面朝下旋转确认，上列为最终方向，seed 不复现方向。）',
    '占星部分请照常询问我的出生信息。',
  ].join('\n');
}
