import { MagicString, parse } from 'vue/compiler-sfc';
import { hasLabel } from '../src/utils/language.js';

const workspace = /\/src\/(?:App|components\/(?:common|layout|modals|settings|studios)\/[^/]+)\.vue$/;
const attributes = new Set(['title', 'aria-label', 'placeholder', 'label', 'loading-text', 'desc']);
const statusFields = new Set(['errorText', 'mhError', 'eventCalError', 'calError', 'createError',
  'noticeText', 'providerStatus', 'directSavedTip', 'store.storageNotice']);

// Conditional labels are safe only if *every* branch is a known string literal.
function fixedLabel(ast) {
  if (ast?.type === 'StringLiteral') return hasLabel(ast.value);
  return ast?.type === 'ConditionalExpression' && fixedLabel(ast.consequent) && fixedLabel(ast.alternate);
}

export function uiLanguage() {
  return {
    name: 'suanmin-ui-language',
    enforce: 'pre',
    transform(source, id) {
      if (!workspace.test(id)) return;
      const { template, scriptSetup } = parse(source, { filename: id }).descriptor;
      if (!template?.ast || !scriptSetup) return;
      const output = new MagicString(source);
      const replace = (loc, result) => output.overwrite(loc.start.offset, loc.end.offset, result);
      const translateExpression = (expression, allowField) => {
        if (!expression) return;
        const { content, ast, loc } = expression;
        const systemLabel = id.endsWith('/KnowledgeStudio.vue') && ['sys.label', 'sys.desc'].includes(content);
        if (fixedLabel(ast) || (allowField && (systemLabel || statusFields.has(content)))) {
          replace(loc, 'suanminLabel(' + loc.source + ')');
        }
      };
      function visit(node) {
        // Vue SFC AST kinds: element 1, text 2, interpolation 5, attribute 6, directive 7.
        if (node.type === 2) {
          const literal = node.content.trim();
          if (hasLabel(literal)) {
            const original = node.loc.source;
            replace(node.loc, original.replace(original.trim(), () => '{{ suanminLabel(' + JSON.stringify(literal) + ') }}'));
          }
        } else if (node.type === 5) {
          translateExpression(node.content, true);
        } else if (node.type === 1) {
          if (['pre', 'code', 'script', 'style', 'svg'].includes(node.tag)) return;
          if (node.tag === 'option' && !node.props.some(p => p.name === 'value' || p.arg?.content === 'value')) return;
          for (const prop of node.props) {
            if (prop.type === 6 && attributes.has(prop.name) && hasLabel(prop.value?.content)) {
              const value = JSON.stringify(prop.value.content).replaceAll('&', '&amp;').replaceAll('"', '&quot;');
              replace(prop.loc, ':' + prop.name + '="suanminLabel(' + value + ')"');
            } else if (prop.type === 7 && prop.name === 'bind' && attributes.has(prop.arg?.content)) {
              translateExpression(prop.exp, false);
            }
          }
          if (node.tag === 'textarea') return;
        }
        node.children?.forEach(visit);
      }
      visit(template.ast);
      if (!output.hasChanged()) return;
      output.appendLeft(scriptSetup.loc.start.offset, "\nimport { translateUI as suanminLabel } from '/src/utils/language.js';\n");
      return { code: output.toString(), map: output.generateMap({ source: id, hires: true }) };
    },
  };
}
