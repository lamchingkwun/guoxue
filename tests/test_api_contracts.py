"""Backend REST API Contract Tests — guards schema drift, enum alignment, security locks, and tool endpoints."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re

from fastapi.testclient import TestClient

from backend.main import app
from backend.rag.chunker import load_all_chunks

client = TestClient(app)


def test_health_contract() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("ok") is True


def test_single_trip_bootstrap_contract() -> None:
    resp = client.get("/api/bootstrap")
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("health", {}).get("ok") is True
    assert body.get("solar_term", {}).get("current_term")
    assert body.get("kb_total_docs", 0) >= 40
    assert isinstance(body.get("providers"), list)
    assert isinstance(body.get("profiles"), list)


def test_knowledge_docs_and_search_enum_contract() -> None:
    docs_resp = client.get("/api/knowledge/docs")
    assert docs_resp.status_code == 200
    docs_body = docs_resp.json()
    assert docs_body.get("total_docs", 0) >= 40

    # All three canonical KnowledgeSystem enum values must succeed (HTTP 200)
    for sys_key, query in (
        ("bazi_classics", "穷通宝典"),
        ("huangli_folklore", "黄历建除"),
        ("astrology_tarot", "太阳星座"),
    ):
        s_resp = client.post("/api/knowledge/search", json={"system": sys_key, "query": query, "top_k": 2})
        assert s_resp.status_code == 200, f"Expected 200 for {sys_key}, got {s_resp.text}"
        s_body = s_resp.json()
        assert s_body.get("system") == sys_key
        assert isinstance(s_body.get("chunks"), list)
        if s_body["chunks"]:
            cid = s_body["chunks"][0]["chunk_id"]
            c_resp = client.get(f"/api/knowledge/chunk/{cid}")
            assert c_resp.status_code == 200
            assert c_resp.json().get("chunk_id") == cid

    # Invalid enum must strictly return HTTP 422
    bad_resp = client.post("/api/knowledge/search", json={"system": "bazi", "query": "穷通", "top_k": 2})
    assert bad_resp.status_code == 422


def test_knowledge_write_endpoints_require_admin_token() -> None:
    resp = client.post(
        "/api/knowledge/docs",
        json={"system": "bazi_classics", "filename": "unauth-test.md", "content": "# Unauthorized test content"},
    )
    assert resp.status_code == 401


def test_natal_and_almanac_30day_scan_contract() -> None:
    natal_resp = client.post(
        "/api/tools/natal",
        json={
            "calendar": "solar",
            "birth_date": "1998-05-12",
            "birth_time": "08:30",
            "gender": "male",
            "birth_place": "广州",
            "include_bazi": True,
            "include_astro": True,
            "include_ziwei": True,
        },
    )
    assert natal_resp.status_code == 200
    nb = natal_resp.json()
    assert nb.get("bazi") and nb.get("astro") and nb.get("ziwei")

    scan_resp = client.post(
        "/api/tools/almanac-scan",
        json={"start_date": "2026-12-07", "days": 30, "activity": "签约", "use_session_bazi": False},
    )
    assert scan_resp.status_code == 200
    sb = scan_resp.json()
    assert sb["days"] == 30
    assert len(sb["calendar"]) == 30
    assert len(sb["top_days"]) == 3
    assert all(16 <= d["score"] <= 98 for d in sb["calendar"])


def test_life_event_birth_hour_reverse_calibration_contract() -> None:
    resp = client.post(
        "/api/tools/calibrate-events",
        json={
            "calendar": "solar",
            "birth_date": "1998-05-12",
            "gender": "male",
            "birth_place": "广州",
            "events": [
                {"year": 2020, "category": "career", "note": "升学突破"},
                {"year": 2023, "category": "relocation", "note": "跨城工作"},
            ],
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["event_count"] == 2
    assert len(body["all_candidates"]) == 12
    assert len(body["top_candidates"]) == 3
    scores = [c["confidence_score"] for c in body["all_candidates"]]
    assert scores == sorted(scores, reverse=True)
    assert all(len(c["match_reasons"]) == 2 for c in body["top_candidates"])


def test_synastry_contract() -> None:
    resp = client.post(
        "/api/tools/synastry",
        json={
            "relation_type": "love",
            "person_a": {
                "name": "甲方",
                "calendar": "solar",
                "birth_date": "1998-05-12",
                "birth_time": "08:30",
                "gender": "male",
                "birth_place": "广州",
            },
            "person_b": {
                "name": "乙方",
                "calendar": "solar",
                "birth_date": "1999-09-18",
                "birth_time": "14:20",
                "gender": "female",
                "birth_place": "上海",
            },
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body.get("overall_score"), (int, float))
    assert len(body.get("dimensions") or []) >= 4


def test_knowledge_chunks_zero_duplicate_ids_and_clean_tables() -> None:
    by_sys = load_all_chunks(Path("knowledge_base"))
    all_chunks = [c for chunks in by_sys.values() for c in chunks]
    all_ids = [c["chunk_id"] for c in all_chunks]
    dups = [cid for cid, cnt in Counter(all_ids).items() if cnt > 1]
    assert not dups, f"Duplicate chunk IDs found: {dups}"
    assert "AT-ASCH-001" in set(all_ids)
    assert "AT-TSCH-001" in set(all_ids)

    headless = [
        c["chunk_id"]
        for c in all_chunks
        if c["excerpt"].count("|") >= 4
        and c["excerpt"].lstrip().startswith("|")
        and not re.search(r"\|[\s:\-]{2,}\|", c["excerpt"])
    ]
    assert not headless, f"Headless markdown table chunks found: {headless}"

    # Verify zero exact-duplicate chunk texts within any knowledge system
    for sys_enum, sys_chunks in by_sys.items():
        norm_texts = [re.sub(r"\s+", "", c["excerpt"]) for c in sys_chunks]
        assert len(norm_texts) == len(set(norm_texts)), f"Duplicate chunk text in {sys_enum.value}"


def test_fortune_rich_liuri_detail_and_exclude_astro_contract() -> None:
    sid = "test-fortune-contract-sid"
    natal_resp = client.post(
        "/api/tools/natal",
        json={
            "session_id": sid,
            "calendar": "solar",
            "birth_date": "1998-05-12",
            "birth_time": "08:30",
            "gender": "male",
            "birth_place": "广州",
            "include_bazi": True,
            "include_astro": True,
            "include_ziwei": True,
        },
    )
    assert natal_resp.status_code == 200

    f_resp = client.post(
        "/api/tools/fortune",
        json={
            "session_id": sid,
            "target_year": 2026,
            "target_date": "2026-12-13",
            "include_astro": False,
        },
    )
    assert f_resp.status_code == 200
    fb = f_resp.json()
    assert fb.get("astro_fortune") is None
    sel_day = fb["bazi_fortune"]["selected_liuri"]
    det = sel_day.get("detail") or {}
    assert det.get("mechanism")
    assert len(det.get("pillar_interactions") or []) >= 1
    assert det.get("zhixing")
    assert det.get("lucky_color")
    assert len(det.get("action_dims") or []) == 4
