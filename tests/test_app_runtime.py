"""Public runtime, offline operation, and opt-in encrypted transfer contracts."""

import asyncio
from base64 import b64encode
from contextlib import closing
from dataclasses import replace
import json
import secrets
import sqlite3

from fastapi.testclient import TestClient

from backend import main
from backend.config import Settings
from backend.runtime import RequestPolicy


def test_sync_is_opt_in_and_rejects_plaintext(monkeypatch):
    client = TestClient(main.app)
    path = "/api/sync/vault"
    headers = {"X-Sync-Key": secrets.token_urlsafe(32)}
    assert client.get(path, headers=headers).status_code == 404
    assert client.get("/api/health").json()["sync_enabled"] is False
    monkeypatch.setattr(main, "settings", replace(main.settings, sync_enabled=True))
    assert client.get("/api/health").json()["sync_enabled"] is True
    assert client.get(path).status_code == 400
    data = {"version": 0, "vault": {"schema": "suanmin_v2_backup", "profiles": [{"name": "private"}]}}
    response = client.put(path, headers=headers, json=data)
    assert response.status_code in (400, 422)
    assert "private" not in response.text


def test_sync_preserves_ciphertext_and_requires_current_version(monkeypatch):
    monkeypatch.setattr(main, "settings", replace(main.settings, sync_enabled=True))
    client = TestClient(main.app)
    path = "/api/sync/vault"
    headers = {"X-Sync-Key": secrets.token_urlsafe(32)}
    vault = {"schema": "suanmin_encrypted_v1", "salt": b64encode(b"s"*16).decode(),
             "iv": b64encode(b"v"*12).decode(), "ciphertext": b64encode(b"x"*32).decode()}
    body = {"version": 0, "vault": vault}
    assert client.get(path, headers=headers).status_code == 404
    created = client.put(path, headers=headers, json=body)
    assert created.status_code == 200
    assert created.json()["version"] == 1
    assert client.put(path, headers=headers, json=body).status_code == 409
    assert client.get(path, headers=headers).json()["vault"] == vault
    assert client.get(path, headers={"X-Sync-Key": secrets.token_urlsafe(32)}).status_code == 404
    assert client.put(path, headers=headers, json={**body, "version": 1}).json()["version"] == 2
    assert client.delete(path + "?version=1", headers=headers).status_code == 409
    assert client.delete(path + "?version=2", headers=headers).status_code == 200
    assert client.get(path, headers=headers).status_code == 404


def test_health_ready_and_private_cache_policy():
    client = TestClient(main.app)
    ready = client.get("/api/ready")
    assert ready.status_code == 200 and ready.json()["ok"] is True
    data = client.get("/api/app/profiles")
    assert "no-store" in data.headers["cache-control"]
    assert data.headers["x-content-type-options"] == "nosniff"
    assert data.headers["referrer-policy"] == "no-referrer"


def test_public_requires_visitor_and_limits_burst():
    settings = replace(main.settings, public=True, requests_per_minute=2)
    client = TestClient(RequestPolicy(main.app, settings))
    path = "/api/app/profiles"
    assert client.get(path).status_code == 400
    headers = {"X-Client-Id": "visitor"}
    assert client.get(path, headers=headers).status_code == 200
    assert client.get(path, headers=headers).status_code == 200
    response = client.get(path, headers=headers)
    assert response.status_code == 429 and int(response.headers["Retry-After"]) > 0
    assert client.get("/api/health").status_code == 200


def test_limits_validate_body_and_request_fields():
    client = TestClient(main.app)
    assert client.post("/api/chat/turn", json={"message": "x" * 4001}).status_code == 422
    large = b"x" * (2 * 1024 * 1024 + 1)
    assert client.post("/api/moods", content=large).status_code == 413
    assert client.post("/api/moods", content=iter([large])).status_code == 413


def test_public_cost_and_timeout_budgets(monkeypatch):
    monkeypatch.setenv("APP_PUBLIC", "true")
    monkeypatch.setenv("LLM_MAX_TOKENS", "200000")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "0")
    monkeypatch.setenv("TURN_HARD_TIMEOUT_SECONDS", "0")
    settings = Settings()
    assert 0 < settings.llm_max_tokens <= 8192
    assert 0 < settings.llm_timeout_seconds <= settings.turn_hard_timeout_seconds <= 180


def test_global_online_budget_survives_database_reopen():
    from backend.storage.app_store import AppPersistenceStore

    assert main.app_store.reserve_online_turn(1)
    assert not AppPersistenceStore(main.app_store.db_path).reserve_online_turn(1)


def test_turn_throttle_counts_stream_and_normal_chat(monkeypatch):
    from backend.runtime import MinuteQuota

    monkeypatch.setattr(main, "settings", replace(main.settings, public=True, turns_per_minute=1))
    monkeypatch.setattr(main, "turn_quota", MinuteQuota())
    client = TestClient(main.app, headers={"X-Client-Id": "streaming"})
    assert client.post("/api/chat/turn", json={"message": "你好"}).status_code == 200
    response = client.post("/api/chat/stream", json={"message": "再见"})
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) >= 1


def test_default_trace_does_not_persist_content():
    client = TestClient(main.app)
    body = {"message": "公历1998年5月12日早8点半，男，广州出生，请排八字", "session_id": "private-session"}
    response = client.post("/api/chat/turn", json=body)
    assert response.status_code == 200
    text = main.settings.trace_log_path.read_text(encoding="utf-8")
    assert "广州" not in text and "1998-05-12" not in text and "private-session" not in text
    row = json.loads(text)
    assert row["steps"] and row["tool_calls"] and "total_tokens" in row["usage"]
    assert "reply_preview" not in row and "user_input" not in row


def test_disconnect_cancels_and_joins_sse_producer(monkeypatch):
    """Send one chunk, disconnect a slow consumer, then check producer cleanup."""
    async def scenario():
        stopped = asyncio.Event()
        disconnected = asyncio.Event()
        sent = []

        async def stream(**kwargs):
            try:
                await kwargs["on_event"]({"type": "assistant_delta", "delta": "hello"})
                await asyncio.Event().wait()
            finally:
                stopped.set()

        monkeypatch.setattr(main.orchestrator, "run_turn", stream)
        requests = asyncio.Queue()
        requests.put_nowait({"type": "http.request", "body": b'{"message":"hello"}'})

        async def receive():
            if not requests.empty():
                return await requests.get()
            await disconnected.wait()
            return {"type": "http.disconnect"}

        async def send(event):
            sent.append(event)
            if event["type"] == "http.response.body" and event.get("body"):
                disconnected.set()

        scope = {
            "type": "http", "http_version": "1.1", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "path": "/api/chat/stream", "method": "POST", "query_string": b"", "scheme": "http",
            "headers": [(b"content-type", b"application/json"), (b"x-client-id", b"cancel")],
            "server": ("localhost", 80), "client": ("127.0.0.1", 12001),
        }
        await asyncio.wait_for(main.app(scope, receive, send), timeout=2)
        assert any(b"assistant_delta" in event.get("body", b"") for event in sent)
        assert stopped.is_set()

    asyncio.run(scenario())


def test_static_directory_indexes_and_spa_fallback(monkeypatch, tmp_path):
    root = tmp_path / "site"
    (root / "privacy").mkdir(parents=True)
    (root / "index.html").write_text("app", encoding="utf-8")
    (root / "privacy" / "index.html").write_text("policy", encoding="utf-8")
    (root / "sw.js").write_text("/* worker */", encoding="utf-8")
    monkeypatch.setattr(main, "settings", replace(main.settings, frontend_dist=root))
    client = TestClient(main.app)
    assert client.get("/privacy/").text == "policy"
    assert client.get("/app/home").text == "app"
    assert client.get("/sw.js").headers["cache-control"] == "no-cache"
    assert client.get("/api/unknown").status_code == 404


def test_readiness_reports_failed_storage_without_private_details(monkeypatch, tmp_path):
    monkeypatch.setattr(main.app_store, "db_path", tmp_path / "missing" / "storage.sqlite")
    client = TestClient(main.app)
    for route in ("/api/ready", "/api/health"):
        response = client.get(route)
        assert response.status_code == 503
        assert str(tmp_path) not in response.text


def test_readiness_checks_tables_required_by_bootstrap():
    with closing(sqlite3.connect(main.mock_db.db_path)) as conn:
        conn.execute("ALTER TABLE daily_moods RENAME TO old_moods")
    assert TestClient(main.app).get("/api/ready").status_code == 503


def test_saving_a_profile_does_not_create_a_remote_vault(monkeypatch):
    monkeypatch.setattr(main, "settings", replace(main.settings, sync_enabled=True))
    client = TestClient(main.app, headers={"X-Client-Id": "manual-sync"})
    profile = {"name": "test", "birth_date": "1998-05-12", "birth_time": "08:30", "gender": "male"}
    assert client.post("/api/app/profiles", json=profile).status_code == 200
    assert client.get("/api/app/backup/export").json()["profiles"][0]["name"] == "test"
    with closing(sqlite3.connect(main.app_store.db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM encrypted_vaults").fetchone()[0] == 0


def test_unicode_operator_password(monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "测试管理口令")
    client = TestClient(main.app)
    response = client.post("/api/admin/login", json={"password": "测试管理口令"})
    assert response.status_code == 200


def test_overview_role_receives_only_aggregates(monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "fixture-owner")
    monkeypatch.setenv("OVERVIEW_PASSWORD", "fixture-reader")
    client = TestClient(main.app)
    login = client.post("/api/admin/login", json={"password":"fixture-reader"}).json()
    assert login["role"] == "overview"
    headers = {"X-Admin-Token":login["token"]}
    view = client.get("/api/admin/overview", headers=headers).json()
    assert "kpis" in view
    assert "llm_base_url" not in view["runtime"]
    assert client.get("/api/admin/traces", headers=headers).status_code == 401
    assert client.get("/api/admin/database/user_profiles", headers=headers).status_code == 401
    assert client.post("/api/admin/logout", headers=headers).is_success
    assert client.get("/api/admin/overview", headers=headers).status_code == 401
