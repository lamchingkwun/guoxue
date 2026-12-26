"""App persistence and visitor contracts using synthetic, disposable records only."""

from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import sqlite3

from fastapi.testclient import TestClient
import pytest

from backend import main
from backend.config import ProviderStore, Settings
from backend.storage.app_store import AppPersistenceStore


def visitor(name):
    return TestClient(main.app, base_url="http://localhost", headers={"X-Client-Id": name})


def test_offline_ignores_inherited_credentials_and_writable_paths(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_API_KEY", "test-only")
    monkeypatch.setenv("LLM_INHERIT_CODEX", "true")
    monkeypatch.setenv("ENABLE_NETWORK_WEATHER", "true")
    monkeypatch.setenv("ENABLE_NETWORK_GEOCODE", "true")
    settings = Settings()
    assert settings.llm_source == "offline" and not settings.llm_api_key
    assert not (settings.enable_network_weather or settings.enable_network_geocode)
    for path in (settings.app_db_path, settings.mock_db_path, settings.trace_log_path,
                 settings.knowledge_index_dir, settings.providers_file):
        assert path.is_relative_to(tmp_path)
    settings.providers_file.write_text('[{"id":"test","apiKey":"fake"}]', encoding="utf-8")
    assert not ProviderStore(settings).get_raw("test")["apiKey"]


def test_share_contains_only_public_enums_and_can_be_revoked():
    owner, other = visitor("owner"), visitor("other")
    payload = {"element": "土", "topic": "study"}
    assert owner.post("/api/shares", json={**payload, "name": "private"}).status_code == 422
    assert owner.post("/api/shares", json={**payload, "element": "unknown"}).status_code == 422
    created = owner.post("/api/shares", json=payload)
    assert created.status_code == 200
    expiry = datetime.fromisoformat(created.json()["expires_at"])
    assert timedelta(days=6, hours=23) < expiry - datetime.now(timezone.utc) <= timedelta(days=7)
    path = "/api/shares/" + created.json()["id"]
    assert other.get(path).json() == payload
    assert other.delete(path).status_code == 404
    assert owner.delete(path).status_code == 200
    assert other.get(path).status_code == 404


def test_public_model_metadata_is_name_only(monkeypatch, tmp_path):
    settings = replace(
        main.settings, public=True, offline=False, providers_file=tmp_path / "providers.json",
        llm_base_url="https://example.invalid/private", llm_api_key="fixture-private-key",
        llm_model="fixture-model", llm_source="env",
    )
    store = ProviderStore(settings)
    monkeypatch.setattr(main, "settings", settings)
    monkeypatch.setattr(main, "provider_store", store)
    client = visitor("model-display")
    expected = [{"id": "env-default", "model": settings.llm_model}]
    for path in ("/api/bootstrap", "/api/settings", "/api/health"):
        response = client.get(path)
        assert response.is_success
        assert settings.llm_base_url not in response.text and settings.llm_api_key not in response.text
        body = response.json()
        if path != "/api/health":
            assert body["providers"] == expected
        if path != "/api/settings":
            health = body.get("health", body)
            assert health["model"] == settings.llm_model
            assert not {"wire_api", "llm_source", "online_llm_configured"} & health.keys()
    raw = store.get_raw("env-default")
    assert raw["baseUrl"] == settings.llm_base_url and raw["apiKey"] == settings.llm_api_key


def test_public_provider_listing_hides_custom_endpoints_and_preserves_damaged_file(tmp_path):
    path = tmp_path / "providers.json"
    store = ProviderStore(replace(main.settings, offline=False, public=True, providers_file=path))
    provider = {"id": "local", "label": "model", "baseUrl": "https://example.invalid/private", "model": "test"}
    assert store.upsert(provider) == {"id": "local", "model": "test"}
    assert store.list_public()[1] == {"id": "local", "model": "test"}
    path.write_text("incomplete", encoding="utf-8")
    assert len(store.list_public()) == 1
    with pytest.raises(ValueError):
        store.upsert(provider)
    assert path.read_text(encoding="utf-8") == "incomplete"


def test_expired_share_is_unavailable(monkeypatch):
    client = visitor("owner")
    share = client.post("/api/shares", json={"element": "木", "topic": "day"})
    assert share.status_code == 200
    monkeypatch.setattr(main.app_store, "_now", lambda: "2099-01-01T00:00:00+00:00")
    assert client.get("/api/shares/" + share.json()["id"]).status_code == 404


def test_same_local_session_name_and_moods_stay_private():
    first, second = visitor("first"), visitor("second")
    natal = {"session_id": "daily", "birth_date": "1998-05-12", "birth_time": "08:30"}
    assert first.post("/api/tools/natal", json=natal).status_code == 200
    assert second.get("/api/sessions/daily").json()["summary"]["has_profile"] is False
    assert second.delete("/api/sessions/daily").status_code == 200
    assert first.get("/api/sessions/daily").json()["summary"]["has_profile"] is True
    mood = {"target_date": "2026-12-10", "note": "first-only", "mood": "great"}
    assert first.post("/api/moods", json=mood).status_code == 200
    assert second.get("/api/moods").json()["moods"] == []
    assert second.post("/api/mock-db/reset").status_code == 200
    assert first.get("/api/moods").json()["moods"][0]["note"] == "first-only"


def test_replacing_one_chart_never_combines_two_profiles():
    client = visitor("single")
    first = {"session_id": "same", "birth_date": "1998-05-12", "birth_time": "08:30", "birth_place": "广州"}
    saved = client.post("/api/tools/natal", json=first).json()
    assert saved["session_summary"]["astro_summary"]
    second = {**first, "birth_date": "1999-09-18", "include_astro": False}
    replacement = client.post("/api/tools/natal", json=second).json()
    assert replacement["session_summary"]["astro_summary"] is None
    assert replacement["session_summary"]["profile"]["birth_date"] == "1999-09-18"


def test_identical_confirmed_mock_actions_have_independent_receipts():
    first, second = visitor("alpha"), visitor("beta")
    proposal = {"tool_name": "mock_save_divination_record", "session_id": "diary", "payload": {"title": "测试记录"}}
    records = []
    for client in (first, second):
        assert client.get("/api/sessions/diary").json()["pending_actions"] == []
        action = client.post("/api/actions/propose", json=proposal).json()["action"]
        confirm = {"session_id": "diary", "confirmation_token": action["confirmation_token"]}
        result = client.post(f"/api/actions/{action['action_id']}/confirm", json=confirm).json()
        assert result["mock_db"]["counts"]["divination_records"] == 1
        records.append(result["receipt"]["record_id"])
    assert records[0] != records[1]
    first.post("/api/mock-db/reset")
    assert second.get("/api/mock-db").json()["divination_records"][0]["id"] == records[1]


def test_backup_portable_across_visitors_with_identical_ids():
    a, b = visitor("first"), visitor("second")
    source = {
        "schema": "suanmin_v2_backup",
        "profiles": [{"id": "p1", "name": "first", "birth_date": "1998-05-12", "notes": "testing"}],
        "conversations": [{"id": "c1", "messages": [{"id": "m1", "role": "user", "text": "hi", "bookmarked": True}]}],
        "reports": [{"id": "r1", "title": "one", "created_at": "2026-01-01T00:00:00+00:00"}],
    }
    assert a.post("/api/app/backup/import", json=source).status_code == 200
    prior = a.get("/api/app/backup/export").json()
    assert "client_id" not in prior["profiles"][0]
    assert prior["reports"][0]["created_at"] == source["reports"][0]["created_at"]
    assert b.get("/api/app/backup/export").json()["profiles"] == []
    assert b.post("/api/app/backup/import", json=prior).status_code == 200
    assert b.get("/api/app/backup/export").json()["profiles"] == prior["profiles"]
    assert b.get("/api/app/reports/r1").json()["report"]["title"] == "one"
    assert b.post("/api/app/messages/m1/bookmark", json={"bookmarked": False}).json()["bookmarks"] == []
    assert len(a.get("/api/app/bookmarks").json()["bookmarks"]) == 1
    assert b.delete("/api/app/conversations/c1").status_code == 200
    assert b.delete("/api/app/profiles/p1").status_code == 200
    assert b.delete("/api/app/reports/r1").status_code == 200
    after = a.get("/api/app/backup/export").json()
    for key in ("profiles", "conversations", "reports"):
        assert after[key] == prior[key]


def test_backup_keeps_old_messages_and_conversations():
    store = main.app_store
    for i in range(51):
        store.save_conversation_snapshot({"id": f"old-{i}", "messages": []})
    messages = [{"id": f"m-{i}", "role": "user", "text": str(i)} for i in range(51)]
    store.save_conversation_snapshot({"id": "new", "messages": messages})
    backup = store.export_backup()
    assert len(backup["conversations"]) == 52
    new = next(c for c in backup["conversations"] if c["id"] == "new")
    assert [m["text"] for m in new["messages"]] == [str(i) for i in range(51)]


def test_invalid_backup_does_not_partially_write():
    client = visitor("owner")
    body = {
        "schema": "suanmin_v2_backup",
        "profiles": [{"id": "p1", "name": "test", "birth_date": "1999-11-12"}],
        "conversations": [{"id": "c1", "messages": ["not an object"]}],
    }
    assert client.post("/api/app/backup/import", json=body).status_code == 400
    assert client.get("/api/app/profiles").json()["profiles"] == []


@pytest.mark.parametrize("fields", [
    {"birth_date": "1998-05-12", "birth_time": "27:75"},
    {"birth_date": "1998-02-05", "calendar": "lunar", "is_leap_month": True},
    {"birth_date": "1800-01-01"},
])
def test_backup_rejects_profiles_that_cannot_be_activated(fields):
    client = visitor("owner")
    body = {"schema": "suanmin_v2_backup", "profiles": [{"id": "test", "name": "test", **fields}]}
    assert client.post("/api/app/backup/import", json=body).status_code == 400
    assert not client.get("/api/app/profiles").json()["profiles"]


def test_mood_backup_includes_all_days_and_transfers_between_visitors():
    first, second = visitor("first"), visitor("second")
    mood = {"target_date": "2026-12-10", "note": "temporary", "mood": "great"}
    entry = first.post("/api/moods", json=mood).json()["item"]
    exported = first.get("/api/app/backup/export").json()
    assert exported["moods"] == [entry]
    assert second.post("/api/app/backup/import", json=exported).json()["imported"]["moods"] == 1
    assert second.get("/api/moods").json()["moods"] == [entry]
    assert second.delete("/api/moods/" + entry["id"]).status_code == 200
    assert first.get("/api/moods").json()["moods"] == [entry]


def test_admin_cannot_delete_an_ambiguous_identifier():
    store = main.app_store
    for client, count in [("first", 1), ("second", 2)]:
        store.save_conversation_snapshot(
            {"id": "chat", "messages": [{"id": str(i), "role": "user", "text": "test"} for i in range(count)]},
            client_id=client,
        )
    rows = main.admin_service.list_database_table(table="app_conversations")["rows"]
    assert sorted(row["msg_count"] for row in rows) == [1, 2]
    with pytest.raises(ValueError):
        main.admin_service.delete_database_record(table="app_conversations", record_id="chat")
    assert len(store.list_conversations(client_id="first")[0]["messages"]) == 1
    assert len(store.list_conversations(client_id="second")[0]["messages"]) == 2


def test_failed_import_rolls_back_every_table():
    store = main.app_store
    with closing(sqlite3.connect(store.db_path)) as db:
        db.execute("""CREATE TRIGGER fail_report BEFORE INSERT ON generated_reports
                      BEGIN SELECT RAISE(ABORT, 'test interrupted import'); END""")
    body = {
        "schema": "suanmin_v2_backup",
        "profiles": [{"id": "p1", "name": "test", "birth_date": "1999-11-12"}],
        "moods": [{"id": "d1", "target_date": "2026-12-10", "mood": "great"}],
        "reports": [{"id": "r1", "title": "one"}],
    }
    with pytest.raises(ValueError, match="冲突"):
        store.import_backup(body, mood_db=main.mock_db.db_path)
    assert not store.list_profiles()
    assert not main.mock_db.list_moods()


def test_legacy_messages_migrate_with_owner_and_bookmark(tmp_path):
    path = tmp_path / "legacy.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE app_conversations(id TEXT PRIMARY KEY, client_id TEXT, title TEXT,
                persona TEXT, session_summary_json TEXT, updated_at TEXT, created_at TEXT);
            INSERT INTO app_conversations VALUES('c', 'visitor', 'old', 'companion', NULL, 't', 't');
            CREATE TABLE app_messages(id TEXT PRIMARY KEY, conversation_id TEXT, role TEXT,
                content TEXT, meta_json TEXT, bookmarked INTEGER, created_at TEXT);
            INSERT INTO app_messages VALUES('m', 'c', 'user', 'original', NULL, 1, 't');
        """)
    store = AppPersistenceStore(path)
    store.save_conversation_snapshot({"id": "c", "messages": [{"id": "m", "role": "user", "text": "new"}]}, client_id="other")
    reopened = AppPersistenceStore(path)
    assert reopened.list_bookmarks(client_id="visitor")[0]["content"] == "original"
    assert reopened.list_conversations(client_id="other")[0]["messages"][0]["text"] == "new"


@pytest.mark.parametrize("hour", [None, "12:00"])
def test_open_report_with_optional_fields_omitted(hour):
    client = visitor("optional-fields")
    body = {"profile_name": "示例", "birth_date": "2000-01-01", "target_year": 2026, "birth_time": hour}
    response = client.post("/api/tools/report", json=body)
    assert response.status_code == 200
    item = response.json()["report"]
    assert item["dayun_curve"] == []
    assert "丙午" in item["chapters"][-1]["plain_summary"]
    assert item["meta"]["gender"] == ""
    if not hour:
        assert item["meta"]["bazi"]["time"] is None
        assert item["meta"]["ziwei_ming"] == "未排"
    assert client.get("/api/app/reports/" + item["id"]).json()["report"] == item


def test_explicit_workspace_erasure_keeps_other_visitors():
    current, other = visitor("current"), visitor("other")
    for client in (current, other):
        assert client.post("/api/app/profiles", json={"name":"示例", "birth_date":"2000-01-01"}).is_success
        assert client.post("/api/tools/natal", json={"session_id":"chart", "birth_date":"2000-01-01"}).is_success
    share = current.post("/api/shares",json={"element":"土","topic":"study"}).json()["id"]
    assert current.delete("/api/app/personal-records").status_code == 400
    assert current.delete("/api/app/personal-records", headers={"X-Confirm-Erase":"personal-records"}).is_success
    assert current.get("/api/app/profiles").json()["profiles"] == []
    assert current.get("/api/shares/"+share).status_code == 404
    assert len(other.get("/api/app/profiles").json()["profiles"]) == 1
    assert not current.get("/api/sessions/chart").json()["summary"]["has_profile"]
    assert other.get("/api/sessions/chart").json()["summary"]["has_profile"]
