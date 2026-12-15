import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  isEverydayStyleQuestion,
  offlineStyleAdvice,
  runDirectBrowserChat,
} from '../src/engine/directLlmClient.js';

test('everyday outfit advice stays separate from chart-based readings', () => {
  assert.equal(isEverydayStyleQuestion('我适合穿什么颜色的衣服'), true);
  assert.equal(isEverydayStyleQuestion('什么颜色的衣服适合我'), true);
  assert.equal(isEverydayStyleQuestion('结合八字，我适合穿什么颜色的衣服'), false);
  assert.equal(isEverydayStyleQuestion('我的五行属木，穿什么颜色'), false);
  const reply = offlineStyleAdvice();
  assert.match(reply,/藏青/);
  assert.match(reply,/肤色/);
  assert.doesNotMatch(reply,/资料不足|命盘/);
});

test('direct model gets a practical style prompt without personal chart or RAG', async () => {
  const originalFetch = globalThis.fetch;
  let request;
  globalThis.fetch = async (_url, options) => {
    request = JSON.parse(options.body);
    return new Response(
      'data: ' + JSON.stringify({choices:[{delta:{content:'先试米白。'},finish_reason:'stop'}]}) + '\n\n' +
      'data: [DONE]\n\n',
      {status:200,headers:{'Content-Type':'text/event-stream'}},
    );
  };
  const events = [];
  try {
    await runDirectBrowserChat({
      config:{enabled:true,baseUrl:'https://example.invalid/v1',model:'test-style',apiKey:'fixture'},
      message:'我适合穿什么颜色的衣服',
      sessionSummary:{
        profile:{birth_date:'2000-01-01',birth_time:'12:00',gender:'male'},
        bazi_summary:{pillars:{year:'甲子',month:'乙丑',day:'丙寅',time:'丁卯'}},
      },
      history:[{role:'assistant',text:'之前的命盘为甲子年、乙丑月、丙寅日、丁卯时。'}],
      onEvent:event=>events.push(event),
    });
  } finally {
    globalThis.fetch = originalFetch;
  }
  const system = request.messages[0].content;
  assert.match(system,/普通穿搭建议/);
  assert.match(system,/肤色/);
  assert.doesNotMatch(system,/典籍观点时.*编号/);
  assert.doesNotMatch(JSON.stringify(request),/甲子|乙丑|丙寅|丁卯/);
  assert.equal(events.find(e=>e.type==='step_update'&&e.step.step_no===4).step.status,'skipped');
  assert.equal(events.find(e=>e.type==='turn_complete').response.insufficient_evidence,false);
});
