import {chromium} from 'playwright';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {extname,resolve,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {once} from 'node:events';
import {gzipSync} from 'node:zlib';

const root=fileURLToPath(new URL('../dist/', import.meta.url));
const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.png':'image/png','.svg':'image/svg+xml','.json':'application/json','.webmanifest':'application/manifest+json'};
Object.assign(mime,{'.webp':'image/webp','.woff2':'font/woff2'});
const server=createServer(async(req,res)=>{
  try {
    const path=new URL(req.url,'http://localhost').pathname;
    const file=resolve(root,'.'+path+(path.endsWith('/')?'index.html':''));
    if(!file.startsWith(resolve(root)+sep)) throw new Error();
    const body=await readFile(file);
    res.writeHead(200,{'Content-Type':mime[extname(file)] || 'application/octet-stream'});
    res.end(body);
  } catch {res.writeHead(404); res.end();}
});
server.listen(0,'127.0.0.1');
await once(server,'listening');
const chrome='C:/Program Files/Google/Chrome/Application/chrome.exe';
let browser;
try {
  browser=await chromium.launch(existsSync(chrome)?{executablePath:chrome}:{});
  console.log('Chromium '+browser.version()+', loopback HTTP, no throttling, no service worker');
  for(const [width,height] of [[390,844],[619,615],[1366,890]]){
    const rows=[];
    for(let run=0; run<5; run++){
      const page=await browser.newPage({viewport:{width,height},serviceWorkers:'block',locale:'zh-CN'});
      await page.addInitScript(()=>{
        const supports=type=>PerformanceObserver.supportedEntryTypes.includes(type);
        window.vitals={lcp:null,cls:null};
        if (supports('largest-contentful-paint')) {
          new PerformanceObserver(list=>{for(const e of list.getEntries()) window.vitals.lcp=e.startTime;})
            .observe({type:'largest-contentful-paint',buffered:true});
        }
        if (supports('layout-shift')) {
          window.vitals.cls=0;
          new PerformanceObserver(list=>{for(const e of list.getEntries()) if(!e.hadRecentInput) window.vitals.cls+=e.value;})
            .observe({type:'layout-shift',buffered:true});
        }
      });
      await page.goto('http://127.0.0.1:'+server.address().port+'/');
      await page.locator('#birth').waitFor();
      await page.bringToFront();
      await page.evaluate(async()=>{
        const bg=getComputedStyle(document.querySelector('.plate'),'::before').backgroundImage;
        const url=bg.match(/url\("([^"]+)"\)/)?.[1];
        if(!url) throw new Error('Missing landscape');
        const art=new Image();
        art.src=url;
        await Promise.all([document.fonts.ready,art.decode(),...[...document.images].map(img=>img.decode())]);
        window.assetsReady=performance.now();
      });
      // Freeze the initial sample before any input. The result redraw can generate a later LCP candidate.
      try {
        await page.waitForFunction(()=>window.vitals.lcp!==null &&
          performance.now()-Math.max(window.vitals.lcp,window.assetsReady)>750,null,{timeout:5500});
      } catch (error) {
        if (error.name!=='TimeoutError') throw error;
        console.warn('LCP missing or unstable',await page.evaluate(()=>({
          supported:PerformanceObserver.supportedEntryTypes.includes('largest-contentful-paint'),
          visibility:document.visibilityState,paint:performance.getEntriesByType('paint').map(e=>e.name)
        })));
        await page.evaluate(()=>{ window.vitals.lcp=null; });
      }
      const metrics=await page.evaluate(async()=>{
        const initial={...window.vitals};
        const scripts=[...new Set(performance.getEntriesByType('resource').map(r=>new URL(r.name).pathname).filter(s=>s.endsWith('.js')))];
        const frame=()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
        async function openSheet(id) {
          const start=performance.now();
          document.getElementById(id).click();
          await frame();
          const sheet=document.querySelector('.moment-sheet[open]');
          if (!sheet || !sheet.getBoundingClientRect().height) throw new Error('Missing picker: '+id);
          const elapsed=performance.now()-start;
          sheet.querySelector('.moment-x').click();
          await frame();
          return elapsed;
        }
        const datePicker=await openSheet('birth');
        const timePicker=await openSheet('birthTime');
        const start=performance.now();
        document.querySelector('.example').click();
        await frame();
        if(!document.querySelector('.pillars')) throw new Error('No result');
        return {...initial,scripts,datePicker,timePicker,result:performance.now()-start};
      });
      const sizes=await Promise.all(metrics.scripts.map(async p=>gzipSync(await readFile(resolve(root,'.'+p))).length));
      metrics.js=sizes.reduce((a,b)=>a+b,0);
      rows.push(metrics);
      await page.close();
    }
    const stats=key=>rows.map(r=>r[key]).filter(Number.isFinite).sort((a,b)=>a-b).map(x=>Number(x.toFixed(3)));
    console.log(JSON.stringify({width,height,runs:rows.length,sortedSamples:{
      lcpMs:stats('lcp'),layoutShiftSum:stats('cls'),initialJsGzipBytes:stats('js'),
      dateToSecondFrameMs:stats('datePicker'),timeToSecondFrameMs:stats('timePicker'),
      sampleToSecondFrameMs:stats('result'),
    }}));
    if (Math.max(...stats('js'))>250*1024) throw new Error('Initial JS including dynamic imports exceeds 250 KiB gzip.');
    if (stats('lcp').length !== rows.length) process.exitCode=1;
  }
} finally {
  await browser?.close();
  server.close();
}
