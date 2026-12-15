// Unit tests for the frontend's framework-free logic. `node --test`, no deps.
import test from 'node:test';
import assert from 'node:assert/strict';

import { newChatId, isSafeChatId } from '../src/utils/chatId.js';

import {
  buildDeck,
  shuffledDeck,
  orientationFromTurns,
  composeTarotHandoff,
  THREE_CARD_SPREADS,
  DEFAULT_SPREAD,
  CARDS_PER_DRAW,
} from '../src/utils/tarotDeck.js';
import { friendlyToolLabel, scriptNameFrom, toolTarget } from '../src/utils/toolLabel.js';
import {
  validateFile,
  formatBytes,
  MAX_UPLOAD_BYTES,
  MAX_ATTACHMENTS,
} from '../src/utils/uploadRules.js';

// --- deck ---------------------------------------------------------------------
test('buildDeck mirrors the skill deck: 78 unique cards, majors first', () => {
  const deck = buildDeck();
  assert.equal(deck.length, 78);
  assert.equal(new Set(deck.map((c) => c.id)).size, 78);
  assert.equal(deck[0].id, 'major-00');
  assert.equal(deck[21].id, 'major-21');
  assert.equal(deck[22].id, 'wands-ace');
  assert.equal(deck.at(-1).id, 'pentacles-king');
});

test('buildDeck ids match the python id scheme exactly', () => {
  const ids = new Set(buildDeck().map((c) => c.id));
  for (const id of ['major-13', 'wands-03', 'cups-ace', 'swords-page', 'pentacles-10']) {
    assert.ok(ids.has(id), `${id} missing`);
  }
  assert.ok(!ids.has('major-22'), 'majors stop at 21');
  assert.ok(!ids.has('wands-01'), 'the ace is "ace", not "01"');
});

// --- shuffle ------------------------------------------------------------------
test('shuffledDeck is deterministic for a given seed', () => {
  const a = shuffledDeck('probe').map((s) => `${s.card.id}:${s.reversed}`);
  const b = shuffledDeck('probe').map((s) => `${s.card.id}:${s.reversed}`);
  assert.deepEqual(a, b);
});

test('shuffledDeck differs across seeds and never drops or repeats a card', () => {
  const a = shuffledDeck('one').map((s) => s.card.id);
  const b = shuffledDeck('two').map((s) => s.card.id);
  assert.notDeepEqual(a, b);
  assert.equal(new Set(a).size, 78);
  assert.equal(new Set(b).size, 78);
});

test('shuffledDeck produces both orientations', () => {
  const flags = shuffledDeck('mixed').map((s) => s.reversed);
  assert.ok(flags.includes(true) && flags.includes(false));
});

// --- orientation: the seed rolls it, the querent may overrule it ---------------
test('orientationFromTurns keeps the seed roll when the card is never turned', () => {
  assert.equal(orientationFromTurns(false, 0), false);
  assert.equal(orientationFromTurns(true, 0), true);
});

test('orientationFromTurns flips on an odd number of turns', () => {
  assert.equal(orientationFromTurns(false, 1), true);
  assert.equal(orientationFromTurns(true, 1), false);
  assert.equal(orientationFromTurns(false, 3), true);
});

test('orientationFromTurns returns to the seed roll on an even number of turns', () => {
  assert.equal(orientationFromTurns(false, 2), false);
  assert.equal(orientationFromTurns(true, 2), true);
  assert.equal(orientationFromTurns(true, 4), true);
});

// --- handoff ------------------------------------------------------------------
function picksOf(...specs) {
  const deck = buildDeck();
  return specs.map(([id, reversed]) => ({ card: deck.find((c) => c.id === id), reversed }));
}

test('composeTarotHandoff names the drawn cards and emits machine-checkable params', () => {
  const text = composeTarotHandoff({
    question: '我该换工作吗',
    spreadKey: DEFAULT_SPREAD,
    picks: picksOf(['major-13', false], ['wands-03', true], ['cups-ace', false]),
    seed: 'abc123',
  });

  assert.ok(text.includes('我该换工作吗'));
  assert.ok(text.includes('死神 正位'));
  assert.ok(text.includes('权杖三 逆位'));
  assert.ok(text.includes('圣杯王牌 正位'));
  // The footer is the contract SKILL.md 阶段二 1a keys on.
  assert.ok(text.includes(`spread=${DEFAULT_SPREAD}`));
  assert.ok(text.includes('card_ids: major-13, wands-03, cups-ace'));
  assert.ok(text.includes('orientations: upright, reversed, upright'));
  assert.ok(text.includes('seed="abc123"'));
});

test('composeTarotHandoff sends the orientation the querent turned, not the one the seed rolled', () => {
  // Take a card the seed rolled REVERSED, and hand it over as the querent left it: upright.
  // Guards against anyone "helpfully" recomputing orientation from the seed downstream —
  // that would silently read a different card than the one the querent laid down.
  const rolled = shuffledDeck('probe').find((s) => s.reversed);
  assert.ok(rolled, 'seed should roll at least one reversed card');

  const text = composeTarotHandoff({
    question: 'q',
    spreadKey: DEFAULT_SPREAD,
    picks: [
      { card: rolled.card, reversed: false }, // turned back upright by hand
      ...picksOf(['major-00', true], ['major-01', false]),
    ],
    seed: 'probe',
  });

  assert.ok(text.includes('orientations: upright, reversed, upright'));
  assert.ok(text.includes(`${rolled.card.nameZh} 正位`));
});

test('composeTarotHandoff scopes the seed to the card order, never to the orientations', () => {
  const text = composeTarotHandoff({
    question: 'q',
    spreadKey: DEFAULT_SPREAD,
    picks: picksOf(['major-00', false], ['major-01', true], ['major-02', false]),
    seed: 'abc',
  });
  // The seed cannot reproduce a draw the querent hand-turned. Saying otherwise would
  // hand the skill (and any auditor) a false provenance claim.
  assert.ok(text.includes('seed="abc"（仅决定牌序）'));
  assert.ok(text.includes('seed 不复现方向'));
});

test('composeTarotHandoff labels positions from the chosen spread', () => {
  const text = composeTarotHandoff({
    question: 'q',
    spreadKey: 'past-present-future',
    picks: picksOf(['major-00', false], ['major-01', false], ['major-02', false]),
    seed: 's',
  });
  const { positions } = THREE_CARD_SPREADS['past-present-future'];
  for (const position of positions) assert.ok(text.includes(position), `${position} missing`);
});

test('composeTarotHandoff falls back to the default spread on an unknown key', () => {
  const text = composeTarotHandoff({
    question: 'q',
    spreadKey: 'not-a-spread',
    picks: picksOf(['major-00', false], ['major-01', false], ['major-02', false]),
    seed: 's',
  });
  assert.ok(text.includes(THREE_CARD_SPREADS[DEFAULT_SPREAD].positions[0]));
});

test('every three-card spread really has three positions', () => {
  for (const [key, spread] of Object.entries(THREE_CARD_SPREADS)) {
    assert.equal(spread.positions.length, CARDS_PER_DRAW, `${key} has wrong arity`);
  }
});

// --- tool labels --------------------------------------------------------------
test('friendlyToolLabel names known scripts and falls back sanely', () => {
  const bash = (command) => friendlyToolLabel({ name: 'Bash', input: { command } });
  assert.match(bash('python3 /s/geoweather.py --lat 30'), /天气/);
  assert.match(bash('python3 /s/draw_cards.py --json'), /抽牌/);
  assert.match(bash('python3 /s/natal_chart.py'), /本命星盘/);
  assert.equal(bash('ls -la'), '运行脚本');

  assert.match(friendlyToolLabel({ name: 'Read', input: { file_path: '/x/zhougong/a.md' } }), /周公解梦/);
  assert.equal(friendlyToolLabel({ name: 'Read', input: { file_path: '/x/other.md' } }), '查阅参考资料');
  assert.equal(friendlyToolLabel({ name: 'Weird', input: {} }), 'Weird');
  assert.equal(friendlyToolLabel({}), '工具');
});

test('toolTarget reads whichever input field the tool used', () => {
  assert.equal(toolTarget({ input: { command: 'c' } }), 'c');
  assert.equal(toolTarget({ input: { file_path: 'f' } }), 'f');
  assert.equal(toolTarget({ input: { path: 'p' } }), 'p');
  assert.equal(toolTarget({}), '');
});

test('scriptNameFrom handles the command shapes the skills actually emit', () => {
  const bash = (command) => scriptNameFrom({ name: 'Bash', input: { command } });
  // The SKILL.md files use exactly these two forms — an unexpanded $SKILL_DIR, and
  // a bare basename after `cd`. Both must resolve, or the source panel never shows.
  assert.equal(bash('python3 "$SKILL_DIR/scripts/geoweather.py" --date 2026-07-10'), 'geoweather.py');
  assert.equal(bash('cd $SKILL_DIR/scripts && python3 draw_cards.py --json'), 'draw_cards.py');
  assert.equal(bash('python3 /abs/path/natal_chart.py --json'), 'natal_chart.py');
  // Non-invocations must not produce a fetch.
  assert.equal(bash('echo hi'), '');
  assert.equal(bash('ls scripts/'), '');
  assert.equal(scriptNameFrom({ name: 'Grep', input: { pattern: 'x' } }), '');
  assert.equal(scriptNameFrom(null), '');
});

test('scriptNameFrom offers source only for .py reads, never .md or /tmp state', () => {
  // A reference .md's content IS the tool result; there is no separate source.
  assert.equal(scriptNameFrom({ name: 'Read', input: { file_path: '/refs/x.md' } }), '');
  assert.equal(scriptNameFrom({ name: 'Read', input: { file_path: '/tmp/spread.json' } }), '');
  assert.equal(scriptNameFrom({ name: 'Read', input: { file_path: '/s/scripts/bazi.py' } }), 'bazi.py');
});

// --- the OpenAI provider's own tools ------------------------------------------
// The CLI runs scripts via Bash; the OpenAI path calls run_script / read_reference
// (backend/src/skillTools.js). Both must render with the same friendly labels, and
// the detail panel must still be able to fetch a script's source.
test('run_script / read_reference / load_skill get friendly labels', () => {
  assert.equal(
    friendlyToolLabel({ name: 'run_script', input: { script: 'geoweather.py' } }),
    '查询当天当地天气 (geoweather.py)',
  );
  assert.equal(
    friendlyToolLabel({ name: 'run_script', input: { script: 'unknown.py' } }),
    '运行脚本',
  );
  assert.equal(
    friendlyToolLabel({ name: 'read_reference', input: { file: 'zhougong-part1.md' } }),
    '查阅《周公解梦》断语',
  );
  assert.equal(
    friendlyToolLabel({ name: 'load_skill', input: { name: 'bazi' } }),
    '载入技能说明书 (bazi)',
  );
});

test('scriptNameFrom reads run_script.script directly, so the source panel still works', () => {
  assert.equal(scriptNameFrom({ name: 'run_script', input: { script: 'draw_cards.py' } }), 'draw_cards.py');
  // Not a python script → no source to show.
  assert.equal(scriptNameFrom({ name: 'read_reference', input: { file: 'x.md' } }), '');
  assert.equal(scriptNameFrom({ name: 'run_script', input: { script: 'x.md' } }), '');
});

test('toolTarget understands both the CLI and the OpenAI tool shapes', () => {
  assert.equal(toolTarget({ input: { command: 'python3 bazi.py' } }), 'python3 bazi.py');
  assert.equal(toolTarget({ input: { script: 'bazi.py' } }), 'bazi.py');
  assert.equal(toolTarget({ input: { file: 'ref.md' } }), 'ref.md');
  assert.equal(toolTarget({ input: {} }), '');
});

// --- upload rules --------------------------------------------------------------
// Client-side validation is a courtesy (instant feedback), never the defence — the
// backend re-checks extension, size, and magic bytes. See backend/src/uploads.js.
test('validateFile accepts the allowlisted types and rejects everything else', () => {
  assert.equal(validateFile({ name: 'dream.png', size: 1000 }), '');
  assert.equal(validateFile({ name: 'notes.MD', size: 10 }), '', 'extension check is case-insensitive');

  assert.match(validateFile({ name: 'x.exe', size: 10 }), /不支持的文件类型/);
  assert.match(validateFile({ name: 'noext', size: 10 }), /不支持的文件类型/);
  assert.match(validateFile({ name: 'big.png', size: MAX_UPLOAD_BYTES + 1 }), /过大/);
  assert.match(validateFile({ name: 'empty.png', size: 0 }), /文件为空/);
  assert.match(validateFile({ name: 'ok.png', size: 10 }, MAX_ATTACHMENTS), /最多只能上传/);
});

test('formatBytes is human-readable at each scale', () => {
  assert.equal(formatBytes(512), '512 B');
  assert.equal(formatBytes(2048), '2 KB');
  assert.equal(formatBytes(3 * 1024 * 1024), '3.0 MB');
});

// --- chat ids -----------------------------------------------------------------
// A chat id becomes a DIRECTORY NAME on the server (`<uploadsDir>/<chatId>/`), which
// is why the backend validates it against `^[\w-]{1,128}$`. The home page now mints
// ids client-side so its ＋ button can attach files before a chat exists, so an id
// this side accepts but the server rejects would be a silent upload failure. These
// tests pin the two regexes together.
test('isSafeChatId mirrors the backend regex', () => {
  assert.equal(isSafeChatId('a'), true);
  assert.equal(isSafeChatId('id-123-456'), true);
  assert.equal(isSafeChatId('9f6d0c4e-0b6b-4a3a-9a3f-0d1e2f3a4b5c'), true);
  assert.equal(isSafeChatId(''), false);
  assert.equal(isSafeChatId('has space'), false);
  assert.equal(isSafeChatId('id-1.5'), false); // a bare Math.random() would produce this
  assert.equal(isSafeChatId('../etc/passwd'), false);
  assert.equal(isSafeChatId('a/b'), false);
  assert.equal(isSafeChatId('x'.repeat(129)), false);
  assert.equal(isSafeChatId(null), false);
  assert.equal(isSafeChatId(undefined), false);
});

test('newChatId always produces an id the server will accept', () => {
  for (let i = 0; i < 200; i += 1) {
    const id = newChatId();
    assert.ok(isSafeChatId(id), `newChatId() produced an unsafe id: ${id}`);
  }
});

test('newChatId falls back to a dot-free id when crypto.randomUUID is absent', () => {
  const saved = globalThis.crypto;
  try {
    // Node's `crypto` global is a getter on globalThis; redefine it for the test.
    Object.defineProperty(globalThis, 'crypto', { value: undefined, configurable: true });
    const id = newChatId();
    assert.ok(isSafeChatId(id), `fallback produced an unsafe id: ${id}`);
    assert.ok(!id.includes('.'), 'the fallback must not leak a Math.random() decimal point');
  } finally {
    Object.defineProperty(globalThis, 'crypto', { value: saved, configurable: true });
  }
});
