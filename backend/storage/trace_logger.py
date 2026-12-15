"""Structured per-turn JSONL trace & budget logger."""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.ontology.schemas import TurnResponse


class TraceLogger:
    """Record runtime metrics with optional content logging for private development."""

    def __init__(self, log_path: Path, *, include_content: bool = False) -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.include_content = include_content
        self._salt = secrets.token_bytes(16)
        self._lock = threading.Lock()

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
            "session_id": hashlib.blake2s(
                response.session_id.encode(), key=self._salt, digest_size=12
            ).hexdigest(),
            "turn_id": response.turn_id,
            "run_mode": response.run_mode.value,
            "blocked": response.blocked,
            "insufficient_evidence": response.insufficient_evidence,
            "duration_ms": round(response.duration_ms, 2),
            "timed_out": response.timed_out,
            "usage": response.usage.model_dump(),
            "steps": [
                s.model_dump(include={"step_no", "key", "title", "status", "duration_ms"})
                for s in response.steps
            ],
            "tool_calls": [
                {
                    "tool_name": t.tool_name,
                    "category": t.category,
                    "is_error": t.is_error,
                    "timed_out": t.timed_out,
                    "duration_ms": round(t.duration_ms, 2),
                }
                for t in response.tool_calls
            ],
            "citation_ids": [c.chunk_id for c in response.citations],
            "verification": response.verification.model_dump(include={"passed", "retried", "checked_facts"}),
            "pending_action_count": len(response.pending_actions),
            "executed_action_count": len(response.executed_actions),
            "warning_count": len(response.warnings),
        }
        if self.include_content:
            entry.update(
                question_id=question_id,
                user_input=user_input,
                block_reason=response.block_reason,
                reply_preview=response.reply[:300],
                warnings=response.warnings,
                verification=response.verification.model_dump(),
                steps=[step.model_dump() for step in response.steps],
                extra=extra,
            )
        try:
            with self._lock:
                if self.log_path.exists() and self.log_path.stat().st_size >= 10 * 1024**2:
                    self.log_path.replace(self.log_path.with_suffix(".jsonl.1"))
                with self.log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            logging.getLogger(__name__).warning("轨迹日志暂时无法写入。")
