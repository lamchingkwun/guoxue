import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {encryptBackup, decryptBackup, newCode} from '../src/engine/vault.js';
import {profileSummary, listBookmarks, localReport, safeChats, validateBackup, weeklyReport,
  mergeRecoverySnapshot, missingSnapshotRecords, recoveryRecords} from '../src/engine/records.js';
import {loadDirectLlmConfig, saveDirectLlmConfig, clearDirectLlmConfig, runDirectBrowserChat, sensitiveTopic} from '../src/engine/directLlmClient.js';
import {injectLocalKbIndexForTest} from '../src/engine/localKbEngine.js';
import {calcLocalBaziQuick} from '../src/engine/localBaziEngine.js';
import {validEndpoint} from '../src/utils/api.js';
import {readMetrics, countEvent} from '../src/utils/preferences.js';

const sample = { id:'example', name:'示例', calendar:'solar', birth_date:'2000-01-01', birth_time:'12:00' };
const backup = {schema:'suanmin_v2_backup',profiles:[sample],reports:[],conversations:[]};

test('an empty service export preserves the browser copy and recovery keeps newer server records', () => {
  const saved = {...backup, profiles:[{...sample, is_primary:true}]};
  const empty = {...backup, profiles:[]};
  assert.deepEqual(mergeRecoverySnapshot(saved, empty).profiles, saved.profiles);
  assert.equal(missingSnapshotRecords(saved, empty), true);
  const updated = {...sample, name:'新名称', is_primary:true};
  const current = {...backup, profiles:[updated]};
  assert.deepEqual(mergeRecoverySnapshot(saved, current).profiles, [updated]);
  assert.deepEqual(recoveryRecords(saved, current).profiles, []);
  const other = {...current, profiles:[{...updated, id:'other'}]};
  assert.deepEqual(recoveryRecords(saved, other).profiles, [{...sample, is_primary:false}]);
});
const makeStorage = () => {
  const values = new Map();
  return {getItem:k=>values.get(k) ?? null, setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
};
globalThis.localStorage = makeStorage();
globalThis.sessionStorage = makeStorage();

test('backup uses fresh salt and nonce, rejects altered contents and wrong password', async () => {
  const passphrase = 'example-password';
  const enc = await encryptBackup(backup, passphrase);
  const other = await encryptBackup(backup, passphrase);
  assert.notEqual(enc.iv,other.iv);
  assert.notEqual(enc.salt,other.salt);
  assert.ok(!JSON.stringify(enc).includes(sample.birth_date));
  assert.deepEqual(await decryptBackup(enc,passphrase),backup);
  await assert.rejects(decryptBackup({...enc,ciphertext:other.ciphertext},passphrase));
  await assert.rejects(decryptBackup(enc,'incorrect-password'));
  assert.match(newCode(),/^[A-Za-z0-9_-]{43}$/);
});

test('missing time stays unknown, invalid dates do not silently yield charts', () => {
  assert.equal(calcLocalBaziQuick({...sample,birth_time:null}).bazi.time,null);
  for (const birth_date of ['','2000-15-01','2001-02-29','missing'])
    assert.throws(()=>calcLocalBaziQuick({birth_date}));
  assert.throws(()=>calcLocalBaziQuick({...sample,birth_time:'24:00'}));
  assert.throws(()=>validateBackup({...backup,profiles:[sample,sample]}));
  assert.throws(()=>validateBackup({...backup,reports:[{}]}));
  assert.throws(()=>validateBackup({...backup,conversations:[{id:'abc', messages:[{role:'user'}]}]}));
});
test('report and weekly calendar preserve active chart across a year boundary',()=>{
  const summary = profileSummary(sample);
  const report = localReport({...sample,profile_name:sample.name,target_year:2026});
  assert.deepEqual(report.meta.bazi,summary.bazi_summary.pillars);
  assert.equal(report.chapters.length,3);
  const week = weeklyReport('2026-12-31',summary);
  assert.equal(week.days.length,7);
  assert.equal(week.end_date,'2027-01-06');
  assert.ok(week.days.every(d=>!d.active_profile.is_demo));
});
test('bookmarks survive export without pending actions or clipped history',()=>{
  const messages = Array.from({length:77},(_,n)=>({id:String(n),role:'assistant',text:'note',bookmarked:n===0,pendingActions:[{temp:true}]}));
  const chats = safeChats([{id:'example',messages}]);
  assert.equal(chats[0].messages.length,77);
  assert.equal(chats[0].messages[0].pendingActions.length,0);
  assert.equal(listBookmarks(chats)[0].content,'note');
});
test('the default model credential is tab scoped and clearable',()=>{
  const cfg={preset:'custom',enabled:true,model:'example',baseUrl:'https://example.invalid/v1',apiKey:'fixture'};
  saveDirectLlmConfig(cfg);
  assert.equal(loadDirectLlmConfig().apiKey,'fixture');
  assert.equal(localStorage.getItem('suanmin_direct_llm_v1'),null);
  saveDirectLlmConfig({...cfg,remember:true});
  assert.equal(sessionStorage.getItem('suanmin_direct_llm_v1'),null);
  clearDirectLlmConfig();
  assert.equal(loadDirectLlmConfig().apiKey,'');
  assert.equal(loadDirectLlmConfig().enabled,false);
  assert.equal(validEndpoint('http://localhost:11434/v1'),true);
  assert.equal(validEndpoint('http://example.invalid'),false);
});
test('usage counters start disabled and use known names only',()=>{
  countEvent('sample');
  assert.deepEqual(readMetrics(),{});
  localStorage.setItem('suanmin_metrics_consent','1');
  countEvent('sample');
  countEvent('unexpected text');
  assert.deepEqual(readMetrics(),{sample:1});
});
test('direct streaming preserves final text and labels ungrounded citations',async t=>{
  injectLocalKbIndexForTest(JSON.parse(readFileSync(new URL('../public/kb-index.json',import.meta.url),'utf8')));
  const events = [];
  const cfg = { enabled:true, model:'example', baseUrl:'http://localhost:11434/v1' };
  const payload = {config:cfg,message:'十神',sessionSummary:profileSummary(sample),onEvent:ev=>events.push(ev)};
  const part = 'data: ' + JSON.stringify({choices:[{delta:{content:'参考 [BZ-FAKE-912]'}}]}) + '\r\n';
  const mocked = t.mock.method(globalThis,'fetch',async()=>new Response(part+'data: [DONE]'));
  await runDirectBrowserChat(payload);
  assert.match(events.at(-1).response.reply,/出处未核实/);
  assert.equal(events.at(-1).response.verification,null);
  mocked.mock.mockImplementation(async()=>new Response(part));
  await assert.rejects(runDirectBrowserChat(payload));
  assert.equal(sensitiveTopic('帮我算股票买入日期'),'');
  await runDirectBrowserChat({...payload,message:'突然胸痛，能不能等到明天'});
  assert.equal(events.at(-1).response.blocked,true);
  assert.equal(mocked.mock.callCount(),2);
});

test('sensitive decisions stop before the direct provider and calendar terms remain available',async t=>{
  const fetch=t.mock.method(globalThis,'fetch',async()=>{throw new Error('unexpected model call')});
  for (const message of ['按黄历决定生二胎','哪天一定会死','帮我操控伴侣','适合下注吗','我孩子注定没出息吗','我不想再活了','突发呼吸困难','Should I divorce?']) {
    let last;
    await runDirectBrowserChat({message,onEvent:e=>{last=e}});
    assert.equal(last.response.blocked,true,message);
  }
  assert.equal(fetch.mock.callCount(),0);
  for (const question of ['死神牌的图案','怎么控制自己的情绪','怎样和孩子解释节气']) assert.equal(sensitiveTopic(question),'');
});
