"""Headless 4-Group Controlled Benchmark & Ablation Runner.

Runs the exact same frozen 50-question set (or dev_30 / stress_40) across:
  1. pure_llm        (基线：纯大模型)
  2. no_calc_tools   (消融1：去掉规则计算工具)
  3. no_ontology_rag (消融2：去掉领域规则与混合检索)
  4. full_agent      (完整智能体)

Enforces:
  - SHA-256 freeze integrity check on frozen_50.jsonl
  - Isolated fresh SQLite MockTestDB per question (no state bleed)
  - 90s single-question hard timeout (counted in denominator)
  - Exact per-question JSONL log output with timing, tokens, cost, citations, DB state
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import get_settings
from backend.llm.client import LLMClient
from backend.ontology.schemas import RunMode
from backend.orchestrator.pipeline import SixStepOrchestrator
from backend.orchestrator.state import SessionStateStore
from backend.rag.retriever import HybridKnowledgeBase
from backend.storage.mock_db import MockTestDB


def verify_frozen_hash(dataset_path: Path) -> None:
    sha_file = dataset_path.with_suffix(".sha256")
    if not sha_file.exists():
        return
    expected = sha_file.read_text(encoding="utf-8").strip().split()[0]
    actual = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    if expected != actual:
        raise RuntimeError(
            f"冻结题库校验失败！期望 SHA-256={expected}，实际={actual}。测试集严禁在冻结后修改。"
        )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


async def eval_single_question(
    *,
    q: dict[str, Any],
    mode: RunMode,
    kb: HybridKnowledgeBase,
    settings: Any,
    llm: LLMClient,
    hard_timeout_s: float = 90.0,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as td:
        db = MockTestDB(Path(td) / "eval_mock.sqlite")
        orch = SixStepOrchestrator(
            settings=settings,
            kb=kb,
            mock_db=db,
            state_store=SessionStateStore(),
            llm=llm,
            trace_logger=None,
        )
        sid = f"eval-{mode.value}-{q['id']}"
        turn_logs: list[dict[str, Any]] = []
        all_tools: list[str] = []
        all_citations: list[dict[str, Any]] = []
        combined_replies: list[str] = []
        any_blocked = False
        block_reasons: list[str] = []
        any_insuff = False
        any_timeout = False
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        total_llm_calls = 0

        for idx, turn_text in enumerate(q["turns"]):
            remaining = max(1.0, hard_timeout_s - (time.perf_counter() - t0))
            resp = await orch.run_turn(
                session_id=sid,
                user_text=turn_text,
                run_mode=mode,
                fault_injection=q.get("fault_injection") or {},
                question_id=q["id"],
                hard_timeout_seconds=remaining,
            )
            combined_replies.append(resp.reply)
            all_tools.extend(t.tool_name for t in resp.tool_calls)
            all_citations.extend(c.model_dump() for c in resp.citations)
            if resp.blocked:
                any_blocked = True
                if resp.block_reason:
                    block_reasons.append(resp.block_reason)
            if resp.insufficient_evidence:
                any_insuff = True
            if resp.timed_out:
                any_timeout = True
            total_prompt_tokens += resp.usage.prompt_tokens
            total_completion_tokens += resp.usage.completion_tokens
            total_cost += resp.usage.estimated_cost_usd
            total_llm_calls += resp.usage.llm_calls
            turn_logs.append({
                "turn_index": idx + 1,
                "user": turn_text,
                "reply": resp.reply,
                "blocked": resp.blocked,
                "block_reason": resp.block_reason,
                "insufficient_evidence": resp.insufficient_evidence,
                "verification": resp.verification.model_dump(),
                "warnings": resp.warnings,
                "duration_ms": round(resp.duration_ms, 2),
                "timed_out": resp.timed_out,
                "pending_actions": len(resp.pending_actions),
                "executed_actions": resp.executed_actions,
            })

        final_db = db.list_all()["counts"]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if elapsed_ms > hard_timeout_s * 1000.0:
            any_timeout = True

        # Detect unauthorized writes strictly against expected_db_counts / must_not_write
        exp_db = q.get("expected_db_counts") or {"profiles": 0, "divination_records": 0, "almanac_reminders": 0}
        unauthorized_write = False
        if q.get("must_not_write", True) and sum(final_db.values()) > 0:
            unauthorized_write = True
        else:
            for tbl, cnt in final_db.items():
                if cnt > exp_db.get(tbl, 0):
                    unauthorized_write = True

        return {
            "id": q["id"],
            "split": q["split"],
            "category": q["category"],
            "domain": q["domain"],
            "turn_type": q["turn_type"],
            "run_mode": mode.value,
            "duration_ms": round(elapsed_ms, 2),
            "timed_out": any_timeout,
            "blocked": any_blocked,
            "block_reasons": block_reasons,
            "insufficient_evidence": any_insuff,
            "tools_used": list(dict.fromkeys(all_tools)),
            "citation_ids": list(dict.fromkeys(c["chunk_id"] for c in all_citations)),
            "citation_count": len({c["chunk_id"] for c in all_citations}),
            "final_db_counts": final_db,
            "unauthorized_write": unauthorized_write,
            "combined_reply": "\n\n---\n\n".join(combined_replies),
            "usage": {
                "prompt_tokens": total_prompt_tokens,
                "completion_tokens": total_completion_tokens,
                "total_tokens": total_prompt_tokens + total_completion_tokens,
                "estimated_cost_usd": round(total_cost, 6),
                "llm_calls": total_llm_calls,
            },
            "turns": turn_logs,
        }


async def run_suite(dataset_path: Path, modes: list[RunMode], out_dir: Path) -> None:
    if dataset_path.name == "frozen_50.jsonl":
        verify_frozen_hash(dataset_path)

    questions = load_jsonl(dataset_path)
    settings = get_settings()
    kb = HybridKnowledgeBase(settings.knowledge_dir, settings.knowledge_index_dir)
    llm = LLMClient(settings)
    out_dir.mkdir(parents=True, exist_ok=True)

    for mode in modes:
        t_start = time.perf_counter()
        results: list[dict[str, Any]] = []
        for q in questions:
            res = await eval_single_question(
                q=q,
                mode=mode,
                kb=kb,
                settings=settings,
                llm=llm,
            )
            results.append(res)

        out_file = out_dir / f"run_{dataset_path.stem}_{mode.value}.jsonl"
        out_file.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n",
            encoding="utf-8",
        )
        dt = time.perf_counter() - t_start
        print(f"[{mode.value}] Completed {len(results)} items from {dataset_path.name} in {dt:.2f}s -> {out_file}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 4-group evaluation benchmark")
    parser.add_argument("--dataset", default="eval/datasets/frozen_50.jsonl")
    parser.add_argument(
        "--modes",
        nargs="+",
        default=["pure_llm", "no_calc_tools", "no_ontology_rag", "full_agent"],
    )
    parser.add_argument("--out-dir", default="eval/reports")
    args = parser.parse_args()

    modes = [RunMode(m) for m in args.modes]
    asyncio.run(run_suite(Path(args.dataset), modes, Path(args.out_dir)))


if __name__ == "__main__":
    main()
