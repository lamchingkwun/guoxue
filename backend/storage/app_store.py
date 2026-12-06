"""Permanent Local/Cloud Application SQLite Store (`data/suanmin_app.sqlite`).

Strictly separated from the course-mandated `mock_test_db.sqlite` (which audits
two-step confirmed mock writes). Supports zero-login per-browser `client_id`
isolation so public multi-visitor deployments never mix users' private profiles,
conversations, bookmarks, or panoramic reports.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


class AppPersistenceStore:
    """Durable SQLite store for V2.0 personal profiles, conversations, and reports."""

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

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _ensure_column(self, conn: sqlite3.Connection, table: str, col: str, ddl: str) -> None:
        cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_profiles (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL DEFAULT 'default',
                    name TEXT NOT NULL,
                    relation_tag TEXT NOT NULL DEFAULT '自己',
                    is_primary INTEGER NOT NULL DEFAULT 0,
                    calendar TEXT NOT NULL DEFAULT 'solar',
                    birth_date TEXT NOT NULL,
                    is_leap_month INTEGER NOT NULL DEFAULT 0,
                    birth_time TEXT,
                    gender TEXT,
                    birth_place TEXT,
                    use_true_solar_time INTEGER NOT NULL DEFAULT 0,
                    late_zi_mode TEXT NOT NULL DEFAULT 'same_day',
                    dst_adjust INTEGER NOT NULL DEFAULT 0,
                    bazi_summary TEXT,
                    astro_summary TEXT,
                    ziwei_summary TEXT,
                    notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_conversations (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL DEFAULT 'default',
                    title TEXT NOT NULL,
                    persona TEXT NOT NULL DEFAULT 'companion',
                    session_summary_json TEXT,
                    updated_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    meta_json TEXT,
                    bookmarked INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_app_messages_conv
                    ON app_messages (conversation_id, created_at);

                CREATE TABLE IF NOT EXISTS generated_reports (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL DEFAULT 'default',
                    report_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    profile_name TEXT NOT NULL,
                    target_year INTEGER,
                    headline TEXT,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            # Non-destructive migration for pre-existing local SQLite databases
            self._ensure_column(conn, "user_profiles", "client_id", "TEXT NOT NULL DEFAULT 'default'")
            self._ensure_column(conn, "app_conversations", "client_id", "TEXT NOT NULL DEFAULT 'default'")
            self._ensure_column(conn, "generated_reports", "client_id", "TEXT NOT NULL DEFAULT 'default'")

    # ------------------------------------------------------------------
    # Profiles (Multi-Profile + Primary Switch + Relation Tags)
    # ------------------------------------------------------------------
    def list_profiles(self, client_id: str = "default") -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM user_profiles WHERE client_id = ? ORDER BY is_primary DESC, updated_at DESC",
                (client_id,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_primary"] = bool(d["is_primary"])
            d["is_leap_month"] = bool(d["is_leap_month"])
            d["use_true_solar_time"] = bool(d["use_true_solar_time"])
            d["dst_adjust"] = bool(d["dst_adjust"])
            out.append(d)
        return out

    def get_profile(self, profile_id: str, client_id: str = "default") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_profiles WHERE id = ? AND client_id = ?",
                (profile_id, client_id),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["is_primary"] = bool(d["is_primary"])
        d["is_leap_month"] = bool(d["is_leap_month"])
        d["use_true_solar_time"] = bool(d["use_true_solar_time"])
        d["dst_adjust"] = bool(d["dst_adjust"])
        return d

    def upsert_profile(self, payload: dict[str, Any], client_id: str = "default") -> dict[str, Any]:
        now = self._now()
        pid = str(payload.get("id") or f"uprof-{uuid.uuid4().hex[:8]}")
        make_primary = bool(payload.get("is_primary", False))

        with self._connect() as conn:
            existing_count = conn.execute(
                "SELECT COUNT(*) FROM user_profiles WHERE client_id = ?",
                (client_id,),
            ).fetchone()[0]
            if existing_count == 0:
                make_primary = True
            if make_primary:
                conn.execute("UPDATE user_profiles SET is_primary = 0 WHERE client_id = ?", (client_id,))

            existing = conn.execute(
                "SELECT created_at FROM user_profiles WHERE id = ? AND client_id = ?",
                (pid, client_id),
            ).fetchone()
            created_at = existing["created_at"] if existing else now

            conn.execute(
                """
                INSERT INTO user_profiles (
                    id, client_id, name, relation_tag, is_primary, calendar, birth_date, is_leap_month,
                    birth_time, gender, birth_place, use_true_solar_time, late_zi_mode, dst_adjust,
                    bazi_summary, astro_summary, ziwei_summary, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    relation_tag = excluded.relation_tag,
                    is_primary = CASE WHEN excluded.is_primary = 1 THEN 1 ELSE user_profiles.is_primary END,
                    calendar = excluded.calendar,
                    birth_date = excluded.birth_date,
                    is_leap_month = excluded.is_leap_month,
                    birth_time = excluded.birth_time,
                    gender = excluded.gender,
                    birth_place = excluded.birth_place,
                    use_true_solar_time = excluded.use_true_solar_time,
                    late_zi_mode = excluded.late_zi_mode,
                    dst_adjust = excluded.dst_adjust,
                    bazi_summary = excluded.bazi_summary,
                    astro_summary = excluded.astro_summary,
                    ziwei_summary = excluded.ziwei_summary,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                WHERE user_profiles.client_id = excluded.client_id
                """,
                (
                    pid,
                    client_id,
                    str(payload.get("name") or "我的命盘").strip()[:40],
                    str(payload.get("relation_tag") or "自己").strip()[:20],
                    1 if make_primary else 0,
                    str(payload.get("calendar") or "solar"),
                    str(payload.get("birth_date") or ""),
                    1 if payload.get("is_leap_month") else 0,
                    payload.get("birth_time") or None,
                    payload.get("gender") or None,
                    payload.get("birth_place") or None,
                    1 if payload.get("use_true_solar_time") else 0,
                    str(payload.get("late_zi_mode") or "same_day"),
                    1 if payload.get("dst_adjust") else 0,
                    payload.get("bazi_summary") or "",
                    payload.get("astro_summary") or "",
                    payload.get("ziwei_summary") or "",
                    str(payload.get("notes") or "")[:300],
                    created_at,
                    now,
                ),
            )
        return self.get_profile(pid, client_id=client_id) or {"id": pid}

    def set_primary_profile(self, profile_id: str, client_id: str = "default") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM user_profiles WHERE id = ? AND client_id = ?",
                (profile_id, client_id),
            ).fetchone()
            if not row:
                return None
            conn.execute("UPDATE user_profiles SET is_primary = 0 WHERE client_id = ?", (client_id,))
            conn.execute(
                "UPDATE user_profiles SET is_primary = 1, updated_at = ? WHERE id = ? AND client_id = ?",
                (self._now(), profile_id, client_id),
            )
        return self.get_profile(profile_id, client_id=client_id)

    def delete_profile(self, profile_id: str, client_id: str = "default") -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT is_primary FROM user_profiles WHERE id = ? AND client_id = ?",
                (profile_id, client_id),
            ).fetchone()
            if not row:
                return False
            was_primary = bool(row["is_primary"])
            conn.execute("DELETE FROM user_profiles WHERE id = ? AND client_id = ?", (profile_id, client_id))
            if was_primary:
                nxt = conn.execute(
                    "SELECT id FROM user_profiles WHERE client_id = ? ORDER BY updated_at DESC LIMIT 1",
                    (client_id,),
                ).fetchone()
                if nxt:
                    conn.execute("UPDATE user_profiles SET is_primary = 1 WHERE id = ?", (nxt["id"],))
            return True

    # ------------------------------------------------------------------
    # Conversations & Messages (Permanent History + Bookmarks)
    # ------------------------------------------------------------------
    def list_conversations(self, limit: int = 30, client_id: str = "default") -> list[dict[str, Any]]:
        with self._connect() as conn:
            convs = conn.execute(
                "SELECT * FROM app_conversations WHERE client_id = ? ORDER BY updated_at DESC LIMIT ?",
                (client_id, limit),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for c in convs:
                msgs = conn.execute(
                    "SELECT * FROM app_messages WHERE conversation_id = ? ORDER BY created_at ASC",
                    (c["id"],),
                ).fetchall()
                msg_list = []
                for m in msgs:
                    meta = json.loads(m["meta_json"]) if m["meta_json"] else {}
                    msg_list.append({
                        "id": m["id"],
                        "role": m["role"],
                        "text": m["content"],
                        "bookmarked": bool(m["bookmarked"]),
                        **meta,
                        "streaming": False,
                    })
                out.append({
                    "id": c["id"],
                    "title": c["title"],
                    "persona": c["persona"] or "companion",
                    "sessionSummary": json.loads(c["session_summary_json"]) if c["session_summary_json"] else None,
                    "updatedAt": c["updated_at"],
                    "messages": msg_list,
                })
        return out

    def save_conversation_snapshot(self, conv: dict[str, Any], client_id: str = "default") -> None:
        cid = str(conv.get("id") or "")
        if not cid:
            return
        now = self._now()
        title = str(conv.get("title") or "新对话")[:80]
        persona = str(conv.get("persona") or "companion")
        summary_json = json.dumps(conv.get("sessionSummary"), ensure_ascii=False) if conv.get("sessionSummary") else None
        messages = conv.get("messages") or []

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT created_at, client_id FROM app_conversations WHERE id = ?",
                (cid,),
            ).fetchone()
            if existing and existing["client_id"] != client_id:
                return
            created_at = existing["created_at"] if existing else now
            conn.execute(
                """
                INSERT INTO app_conversations (id, client_id, title, persona, session_summary_json, updated_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    persona = excluded.persona,
                    session_summary_json = excluded.session_summary_json,
                    updated_at = excluded.updated_at
                """,
                (cid, client_id, title, persona, summary_json, now, created_at),
            )
            conn.execute("DELETE FROM app_messages WHERE conversation_id = ?", (cid,))
            for idx, m in enumerate(messages[-50:]):
                mid = str(m.get("id") or f"msg-{uuid.uuid4().hex[:8]}")
                role = str(m.get("role") or "user")
                text = str(m.get("text") or "")
                bookmarked = 1 if m.get("bookmarked") else 0
                meta = {
                    k: v
                    for k, v in m.items()
                    if k not in {"id", "role", "text", "bookmarked", "streaming"}
                }
                ts = f"{now[:19]}.{idx:06d}Z"
                conn.execute(
                    """
                    INSERT INTO app_messages (id, conversation_id, role, content, meta_json, bookmarked, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (mid, cid, role, text, json.dumps(meta, ensure_ascii=False), bookmarked, ts),
                )

    def delete_conversation(self, conv_id: str, client_id: str = "default") -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM app_conversations WHERE id = ? AND client_id = ?",
                (conv_id, client_id),
            ).fetchone()
            if not row:
                return
            conn.execute("DELETE FROM app_messages WHERE conversation_id = ?", (conv_id,))
            conn.execute("DELETE FROM app_conversations WHERE id = ? AND client_id = ?", (conv_id, client_id))

    def toggle_bookmark(self, msg_id: str, bookmarked: bool, client_id: str = "default") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE app_messages
                SET bookmarked = ?
                WHERE id = ?
                  AND conversation_id IN (SELECT id FROM app_conversations WHERE client_id = ?)
                """,
                (1 if bookmarked else 0, msg_id, client_id),
            )
            return cur.rowcount > 0

    def list_bookmarks(self, limit: int = 40, client_id: str = "default") -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.id, m.conversation_id, m.content, m.created_at, c.title AS conv_title
                FROM app_messages m
                INNER JOIN app_conversations c ON c.id = m.conversation_id
                WHERE m.bookmarked = 1 AND c.client_id = ?
                ORDER BY m.created_at DESC
                LIMIT ?
                """,
                (client_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Generated Panoramic Reports Archive
    # ------------------------------------------------------------------
    def save_report(self, report: dict[str, Any], client_id: str = "default") -> dict[str, Any]:
        rid = str(report.get("id") or f"rep-{uuid.uuid4().hex[:8]}")
        now = self._now()
        stored = {**report, "id": rid, "created_at": now}
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO generated_reports (
                    id, client_id, report_type, title, profile_name, target_year, headline, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid,
                    client_id,
                    str(report.get("report_type") or "panoramic"),
                    str(report.get("title") or "个人命理全景报告"),
                    str(report.get("profile_name") or "我的命盘"),
                    report.get("target_year"),
                    str(report.get("headline") or ""),
                    json.dumps(stored, ensure_ascii=False),
                    now,
                ),
            )
        return stored

    def list_reports(self, limit: int = 30, client_id: str = "default") -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, report_type, title, profile_name, target_year, headline, created_at
                FROM generated_reports
                WHERE client_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (client_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_report(self, report_id: str, client_id: str = "default") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM generated_reports WHERE id = ? AND client_id = ?",
                (report_id, client_id),
            ).fetchone()
        if not row:
            return None
        return json.loads(row["payload_json"])

    def delete_report(self, report_id: str, client_id: str = "default") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM generated_reports WHERE id = ? AND client_id = ?",
                (report_id, client_id),
            )
            return cur.rowcount > 0

    def adopt_legacy_default(self, client_id: str) -> int:
        """For single-user localhost dev: adopt pre-isolation 'default' records into the browser's client_id."""
        if not client_id or client_id == "default":
            return 0
        moved = 0
        with self._connect() as conn:
            has_primary = conn.execute(
                "SELECT COUNT(*) FROM user_profiles WHERE client_id = ? AND is_primary = 1",
                (client_id,),
            ).fetchone()[0]
            legacy_profiles = conn.execute(
                "SELECT id FROM user_profiles WHERE client_id = 'default'"
            ).fetchall()
            if legacy_profiles:
                if has_primary:
                    conn.execute("UPDATE user_profiles SET is_primary = 0 WHERE client_id = 'default'")
                cur = conn.execute(
                    "UPDATE user_profiles SET client_id = ? WHERE client_id = 'default'",
                    (client_id,),
                )
                moved += cur.rowcount
            cur_c = conn.execute(
                "UPDATE app_conversations SET client_id = ? WHERE client_id = 'default'",
                (client_id,),
            )
            moved += cur_c.rowcount
            cur_r = conn.execute(
                "UPDATE generated_reports SET client_id = ? WHERE client_id = 'default'",
                (client_id,),
            )
            moved += cur_r.rowcount
        return moved

    # ------------------------------------------------------------------
    # Full JSON Backup Export & Import
    # ------------------------------------------------------------------
    def export_backup(self, client_id: str = "default") -> dict[str, Any]:
        with self._connect() as conn:
            reports_full = [
                json.loads(r["payload_json"])
                for r in conn.execute(
                    "SELECT payload_json FROM generated_reports WHERE client_id = ? ORDER BY created_at DESC",
                    (client_id,),
                ).fetchall()
            ]
        return {
            "schema": "suanmin_v2_backup",
            "exported_at": self._now(),
            "profiles": self.list_profiles(client_id=client_id),
            "conversations": self.list_conversations(limit=50, client_id=client_id),
            "reports": reports_full,
        }

    def import_backup(self, data: dict[str, Any], client_id: str = "default") -> dict[str, int]:
        if not isinstance(data, dict) or data.get("schema") != "suanmin_v2_backup":
            raise ValueError("备份文件格式不正确（仅支持本应用导出的 JSON 备份）。")
        p_cnt = c_cnt = r_cnt = 0
        for p in data.get("profiles") or []:
            if isinstance(p, dict) and p.get("birth_date"):
                self.upsert_profile(p, client_id=client_id)
                p_cnt += 1
        for c in data.get("conversations") or []:
            if isinstance(c, dict) and c.get("id"):
                self.save_conversation_snapshot(c, client_id=client_id)
                c_cnt += 1
        for r in data.get("reports") or []:
            if isinstance(r, dict) and r.get("title"):
                rid = r.get("id")
                if not (rid and self.get_report(str(rid), client_id=client_id)):
                    self.save_report(r, client_id=client_id)
                    r_cnt += 1
        return {"profiles": p_cnt, "conversations": c_cnt, "reports": r_cnt}
