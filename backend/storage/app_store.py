"""Per-browser storage for profiles, conversations, bookmarks and reports.

Visitor IDs separate namespaces. Account authentication belongs to the deployment.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator


class AppPersistenceStore:
    """Durable SQLite store for V2.0 personal profiles, conversations, and reports."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(
        self, shared: sqlite3.Connection | None = None, *, write: bool = False, mood_db: Path | None = None
    ) -> Iterator[sqlite3.Connection]:
        if shared is not None:
            yield shared
            return
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            if mood_db is not None:
                conn.execute("ATTACH DATABASE ? AS journal", (str(mood_db),))
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def check_storage(self) -> None:
        with self._connect() as conn:
            for table in ("user_profiles", "app_conversations", "app_messages", "generated_reports", "shared_cards"):
                conn.execute(f"SELECT client_id, id FROM {table} LIMIT 0")
            conn.execute("SELECT key_hash,version FROM encrypted_vaults LIMIT 0")
            conn.execute("SELECT day,reserved FROM online_turn_budget LIMIT 0")

    def _init_schema(self) -> None:
        # All renames, copies and index recreation commit together, including on
        # upgrades from databases where no table had a client_id column.
        schema = """
        CREATE TABLE IF NOT EXISTS user_profiles (
            id TEXT NOT NULL,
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
            updated_at TEXT NOT NULL,
            PRIMARY KEY (client_id, id)
        );

        CREATE TABLE IF NOT EXISTS app_conversations (
            id TEXT NOT NULL,
            client_id TEXT NOT NULL DEFAULT 'default',
            title TEXT NOT NULL,
            persona TEXT NOT NULL DEFAULT 'companion',
            session_summary_json TEXT,
            updated_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (client_id, id)
        );

        CREATE TABLE IF NOT EXISTS app_messages (
            id TEXT NOT NULL,
            client_id TEXT NOT NULL DEFAULT 'default',
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            meta_json TEXT,
            bookmarked INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            PRIMARY KEY (client_id, id)
        );

        CREATE TABLE IF NOT EXISTS generated_reports (
            id TEXT NOT NULL,
            client_id TEXT NOT NULL DEFAULT 'default',
            report_type TEXT NOT NULL,
            title TEXT NOT NULL,
            profile_name TEXT NOT NULL,
            target_year INTEGER,
            headline TEXT,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (client_id, id)
        );

        CREATE TABLE IF NOT EXISTS shared_cards (
            id TEXT PRIMARY KEY,
            client_id TEXT NOT NULL,
            element TEXT NOT NULL CHECK(element IN ('木', '火', '土', '金', '水')),
            topic TEXT NOT NULL CHECK(topic IN ('day', 'study')),
            expires_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_shared_expiry ON shared_cards (expires_at);

        CREATE TABLE IF NOT EXISTS encrypted_vaults (
            key_hash TEXT PRIMARY KEY,
            version INTEGER NOT NULL,
            vault_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS online_turn_budget (
            day TEXT PRIMARY KEY,
            reserved INTEGER NOT NULL
        );
        """
        owned = ("user_profiles", "app_conversations", "app_messages", "generated_reports")
        with self._connect(write=True) as conn:
            legacy = {}
            for table in owned:
                columns = conn.execute(f"PRAGMA table_info({table})").fetchall()
                if columns and not any(col["name"] == "client_id" and col["pk"] for col in columns):
                    legacy[table] = {col["name"] for col in columns}
                    conn.execute(f"ALTER TABLE {table} RENAME TO {table}_legacy")
            # executescript() would commit before migration is complete.
            for statement in schema.split(";"):
                if statement.strip():
                    conn.execute(statement)
            for table, previous in legacy.items():
                target = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
                fields = [name for name in target if name in previous]
                expressions = [f"old.{name}" for name in fields]
                if table == "app_messages" and "client_id" not in previous:
                    fields.append("client_id")
                    expressions.append(
                        "COALESCE((SELECT client_id FROM app_conversations WHERE id=old.conversation_id),'default')"
                    )
                conn.execute(
                    f"INSERT INTO {table} ({','.join(fields)}) "
                    f"SELECT {','.join(expressions)} FROM {table}_legacy AS old"
                )
                conn.execute(f"DROP TABLE {table}_legacy")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_owner ON app_messages(client_id,conversation_id,created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_profiles_owner ON user_profiles(client_id,is_primary,updated_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chats_owner ON app_conversations(client_id,updated_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_owner ON generated_reports(client_id,created_at)")

    def reserve_online_turn(self, limit: int) -> bool:
        """Charge each admitted online turn once, across workers and process restarts."""
        day = self._now()[:10]
        with self._connect(write=True) as conn:
            conn.execute("DELETE FROM online_turn_budget WHERE day < ?", (day,))
            result = conn.execute(
                """INSERT INTO online_turn_budget(day,reserved) VALUES(?,1)
                   ON CONFLICT(day) DO UPDATE SET reserved=reserved+1 WHERE reserved < ?""",
                (day, limit),
            )
            return result.rowcount > 0

    def create_share(self, client_id: str, element: str, topic: str) -> dict[str, str]:
        share_id = secrets.token_urlsafe(24)
        now = self._now()
        expires = (datetime.fromisoformat(now) + timedelta(days=7)).isoformat()
        with self._connect() as conn:
            conn.execute("DELETE FROM shared_cards WHERE expires_at <= ?", (now,))
            conn.execute(
                "INSERT INTO shared_cards(id,client_id,element,topic,expires_at) VALUES(?,?,?,?,?)",
                (share_id, client_id, element, topic, expires),
            )
        return {"id": share_id, "expires_at": expires}

    def get_share(self, share_id: str) -> dict[str, str] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT element, topic FROM shared_cards WHERE id = ? AND expires_at > ?",
                (share_id, self._now()),
            ).fetchone()
        return dict(row) if row else None

    def revoke_share(self, client_id: str, share_id: str) -> bool:
        with self._connect() as conn:
            return conn.execute(
                "DELETE FROM shared_cards WHERE id = ? AND client_id = ?", (share_id, client_id)
            ).rowcount > 0

    def get_vault(self, key_hash: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT version,vault_json,updated_at FROM encrypted_vaults WHERE key_hash=?", (key_hash,)
            ).fetchone()
        if not row:
            return None
        return {"version": row["version"], "updated_at": row["updated_at"], "vault": json.loads(row["vault_json"])}

    def update_vault(self, key_hash: str, version: int, vault: dict[str, str] | None) -> dict[str, Any] | None:
        """Compare and swap in one SQLite transaction. A missing match means a stale version."""
        now = self._now()
        with self._connect() as conn:
            if vault is None:
                result = conn.execute("DELETE FROM encrypted_vaults WHERE key_hash=? AND version=?", (key_hash, version))
                return {"ok": True} if result.rowcount else None
            encoded = json.dumps(vault, separators=(",", ":"))
            if version == 0:
                result = conn.execute(
                    "INSERT INTO encrypted_vaults VALUES(?,1,?,?) ON CONFLICT(key_hash) DO NOTHING",
                    (key_hash, encoded, now),
                )
            else:
                result = conn.execute(
                    "UPDATE encrypted_vaults SET version=version+1,vault_json=?,updated_at=? WHERE key_hash=? AND version=?",
                    (encoded, now, key_hash, version),
                )
            return {"version": version + 1, "updated_at": now} if result.rowcount else None

    # ------------------------------------------------------------------
    # Profiles (Multi-Profile + Primary Switch + Relation Tags)
    # ------------------------------------------------------------------
    def list_profiles(
        self, client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        with self._connect(_conn) as conn:
            rows = conn.execute(
                "SELECT * FROM user_profiles WHERE client_id = ? ORDER BY is_primary DESC, updated_at DESC",
                (client_id,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d.pop("client_id", None)
            d["is_primary"] = bool(d["is_primary"])
            d["is_leap_month"] = bool(d["is_leap_month"])
            d["use_true_solar_time"] = bool(d["use_true_solar_time"])
            d["dst_adjust"] = bool(d["dst_adjust"])
            out.append(d)
        return out

    def get_profile(
        self, profile_id: str, client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        with self._connect(_conn) as conn:
            row = conn.execute(
                "SELECT * FROM user_profiles WHERE id = ? AND client_id = ?",
                (profile_id, client_id),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d.pop("client_id", None)
        d["is_primary"] = bool(d["is_primary"])
        d["is_leap_month"] = bool(d["is_leap_month"])
        d["use_true_solar_time"] = bool(d["use_true_solar_time"])
        d["dst_adjust"] = bool(d["dst_adjust"])
        return d

    def upsert_profile(
        self, payload: dict[str, Any], client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = self._now()
        pid = str(payload.get("id") or f"uprof-{uuid.uuid4().hex}")
        make_primary = bool(payload.get("is_primary", False))

        with self._connect(_conn, write=True) as conn:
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
            created_at = existing["created_at"] if existing else (payload.get("created_at") or now)

            conn.execute(
                """
                INSERT INTO user_profiles (
                    id, client_id, name, relation_tag, is_primary, calendar, birth_date, is_leap_month,
                    birth_time, gender, birth_place, use_true_solar_time, late_zi_mode, dst_adjust,
                    bazi_summary, astro_summary, ziwei_summary, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(client_id, id) DO UPDATE SET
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
                    (payload.get("updated_at") or now) if _conn is not None else now,
                ),
            )
            return self.get_profile(pid, client_id=client_id, _conn=conn) or {"id": pid}

    def set_primary_profile(self, profile_id: str, client_id: str = "default") -> dict[str, Any] | None:
        with self._connect(write=True) as conn:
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
        with self._connect(write=True) as conn:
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
                    conn.execute("UPDATE user_profiles SET is_primary = 1 WHERE id = ? AND client_id = ?", (nxt["id"], client_id))
            return True

    # ------------------------------------------------------------------
    # Conversations & Messages (Permanent History + Bookmarks)
    # ------------------------------------------------------------------
    def list_conversations(
        self, limit: int = 30, client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        with self._connect(_conn) as conn:
            convs = conn.execute(
                "SELECT * FROM app_conversations WHERE client_id = ? ORDER BY updated_at DESC LIMIT ?",
                (client_id, limit),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for c in convs:
                msgs = conn.execute(
                    "SELECT * FROM app_messages WHERE conversation_id = ? AND client_id = ? ORDER BY created_at ASC",
                    (c["id"], client_id),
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
                    "createdAt": c["created_at"],
                    "messages": msg_list,
                })
        return out

    def save_conversation_snapshot(
        self, conv: dict[str, Any], client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> None:
        cid = str(conv.get("id") or "")
        if not cid:
            raise ValueError("缺少会话编号。")
        now = self._now()
        title = str(conv.get("title") or "新对话")[:80]
        persona = str(conv.get("persona") or "companion")
        summary_json = json.dumps(conv.get("sessionSummary"), ensure_ascii=False) if conv.get("sessionSummary") else None
        messages = conv.get("messages") or []

        with self._connect(_conn, write=True) as conn:
            existing = conn.execute(
                "SELECT created_at FROM app_conversations WHERE id = ? AND client_id = ?",
                (cid, client_id),
            ).fetchone()
            created_at = existing["created_at"] if existing else (conv.get("createdAt") or now)
            if _conn is not None and isinstance(conv.get("updatedAt"), str):
                now = conv["updatedAt"]
            conn.execute(
                """
                INSERT INTO app_conversations (id, client_id, title, persona, session_summary_json, updated_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(client_id, id) DO UPDATE SET
                    title = excluded.title,
                    persona = excluded.persona,
                    session_summary_json = excluded.session_summary_json,
                    updated_at = excluded.updated_at
                """,
                (cid, client_id, title, persona, summary_json, now, created_at),
            )
            conn.execute("DELETE FROM app_messages WHERE conversation_id = ? AND client_id = ?", (cid, client_id))
            for idx, m in enumerate(messages):
                mid = str(m.get("id") or f"msg-{uuid.uuid4().hex}")
                role = str(m.get("role") or "user")
                text = str(m.get("text") or "")
                bookmarked = 1 if m.get("bookmarked") else 0
                meta = {
                    k: v
                    for k, v in m.items()
                    if k not in {"id", "role", "text", "bookmarked", "streaming", "pendingActions", "executedActions", "confirmation_token"}
                }
                ts = f"{now[:19]}.{idx:06d}Z"
                conn.execute(
                    """
                    INSERT INTO app_messages (client_id, id, conversation_id, role, content, meta_json, bookmarked, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (client_id, mid, cid, role, text, json.dumps(meta, ensure_ascii=False), bookmarked, ts),
                )

    def delete_conversation(self, conv_id: str, client_id: str = "default") -> None:
        with self._connect(write=True) as conn:
            row = conn.execute(
                "SELECT id FROM app_conversations WHERE id = ? AND client_id = ?",
                (conv_id, client_id),
            ).fetchone()
            if not row:
                return
            conn.execute("DELETE FROM app_messages WHERE conversation_id = ? AND client_id = ?", (conv_id, client_id))
            conn.execute("DELETE FROM app_conversations WHERE id = ? AND client_id = ?", (conv_id, client_id))

    def toggle_bookmark(self, msg_id: str, bookmarked: bool, client_id: str = "default") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE app_messages
                SET bookmarked = ?
                WHERE id = ?
                  AND client_id = ?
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
                INNER JOIN app_conversations c ON c.id = m.conversation_id AND c.client_id = m.client_id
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
    def save_report(
        self, report: dict[str, Any], client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        rid = str(report.get("id") or f"rep-{uuid.uuid4().hex}")
        now = report.get("created_at") or self._now()
        stored = {**report, "id": rid, "created_at": now}
        with self._connect(_conn, write=True) as conn:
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

    def list_reports(self, limit: int = -1, client_id: str = "default") -> list[dict[str, Any]]:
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

    def get_report(
        self, report_id: str, client_id: str = "default", *, _conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        with self._connect(_conn) as conn:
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
        with self._connect(write=True) as conn:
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
            conn.execute("UPDATE app_messages SET client_id = ? WHERE client_id = 'default'", (client_id,))
            cur_r = conn.execute(
                "UPDATE generated_reports SET client_id = ? WHERE client_id = 'default'",
                (client_id,),
            )
            moved += cur_r.rowcount
        return moved

    # ------------------------------------------------------------------
    # Full JSON Backup Export & Import
    # ------------------------------------------------------------------
    def clear_personal_records(self, client_id: str, mood_db: Path) -> None:
        """Delete only the requesting workspace, including its published links, in one transaction."""
        with self._connect(write=True, mood_db=mood_db) as conn:
            for table in ("app_messages", "app_conversations", "generated_reports", "user_profiles", "shared_cards",
                          "journal.daily_moods", "journal.profiles", "journal.divination_records",
                          "journal.almanac_reminders", "journal.write_audit_log"):
                conn.execute(f"DELETE FROM {table} WHERE client_id=?", (client_id,))

    def export_backup(self, client_id: str = "default", *, mood_db: Path | None = None) -> dict[str, Any]:
        with self._connect(mood_db=mood_db) as conn:
            reports_full = [
                json.loads(r["payload_json"])
                for r in conn.execute(
                    "SELECT payload_json FROM generated_reports WHERE client_id = ? ORDER BY created_at DESC",
                    (client_id,),
                ).fetchall()
            ]
            moods = []
            if mood_db is not None:
                moods = [dict(row) for row in conn.execute(
                    """SELECT id, target_date, mood, note, ten_god, profile_label, created_at
                       FROM journal.daily_moods WHERE client_id=? ORDER BY target_date DESC, created_at DESC""",
                    (client_id,),
                )]
            return {
                "schema": "suanmin_v2_backup",
                "exported_at": self._now(),
                "profiles": self.list_profiles(client_id=client_id, _conn=conn),
                "conversations": self.list_conversations(limit=-1, client_id=client_id, _conn=conn),
                "reports": reports_full,
                "moods": moods,
            }

    def import_backup(
        self, data: dict[str, Any], client_id: str = "default", *, mood_db: Path | None = None
    ) -> dict[str, int]:
        from backend.storage.backup import validate_backup

        data = validate_backup(data)
        if data["moods"] and mood_db is None:
            raise ValueError("缺少心情记录库，未导入。")
        added = 0
        try:
            with self._connect(write=True, mood_db=mood_db) as conn:
                for mood in data["moods"]:
                    conn.execute(
                        """INSERT INTO journal.daily_moods
                           (client_id, id, target_date, mood, note, ten_god, profile_label, created_at)
                           VALUES(?,?,?,?,?,?,?,?)
                           ON CONFLICT(client_id,id) DO UPDATE SET target_date=excluded.target_date,
                           mood=excluded.mood,note=excluded.note,ten_god=excluded.ten_god,
                           profile_label=excluded.profile_label,created_at=excluded.created_at""",
                        (client_id, mood["id"], mood["target_date"], mood["mood"], mood.get("note", ""),
                         mood.get("ten_god"), mood.get("profile_label"), mood.get("created_at") or self._now()),
                    )
                for profile in data["profiles"]:
                    self.upsert_profile(profile, client_id=client_id, _conn=conn)
                for chat in data["conversations"]:
                    self.save_conversation_snapshot(chat, client_id=client_id, _conn=conn)
                for report in data["reports"]:
                    if not self.get_report(report["id"], client_id=client_id, _conn=conn):
                        self.save_report(report, client_id=client_id, _conn=conn)
                        added += 1
        except sqlite3.IntegrityError as exc:
            raise ValueError("备份记录冲突，未写入任何数据。") from exc
        return {
            "profiles": len(data["profiles"]), "conversations": len(data["conversations"]),
            "reports": added, "moods": len(data["moods"]),
        }
