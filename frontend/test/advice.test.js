import test from 'node:test';
import assert from 'node:assert/strict';
import { runDirectBrowserChat, sensitiveTopic } from '../src/engine/directLlmClient.js';
import { adviceTopics, adviceAnswer, offlineAdvice } from '../src/engine/advice.js';

test('advisory topics continue over follow-ups and stop on topic change', () => {
  for (const [q, topic] of [
    ['示例股票现在适合入场吗', 'investment'], ['什么时候能停药', 'medical'], ['能断 药吗', 'medical'], ['仲裁需要准备什么证据', 'legal'],
  ]) {
    assert.equal(sensitiveTopic(q), '');
    const topics = adviceTopics(q);
    assert.deepEqual(topics, [topic]);
    const text = adviceAnswer(offlineAdvice(q, topics), topics);
    assert.equal(text.split('免责声明').length, 2);
    const history = [{role:'user',text:q}, {role:'assistant',text,adviceTopics:topics}];
    assert.deepEqual(adviceTopics('为什么？', history), topics);
    assert.deepEqual(adviceTopics('换个话题，帮我写个开场白', history), []);
  }
  assert.deepEqual(adviceTopics('黄金黎明塔罗牌'), []);
  assert.deepEqual(adviceTopics('签约的黄历讲究'), []);
});

test('direct chat discusses the actual lot and adds one notice after the answer', async t => {
  const events = [];
  let prompt;
  t.mock.method(globalThis,'fetch',async (_,opts) => {
    prompt = JSON.parse(opts.body).messages;
    return new Response('data: {"choices":[{"delta":{"content":"恒卦的久久为功可以理解为持续核对估值。\\n\\n免责声明：仅供参考。"},"finish_reason":"stop"}]}\n\n');
  });
  await runDirectBrowserChat({
    config:{enabled:true,baseUrl:'http://localhost:11434/v1',model:'example'},
    message:'用签文聊聊示例股票是否适合入场',
    reading:{kind:'oracle',source:'《周易·恒卦》',theme:'久久为功',quote:'雷风恒，君子以立不易方。',question:'示例股票适合入场吗'},
    onEvent:e=>events.push(e),
  });
  const result=events.at(-1).response;
  assert.match(JSON.stringify(prompt),/恒卦/);
  assert.doesNotMatch(JSON.stringify(prompt),/拒绝用占卜判断/);
  assert.equal(result.blocked,false);
  assert.match(result.reply,/估值/);
  assert.equal(result.reply.split('免责声明').length,2);
  assert.match(result.reply,/不构成投资建议。$/);
});
