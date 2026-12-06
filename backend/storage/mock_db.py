"""Local SQLite Mock Test Database (本地测试库·模拟).

Strictly separated from read-only calculation tools. All written rows carry
`is_mock = 1` and enforce `idempotency_key` uniqueness to prevent duplicate orders.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


class MockTestDB:
    """Manages the 3 mock business tables + write audit log."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    receipt_id TEXT NOT NULL,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    session_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    calendar TEXT NOT NULL,
                    birth_date TEXT NOT NULL,
                    birth_time TEXT,
                    gender TEXT,
                    birth_place TEXT,
                    bazi_summary TEXT,
                    astro_summary TEXT,
                    payload_json TEXT NOT NULL,
                    is_mock INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS divination_records (
                    id TEXT PRIMARY KEY,
                    receipt_id TEXT NOT NULL,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    session_id TEXT NOT NULL,
                    record_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    is_mock INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS almanac_reminders (
                    id TEXT PRIMARY KEY,
                    receipt_id TEXT NOT NULL,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    session_id TEXT NOT NULL,
                    target_date TEXT NOT NULL,
                    activity TEXT NOT NULL,
                    verdict TEXT,
                    yi_summary TEXT,
                    ji_summary TEXT,
                    conflict_note TEXT,
                    payload_json TEXT NOT NULL,
                    is_mock INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS write_audit_log (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    action_id TEXT,
                    tool_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS daily_moods (
                    id TEXT PRIMARY KEY,
                    target_date TEXT NOT NULL,
                    mood TEXT NOT NULL,
                    note TEXT NOT NULL,
                    ten_god TEXT,
                    profile_label TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def log_audit(
        self,
        *,
        session_id: str,
        action_id: str | None,
        tool_name: str,
        status: str,
        reason: str = "",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO write_audit_log (id, session_id, action_id, tool_name, status, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (f"aud-{uuid.uuid4().hex[:10]}", session_id, action_id, tool_name, status, reason, self._now()),
            )

    def save_profile(self, *, session_id: str, idempotency_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM profiles WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if existing:
                return {
                    "mode": "模拟",
                    "table": "profiles",
                    "record_id": existing["id"],
                    "receipt_id": existing["receipt_id"],
                    "already_existed": True,
                    "message": f"[模拟] 命盘档案已存在（防重复落单），回执编号 {existing['receipt_id']}。",
                }

            rec_id = f"prof-{uuid.uuid4().hex[:8]}"
            receipt_id = f"MOCK-PROF-{uuid.uuid4().hex[:6].upper()}"
            now = self._now()
            conn.execute(
                """
                INSERT INTO profiles (
                    id, receipt_id, idempotency_key, session_id, label, calendar,
                    birth_date, birth_time, gender, birth_place, bazi_summary, astro_summary,
                    payload_json, is_mock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    rec_id,
                    receipt_id,
                    idempotency_key,
                    session_id,
                    payload.get("label") or f"{payload.get('birth_date', '')} 命盘",
                    payload.get("calendar") or "solar",
                    payload.get("birth_date") or "",
                    payload.get("birth_time"),
                    payload.get("gender"),
                    payload.get("birth_place"),
                    payload.get("bazi_summary") or "",
                    payload.get("astro_summary") or "",
                    json.dumps(payload, ensure_ascii=False),
                    now,
                ),
            )
            return {
                "mode": "模拟",
                "table": "profiles",
                "record_id": rec_id,
                "receipt_id": receipt_id,
                "already_existed": False,
                "created_at": now,
                "message": f"[模拟] 已写入本地测试库「已存命盘」，回执编号 {receipt_id}。",
            }

    def save_divination_record(
        self, *, session_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM divination_records WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if existing:
                return {
                    "mode": "模拟",
                    "table": "divination_records",
                    "record_id": existing["id"],
                    "receipt_id": existing["receipt_id"],
                    "already_existed": True,
                    "message": f"[模拟] 该占卜记录已存在（防重复落单），回执编号 {existing['receipt_id']}。",
                }

            rec_id = f"rec-{uuid.uuid4().hex[:8]}"
            receipt_id = f"MOCK-REC-{uuid.uuid4().hex[:6].upper()}"
            now = self._now()
            conn.execute(
                """
                INSERT INTO divination_records (
                    id, receipt_id, idempotency_key, session_id, record_type, title,
                    summary, citations_json, payload_json, is_mock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    rec_id,
                    receipt_id,
                    idempotency_key,
                    session_id,
                    payload.get("record_type") or "comprehensive",
                    payload.get("title") or "命理解读记录",
                    payload.get("summary") or "",
                    json.dumps(payload.get("citations") or [], ensure_ascii=False),
                    json.dumps(payload, ensure_ascii=False),
                    now,
                ),
            )
            return {
                "mode": "模拟",
                "table": "divination_records",
                "record_id": rec_id,
                "receipt_id": receipt_id,
                "already_existed": False,
                "created_at": now,
                "message": f"[模拟] 已写入本地测试库「占卜记录」，回执编号 {receipt_id}。",
            }

    def create_almanac_reminder(
        self, *, session_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM almanac_reminders WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if existing:
                return {
                    "mode": "模拟",
                    "table": "almanac_reminders",
                    "record_id": existing["id"],
                    "receipt_id": existing["receipt_id"],
                    "already_existed": True,
                    "message": f"[模拟] 该择日提醒已存在（防重复落单），回执编号 {existing['receipt_id']}。",
                }

            rec_id = f"rem-{uuid.uuid4().hex[:8]}"
            receipt_id = f"MOCK-REM-{uuid.uuid4().hex[:6].upper()}"
            now = self._now()
            conn.execute(
                """
                INSERT INTO almanac_reminders (
                    id, receipt_id, idempotency_key, session_id, target_date, activity,
                    verdict, yi_summary, ji_summary, conflict_note, payload_json, is_mock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    rec_id,
                    receipt_id,
                    idempotency_key,
                    session_id,
                    payload.get("target_date") or "",
                    payload.get("activity") or "择日事项",
                    payload.get("verdict") or "",
                    payload.get("yi_summary") or "",
                    payload.get("ji_summary") or "",
                    payload.get("conflict_note") or "",
                    json.dumps(payload, ensure_ascii=False),
                    now,
                ),
            )
            return {
                "mode": "模拟",
                "table": "almanac_reminders",
                "record_id": rec_id,
                "receipt_id": receipt_id,
                "already_existed": False,
                "created_at": now,
                "message": f"[模拟] 已写入本地测试库「择日提醒」，回执编号 {receipt_id}。",
            }

    def list_all(self) -> dict[str, Any]:
        with self._connect() as conn:
            profiles = [dict(r) for r in conn.execute("SELECT * FROM profiles ORDER BY created_at DESC").fetchall()]
            records = [
                dict(r)
                for r in conn.execute("SELECT * FROM divination_records ORDER BY created_at DESC").fetchall()
            ]
            reminders = [
                dict(r)
                for r in conn.execute("SELECT * FROM almanac_reminders ORDER BY created_at DESC").fetchall()
            ]
            audits = [
                dict(r)
                for r in conn.execute("SELECT * FROM write_audit_log ORDER BY created_at DESC LIMIT 50").fetchall()
            ]
        return {
            "is_mock": True,
            "counts": {
                "profiles": len(profiles),
                "divination_records": len(records),
                "almanac_reminders": len(reminders),
            },
            "profiles": profiles,
            "divination_records": records,
            "almanac_reminders": reminders,
            "audit_log": audits,
        }

    def get_profile(self, record_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM profiles WHERE id = ?", (record_id,)).fetchone()
            return dict(row) if row else None

    def save_mood(
        self,
        *,
        target_date: str,
        mood: str,
        note: str,
        ten_god: str = "",
        profile_label: str = "",
    ) -> dict[str, Any]:
        rec_id = f"mood-{uuid.uuid4().hex[:8]}"
        now = self._now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_moods (id, target_date, mood, note, ten_god, profile_label, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (rec_id, target_date, mood, note.strip(), ten_god, profile_label, now),
            )
            row = conn.execute("SELECT * FROM daily_moods WHERE id = ?", (rec_id,)).fetchone()
        return dict(row) if row else {"id": rec_id}

    def list_moods(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM daily_moods ORDER BY target_date DESC, created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_mood(self, record_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM daily_moods WHERE id = ?", (record_id,))
            return cur.rowcount > 0

    def delete_item(self, table: str, record_id: str) -> bool:
        allowed = {"profiles", "divination_records", "almanac_reminders", "daily_moods"}
        if table not in allowed:
            raise ValueError(f"非法表名：{table}")
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,))
            return cur.rowcount > 0

    def reset(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                DELETE FROM profiles;
                DELETE FROM divination_records;
                DELETE FROM almanac_reminders;
                DELETE FROM write_audit_log;
                DELETE FROM daily_moods;
                """
            )
