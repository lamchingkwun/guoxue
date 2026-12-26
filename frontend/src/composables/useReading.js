import { shallowReactive, ref } from 'vue';
import { entries, addPage, isCurrent, openedId, savePage, labels, jobs, notebookReady } from '../engine/notebook.js';
import { findSources, interpret, snapshotFacts } from '../engine/interpretation.js';
import { useAgentStore } from '../stores/agent.js';

export const pending = shallowReactive(new Set());
export const finished = ref('');
export const drafts = shallowReactive(new Map());

export async function ask(page, raw, options = {}) {
  const question = raw?.trim();
  if (!page || !question || !isCurrent(page) || pending.has(page.id)) return;
  const store = useAgentStore();
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort('timeout'), options.deep ? 145000 : 65000);
  jobs.set(page.id,ctrl);
  pending.add(page.id);
  page.error = '';
  if (!options.replace) drafts.delete(page.id);
  try {
    await findSources(page);
    if (!isCurrent(page) || (ctrl.signal.aborted && ctrl.signal.reason !== 'timeout')) return;
    let task = options.task || page.task || '';
    const perspectives = [];
    if (options.deep && page.kind === 'natal') {
      // Independent passes receive only their own system's data.
      for (const [i,fact] of page.facts.slice(0,3).entries()) {
        if (ctrl.signal.aborted || fact.includes('未排')) continue;
        const result = await interpret({...page,facts:[fact],turns:[],sources:[]},question,store,ctrl.signal,'仅分析这个体系，限一段。');
        if (result.mode.startsWith('AI')) perspectives.push('F'+(i+1)+' '+result.parts.map(p=>p.text).join('').slice(0,105));
      }
      if (perspectives.length) task = ('综合以下独立解读，分清一致和分歧。'+perspectives.join(' / ')).slice(0,500);
    }
    if (ctrl.signal.aborted && ctrl.signal.reason !== 'timeout') return;
    const context = options.replace ? {...page,turns:page.turns.slice(0,-1)} : page;
    const turn = await interpret(context,question,store,ctrl.signal,task);
    if (ctrl.signal.aborted && ctrl.signal.reason !== 'timeout') return;
    if (!isCurrent(page)) return;
    const record = {question,...turn};
    if (options.replace) {
      if (!turn.mode.startsWith('AI') && options.replace.mode.startsWith('AI')) {
        page.error = '本轮未能连接模型，已保留原解读。';
        return;
      }
      page.turns.splice(page.turns.indexOf(options.replace),1,record);
    } else page.turns.push(record);
    savePage(page);
    if (openedId.value !== page.id) finished.value = page.id;
  } catch {
    if (!isCurrent(page) || ctrl.signal.aborted) return;
    drafts.set(page.id,question);
    page.error = '暂时无法解读，原记录已保留。';
  } finally {
    clearTimeout(timer);
    if (ctrl.signal.aborted && ctrl.signal.reason !== 'timeout' && !options.replace &&
        !drafts.has(page.id) && isCurrent(page)) drafts.set(page.id,question);
    jobs.delete(page.id);
    pending.delete(page.id);
  }
}

export async function openReading(kind, prompt, data = {}) {
  await notebookReady;
  const {id, reading, deep, title, sources = [], keyword, system, task} = data;
  const facts = data.facts || (reading ? snapshotFacts(reading) : [prompt]);
  let page = entries.value.find(p => id ? p.id === id :
    p.kind === kind && !p.legacy && p.question === prompt && p.title === (title || labels[kind]) &&
    JSON.stringify(p.facts) === JSON.stringify(facts) &&
    (!sources.length || sources.every((s,i) => p.sources[i]?.excerpt === s.excerpt)));
  if (id && !page && !reading) return;
  if (!page) page = await addPage({
    kind, title:title || labels[kind], question:prompt, summary:facts[0], reading, facts,
    sources, keyword, system, task,
  });
  openedId.value = page.id;
  if (!page.turns.length || deep) await ask(page,prompt,{deep});
}
