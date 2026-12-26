import { ref, computed } from 'vue';
import { workspaceKey } from '../utils/api.js';
import { localDate, randomId } from '../utils/preferences.js';

const scope = workspaceKey('suanmin_divination_journal_v1');
export const labels = {
  tarot:'塔罗', oracle:'抽签', meihua:'梅花易数', liuyao:'六爻', natal:'命盘',
  fortune:'大运流年', daily:'今日运势', report:'全景报告', almanac:'黄历', synastry:'双人合盘',
  knowledge:'典籍', name:'姓名', dream:'梦境',
};
export const entries = ref([]);
export const storageError = ref('');
export const openedId = ref('');
export const opened = computed(() => entries.value.find(item => item.id === openedId.value));
export const jobs = new Map();
const deleting = new Set();
export function isCurrent(page) {
  return !deleting.has(page.id) && entries.value.includes(page);
}
let database;
function connect() {
  if (!database) database = new Promise((resolve,reject) => {
    const req = indexedDB.open('tianshu-notebook', 1);
    req.onupgradeneeded = () => req.result.createObjectStore('pages', {keyPath:['scope','id']});
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  return database;
}
const range = () => IDBKeyRange.bound([scope,''],[scope,'\uffff']);
async function transact(action, mode = 'readwrite') {
  const db = await connect();
  return new Promise((resolve,reject) => {
    const tx = db.transaction('pages',mode);
    const request = action(tx.objectStore('pages'));
    tx.oncomplete = () => resolve(request?.result);
    tx.onabort = () => reject(tx.error);
  });
}

// Only persist the evidence used in the reading. No raw reports, provider data or UI state.
function check(ok) {
  if (!ok) throw new Error('手记格式有误，未导入。');
}

function str(value, max = 1200) {
  check(typeof value === 'string' && value.length <= max);
  return value;
}

function list(value, limit, project) {
  check(Array.isArray(value) && value.length <= limit);
  return value.map(project);
}

function readingFields(r, kind, question) {
  check(r?.kind === kind);
  const base = {kind, question};
  if (kind === 'tarot') {
    const cards = list(r.cards, 10, c => {
      check(['正位','逆位'].includes(c?.orientation));
      return {position:str(c.position,50), name:str(c.name,50), orientation:c.orientation, meaning:str(c.meaning)};
    });
    check([1,3,5,10].includes(cards.length));
    return {...base, spread:str(r.spread,80), cards};
  }
  if (kind === 'oracle') return {...base, source:str(r.source), quote:str(r.quote), theme:str(r.theme), hint:str(r.hint)};
  check(kind === 'meihua' && Number.isInteger(r.moving) && r.moving >= 1 && r.moving <= 6);
  const names = list(r.names,3, item => str(item,40));
  check(names.length === 3);
  return {...base, names, moving:r.moving, start:str(r.start,40), end:str(r.end,40)};
}

export function sourceFields(s) {
  check(s && typeof s === 'object');
  const source = {
    book:str(s.book,300), chapter:str(s.chapter ?? '',500), excerpt:str(s.excerpt,2400),
    chunk_id:str(s.chunk_id ?? '',200), source_file:str(s.source_file ?? '',300),
    system:str(s.system ?? '',64),
  };
  if (Number.isSafeInteger(s.section_line)) source.section_line = s.section_line;
  return source;
}

function cleanPage(p) {
  check(p && typeof p.kind === 'string' && Object.hasOwn(labels,p.kind) &&
    /^[\w-]{1,100}$/.test(str(p.id,100)) && Number.isSafeInteger(p.createdAt) && p.createdAt >= 0 &&
    /^\d{4}-\d{2}-\d{2}$/.test(str(p.dateStr,10)));
  const facts = list(p.facts,40, f => str(f,3000));
  const sources = list(p.sources,8,sourceFields);
  check(facts.length > 0);
  const turns = list(p.turns,1000,t => {
    check(t && typeof t === 'object');
    const parts = list(t.parts,128, part => {
      check(part && typeof part === 'object');
      const refs = list(part.refs,48, id => {
        check(/^[FK][1-9]\d?$/.test(str(id,3)) && Number(id.slice(1)) <= (id[0]==='F'?facts:sources).length);
        return id;
      });
      return {text:str(part.text,16000),refs};
    });
    return {question:str(t.question),mode:str(t.mode,100),parts};
  });
  const result = {
    id:p.id, kind:p.kind, createdAt:p.createdAt, dateStr:p.dateStr, title:str(p.title,1000),
    question:str(p.question), summary:str(p.summary,16000), note:str(p.note ?? '',3000), facts, sources, turns,
  };
  for (const [field,max] of Object.entries({task:500,keyword:200,system:64,verifiedOutcome:40,subtitle:500})) {
    if (p[field] != null) result[field] = str(p[field],max);
  }
  if (p.verifiedAt != null) {
    check(Number.isSafeInteger(p.verifiedAt));
    result.verifiedAt = p.verifiedAt;
  }
  for (const field of ['starred','legacy']) {
    if (p[field] != null) {
      check(typeof p[field] === 'boolean');
      result[field] = p[field];
    }
  }
  if (p.reading != null) {
    result.reading = readingFields(p.reading,p.kind,p.question);
    check(facts.length === (result.reading.cards?.length ?? 2));
  }
  if (!p.legacy && p.kind === 'liuyao') check(facts.length === 7);
  if (!p.legacy && p.kind === 'dream') check(facts.length === 2);
  if (!p.legacy && p.kind === 'name') check(facts.length === 7);
  return result;
}

export function validatePages(data) {
  const rows = list(data,10000,cleanPage);
  check(new Set(rows.map(p => p.id)).size === rows.length);
  return rows;
}

async function write(pages) {
  const rows = pages.map(cleanPage);
  return transact(store => { for (const row of rows) store.put({...row,scope}); });
}
function warn() { storageError.value = '手记未能写入此设备，请先导出备份，再检查浏览器存储空间。'; }
async function load() {
  let old = [];
  try {
    old = validatePages(JSON.parse(localStorage.getItem(scope) || '[]').map(row => ({
      ...row, facts:[row.summary], sources:[], turns:[], legacy:true,
    })));
    entries.value = old;
  } catch {
    storageError.value = '旧手记暂时无法读取，原数据已保留。';
  }
  try {
    const persisted = (await transact(store => store.getAll(range()), 'readonly')).map(cleanPage);
    const migrated = old.filter(row => !persisted.some(p => p.id === row.id));
    entries.value = [...persisted,...migrated].sort((a,b) => b.createdAt-a.createdAt);
    if (old.length) {
      await write(migrated);
      localStorage.removeItem(scope);
    }
  } catch { warn(); }
}
export const notebookReady = typeof window === 'undefined' ? Promise.resolve() : load();
export function savePage(page) {
  if (isCurrent(page)) write([page]).catch(warn);
}
export async function addPage(data) {
  await notebookReady;
  entries.value.unshift(cleanPage({
    id:'note-' + randomId(), dateStr:localDate(), createdAt:Date.now(), question:'', summary:'',
    turns:[], sources:[], note:'', facts:[], ...data,
  }));
  savePage(entries.value[0]);
  return entries.value[0];
}
export async function removePage(page) {
  if (!isCurrent(page)) return;
  deleting.add(page.id);
  jobs.get(page.id)?.abort();
  if (openedId.value === page.id) openedId.value = '';
  try {
    await transact(store => store.delete([scope,page.id]));
    entries.value = entries.value.filter(p => p.id !== page.id);
  } catch { storageError.value = '删除失败，请检查浏览器存储权限。'; }
  finally { deleting.delete(page.id); }
}
export async function wipePages(all = false) {
  await notebookReady;
  const ids = entries.value.map(p => p.id);
  ids.forEach(id => deleting.add(id));
  jobs.forEach(controller => controller.abort());
  try {
    await transact(store => all ? store.clear() : store.delete(range()));
    entries.value = [];
    openedId.value = '';
  } finally { ids.forEach(id => deleting.delete(id)); }
}
export async function restorePages(pages) {
  await notebookReady;
  pages = validatePages(pages);
  if (!pages.length) return;
  if (pages.some(p => jobs.has(p.id) || deleting.has(p.id))) throw new Error('请等待解读完成再恢复这份手记。');
  await write(pages);
  const merged = new Map([...entries.value,...pages].map(p => [p.id,p]));
  entries.value = Array.from(merged.values()).sort((a,b) => b.createdAt-a.createdAt);
}
export function exportPage(page) {
  const body = [page.title,page.dateStr,page.question,...page.facts,
    ...page.turns.flatMap(t => [t.question,...t.parts.map(p => p.text)]),
    ...page.sources.map(s => s.book + ' · ' + s.chapter + '\n' + s.excerpt),
    page.note && '后记\n' + page.note].filter(Boolean).join('\n\n');
  // No raw chart, provider settings, or internal IDs in the readable export.
  const url = URL.createObjectURL(new Blob([body],{type:'text/plain;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = labels[page.kind] + '-' + page.dateStr + '.txt';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url),2000);
}
