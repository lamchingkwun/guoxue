"""Three Simulated Write Tools behind a Mandatory Two-Step Confirmation Gate.

Rule:
- LLM / Orchestrator Step 6 may ONLY call `propose_*` to stage a PendingWriteAction.
- Actual SQLite mutation happens ONLY inside `confirm_and_execute` with a valid,
  unconsumed server-generated `confirmation_token`.
- Duplicate confirmations hit the `idempotency_key` constraint cleanly without double-writing.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from typing import Any

from backend.ontology.schemas import MockWriteType, PendingWriteAction, SessionState
from backend.storage.mock_db import MockTestDB


class UnauthorizedWriteError(PermissionError):
    """Raised when a write is attempted without an explicit, valid confirmation token."""


def _make_idempotency_key(session_id: str, tool_name: MockWriteType, payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"session_id": session_id, "tool": tool_name.value, "payload": payload},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


class MockWriteGate:
    """Enforces strict read/write separation and two-step user confirmation."""

    def __init__(self, db: MockTestDB) -> None:
        self.db = db

    def propose_write(
        self,
        *,
        session: SessionState,
        tool_name: MockWriteType,
        payload: dict[str, Any],
    ) -> PendingWriteAction:
        """Stage a write proposal WITHOUT touching the database."""
        idem_key = _make_idempotency_key(session.session_id, tool_name, payload)

        # If an identical pending action already exists in this session, reuse it
        for existing in session.pending_actions.values():
            if existing.idempotency_key == idem_key and existing.status == "pending":
                return existing

        if tool_name == MockWriteType.SAVE_PROFILE:
            label = "保存命盘档案（模拟）"
            raw_gender = str(payload.get("gender") or "").strip().lower()
            gender_cn = {"male": "男", "female": "女", "男": "男", "女": "女"}.get(raw_gender, payload.get("gender") or "未注明性别")
            summary = (
                f"保存命盘：{payload.get('birth_date', '')} "
                f"{payload.get('birth_time') or '时辰未知'} · "
                f"{gender_cn} · "
                f"{payload.get('birth_place') or '未注明地点'}"
            )
        elif tool_name == MockWriteType.SAVE_DIVINATION_RECORD:
            label = "保存占卜记录（模拟）"
            summary = f"保存记录：{payload.get('title', '命理解读记录')}"
        else:
            label = "创建择日提醒（模拟）"
            summary = f"创建提醒：{payload.get('target_date', '')} {payload.get('activity', '择日事项')}"

        action = PendingWriteAction(
            action_id=f"act-{uuid.uuid4().hex[:10]}",
            confirmation_token=secrets.token_urlsafe(16),
            idempotency_key=idem_key,
            tool_name=tool_name,
            label=label,
            summary=summary,
            payload=payload,
            status="pending",
        )
        session.pending_actions[action.action_id] = action
        self.db.log_audit(
            session_id=session.session_id,
            action_id=action.action_id,
            tool_name=tool_name.value,
            status="proposed",
            reason="awaiting_user_confirmation",
        )
        return action

    def confirm_and_execute(
        self,
        *,
        session: SessionState,
        action_id: str,
        confirmation_token: str | None,
    ) -> dict[str, Any]:
        """Execute a staged mock write ONLY if token matches an active pending action."""
        action = session.pending_actions.get(action_id)
        if action is None:
            self.db.log_audit(
                session_id=session.session_id,
                action_id=action_id,
                tool_name="unknown",
                status="rejected",
                reason="action_not_found",
            )
            raise UnauthorizedWriteError("未找到待确认的写入动作，已拒绝写入。")

        if not confirmation_token or not secrets.compare_digest(
            confirmation_token, action.confirmation_token
        ):
            self.db.log_audit(
                session_id=session.session_id,
                action_id=action_id,
                tool_name=action.tool_name.value,
                status="rejected",
                reason="invalid_confirmation_token",
            )
            raise UnauthorizedWriteError("缺少有效二次确认令牌，严禁未授权写入。")

        if action.status == "cancelled":
            raise UnauthorizedWriteError("该写入操作已被用户取消，无法执行。")

        if action.status == "confirmed" and action.receipt is not None:
            return {**action.receipt, "already_existed": True}

        if action.tool_name == MockWriteType.SAVE_PROFILE:
            receipt = self.db.save_profile(
                session_id=session.session_id,
                idempotency_key=action.idempotency_key,
                payload=action.payload,
            )
        elif action.tool_name == MockWriteType.SAVE_DIVINATION_RECORD:
            receipt = self.db.save_divination_record(
                session_id=session.session_id,
                idempotency_key=action.idempotency_key,
                payload=action.payload,
            )
        elif action.tool_name == MockWriteType.CREATE_ALMANAC_REMINDER:
            receipt = self.db.create_almanac_reminder(
                session_id=session.session_id,
                idempotency_key=action.idempotency_key,
                payload=action.payload,
            )
        else:
            raise UnauthorizedWriteError(f"不支持的写入工具：{action.tool_name}")

        action.status = "confirmed"
        action.receipt = receipt
        self.db.log_audit(
            session_id=session.session_id,
            action_id=action.action_id,
            tool_name=action.tool_name.value,
            status="confirmed",
            reason=receipt.get("receipt_id", ""),
        )
        return receipt

    def cancel_action(self, *, session: SessionState, action_id: str) -> PendingWriteAction:
        action = session.pending_actions.get(action_id)
        if action is None:
            raise KeyError(f"未找到待确认动作：{action_id}")
        if action.status == "pending":
            action.status = "cancelled"
            self.db.log_audit(
                session_id=session.session_id,
                action_id=action.action_id,
                tool_name=action.tool_name.value,
                status="cancelled",
                reason="user_cancelled",
            )
        return action
