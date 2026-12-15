"""Knowledge Base Chunker: parses Markdown corpora into provenance-tagged chunks.

Every chunk carries:
- chunk_id: deterministic stable ID (e.g., BZ-QTBD-001, HL-TERM-012, AT-GD-005)
- system: bazi_classics | huangli_folklore | astrology_tarot
- book: human-readable classic / corpus source name
- chapter: markdown heading path
- excerpt: clean text passage
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from backend.ontology.schemas import KnowledgeSystem
from backend.rag.provenance import source_record

BOOK_TITLE_MAP: dict[str, tuple[str, str]] = {
    # Bazi classics
    "qiongtong-baodian.md": ("《穷通宝典》", "QTBD"),
    "sanming-ditian-yuanhai.md": ("《三命通会·滴天髓·渊海子平》", "SDYH"),
    "ziping-qianli-xieji-shenfeng-guolao.md": ("《子平真诠·千里命稿·协纪辨方书·神峰通考·果老星宗》", "ZQXS"),
    "classical-texts.md": ("《八字九部经典核心摘要》", "CLTX"),
    "dayun-rules.md": ("《千里命稿·大运流年排法规则》", "DYRL"),
    "shichen-table.md": ("《传统时辰与五鼠遁元对照表》", "SHCH"),
    "wuxing-tables.md": ("《五行干支十神藏干基础表》", "WXTB"),
    "liushi-jiazi-nayin.md": ("《六十甲子纳音与日柱论命全典》", "LXJZ"),
    "shishen-geju-shensha.md": ("《十神心性、格局成败与常用神煞全典》", "SSGS"),
    "ziwei-doushu-classics.md": ("《紫微斗数全书·十四主星十二宫与四化辑要》", "ZWDS"),
    "liunian-liuyue-liuri-hepan.md": ("《子平岁运四维联动与合盘法度》", "SYYH"),
    "diaohou-yongshen.md": ("《穷通宝典·子平真诠·滴天髓调候用神汇编》", "DHYS"),
    "ganzhi-shishen.md": ("《干支十神与刑冲合害汇编》", "GZSS"),
    # Huangli folklore
    "huangli-terms.md": ("《黄历宜忌与建除十二神民俗词典》", "HLTM"),
    "shensha-fangwei.md": ("《协纪辨方书·神煞廿八宿彭祖百忌汇编》", "SSFW"),
    "zeri-classics.md": ("《钦定协纪辨方书·玉匣记择日典籍》", "ZRCL"),
    "ershisi-jieqi-minsu.md": ("《二十四节气、岁时民俗与择日实务全典》", "JQMS"),
    "wuxing-yinyang.md": ("《阴阳五行与六十甲子纳音民俗考》", "WXYY"),
    "hongfan-shuzheng.md": ("《尚书·洪范·庶征与稽疑》", "HFSZ"),
    "baihu-zaibian.md": ("《白虎通义·五行与蓍龟》", "BHZB"),
    "tianren-ganying.md": ("《春秋繁露·天人感应与同类相动》", "TRGY"),
    "meihua-yishu.md": ("《梅花易数·体用生克与时间起卦》", "MHYS"),
    "liushisi-gua.md": ("《周易·六十四卦卦辞汇编》", "LSSG"),
    "zhouyi-guaxiang.md": ("《周易·说卦传与八卦取象》", "ZYGX"),
    # Astrology & Tarot
    "golden-dawn.md": ("《黄金黎明塔罗与占星对应总表》", "GDWN"),
    "ethics-and-positioning.md": ("《占星塔罗伦理边界与问题重构协议》", "ETHC"),
    "planets.md": ("《西洋占星·十大行星与月交点典籍汇编》", "PLNT"),
    "zodiac-signs.md": ("《西洋占星·黄道十二星座典籍汇编》", "ZDCS"),
    "nodes-chiron-lunar-phases.md": ("《西洋占星进阶·南北交点凯龙月相与宫主星》", "ANCH"),
    "houses.md": ("《西洋占星·后天十二宫位释义》", "HOUS"),
    "house-systems.md": ("《西洋占星·分宫制流派与极地降级考》", "HSYS"),
    "aspects.md": ("《西洋占星·相位与容许度流派对照》", "ASPC"),
    "axes-angles.md": ("《西洋占星·四轴上升天顶解读》", "AXES"),
    "dignities.md": ("《西洋占星·必然尊贵与偶然尊贵》", "DIGN"),
    "transits.md": ("《西洋占星·行运盘推演法则》", "TRNS"),
    "lunar-returns-eclipses.md": ("《西洋占星·月返流月、新满月与日月蚀推运法度》", "LREC"),
    "progressions-solar-arc.md": ("《西洋占星·太阳弧与次限推运》", "SLAR"),
    "synastry.md": ("《西洋占星·比较盘与组合盘》", "SYNS"),
    "schools.md": ("《西洋占星/塔罗学派流派分歧录》", "SCHL"),
    "major-arcana.md": ("《塔罗·二十二张大阿卡纳正逆位牌义》", "TMJR"),
    "minor-wands.md": ("《塔罗·权杖组牌义》", "TMWD"),
    "minor-cups.md": ("《塔罗·圣杯组牌义》", "TMCP"),
    "minor-swords.md": ("《塔罗·宝剑组牌义》", "TMSW"),
    "minor-pentacles.md": ("《塔罗·星币组牌义》", "TMPN"),
    "spreads.md": ("《塔罗·常用牌阵与牌位语义》", "TSPR"),
    "combinations.md": ("《塔罗·牌面组合与四种逆位流派》", "TCMB"),
    "elements-and-numbers.md": ("《塔罗·元素尊贵与数字象征》", "TELM"),
    "intuitive-dialogue.md": ("《塔罗·直觉对话与开放式提问》", "TINT"),
    "therapeutic-reading.md": ("《塔罗·治疗性反思与赋权解读》", "TTHP"),
}

SYSTEM_PREFIX = {
    KnowledgeSystem.BAZI_CLASSICS: "BZ",
    KnowledgeSystem.HUANGLI_FOLKLORE: "HL",
    KnowledgeSystem.ASTROLOGY_TAROT: "AT",
}

# Files that logically belong to Bazi classics even if originally placed under zhanshi-jixiong
_HUANGLI_BAZI_OVERLAP = {"diaohou-yongshen.md", "ganzhi-shishen.md"}


def _normalize_prose_wraps(text: str) -> str:
    """Join hard-wrapped soft newlines inside Chinese prose paragraphs while preserving tables/lists/quotes."""
    lines = text.splitlines()
    out: list[str] = []
    for ln in lines:
        s = ln.rstrip()
        if not s:
            out.append("")
            continue
        is_struct = bool(re.match(r"^\s*(?:[#>*\-+]|\d+[.)、]|\||```)", s))
        if (
            out
            and out[-1]
            and not is_struct
            and not re.match(r"^\s*(?:[#>*\-+]|\d+[.)、]|\||```)", out[-1])
            and not out[-1].endswith(("：", ":", "。", "！", "？", "；", "---"))
        ):
            sep = "" if re.search(r"[\u4e00-\u9fff，、（）《》「」]$", out[-1]) else " "
            out[-1] = out[-1] + sep + s.lstrip()
        else:
            out.append(s)
    return "\n".join(out)


def _extract_table_header(lines: list[str]) -> tuple[str | None, int]:
    """If lines start with a Markdown table (header + --- separator), return (header_block, body_start_idx)."""
    if len(lines) >= 2 and lines[0].lstrip().startswith("|") and re.match(r"^\s*\|[\s:\-|]+\|\s*$", lines[1]):
        return f"{lines[0]}\n{lines[1]}", 2
    return None, 0


def _clean_chunk_text(text: str) -> str:
    """Trim stray horizontal rules (---) and outer whitespace so tiny divider stubs never pollute chunks."""
    cleaned = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", text or "").strip()
    return cleaned


def _split_long_section(text: str, max_chars: int = 560) -> list[str]:
    text = _normalize_prose_wraps(_clean_chunk_text(text))
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    paragraphs = [_clean_chunk_text(p) for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p]
    chunks: list[str] = []
    buf = ""
    for para in paragraphs:
        if len(para) > max_chars:
            # Attach short lead-in sentences (<100 chars, e.g. table captions ending with "：") to the first chunk
            lead_prefix = ""
            if buf:
                if len(buf.strip()) < 100:
                    lead_prefix = buf.strip() + "\n\n"
                else:
                    chunks.append(buf.strip())
                buf = ""
            lines = [ln for ln in para.splitlines() if ln.strip()]
            table_hdr, start_idx = _extract_table_header(lines)
            if table_hdr:
                cur_rows: list[str] = []
                first_chunk = True
                cur_len = len(lead_prefix) + len(table_hdr)
                for row in lines[start_idx:]:
                    if cur_rows and cur_len + len(row) + 1 > max_chars:
                        prefix_text = lead_prefix if first_chunk else ""
                        chunks.append(f"{prefix_text}{table_hdr}\n" + "\n".join(cur_rows))
                        first_chunk = False
                        cur_rows = [row]
                        cur_len = len(table_hdr) + len(row) + 1
                    else:
                        cur_rows.append(row)
                        cur_len += len(row) + 1
                if cur_rows:
                    prefix_text = lead_prefix if first_chunk else ""
                    chunks.append(f"{prefix_text}{table_hdr}\n" + "\n".join(cur_rows))
            else:
                buf = lead_prefix.strip()
                for ln in lines:
                    if buf and len(buf) + len(ln) + 1 > max_chars:
                        chunks.append(buf.strip())
                        buf = ln
                    else:
                        buf = (buf + "\n" + ln).strip() if buf else ln
                if buf:
                    chunks.append(buf.strip())
                    buf = ""
            continue
        if buf and len(buf) + len(para) + 2 > max_chars:
            chunks.append(buf.strip())
            buf = para
        else:
            buf = (buf + "\n\n" + para).strip() if buf else para
    if buf.strip():
        chunks.append(buf.strip())

    # Merge any tiny trailing remainder (<85 chars) into the preceding chunk to prevent stub fragments
    merged: list[str] = []
    for piece in chunks:
        cleaned = _clean_chunk_text(piece)
        if not cleaned:
            continue
        if merged and len(cleaned) < 85 and len(merged[-1]) + len(cleaned) + 2 <= max_chars + 160:
            merged[-1] = f"{merged[-1]}\n\n{cleaned}"
        else:
            merged.append(cleaned)
    return merged


def _infer_book_for_section(default_book: str, heading: str) -> str:
    """For combined multi-book files, extract exact book title when heading names it."""
    m = re.search(r"(《[^》]{2,16}》)", heading)
    if m:
        return m.group(1)
    return default_book


def _fallback_code(stem: str) -> str:
    ascii_alnum = re.sub(r"[^A-Z0-9]", "", stem.upper())
    if len(ascii_alnum) >= 2:
        return ascii_alnum[:4]
    return hashlib.md5(stem.encode("utf-8")).hexdigest()[:4].upper()


def chunk_markdown_file(path: Path, system: KnowledgeSystem) -> list[dict[str, Any]]:
    """Split a Markdown file by headings into structured, citation-ready chunks."""
    raw = path.read_text(encoding="utf-8")
    source = source_record(path, raw, system).model_dump()
    default_book, code = BOOK_TITLE_MAP.get(path.name, (f"《{path.stem}》", _fallback_code(path.stem)))
    prefix = SYSTEM_PREFIX[system]

    # Disambiguate schools.md strictly by immediate directory name (astrology/ vs tarot/)
    # Note: checking `"tarot" in str(path.parent)` previously matched `astrology_tarot/astrology` causing 11 duplicate IDs!
    if path.name == "schools.md":
        if path.parent.name.lower() == "tarot":
            default_book, code = ("《塔罗三大体系与流派分歧录》", "TSCH")
        else:
            default_book, code = ("《西洋占星流派分歧录》", "ASCH")

    lines = raw.splitlines()
    h1 = default_book
    h2 = ""
    h3 = ""
    sec_lines: list[str] = []
    section_line = 1
    sections: list[tuple[str, str, int]] = []
    pending_lead: tuple[str, str, int] | None = None  # Carry brief H2 intro (<90 chars) into first H3 child

    min_section_len = 24 if path.name in BOOK_TITLE_MAP else 8

    def flush(next_level: int = 0) -> None:
        nonlocal pending_lead
        body = _clean_chunk_text("\n".join(sec_lines))
        if h2.strip() in {"目录", "索引"} or h3.strip() in {"目录", "索引"}:
            return
        if not body:
            return
        # If this is a short H2 lead-in right before an H3 child, attach it to the first H3 child instead of emitting a tiny stub
        if h2 and not h3 and next_level == 3 and len(body) < 100:
            pending_lead = (h2, body, section_line)
            return
        if pending_lead and pending_lead[0] == h2 and h3:
            body = f"{pending_lead[1]}\n\n{body}"
            pending_lead = None
        elif pending_lead:
            # Previous H2 had no H3 child that consumed it — flush it cleanly
            prev_h2, prev_body, prev_line = pending_lead
            pending_lead = None
            if len(prev_body) >= min_section_len:
                sections.append((prev_h2, prev_body, prev_line))
        if len(body) >= min_section_len:
            chapter = " / ".join(x for x in (h2, h3) if x) or h1
            sections.append((chapter, body, section_line))

    for line_num, ln in enumerate(lines, 1):
        m = re.match(r"^(#{1,3})\s+(.+?)\s*$", ln)
        if m:
            level = len(m.group(1))
            flush(next_level=level)
            section_line = line_num
            sec_lines = []
            title = m.group(2).strip()
            if level == 1:
                h1, h2, h3 = title, "", ""
            elif level == 2:
                h2, h3 = title, ""
            else:
                h3 = title
        else:
            sec_lines.append(ln)
    flush(next_level=0)
    if pending_lead and len(pending_lead[1]) >= min_section_len:
        sections.append(pending_lead)

    if not sections and len(raw.strip()) >= 10:
        sections.append((h1, raw.strip(), 1))

    results: list[dict[str, Any]] = []
    seq = 1
    for chapter, body, heading_line in sections:
        book = _infer_book_for_section(default_book, chapter)
        for piece in _split_long_section(body):
            cid = f"{prefix}-{code}-{seq:03d}"
            seq += 1
            results.append({
                "chunk_id": cid,
                "system": system.value,
                "book": book,
                "chapter": chapter,
                "source_file": path.name,
                "source": source,
                "section_line": heading_line,
                "excerpt": piece,
            })
    return results


def load_all_chunks(knowledge_dir: Path) -> dict[KnowledgeSystem, list[dict[str, Any]]]:
    """Scan all three domain knowledge directories with strict system isolation & content deduplication."""
    by_system: dict[KnowledgeSystem, list[dict[str, Any]]] = {
        KnowledgeSystem.BAZI_CLASSICS: [],
        KnowledgeSystem.HUANGLI_FOLKLORE: [],
        KnowledgeSystem.ASTROLOGY_TAROT: [],
    }
    seen_hashes: dict[KnowledgeSystem, set[str]] = {sys_k: set() for sys_k in by_system}

    def _extend_unique(target_sys: KnowledgeSystem, items: list[dict[str, Any]]) -> None:
        bucket = by_system[target_sys]
        seen = seen_hashes[target_sys]
        for ch in items:
            norm = re.sub(r"\s+", "", ch.get("excerpt", ""))
            sig = hashlib.md5(norm.encode("utf-8")).hexdigest()
            if sig in seen:
                continue
            seen.add(sig)
            bucket.append(ch)

    dir_map = {
        KnowledgeSystem.BAZI_CLASSICS: knowledge_dir / "bazi_classics",
        KnowledgeSystem.HUANGLI_FOLKLORE: knowledge_dir / "huangli_folklore",
        KnowledgeSystem.ASTROLOGY_TAROT: knowledge_dir / "astrology_tarot",
    }

    for system, folder in dir_map.items():
        if not folder.exists():
            continue
        for md in sorted(folder.rglob("*.md")):
            if system == KnowledgeSystem.HUANGLI_FOLKLORE and md.name in _HUANGLI_BAZI_OVERLAP:
                # Route Bazi-specific diaohou/ganzhi references into Bazi classics library (deduped against canonical files)
                _extend_unique(
                    KnowledgeSystem.BAZI_CLASSICS,
                    chunk_markdown_file(md, KnowledgeSystem.BAZI_CLASSICS),
                )
                continue
            _extend_unique(system, chunk_markdown_file(md, system))

    return by_system
