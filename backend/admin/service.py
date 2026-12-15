"""Admin Operational Analytics, Trace Inspector, DB Governance & Eval Aggregator.

Zero external dependencies: reads real project telemetry directly from:
- `logs/trace_log.jsonl` (TraceLogger)
- `data/suanmin_app.sqlite` (AppPersistenceStore)
- `data/mock_test_db.sqlite` (MockTestDB + write_audit_log)
- optional local evaluation summary JSON when present
- `HybridKnowledgeBase` & `ProviderStore`
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

TOOL_LABEL_CN = {
    "calc_bazi": "八字四柱排盘",
    "calc_astrology": "西洋占星排盘",
    "calc_bazi_fortune": "八字大运流年",
    "calc_astro_fortune": "西洋占星行运",
    "query_almanac": "黄历宜忌择日",
    "draw_tarot": "塔罗牌阵与对应桥",
    "search_knowledge": "混合典籍检索",
    "mock_save_profile": "写入·保存命盘",
    "mock_save_divination": "写入·保存占卜",
    "mock_save_almanac_reminder": "写入·择日提醒",
}


class AdminAnalyticsService:
    """Aggregates live operational metrics, Langfuse-style traces, DB tables & eval benchmarks."""

    def __init__(
        self,
        *,
        project_root: Path,
        trace_log_path: Path,
        app_db_path: Path,
        mock_db_path: Path,
        started_at: float | None = None,
    ) -> None:
        self.project_root = Path(project_root)
        self.trace_log_path = Path(trace_log_path)
        self.app_db_path = Path(app_db_path)
        self.mock_db_path = Path(mock_db_path)
        self.started_at = started_at or time.time()
        self._trace_cache_mtime: float = -1.0
        self._trace_cache_rows: list[dict[str, Any]] = []

    def _load_traces(self) -> list[dict[str, Any]]:
        """Load JSONL trace records with mtime-based in-memory caching."""
        if not self.trace_log_path.exists():
            return []
        try:
            mtime = self.trace_log_path.stat().st_mtime
        except OSError:
            return []
        if mtime == self._trace_cache_mtime:
            return self._trace_cache_rows

        rows: list[dict[str, Any]] = []
        try:
            with self.trace_log_path.open("r", encoding="utf-8", errors="ignore") as f:
                for idx, line in enumerate(f, start=1):
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        obj = json.loads(s)
                        if isinstance(obj, dict):
                            obj.setdefault("_line", idx)
                            rows.append(obj)
                    except json.JSONDecodeError:
                        continue
        except OSError:
            return []

        self._trace_cache_mtime = mtime
        self._trace_cache_rows = rows
        return rows

    @staticmethod
    def _percentile(values: list[float], pct: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        k = int(round((len(ordered) - 1) * pct))
        return round(float(ordered[max(0, min(len(ordered) - 1, k))]), 1)

    @staticmethod
    def _has_tool_error(trace: dict[str, Any]) -> bool:
        return any(bool(tc.get("is_error") or tc.get("timed_out")) for tc in (trace.get("tool_calls") or []))

    def _sqlite_stats(self) -> dict[str, Any]:
        app_stats = {
            "visitors": 0,
            "profiles": 0,
            "conversations": 0,
            "messages": 0,
            "bookmarks": 0,
            "reports": 0,
            "size_kb": round(self.app_db_path.stat().st_size / 1024, 1) if self.app_db_path.exists() else 0.0,
        }
        if self.app_db_path.exists():
            try:
                conn = sqlite3.connect(str(self.app_db_path), timeout=5.0)
                cur = conn.cursor()
                app_stats["profiles"] = cur.execute("SELECT COUNT(*) FROM user_profiles").fetchone()[0]
                app_stats["conversations"] = cur.execute("SELECT COUNT(*) FROM app_conversations").fetchone()[0]
                app_stats["messages"] = cur.execute("SELECT COUNT(*) FROM app_messages").fetchone()[0]
                app_stats["bookmarks"] = cur.execute("SELECT COUNT(*) FROM app_messages WHERE bookmarked = 1").fetchone()[0]
                app_stats["reports"] = cur.execute("SELECT COUNT(*) FROM generated_reports").fetchone()[0]
                v_set = set()
                for tbl in ("user_profiles", "app_conversations", "generated_reports"):
                    try:
                        for (cid,) in cur.execute(f"SELECT DISTINCT client_id FROM {tbl}").fetchall():
                            if cid:
                                v_set.add(cid)
                    except sqlite3.OperationalError:
                        pass
                app_stats["visitors"] = len(v_set)
                conn.close()
            except sqlite3.Error:
                pass

        mock_stats = {
            "profiles": 0,
            "divination_records": 0,
            "almanac_reminders": 0,
            "write_audit_log": 0,
            "daily_moods": 0,
            "size_kb": round(self.mock_db_path.stat().st_size / 1024, 1) if self.mock_db_path.exists() else 0.0,
        }
        if self.mock_db_path.exists():
            try:
                conn = sqlite3.connect(str(self.mock_db_path), timeout=5.0)
                cur = conn.cursor()
                for tbl in ("profiles", "divination_records", "almanac_reminders", "write_audit_log", "daily_moods"):
                    try:
                        mock_stats[tbl] = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                    except sqlite3.OperationalError:
                        pass
                conn.close()
            except sqlite3.Error:
                pass

        return {"app_db": app_stats, "mock_db": mock_stats}

    def get_overview(
        self,
        *,
        settings: Any,
        kb: Any,
        provider_store: Any,
        active_session_count: int = 0,
    ) -> dict[str, Any]:
        traces = self._load_traces()
        now_utc = datetime.now(timezone.utc)
        cutoff_24h = (now_utc - timedelta(hours=24)).isoformat()

        total_turns = len(traces)
        turns_24h = 0
        blocked_turns = 0
        insufficient_turns = 0
        tool_degraded_turns = 0
        total_prompt = 0
        total_completion = 0
        total_tokens = 0
        total_cost = 0.0
        durations: list[float] = []
        sessions_seen: set[str] = set()

        daily_buckets: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"date": "", "turns": 0, "errors": 0, "blocked": 0, "tokens": 0, "dur_sum": 0.0}
        )
        tool_stats: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"tool_name": "", "calls": 0, "errors": 0, "dur_sum": 0.0}
        )
        block_reasons: Counter[str] = Counter()
        mode_counts: Counter[str] = Counter()

        for tr in traces:
            ts = str(tr.get("timestamp") or "")
            if ts >= cutoff_24h:
                turns_24h += 1
            if tr.get("session_id"):
                sessions_seen.add(str(tr["session_id"]))
            mode_counts[str(tr.get("run_mode") or "full_agent")] += 1

            is_blk = bool(tr.get("blocked"))
            is_ins = bool(tr.get("insufficient_evidence"))
            is_err = self._has_tool_error(tr)
            if is_blk:
                blocked_turns += 1
                reason = str(tr.get("block_reason") or "安全护栏拦截")[:48]
                block_reasons[reason] += 1
            if is_ins:
                insufficient_turns += 1
            if is_err:
                tool_degraded_turns += 1

            dur = float(tr.get("duration_ms") or 0.0)
            durations.append(dur)

            usage = tr.get("usage") or {}
            pt = int(usage.get("prompt_tokens") or 0)
            ct = int(usage.get("completion_tokens") or 0)
            tt = int(usage.get("total_tokens") or (pt + ct))
            cost = float(usage.get("estimated_cost_usd") or 0.0)
            total_prompt += pt
            total_completion += ct
            total_tokens += tt
            total_cost += cost

            day_key = ts[:10] if len(ts) >= 10 else "unknown"
            b = daily_buckets[day_key]
            b["date"] = day_key
            b["turns"] += 1
            if is_err:
                b["errors"] += 1
            if is_blk:
                b["blocked"] += 1
            b["tokens"] += tt
            b["dur_sum"] += dur

            for tc in tr.get("tool_calls") or []:
                tname = str(tc.get("tool_name") or "unknown")
                ts_rec = tool_stats[tname]
                ts_rec["tool_name"] = tname
                ts_rec["calls"] += 1
                if tc.get("is_error") or tc.get("timed_out"):
                    ts_rec["errors"] += 1
                ts_rec["dur_sum"] += float(tc.get("duration_ms") or 0.0)

        daily_series = []
        for dk in sorted(daily_buckets.keys())[-10:]:
            b = daily_buckets[dk]
            daily_series.append({
                "date": b["date"],
                "turns": b["turns"],
                "errors": b["errors"],
                "blocked": b["blocked"],
                "tokens": b["tokens"],
                "avg_ms": round(b["dur_sum"] / max(1, b["turns"]), 1),
            })

        tool_breakdown = []
        total_tool_calls = 0
        total_tool_errors = 0
        for rec in sorted(tool_stats.values(), key=lambda x: x["calls"], reverse=True):
            total_tool_calls += rec["calls"]
            total_tool_errors += rec["errors"]
            tool_breakdown.append({
                "tool_name": rec["tool_name"],
                "label": TOOL_LABEL_CN.get(rec["tool_name"], rec["tool_name"]),
                "calls": rec["calls"],
                "errors": rec["errors"],
                "success_rate": round(100.0 * (rec["calls"] - rec["errors"]) / max(1, rec["calls"]), 1),
                "avg_ms": round(rec["dur_sum"] / max(1, rec["calls"]), 1),
            })

        kb_stats = kb.stats() if kb else {}
        kb_total_chunks = sum(int(v) for v in kb_stats.values()) if isinstance(kb_stats, dict) else 0
        db_info = self._sqlite_stats()
        trace_size_kb = (
            round(self.trace_log_path.stat().st_size / 1024, 1) if self.trace_log_path.exists() else 0.0
        )

        return {
            "kpis": {
                "total_turns": total_turns,
                "turns_24h": turns_24h,
                "unique_sessions": len(sessions_seen),
                "active_ram_sessions": active_session_count,
                "total_tokens": total_tokens,
                "prompt_tokens": total_prompt,
                "completion_tokens": total_completion,
                "estimated_cost_usd": round(total_cost, 4),
                "avg_duration_ms": round(sum(durations) / max(1, len(durations)), 1) if durations else 0.0,
                "p50_duration_ms": self._percentile(durations, 0.50),
                "p95_duration_ms": self._percentile(durations, 0.95),
                "tool_calls_total": total_tool_calls,
                "tool_success_rate": round(
                    100.0 * (total_tool_calls - total_tool_errors) / max(1, total_tool_calls), 1
                ) if total_tool_calls else 100.0,
                "tool_degraded_turns": tool_degraded_turns,
                "blocked_turns": blocked_turns,
                "insufficient_turns": insufficient_turns,
            },
            "daily_series": daily_series,
            "tool_breakdown": tool_breakdown,
            "block_reasons": [{"reason": r, "count": c} for r, c in block_reasons.most_common(8)],
            "mode_counts": dict(mode_counts),
            "storage": {
                **db_info,
                "trace_log_kb": trace_size_kb,
            },
            "knowledge": {
                "system_chunks": kb_stats,
                "total_chunks": kb_total_chunks,
            },
            "runtime": {
                "is_cloud": settings.public,
                "llm_source": settings.llm_source,
                "llm_model": settings.llm_model,
                "llm_base_url": settings.llm_base_url,
                "llm_max_tokens": settings.llm_max_tokens,
                "llm_timeout_seconds": settings.llm_timeout_seconds,
                "provider_count": len(provider_store.list_public()) if provider_store else 0,
                "uptime_sec": int(time.time() - self.started_at),
            },
        }

    def list_traces(
        self,
        *,
        status: str = "all",
        query: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        traces = list(reversed(self._load_traces()))
        q = (query or "").strip().lower()

        filtered: list[dict[str, Any]] = []
        for tr in traces:
            is_err = self._has_tool_error(tr)
            is_blk = bool(tr.get("blocked"))
            is_ins = bool(tr.get("insufficient_evidence"))
            dur = float(tr.get("duration_ms") or 0.0)

            if status == "error" and not is_err:
                continue
            elif status == "blocked" and not is_blk:
                continue
            elif status == "insufficient" and not is_ins:
                continue
            elif status == "slow" and dur < 10000.0:
                continue

            if q:
                hay = " ".join([
                    str(tr.get("user_input") or ""),
                    str(tr.get("reply_preview") or ""),
                    str(tr.get("session_id") or ""),
                    str(tr.get("block_reason") or ""),
                    " ".join(str(c) for c in (tr.get("citation_ids") or [])),
                ]).lower()
                if q not in hay:
                    continue

            filtered.append({
                "turn_id": tr.get("turn_id") or f"line-{tr.get('_line')}",
                "timestamp": tr.get("timestamp") or "",
                "session_id": tr.get("session_id") or "",
                "run_mode": tr.get("run_mode") or "full_agent",
                "user_input": tr.get("user_input") or "",
                "reply_preview": tr.get("reply_preview") or "",
                "duration_ms": round(dur, 1),
                "blocked": is_blk,
                "block_reason": tr.get("block_reason") or "",
                "insufficient_evidence": is_ins,
                "has_tool_error": is_err,
                "timed_out": bool(tr.get("timed_out")),
                "usage": tr.get("usage") or {},
                "steps": tr.get("steps") or [],
                "tool_calls": [
                    {
                        **tc,
                        "label": TOOL_LABEL_CN.get(str(tc.get("tool_name") or ""), str(tc.get("tool_name") or "")),
                    }
                    for tc in (tr.get("tool_calls") or [])
                ],
                "citation_ids": tr.get("citation_ids") or [],
                "verification": tr.get("verification") or {},
                "warnings": tr.get("warnings") or [],
            })

        lim = max(1, min(200, int(limit)))
        off = max(0, int(offset))
        return {
            "total": len(filtered),
            "limit": lim,
            "offset": off,
            "items": filtered[off : off + lim],
        }

    def list_database_table(self, *, table: str, limit: int = 80) -> dict[str, Any]:
        lim = max(1, min(200, int(limit)))
        allowed_app = {"user_profiles", "app_conversations", "generated_reports"}
        allowed_mock = {"write_audit_log", "profiles", "divination_records", "almanac_reminders", "daily_moods"}

        if table in allowed_app:
            if not self.app_db_path.exists():
                return {"table": table, "db": "app", "rows": [], "total": 0}
            conn = sqlite3.connect(str(self.app_db_path), timeout=5.0)
            conn.row_factory = sqlite3.Row
            try:
                if table == "user_profiles":
                    total = conn.execute("SELECT COUNT(*) FROM user_profiles").fetchone()[0]
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            """
                            SELECT id, client_id, name, relation_tag, is_primary, calendar,
                                   birth_date, birth_time, gender, birth_place,
                                   bazi_summary, astro_summary, ziwei_summary, created_at, updated_at
                            FROM user_profiles ORDER BY updated_at DESC LIMIT ?
                            """,
                            (lim,),
                        ).fetchall()
                    ]
                elif table == "app_conversations":
                    total = conn.execute("SELECT COUNT(*) FROM app_conversations").fetchone()[0]
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            """
                            SELECT c.id, c.client_id, c.title, c.persona, c.created_at, c.updated_at,
                                   (SELECT COUNT(*) FROM app_messages m WHERE m.conversation_id = c.id
                                    AND m.client_id = c.client_id) AS msg_count
                            FROM app_conversations c ORDER BY c.updated_at DESC LIMIT ?
                            """,
                            (lim,),
                        ).fetchall()
                    ]
                else:
                    total = conn.execute("SELECT COUNT(*) FROM generated_reports").fetchone()[0]
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            """
                            SELECT id, client_id, report_type, title, profile_name, target_year, headline, created_at
                            FROM generated_reports ORDER BY created_at DESC LIMIT ?
                            """,
                            (lim,),
                        ).fetchall()
                    ]
                return {"table": table, "db": "app", "total": total, "rows": rows}
            finally:
                conn.close()

        if table in allowed_mock:
            if not self.mock_db_path.exists():
                return {"table": table, "db": "mock", "rows": [], "total": 0}
            conn = sqlite3.connect(str(self.mock_db_path), timeout=5.0)
            conn.row_factory = sqlite3.Row
            try:
                total = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if table == "write_audit_log":
                    sql = "SELECT id, session_id, action_id, tool_name, status, reason, created_at FROM write_audit_log ORDER BY created_at DESC LIMIT ?"
                elif table == "profiles":
                    sql = "SELECT id, receipt_id, session_id, label, calendar, birth_date, birth_time, gender, birth_place, bazi_summary, created_at FROM profiles ORDER BY created_at DESC LIMIT ?"
                elif table == "divination_records":
                    sql = "SELECT id, receipt_id, session_id, record_type, title, summary, created_at FROM divination_records ORDER BY created_at DESC LIMIT ?"
                elif table == "almanac_reminders":
                    sql = "SELECT id, receipt_id, session_id, target_date, activity, verdict, conflict_note, created_at FROM almanac_reminders ORDER BY created_at DESC LIMIT ?"
                else:
                    sql = "SELECT id, target_date, mood, note, ten_god, profile_label, created_at FROM daily_moods ORDER BY created_at DESC LIMIT ?"
                rows = [dict(r) for r in conn.execute(sql, (lim,)).fetchall()]
                return {"table": table, "db": "mock", "total": total, "rows": rows}
            finally:
                conn.close()

        raise ValueError(f"不支持的数据表：{table}")

    def delete_database_record(self, *, table: str, record_id: str) -> bool:
        allowed_app = {"user_profiles", "app_conversations", "generated_reports"}
        allowed_mock = {"profiles", "divination_records", "almanac_reminders", "daily_moods"}
        db_path = self.app_db_path if table in allowed_app else self.mock_db_path
        if table in allowed_app | allowed_mock and db_path.exists():
            conn = sqlite3.connect(str(db_path), timeout=5.0)
            try:
                conn.execute("BEGIN IMMEDIATE")
                rows = conn.execute(f"SELECT client_id FROM {table} WHERE id = ? LIMIT 2", (record_id,)).fetchall()
                if not rows:
                    return False
                if len(rows) > 1:
                    raise ValueError("多位访客拥有相同编号，请在对应的访客档案中删除。")
                args = (record_id, rows[0][0])
                if table == "app_conversations":
                    conn.execute("DELETE FROM app_messages WHERE conversation_id=? AND client_id=?", args)
                cur = conn.execute(f"DELETE FROM {table} WHERE id=? AND client_id=?", args)
                if table == "user_profiles":
                    conn.execute("""
                        UPDATE user_profiles SET is_primary = 1
                        WHERE client_id=? AND id=(
                            SELECT id FROM user_profiles WHERE client_id=?
                            ORDER BY is_primary DESC, updated_at DESC LIMIT 1
                        )
                    """, (args[1], args[1]))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()
        raise ValueError(f"表 {table} 不允许删除或不存在（审计日志不可删除）")

    def get_eval_summary(self) -> dict[str, Any]:
        summary_path = self.project_root / "eval" / "reports" / "eval_summary.json"
        if not summary_path.exists():
            return {"available": False, "groups": []}
        try:
            raw = json.loads(summary_path.read_text(encoding="utf-8"))
        except Exception:
            return {"available": False, "groups": []}

        groups = []
        for item in raw if isinstance(raw, list) else []:
            groups.append({
                "mode": item.get("mode"),
                "total_questions": item.get("total_questions", 50),
                "pass_count": item.get("overall_pass_count", 0),
                "pass_rate": round(float(item.get("overall_pass_rate", 0.0)) * 100, 1),
                "scores_35": item.get("scores_35") or {},
                "breakdown": item.get("breakdown") or {},
                "latency_s": item.get("latency_s") or {},
                "budget": item.get("budget") or {},
            })
        return {
            "available": bool(groups),
            "dataset": "eval/datasets/frozen_50.jsonl",
            "groups": groups,
        }
