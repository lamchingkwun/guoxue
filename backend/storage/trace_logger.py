"""Structured per-turn JSONL trace & budget logger."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.ontology.schemas import TurnResponse


class TraceLogger:
    """Appends immutable JSONL trace records for observability and 120-question audit."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        user_input: str,
        response: TurnResponse,
        question_id: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "question_id": question_id,
            "session_id": response.session_id,
            "turn_id": response.turn_id,
            "run_mode": response.run_mode.value,
            "user_input": user_input,
            "blocked": response.blocked,
            "block_reason": response.block_reason,
            "insufficient_evidence": response.insufficient_evidence,
            "duration_ms": round(response.duration_ms, 2),
            "timed_out": response.timed_out,
            "usage": response.usage.model_dump(),
            "steps": [s.model_dump() for s in response.steps],
            "tool_calls": [
                {
                    "tool_name": t.tool_name,
                    "category": t.category,
                    "is_error": t.is_error,
                    "timed_out": t.timed_out,
                    "duration_ms": round(t.duration_ms, 2),
                    "warnings": t.warnings,
                }
                for t in response.tool_calls
            ],
            "citation_ids": [c.chunk_id for c in response.citations],
            "verification": response.verification.model_dump(),
            "pending_action_count": len(response.pending_actions),
            "executed_actions": response.executed_actions,
            "warnings": response.warnings,
            "reply_preview": response.reply[:300],
            **(extra or {}),
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
