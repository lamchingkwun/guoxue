import test from 'node:test';
import assert from 'node:assert/strict';
import { runDirectBrowserChat } from '../src/engine/directLlmClient.js';
import { localDialogue, isConversation, boundaryFollowUp, recentDialogue } from '../src/engine/dialogue.js';

test('capabilities, an isolated why and ordinary conversation do not search the classics', () => {
  for (const q of ['你能算命吗', '你能帮我看八字吗？', '你会算命嘛？']) {
    assert.match(localDialogue(q, []), /八字.*出生/);
  }
  for (const q of ['明天要做展示，我有点紧张', '为什么', '能再具体一点吗', '谢谢你']) {
    assert.equal(isConversation(q), true);
    assert.doesNotMatch(localDialogue(q, []), /八字典籍|资料不足/);
  }
  for (const q of ['十神', '按我的星盘排盘', '甲木生于酉月怎么调候', '《穷通宝典》讲了什么', '帮我抽三张塔罗牌']) {
    assert.equal(isConversation(q), false, q);
  }
});

test('explanations only follow a relevant refusal, including after restoring a legacy chat', () => {
  const history = [{role:'user', text:'用抽签看看示例股票现在适不适合入场'},
    {role:'assistant', text:'这类决定不能由命盘或占卜判断。请根据现实证据和相应专业人士的意见处理。'}];
  assert.match(boundaryFollowUp('为什么', history).reply, /股/);
  assert.equal(boundaryFollowUp('换个话题，帮我写个开场白', history), null);
  assert.equal(boundaryFollowUp('为什么', []), null);
  assert.deepEqual(recentDialogue(history, '现在帮我准备一次面试'), []);
  assert.deepEqual(recentDialogue([{role:'user', text:'上个项目'}], '换个话题，今天想聊读书'), []);
});

test('a question about a card keeps its original position on device', () => {
  const history = [
    {role:'user', text:'我在灵感占卜台采用「情境-行动-结果」牌阵\n2. 行动：恋人（正位）'},
    {role:'assistant', text:'**行动 · 恋人（正位）**  提醒你先想清取舍。'},
  ];
  assert.ok(isConversation('刚才第二张恋人牌呢', history));
  assert.match(localDialogue('刚才第二张恋人牌呢', history), /恋人（正位）.*取舍/);
  assert.ok(!isConversation('请重新抽三张牌',history));
});

test('direct chat uses recent conversation without injecting a birth chart or a daily calendar', async t => {
  let request;
  t.mock.method(globalThis,'fetch',async (url,opts) => {
    request = JSON.parse(opts.body);
    return new Response('data: {"choices":[{"delta":{"content":"试着先说结论。"},"finish_reason":"stop"}]}\n\n');
  });
  const events = [];
  await runDirectBrowserChat({
    config:{enabled:true,baseUrl:'http://localhost:11434/v1',model:'test'},
    message:'为什么？',
    history:[{role:'user',text:'我在准备模拟答辩'},{role:'assistant',text:'先精简开场白。'}],
    sessionSummary:{profile:{birth_date:'2001-02-03'}},onEvent:e=>events.push(e),
  });
  assert.match(JSON.stringify(request.messages), /模拟答辩/);
  assert.doesNotMatch(JSON.stringify(request.messages), /今日历法|2001-02-03|本命四柱|检索参考资料/);
  assert.equal(events.at(-1).response.conversational, true);
  assert.equal(events.at(-1).response.reply, '试着先说结论。');
});
