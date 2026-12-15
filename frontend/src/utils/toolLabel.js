// Friendly, human labels for a tool block. Shared by the collapsed pill and the
// detail panel so a tag and its panel header can never disagree.

export const STATUS_TEXT = { running: '进行中', done: '完成', error: '出错' };

/** The command line / path / pattern a tool was invoked with. Never the source. */
export function toolTarget(block) {
  const input = block?.input || {};
  return String(
    // Claude CLI shapes first, then the OpenAI provider's own tools
    // (run_script / read_reference / load_skill — see backend/src/skillTools.js).
    input.command || input.file_path || input.path || input.script || input.file || input.name || '',
  );
}

// The BASENAME of a python script the tool ran, if any.
//
// A basename is all the browser can honestly know: the skills invoke scripts as
// `python3 "$SKILL_DIR/scripts/geoweather.py"` (the shell variable is never expanded
// in the recorded command) or as a bare `python3 draw_cards.py` after a `cd`. The
// backend resolves the name against an index of the skill dirs, so no path from
// here is ever trusted. Only `.py`: a `Read` of a reference `.md` has no separate
// "source" to show — its content already *is* the tool result.
const SCRIPT_NAME_RE = /([\w.-]+\.py)\b/;

export function scriptNameFrom(block) {
  if (!block) return '';
  // The OpenAI provider names the script outright — no parsing needed.
  if (block.name === 'run_script') {
    const script = String(block.input?.script || '');
    return script.endsWith('.py') ? script : '';
  }
  if (block.name === 'Read') {
    const path = String(block.input?.file_path || block.input?.path || '');
    const match = SCRIPT_NAME_RE.exec(path);
    return match && path.endsWith('.py') ? match[1] : '';
  }
  if (block.name !== 'Bash') return '';
  const command = String(block.input?.command || '');
  // Ignore the test runner's own `-p 'test_*.py'` glob and similar non-invocations.
  if (!/python3?\s/.test(command)) return '';
  const match = SCRIPT_NAME_RE.exec(command);
  return match ? match[1] : '';
}

// The basenames of 风水堪舆's references, as the OpenAI path names them (it passes a
// basename, never a path, so the `fengshui-kanyu` directory name is not there to match
// on). `wuxing-fangwei` must be listed here even though a generic `wuxing` branch
// follows: this branch runs first, which is the only reason 风水's own 五行方位 table is
// labelled 堪舆 while zhanshi/bazi's wuxing-*.md still label as 五行/周易.
const FENGSHUI_REF_RE =
  /(zangshu|qingnang|qingwu|hanlong|yilong|xuexin|dutian|tianyu|zhaijing|yangzhai|yinzhai|luantou|xuankong|bazhai|kanyu|wuxing-fangwei|core-concepts|modern-architecture)/;

export function friendlyToolLabel(block) {
  const name = block?.name;
  const target = toolTarget(block);

  // The CLI runs the skills' scripts through Bash; the OpenAI provider calls them
  // through its own `run_script` tool. Same scripts, so the same labels apply.
  if (name === 'Bash' || name === 'run_script') {
    if (target.includes('geoweather')) return '查询当天当地天气 (geoweather.py)';
    if (target.includes('birthinfo')) return '推算农历 / 属相 / 纳音五行 (birthinfo.py)';
    if (target.includes('almanac')) return '排黄历宜忌 / 值神 / 冲煞 (almanac.py)';
    if (target.includes('draw_cards')) return '洗牌抽牌 (draw_cards.py)';
    if (target.includes('natal_chart')) return '排本命星盘 (natal_chart.py)';
    if (target.includes('tarot_astro_link')) return '牌 ↔ 盘 对应 (tarot_astro_link.py)';
    if (target.includes('transit')) return '推行运盘 (transit.py)';
    // 风水堪舆
    if (target.includes('fengshui_analysis')) return '综合堪舆推演 (fengshui_analysis.py)';
    if (target.includes('compass')) return '罗盘定向 · 二十四山 (compass.py)';
    if (target.includes('xuankong')) return '排玄空飞星 (xuankong.py)';
    if (target.includes('bazhai')) return '八宅游年 · 命卦 (bazhai.py)';
    if (target.includes('sanyuan')) return '三元九运 (sanyuan.py)';
    if (target.includes('surroundings')) return '查周边砂水地势 (surroundings.py)';
    // 起名（bazi_wuxing 必须先于下面的 bazi 兜底，否则会被它吃掉）
    if (target.includes('bazi_wuxing')) return '推八字五行喜用 (bazi_wuxing.py)';
    if (target.includes('char_lookup')) return '查字库音形义五行 (char_lookup.py)';
    if (target.includes('name_score')) return '名字五项体检 (name_score.py)';
    if (target.includes('hepan')) return '父母合参 / 合盘 (hepan.py)';
    // 共用：塔罗占星与风水堪舆都用 geocode.py 定位
    if (target.includes('geocode')) return '定位经纬度 (geocode.py)';
    if (target.includes('bazi')) return '排四柱八字 (bazi.py)';
    return '运行脚本';
  }

  // Likewise for reading a skill's references: `Read`/`Grep`/`Glob` on the CLI,
  // `read_reference` on the OpenAI path.
  if (name === 'Read' || name === 'Grep' || name === 'Glob' || name === 'read_reference') {
    if (target.includes('zhougong')) return '查阅《周公解梦》断语';
    // 堪舆典籍必须先判：风水自己的 wuxing-fangwei.md 否则会被下面的 wuxing 通用分支吃掉。
    // CLI 传来的是绝对路径（含 fengshui-kanyu 目录名），OpenAI 路径只有 basename。
    if (target.includes('fengshui') || FENGSHUI_REF_RE.test(target)) return '查阅堪舆典籍';
    if (target.includes('wuxing') || target.includes('zhouyi')) return '参照五行 / 周易典籍';
    if (target.includes('psychology')) return '参照现代心理学';
    if (target.includes('tarot')) return '查阅塔罗牌义';
    if (target.includes('bazi')) return '查阅命理典籍';
    return '查阅参考资料';
  }

  if (name === 'load_skill') return `载入技能说明书${target ? ` (${target})` : ''}`;

  return name || '工具';
}
