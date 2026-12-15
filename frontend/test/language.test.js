import test from 'node:test';
import assert from 'node:assert/strict';
import { compileTemplate, parse } from 'vue/compiler-sfc';
import { installLanguage, translateUI } from '../src/utils/language.js';
import { uiLanguage } from '../scripts/ui-language.mjs';
import { glossary } from '../src/utils/reading.js';

test('every reading glossary entry has an English heading and explanation',()=>{
  for(const [name,definition] of Object.entries(glossary)) {
    assert.match(translateUI(name,'en'), /[a-z]/i);
    assert.match(translateUI(definition,'en'), /[a-z]/i);
  }
});

test('workspace language is limited to exact labels and known locales', () => {
  assert.equal(translateUI('立即排盘', 'en'), 'Calculate');
  assert.equal(translateUI('立即排盘', 'zh-Hant'), '立即排盤');
  assert.equal(translateUI('立即排盘', 'zh-CN'), '立即排盘');
  assert.equal(translateUI('立即排盘', 'other'), '立即排盘');
  assert.equal(translateUI('请填写出生日期。', 'en'), 'Enter a birth date.');
  assert.equal(translateUI('《任意书》里的“今日”', 'en'), '《任意书》里的“今日”');
});

test('workspace mount and cleanup preserve the surrounding language', () => {
  const root = { ownerDocument: { documentElement: { lang: 'en' } } };
  const cleanup = installLanguage(root);
  assert.equal(root.ownerDocument.documentElement.lang, 'zh-CN');
  cleanup();
  assert.equal(root.ownerDocument.documentElement.lang, 'en');
});

test('Vue translation changes literal UI only, preserving data, fields and option values', () => {
  const file = '/src/components/studios/Example.vue';
  const source = `<script setup>const busy = false</script><template>
    <button title="保存" @click="send('保存')">{{ busy ? '保存中…' : '保存' }}</button>
    <label>出生日期<input placeholder="选择出生城市" v-model="profile.name"></label>
    <p>{{ message }}</p><strong>{{ profile.name }}</strong><pre>保存</pre>
    <button>{{ busy ? '保存' : profile.name }}</button><div v-html="article"></div>
    <textarea>保存</textarea><option>保存</option></template>`;
  const result = uiLanguage().transform(source, file);
  assert.match(result.code, /suanminLabel\(busy \? '保存中…' : '保存'\)/);
  assert.match(result.code, /:placeholder="suanminLabel/);
  for (const original of ['@click="send(\'保存\')"', 'v-model="profile.name"', '{{ message }}',
    '{{ profile.name }}', "<button>{{ busy ? '保存' : profile.name }}</button>",
    '<pre>保存</pre>', '<textarea>保存</textarea>', '<option>保存</option>', 'v-html="article"']) {
    assert.ok(result.code.includes(original));
  }
  const template = parse(result.code).descriptor.template.content;
  assert.deepEqual(compileTemplate({ filename: file, source: template, id: 'example' }).errors, []);
  assert.equal(uiLanguage().transform(source, '/src/components/chat/Message.vue'), undefined);
});
