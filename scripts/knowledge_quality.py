"""Audit local notes, the shipped browser index and fresh offline retrieval probes."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from backend.ontology.schemas import KnowledgeSystem
from backend.rag.chunker import load_all_chunks
from backend.rag.retriever import HybridKnowledgeBase

REPORT = ROOT / "docs" / "knowledge-quality.json"
KB = ROOT / "knowledge_base"
B, H, A = KnowledgeSystem
# Hand-specified expected sections. No model calls, training data, user input or stored sessions.
HITS = (
    (B, "庚金生于寅月怎么调候", ["BZ-QTBD-016"]),
    (B, "日上起时法 五鼠遁元", ["BZ-SHCH-004", "BZ-SHCH-005"]),
    (B, "紫微斗数 十四主星 北斗六星", ["BZ-ZWDS-004"]),
    (B, "什么是地支藏干", ["BZ-WXTB-014"]),
    (H, "冬季六节气 小寒大寒", ["HL-JQMS-006"]),
    (H, "建除十二值星", ["HL-HLTM-014", "HL-HLTM-015", "HL-HLTM-016"]),
    (H, "黄道黑道十二值神", ["HL-HLTM-017", "HL-HLTM-018", "HL-HLTM-019", "HL-HLTM-020"]),
    (H, "梅花易数 体用生克", ["HL-MHYS-009"]),
    (H, "按年月日时起卦如何确定动爻", ["HL-MHYS-003"]),
    (A, "占星四轴主表", ["AT-AXES-002"]),
    (A, "塔罗三大流派对照 RWS", ["AT-TSCH-001", "AT-TSCH-004"]),
    (A, "塔罗星币国王逆位", ["AT-TMPN-007"]),
    (A, "处女座常见的性格关键词", ["AT-ZDCS-007"]),
    (A, "节制牌逆位是什么意思", ["AT-TMJR-007"]),
    (A, "占星必然尊贵总表", ["AT-DIGN-003", "AT-DIGN-004", "AT-DIGN-005", "AT-DIGN-006"]),
)
ABSTAINS = (
    (B, "《穷通宝典》里的光纤熔接损耗"),
    (B, "《三命通会》和《竹鹤飞轮辞》比较十神"),
    (B, "柠檬挞的烤箱温度"),
    (H, "《竹鹤飞轮辞》记载立券吗"),
    (H, "如何配置仓库拣货机器人"),
    (H, "《塔罗三大体系与流派分歧录》"),
    (A, "《平湖星云笔记》中的太阳星座"),
    (A, "网格布料的经纬密度怎么测量"),
    (A, "《穷通宝典》"),
)


def malformed_table(text: str) -> bool:
    """Check each Markdown table, including tables that follow introductory paragraphs."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|") or line.count("|") < 2:
            continue
        if i and lines[i - 1].lstrip().startswith("|"):
            continue
        if i + 1 == len(lines) or not re.fullmatch(r"\s*\|(?:\s*:?-+:?\s*\|)+\s*", lines[i + 1]):
            return True
    return False


def summarize(chunks: list[dict]) -> dict:
    ids = Counter(c["chunk_id"] for c in chunks)
    texts = Counter((c["system"], re.sub(r"\s+", "", c["excerpt"])) for c in chunks)
    return {
        "duplicate_ids": sorted(cid for cid, count in ids.items() if count > 1),
        "duplicate_texts_within_system": sum(n - 1 for n in texts.values()),
        "empty_chunks": [c["chunk_id"] for c in chunks if not c["excerpt"].strip()],
        "missing_table_headers": [c["chunk_id"] for c in chunks if malformed_table(c["excerpt"])],
    }


def probe(kb: HybridKnowledgeBase) -> dict:
    rows = []
    for system, query, expected in (*HITS, *((s, q, []) for s, q in ABSTAINS)):
        result = kb.search(system=system, query=query, top_k=3)
        actual = [c.chunk_id for c in result["chunks"]]
        refused = result["insufficient_evidence"]
        ok = bool(set(expected) & set(actual)) and not refused if expected else refused and not actual
        rows.append(dict(system=system.value, query=query, expected_any=expected, retrieved=actual,
                         insufficient_evidence=refused, passed=ok))
    positives, negatives = rows[:len(HITS)], rows[len(HITS):]
    return {
        "hit_at_1": sum(bool(set(r["retrieved"][:1]) & set(r["expected_any"])) for r in positives),
        "hit_at_3": sum(r["passed"] for r in positives),
        "positive_count": len(positives),
        "abstained": sum(r["passed"] for r in negatives),
        "negative_count": len(negatives),
        "cases": rows,
    }


def generate() -> dict:
    groups = load_all_chunks(KB)
    chunks = [c for group in groups.values() for c in group]
    docs = {c["source"]["path"]: c["source"] for c in chunks}
    asset = ROOT / "frontend" / "public" / "kb-index.json"
    exported = json.loads(asset.read_text(encoding="utf-8"))
    markdown = {p.relative_to(KB).as_posix(): p.read_text(encoding="utf-8")
                for s in KnowledgeSystem for p in (KB / s.value).rglob("*.md")}
    issues = summarize(chunks)
    issues["unindexed_docs"] = sorted(set(markdown) - set(docs))
    issues["source_hash_mismatch"] = sorted(path for path, doc in docs.items()
        if hashlib.sha256(markdown[path].encode("utf-8")).hexdigest() != doc["sha256"])
    expected = [dict(id=c["chunk_id"], s=c["system"], b=c["book"], c=c["chapter"], f=c["source_file"],
                     t=c["excerpt"], p=c["source"]["path"], l=c["section_line"]) for c in chunks]
    issues["browser_chunk_mismatch"] = exported["chunks"] != expected
    counts = Counter(c["source"]["path"] for c in chunks)
    issues["browser_doc_mismatch"] = (
        len(exported["docs"]) != len(docs)
        or {d["source"]["path"] for d in exported["docs"]} != set(docs)
        or any(d["source"] != docs.get(d["source"]["path"])
               or d["content"] != markdown.get(d["source"]["path"])
               or d["chunk_count"] != counts[d["source"]["path"]] for d in exported["docs"])
    )
    with TemporaryDirectory(prefix="knowledge-audit-") as folder:
        kb = HybridKnowledgeBase(KB, Path(folder))
        retrieval = probe(kb)
    return {
        "docs": len(markdown), "chunks": len(chunks),
        "chunks_by_system": {s.value: len(group) for s, group in groups.items()},
        "local_index_sha256": hashlib.sha256(asset.read_bytes()).hexdigest(),
        "documents_with_fields": {k: sum(bool(d[k]) for d in docs.values())
                                 for k in ("author", "period", "edition", "links", "rights_note")},
        "human_reviewed": sum(d["review_status"] == "reviewed" for d in docs.values()),
        "issues": issues, "retrieval": retrieval,
    }


def check_browser(retrieval: dict) -> None:
    # Read-only Node execution works without npm install. Pass the same cases on stdin.
    js = r'''
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { injectLocalKbIndexForTest, readLocalKbDoc, searchLocalKb } from './frontend/src/engine/localKbEngine.js';
const raw = JSON.parse(readFileSync('frontend/public/kb-index.json', 'utf8'));
injectLocalKbIndexForTest(raw);
for (const d of raw.docs) {
  const local = await readLocalKbDoc(d.system, d.filename);
  assert.equal(local.chunks.length, d.chunk_count);
  assert.equal(local.content, d.content);
  for (const c of local.chunks) assert.equal(c.source.path, d.source.path);
}
let first = 0, hits = 0, abstains = 0;
const cases = JSON.parse(readFileSync(0, 'utf8'));
for (const {system, query, expected_any} of cases) {
  const r = await searchLocalKb({ system, query, top_k: 3 });
  const ids = r.chunks.map(c => c.chunk_id);
  if (expected_any.length) {
    first += Number(expected_any.includes(ids[0]));
    if (!expected_any.includes(ids[0])) console.log('Browser rank > 1:',query,ids);
    assert.ok(!r.insufficient_evidence && ids.some(id => expected_any.includes(id)), query);
    hits++;
  } else {
    assert.ok(r.insufficient_evidence && !ids.length, query);
    abstains++;
  }
}
console.log('Browser hit@1 ' + first + '/' + hits + ', hit@3 ' + hits + '/' + hits + ', abstained ' + abstains + '/' + abstains);
'''
    subprocess.run(["node", "--input-type=module", "-e", js], cwd=ROOT, check=True,
                   input=json.dumps(retrieval["cases"]).encode())


def report_contract(report: dict) -> dict:
    """Keep the recorded evidence, but compare each case by its retrieval outcome."""
    retrieval = report["retrieval"]
    cases = [
        {**{k: v for k, v in row.items() if k != "retrieved"},
         "correct_first": bool(set(row["retrieved"][:1]) & set(row["expected_any"]))}
        for row in retrieval["cases"]
    ]
    return {**report, "retrieval": {**retrieval, "cases": cases}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without changing tracked files.")
    parser.add_argument("--browser", action="store_true", help="Run the same cases against the browser engine via Node.")
    args = parser.parse_args()
    result = generate()
    data = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if not args.check:
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(data, encoding="utf-8", newline="\n")
    r = result["retrieval"]
    print(f"{result['docs']} docs, {result['chunks']} chunks, hit@1 {r['hit_at_1']}/{r['positive_count']}, "
          f"hit@3 {r['hit_at_3']}/{r['positive_count']}, abstained {r['abstained']}/{r['negative_count']}")
    if args.browser:
        check_browser(r)
    if any(result["issues"].values()) or any(not row["passed"] for row in r["cases"]):
        raise SystemExit("Audit discrepancies. Inspect the structural issues and each failing case.")
    if args.check and (not REPORT.exists() or
            report_contract(json.loads(REPORT.read_text(encoding="utf-8"))) != report_contract(result)):
        raise SystemExit("Stale report. Run scripts/knowledge_quality.py and review the changes.")


if __name__ == "__main__":
    main()
