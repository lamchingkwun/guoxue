import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {gzipSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';

const dist = fileURLToPath(new URL('../dist/',import.meta.url));
const html = readFileSync(join(dist,'index.html'),'utf8');
const paths = [...html.matchAll(/(?:src|href)="[^"]*?assets\/([^"\/]+\.js)"/g)].map(m=>m[1]);
if (!paths.some(path=>path.startsWith('index-'))) throw new Error('Missing app entry');
const files = [...new Set(paths)].map(path=>({path, gzip:gzipSync(readFileSync(join(dist,'assets',path))).length}));
const size = files.reduce((total,file)=>total+file.gzip,0);
console.table(files);
console.log('Initial scripts and module preloads, gzip: ' + size + ' bytes.');
if (size > 250*1024 || files.some(({path})=>/^(?:three|echarts|motion|gsap|markdown|vfx)-/.test(path)))
  throw new Error('Entry scripts exceed the 250 KiB budget or eagerly load studio libraries.');
