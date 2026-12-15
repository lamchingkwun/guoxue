// Flagship Markdown rendering:
// - Generates deterministic heading IDs for intra-document anchor navigation
// - Distinguishes external HTTP(S) links vs internal #anchor / .md cross-doc links
// - Fixes CommonMark CJK punctuation flanking bug for **bold**
// - Turns verifiable citation IDs ([BZ-QTBD-006] / `BZ-QTBD-006`) into clickable
//   inline numbered superscript pills while preserving DOMPurify XSS sanitization.
import MarkdownIt from 'markdown-it';
import DOMPurify from 'dompurify';

export function slugifyHeading(text) {
  return String(text || '')
    .replace(/\uE000\/?B\uE001/g, '')
    .trim()
    .toLowerCase()
    .replace(/[《》「」『』【】（）()：:、，,。．.·/\\]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
}

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
});

md.renderer.rules.table_open = () => '<div class="table-scroll"><table>';
md.renderer.rules.table_close = () => '</table></div>';

const defaultHeadingOpen =
  md.renderer.rules.heading_open ||
  ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options));

md.renderer.rules.heading_open = (tokens, idx, options, env, self) => {
  const inlineToken = tokens[idx + 1];
  if (inlineToken && inlineToken.type === 'inline') {
    const rawText = inlineToken.content || '';
    const slug = slugifyHeading(rawText);
    if (slug) {
      tokens[idx].attrSet('id', slug);
    }
  }
  return defaultHeadingOpen(tokens, idx, options, env, self);
};

const defaultLinkOpen =
  md.renderer.rules.link_open ||
  ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options));

md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  const token = tokens[idx];
  const href = token.attrGet('href') || '';
  if (/^https?:\/\//i.test(href)) {
    token.attrSet('target', '_blank');
    token.attrSet('rel', 'noopener noreferrer');
    token.attrJoin('class', 'md-ext-link');
  } else {
    token.attrJoin('class', 'md-internal-link');
  }
  return defaultLinkOpen(tokens, idx, options, env, self);
};

const CHUNK_CITE_RE = /\[`?((?:BZ|HL|AT)-[A-Z0-9]{3,6}-\d{3})`?\]/g;

function normalizeCjkBold(source) {
  const parts = String(source).split(/(```[\s\S]*?```|`[^`\n]+`)/g);
  return parts
    .map((part, idx) => {
      if (idx % 2 === 1) return part;
      return part.replace(/\*\*([^*\n]+?)\*\*/g, (_m, inner) => `\uE000B\uE001${inner}\uE000/B\uE001`);
    })
    .join('');
}

export function renderMarkdown(text, citations = []) {
  if (!text) return '';
  const citeOrder = [];
  const validMap = new Map((citations || []).map((c) => [c.chunk_id, c]));

  const withPlaceholders = normalizeCjkBold(text).replace(CHUNK_CITE_RE, (_m, cid) => {
    if (!validMap.has(cid)) return '〔出处未核实〕';
    let num = citeOrder.indexOf(cid) + 1;
    if (num === 0) {
      citeOrder.push(cid);
      num = citeOrder.length;
    }
    const book = validMap.get(cid)?.book || '查看典籍出处';
    return `\uE000CITE:${cid}:${num}:${book.replace(/[\uE000\uE001:]/g, '')}\uE001`;
  });

  let html = md.render(withPlaceholders);

  // Restore CJK-safe bold markers
  html = html.replace(/\uE000B\uE001([\s\S]*?)\uE000\/B\uE001/g, '<strong>$1</strong>');

  // Restore clickable inline citation badges
  html = html.replace(/\uE000CITE:([A-Z0-9-]+):(\d+):([^\uE001]*)\uE001/g, (_m, cid, num, title) => {
    const safeTitle = title.replace(/"/g, '&quot;');
    return `<button type="button" class="inline-cite-btn" data-chunk-id="${cid}" title="${safeTitle}">${num}</button>`;
  });

  return DOMPurify.sanitize(html, {
    ADD_TAGS: ['button'],
    ADD_ATTR: ['id', 'href', 'target', 'rel', 'data-chunk-id', 'title', 'type', 'class'],
  });
}

export function useMarkdown() {
  return { render: renderMarkdown };
}
