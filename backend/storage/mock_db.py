"""Local SQLite Mock Test Database (本地测试库·模拟).

Strictly separated from read-only calculation tools. All written rows carry
`is_mock = 1` and enforce `idempotency_key` uniqueness to prevent duplicate orders.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from hashlib import sha256
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.storage.visitor import current_client_id


_BUSINESS_TABLES = ("profiles", "divination_records", "almanac_reminders")
_TABLES = (*_BUSINESS_TABLES, "daily_moods", "write_audit_log")


def _scoped_key(key: str) -> str:
    """Preserve existing local receipts; new visitor keys occupy distinct namespaces."""
    owner = current_client_id()
    return key if owner == "default" else sha256(f"{owner}:{key}".encode()).hexdigest()


def _public_row(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys() if key not in {"client_id", "idempotency_key", "payload_json"}}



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

                """
            )

            conn.execute("BEGIN IMMEDIATE")
            old_moods = conn.execute("PRAGMA table_info(daily_moods)").fetchall()
            migrate = old_moods and not any(r["name"] == "client_id" and r["pk"] for r in old_moods)
            if migrate:
                conn.execute("ALTER TABLE daily_moods RENAME TO daily_moods_legacy")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_moods (
                    id TEXT NOT NULL, client_id TEXT NOT NULL DEFAULT 'default',
                    target_date TEXT NOT NULL, mood TEXT NOT NULL, note TEXT NOT NULL,
                    ten_god TEXT, profile_label TEXT, created_at TEXT NOT NULL,
                    PRIMARY KEY(client_id, id)
                )
            """)
            if migrate:
                owner = "client_id" if any(r["name"] == "client_id" for r in old_moods) else "'default'"
                conn.execute(f"""
                    INSERT INTO daily_moods
                    SELECT id, {owner}, target_date, mood, note, ten_god, profile_label, created_at
                    FROM daily_moods_legacy
                """)
                conn.execute("DROP TABLE daily_moods_legacy")
            for table in _TABLES:
                fields = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
                if "client_id" not in fields:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN client_id TEXT NOT NULL DEFAULT 'default'")
                conn.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_visitor ON {table}(client_id,created_at)")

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
                INSERT INTO write_audit_log (client_id, id, session_id, action_id, tool_name, status, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (current_client_id(), f"aud-{uuid.uuid4().hex[:10]}", session_id, action_id, tool_name, status, reason, self._now()),
            )

    def save_profile(self, *, session_id: str, idempotency_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            idempotency_key = _scoped_key(idempotency_key)
            existing = conn.execute(
                "SELECT * FROM profiles WHERE client_id = ? AND idempotency_key = ?", (current_client_id(), idempotency_key)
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

            rec_id = f"prof-{uuid.uuid4().hex}"
            receipt_id = f"MOCK-PROF-{uuid.uuid4().hex[:6].upper()}"
            now = self._now()
            conn.execute(
                """
                INSERT INTO profiles (
                    client_id, id, receipt_id, idempotency_key, session_id, label, calendar,
                    birth_date, birth_time, gender, birth_place, bazi_summary, astro_summary,
                    payload_json, is_mock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    current_client_id(),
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
            conn.execute("BEGIN IMMEDIATE")
            idempotency_key = _scoped_key(idempotency_key)
            existing = conn.execute(
                "SELECT * FROM divination_records WHERE client_id = ? AND idempotency_key = ?", (current_client_id(), idempotency_key)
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

            rec_id = f"rec-{uuid.uuid4().hex}"
            receipt_id = f"MOCK-REC-{uuid.uuid4().hex[:6].upper()}"
            now = self._now()
            conn.execute(
                """
                INSERT INTO divination_records (
                    client_id, id, receipt_id, idempotency_key, session_id, record_type, title,
                    summary, citations_json, payload_json, is_mock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    current_client_id(),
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
            conn.execute("BEGIN IMMEDIATE")
            idempotency_key = _scoped_key(idempotency_key)
            existing = conn.execute(
                "SELECT * FROM almanac_reminders WHERE client_id = ? AND idempotency_key = ?", (current_client_id(), idempotency_key)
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

            rec_id = f"rem-{uuid.uuid4().hex}"
            receipt_id = f"MOCK-REM-{uuid.uuid4().hex[:6].upper()}"
            now = self._now()
            conn.execute(
                """
                INSERT INTO almanac_reminders (
                    client_id, id, receipt_id, idempotency_key, session_id, target_date, activity,
                    verdict, yi_summary, ji_summary, conflict_note, payload_json, is_mock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    current_client_id(),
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

    def counts(self) -> dict[str, int]:
        with self._connect() as conn:
            conn.execute("SELECT id,client_id FROM daily_moods LIMIT 0")
            conn.execute("SELECT id,client_id FROM write_audit_log LIMIT 0")
            return {
                table: conn.execute(f"SELECT COUNT(*) FROM {table} WHERE client_id = ?", (current_client_id(),)).fetchone()[0]
                for table in _BUSINESS_TABLES
            }

    def list_all(self) -> dict[str, Any]:
        with self._connect() as conn:
            def rows(table: str, limit: int = -1) -> list[dict[str, Any]]:
                return [_public_row(r) for r in conn.execute(
                    f"SELECT * FROM {table} WHERE client_id = ? ORDER BY created_at DESC LIMIT ?",
                    (current_client_id(), limit),
                )]
            profiles, records, reminders = (rows(table) for table in _BUSINESS_TABLES)
            audits = rows("write_audit_log", limit=50)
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
            row = conn.execute("SELECT * FROM profiles WHERE id = ? AND client_id = ?", (record_id, current_client_id())).fetchone()
            return _public_row(row) if row else None

    def save_mood(
        self,
        *,
        target_date: str,
        mood: str,
        note: str,
        ten_god: str = "",
        profile_label: str = "",
    ) -> dict[str, Any]:
        rec_id = f"mood-{uuid.uuid4().hex}"
        now = self._now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_moods (client_id, id, target_date, mood, note, ten_god, profile_label, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (current_client_id(), rec_id, target_date, mood, note.strip(), ten_god, profile_label, now),
            )
            row = conn.execute("SELECT * FROM daily_moods WHERE id = ? AND client_id = ?", (rec_id, current_client_id())).fetchone()
        return _public_row(row) if row else {"id": rec_id}

    def list_moods(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM daily_moods WHERE client_id = ? ORDER BY target_date DESC, created_at DESC LIMIT ?",
                (current_client_id(), limit),
            ).fetchall()
        return [_public_row(r) for r in rows]

    def delete_mood(self, record_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM daily_moods WHERE id = ? AND client_id = ?", (record_id, current_client_id()))
            return cur.rowcount > 0

    def delete_item(self, table: str, record_id: str) -> bool:
        allowed = {"profiles", "divination_records", "almanac_reminders", "daily_moods"}
        if table not in allowed:
            raise ValueError(f"非法表名：{table}")
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM {table} WHERE id = ? AND client_id = ?", (record_id, current_client_id()))
            return cur.rowcount > 0

    def reset(self) -> None:
        with self._connect() as conn:
            for table in _TABLES:
                conn.execute(f"DELETE FROM {table} WHERE client_id = ?", (current_client_id(),))
