import { readFile } from 'node:fs/promises';
import { bazi, almanac, createSearch } from '../frontend/src/sdk.js';

const index = new URL('../frontend/public/kb-index.json', import.meta.url);
const search = createSearch(JSON.parse(await readFile(index, 'utf8')));
console.log(bazi('2000-01-01', '12:00').bazi);
console.log(almanac('2026-04-05').lunar.label);
for (const hit of search('十神', {limit: 1}).chunks) {
  console.log(hit.chunk_id, hit.book, hit.chapter, hit.source_file);
}
