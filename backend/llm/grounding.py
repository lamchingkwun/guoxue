"""Bounded, source-focused inputs shared by offline answers and model prompts."""
from __future__ import annotations

import re
from typing import Any

from backend.ontology.schemas import CitationChunk
from backend.rag.lookup import matching_entry


def plain_excerpt(text: str) -> str:
    """Ignore layout markers, without removing negations, numbers or punctuation."""
    return re.sub(r"\s+", " ", re.sub(r"[*#>|]", " ", text)).strip()


def select_evidence(citations: list[CitationChunk], limit: int = 4) -> list[CitationChunk]:
    # Give each requested domain an opportunity to be represented.
    first = {}
    for chunk in citations:
        first.setdefault(chunk.system, chunk)
    chosen = list(first.values())
    return (chosen + [c for c in citations if c not in chosen])[:limit]


def evidence_question(question: str, facts: dict[str, Any]) -> str:
    bz = facts.get("bazi")
    if not bz:
        return question
    dm = bz["day_master"]
    return f"{question} {dm['gan']}{dm['wuxing']}生于{bz['wangshuai_inputs']['month_zhi']}月调候"


def evidence_quote(c: CitationChunk, question: str, limit: int = 96) -> str:
    """Choose a relevant row before truncation, not the first rows of a long table."""
    match = matching_entry(question, c.chapter, c.excerpt)
    if match:
        return plain_excerpt(match[1])[:limit]
    terms = set(re.findall(r"(?=([\u4e00-\u9fff]{2}))", question))
    rows = [plain_excerpt(row) for row in c.excerpt.splitlines() if "http" not in row]
    candidates = [s.strip("- ") for s in rows if len(s.strip("- ")) >= 5]
    if not candidates:
        return plain_excerpt(c.excerpt)[:limit]
    row = max(candidates, key=lambda s: sum(term in s for term in terms))
    if len(row) <= limit:
        return row
    hits = [row.index(t) for t in terms if t in row]
    start = min(max(0, min(hits, default=0) - 15), len(row) - limit)
    return row[start:start + limit]


def evidence_line(c: CitationChunk, question: str) -> str:
    quote = evidence_quote(c, question)
    label = matching_entry(question, c.chapter, c.excerpt)
    detail = label[0] if label else c.chapter
    return f"- {c.book} · {detail} “{quote}” [{c.chunk_id}]"


def calculation_facts(facts: dict[str, Any]) -> dict[str, Any]:
    """Keep every tool represented. Exclude long timelines, templates and derived advice."""
    selected = {}
    fields = {
        "bazi": ("solar", "time", "has_time", "calculation_basis", "bazi", "day_master", "zodiac", "year_boundary_note"),
        "bazi_fortune": ("target_year", "target_date", "start_solar", "direction"),
        "astro": ("summary",),
        "astro_fortune": ("target_date", "transiting_summary"),
    }
    for tool, keys in fields.items():
        if data := facts.get(tool):
            selected[tool] = {k: data[k] for k in keys if k in data}
    if data := facts.get("bazi_fortune"):
        for label in ("liunian", "active_dayun", "selected_liuyue", "selected_liuri"):
            record = data.get(label) or {}
            selected["bazi_fortune"][label] = {k: record[k] for k in ("ganzhi", "year", "start_year", "end_year") if k in record}
    if data := facts.get("almanac"):
        alm = data["almanac"]
        selected["almanac"] = {k: alm.get(k) for k in ("solar", "chong", "yi", "ji", "zhixing", "tianshen")}
        selected["almanac"]["rule_assessment"] = {
            k: data["assessment"].get(k) for k in ("activity", "verdict", "conflicts", "vetoes")
        }
    if data := facts.get("tarot"):
        selected["tarot"] = [{k: c.get(k) for k in ("position", "name_zh", "orientation", "meaning", "source_id")}
                             for c in data["spread"]["cards"]]
        if data.get("correspondence", {}).get("has_chart"):
            selected["links"] = {c["name_zh"]: [r.get("detail") for r in c["resonances"][:2]]
                                 for c in data["correspondence"]["cards"]}
    for key in ("oracle", "meihua"):
        if key in facts:
            selected[key] = facts[key]
    return selected
