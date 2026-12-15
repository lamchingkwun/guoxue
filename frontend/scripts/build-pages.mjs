import { createHash } from 'node:crypto';
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { guides, privacy } from './site-content.mjs';

const project = fileURLToPath(new URL('../', import.meta.url));
const dist = join(project, 'dist');
const base = process.env.VITE_BASE_PATH || '/';
if (!/^\/(?:[\w-]+\/)*$/.test(base)) throw new Error('VITE_BASE_PATH must be a path like / or /app/.');
const site = new URL(process.env.VITE_SITE_URL || 'http://127.0.0.1:8796/');
if (!['http:', 'https:'].includes(site.protocol) || site.username || site.password || site.search || site.hash) {
  throw new Error('VITE_SITE_URL must be an HTTP(S) URL without credentials, query or hash.');
}
if (!site.pathname.endsWith('/')) site.pathname += '/';
const brand = '国学命理 · SuanminAgent';
const escape = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;');
const absolute = path => escape(new URL(path, site).href);
const write = (path, content) => {
  mkdirSync(dirname(join(dist, path)), { recursive: true });
  writeFileSync(join(dist, path), content);
};
const index = {
  path: 'guides/', title: '使用指南', action: '开始排盘', hash: 'start',
  summary: '从示例开始，核对四柱、节气和整理稿出处。指南可以离线阅读。',
};
const pages = [index, ...guides, ...privacy];
const languages = privacy.map(page =>
  `<link rel="alternate" hreflang="${page.lang}" href="${absolute(page.path)}">`).join('\n');

function metadata({ path, title, summary, lang = 'zh-CN' }) {
  const type = path ? 'WebPage' : 'WebApplication';
  const data = { '@context': 'https://schema.org', '@type': type, name: title,
    url: new URL(path, site).href, description: summary, inLanguage: lang };
  return `<link rel="canonical" href="${absolute(path)}">
${path.startsWith('privacy/') ? languages : ''}
<meta property="og:type" content="website">
<meta property="og:site_name" content="${brand}">
<meta property="og:title" content="${escape(title)}">
<meta property="og:description" content="${escape(summary)}">
<meta property="og:url" content="${absolute(path)}">
<meta property="og:image" content="${absolute('og-cover.png')}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${brand}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="${absolute('og-cover.png')}">
<script type="application/ld+json">${JSON.stringify(data).replaceAll('<', '\\u003c')}</script>`;
}

const style = `
*{box-sizing:border-box}
body{margin:0 auto;max-width:760px;padding:0 24px 52px;background:#f7f3e9;color:#112f36;font:17px/1.85 system-ui,"Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
a{color:#155b50;text-underline-offset:.25em}
a:focus-visible{outline:3px solid #b64b34;outline-offset:4px}
header,nav,footer{display:flex;align-items:center;gap:0 22px;flex-wrap:wrap}
header{padding:18px 0;justify-content:space-between;border-bottom:1px solid #cdd5cb}
header a,footer a{display:inline-flex;align-items:center;min-height:44px;font-size:15px}
.brand{font-weight:650;text-decoration:none;gap:10px}
img{border-radius:9px}
[aria-current]{color:#b64b34;font-weight:650;text-decoration:none}
h1,h2{color:#103f39;line-height:1.38}
h1{margin:54px 0 18px;font:600 clamp(32px,6vw,46px)/1.35 Georgia,"Songti SC",SimSun,serif}
h2{margin:36px 0 8px;font:600 21px/1.5 Georgia,"Songti SC",SimSun,serif}
main{counter-reset:guide}
h2:has(a)::before{counter-increment:guide;content:counter(guide,decimal-leading-zero);color:#ac3b28;margin-right:.75em;font:17px Georgia,serif}
main h2 a{text-decoration:none}
main h2 a:hover{color:#ac3b28;text-decoration:underline}
p{margin:0}
.intro{font-size:19px;color:#435950}
.action{display:inline-block;margin:38px 0;padding:9px 18px;border-radius:10px;color:#fff7df;background:#103e40;text-decoration:none}
.action::after{content:' →';margin-left:1em;color:#f6d595}
.action:hover{background:#963623}
footer{padding:16px 0;border-top:1px solid #cdd5cb}
@media(max-width:480px){h1{margin-top:32px}body{padding-inline:20px}header{padding:12px 0}}
`;
function render(page) {
  const { title, summary, lang = 'zh-CN', path, action, hash = 'start' } = page;
  const languageLinks = privacy.includes(page) ? '<nav>' + privacy.map(other =>
    `<a lang="${other.lang}" hreflang="${other.lang}" href="${base}${other.path}"${other === page ? ' aria-current="page"' : ''}>${other.label}</a>`
  ).join('') + '</nav>' : '';
  const body = page === index ? guides.map(item =>
    `<h2><a href="${base}${item.path}">${item.title}</a></h2><p>${item.summary}</p>`
  ).join('\n') : page.sections.map(([heading, copy]) => `<h2>${heading}</h2><p>${copy}</p>`).join('\n');
  const footer = lang === 'zh-CN' ? '<footer>' + pages.filter(p => p !== page && (!p.lang || p.lang === lang))
    .map(p => `<a href="${base}${p.path}">${p.title}</a>`).join('') + '</footer>' : '';
  return `<!doctype html>
<html lang="${lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#103f39">
<link rel="icon" href="${base}og-icon-192.png">
<title>${title} | ${brand}</title>
<meta name="description" content="${escape(summary)}">
${metadata(page)}
<style>${style}</style>
</head>
<body>
<header><a class="brand" href="${base}"><img src="${base}og-icon-192.png" alt="" width="32" height="32">${brand}</a>${languageLinks}</header>
<main>
<h1>${title}</h1><p class="intro">${summary}</p>
${body}
<a class="action" href="${base}#${hash}">${action}</a>
</main>
${footer}
</body></html>\n`;
}

const html = readFileSync(join(dist, 'index.html'), 'utf8');
const marker = /<!-- public-metadata -->(?:[\s\S]*?<!-- end-public-metadata -->)?/;
if (!marker.test(html)) throw new Error('Missing metadata insertion point in index.html.');
const home = { path: '', title: brand, summary: html.match(/name="description" content="([^"]+)"/)?.[1] || brand };
write('index.html', html.replace(marker, () => '<!-- public-metadata -->\n' + metadata(home) + '\n<!-- end-public-metadata -->'));
for (const page of pages) write(page.path + 'index.html', render(page));
const routes = [home, ...pages].map(page => page.path);
write('robots.txt', `User-agent: *\nAllow: ${base}\nSitemap: ${absolute('sitemap.xml')}\n`);
write('sitemap.xml', `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${routes.map(path => `  <url><loc>${absolute(path)}</loc></url>`).join('\n')}
</urlset>\n`);

// Only hashed chunks, known icons and explicitly generated public pages are
// eligible. No blanket cache of navigation requests or live API responses.
const assets = readdirSync(join(dist, 'assets')).filter(file =>
  /^[\w.-]+-[\w-]{8}\.(js|css|woff2?|png|webp|svg)$/.test(file)
  || ['tianwen-brand.svg', 'tianwen-logo.webp'].includes(file));
const files = [
  ...routes, 'OFL-mashanzheng.txt', 'OFL-zcoolxiaowei.txt', 'manifest.webmanifest', 'kb-index.json', 'og-icon-192.png', 'og-icon-512.png',
  ...assets.map(file => 'assets/' + file),
];
const hash = bytes => createHash('sha256').update(bytes).digest('base64');
const resources = files.sort().map(path => {
  const file = routes.includes(path) ? path + 'index.html' : path;
  return [path || './', 'sha256-' + hash(readFileSync(join(dist, file)))];
});
const worker = readFileSync(join(project, 'public/sw.js'), 'utf8');
const revision = createHash('sha256').update(worker).update(JSON.stringify(resources)).digest('hex').slice(0, 20);
write('sw.js', worker.replace('__BUILD_REVISION__', revision).replace('/* BUILD_RESOURCES */ []', JSON.stringify(resources)));
console.log(`${routes.length} public pages, ${files.length} offline resources, revision ${revision}`);
