import test from 'node:test';
import assert from 'node:assert/strict';
import { buildDeck, composeNaturalTarotPrompt, THREE_CARD_SPREADS } from '../src/utils/tarotDeck.js';
import { tarotReading, localReading, acceptsReading } from '../src/engine/divinationReading.js';
import { runDirectBrowserChat } from '../src/engine/directLlmClient.js';

const deck = buildDeck();
const draw = {
  question: '模拟机器人比赛的项目答辩该怎么准备',
  spreadKey: 'situation-action-outcome',
  picks: ['major-11','major-06','swords-09'].map((id,i) => ({
    card: deck.find(card => card.id === id), reversed: i !== 1,
  })),
};

test('on-device reading uses all three final orientations, actual question and layout', () => {
  for (const spreadKey of Object.keys(THREE_CARD_SPREADS)) {
    const reading = tarotReading({...draw, spreadKey});
    const answer = localReading(reading);
    assert.match(answer, /正义（逆位）/);
    assert.match(answer, /恋人（正位）/);
    assert.match(answer, /宝剑九（逆位）/);
    assert.match(answer, /评委|评分/);
    assert.match(answer, /答辩/);
    for (const pos of THREE_CARD_SPREADS[spreadKey].positions) assert.ok(answer.includes(pos));
    assert.ok(acceptsReading(reading, answer));
    assert.ok(!acceptsReading(reading, answer.replace('正义（逆位）','正义（正位）')));
  }
  const next = localReading(tarotReading({...draw,question:'下次面试如何准备？'}));
  assert.match(next,/岗位/);
  assert.doesNotMatch(next,/评分|答辩/);
});

test('direct model sees the draw without unrelated birth data, and an irrelevant answer stays private', async () => {
  const saved = globalThis.fetch;
  const events = [];
  let request;
  globalThis.fetch = async (_url, init) => {
    request = JSON.parse(init.body);
    return new Response('data: {"choices":[{"delta":{"content":"无关回答"},"finish_reason":"stop"}]}\n\n');
  };
  try {
    await runDirectBrowserChat({
      config:{enabled:true, baseUrl:'https://example.invalid/v1',model:'fixture',apiKey:'fixture'},
      message:composeNaturalTarotPrompt(draw), reading:tarotReading(draw),
      history:[{role:'user',text:'之前的测试内容'}],
      sessionSummary:{profile:{birth_date:'2000-01-01'}},
      onEvent:e=>events.push(e),
    });
  } finally { globalThis.fetch = saved; }
  assert.match(JSON.stringify(request.messages), /宝剑九/);
  assert.doesNotMatch(JSON.stringify(request.messages), /今日历法|之前的测试内容|本命四柱/);
  assert.ok(!events.some(e=>e.text?.includes('无关回答')));
  const result = events.at(-1).response;
  assert.match(result.reply, /答辩/);
  assert.equal(result.local, true);
});
