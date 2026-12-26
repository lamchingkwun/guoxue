"""Run with the core + test extras. Adapter tests run when those extras are installed."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest

from suanmin import KnowledgeBase, almanac, bazi, liuyao, search, ziwei
from suanmin.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_offline_cli_without_site_packages():
    # Isolate imports from FastAPI, model configuration, the user's CWD and site packages.
    code = """
import sys
sys.path.insert(0, sys.argv[1])
def audit(event, args):
    if event in {'socket.connect', 'socket.getaddrinfo'}:
        raise AssertionError(event)
    if event == 'open' and str(args[0]).endswith(('.env', 'providers.json', '.sqlite')):
        raise AssertionError('Unexpected application state read')
sys.addaudithook(audit)
from suanmin.cli import main
assert not {'backend.config', 'backend.main', 'fastapi', 'pydantic'}.intersection(sys.modules)
raise SystemExit(main(['doctor']))
"""
    result = subprocess.run(
        [sys.executable, "-IS", "-c", code, str(EXAMPLES.parent)],
        capture_output=True, encoding="utf-8", check=True, timeout=15,
    )
    report = json.loads(result.stdout)
    assert report["ok"] and report["chunks"] > 0
    assert report["extras"] == {"api": False, "mcp": False}


def test_liuyao(capsys):
    cast = liuyao([6, 7, 7, 7, 7, 7], "甲子")
    assert cast["title"] == "天风姤 → 乾为天" and cast["moves"] == [1]
    assert cast["rows"][0]["mark"] == "世" and cast["rows"][3]["mark"] == "应"
    assert main(["liuyao", "6", "7", "7", "7", "7", "7", "--day", "甲子"]) == 0
    assert json.loads(capsys.readouterr().out) == cast
    assert main(["liuyao", "6", "7", "7", "7", "7", "5", "--day", "甲子"]) == 2
    for invalid in ([6] * 5, [7] * 7, [6.0] * 6, "677777", [9] * 5 + [True]):
        with pytest.raises(ValueError):
            liuyao(invalid, "甲子")
    for day in ("甲丑", "甲", None, "01"):
        with pytest.raises(ValueError):
            liuyao([7] * 6, day)


def test_calendar_boundaries():
    assert bazi("2000-01-01", "12:00")["bazi"] == {
        "year": "己卯", "month": "丙子", "day": "戊午", "time": "戊午",
    }
    assert bazi("2000-01-01")["bazi"]["time"] is None
    assert bazi("2000-01-01", "23:30", late_zi="next_day")["bazi"]["day"] == bazi("2000-01-02")["bazi"]["day"]
    assert bazi("2023-02-01", calendar="lunar", leap=True)["solar"] == "2023-03-22"
    assert almanac("2026-04-05", "23:59")["current_shichen"]["index"] == 12
    assert len(ziwei("2000-01-01", "12:00")["palaces"]) == 12


@pytest.mark.parametrize("date,time", [
    ("2101-01-01", "12:00"), ("2001-02-29", "12:00"), ("2000-01-01", "24:00"),
    ("2000-01-01", "09"), ("20000101", "00:00"), ("2000-01-01", ""),
])
def test_invalid_dates(date, time):
    for tool in (bazi, almanac, ziwei):
        with pytest.raises(ValueError):
            tool(date, time)


def test_cli_invalid_arguments(capsys):
    assert main(["bazi", "2000-01-01", "--leap"]) == 2
    assert main(["bazi", "2024-02-01", "--calendar", "lunar", "--leap"]) == 2
    assert main(["search", "立春", "--limit", "21"]) == 2
    assert main(["serve", "--port", "0"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "Traceback" not in captured.err


def test_provenance_and_custom_library(tmp_path, capsys):
    hit = search("立春", limit=1)["chunks"][0]
    assert hit["line"] > 0 and len(hit["sha256"]) == 64
    assert not Path(hit["source_file"]).is_absolute()
    assert search(hit["chunk_id"], limit=1)["chunks"][0] == {**hit, "score": 3}
    with pytest.raises(ValueError):
        KnowledgeBase(tmp_path)
    assert main(["search", "立春", "--kb", str(EXAMPLES / "knowledge")]) == 0
    example = json.loads(capsys.readouterr().out)["chunks"][0]
    assert example["source_file"] == "seasons.md" and example["line"] == 5
    for folder in ("a", "b", ".hidden"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "notes.md").write_text("# Header\nMy private example", encoding="utf-8")
    kb = KnowledgeBase(tmp_path)
    hits = kb.search("header PRIVATE")["chunks"]
    assert {h["source_file"] for h in hits} == {"a/notes.md", "b/notes.md"}
    assert len({h["chunk_id"] for h in hits}) == 2
    assert kb.search("立春") == {"chunks": [], "insufficient_evidence": True}


def test_rest_and_extension():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from examples.extension import tool
    from suanmin.api import create_app

    with pytest.raises(ValueError, match="duplicate"):
        create_app(extra_tools=[tool, tool])
    with TestClient(create_app(EXAMPLES / "knowledge", extra_tools=[tool]), base_url="http://127.0.0.1") as client:
        assert client.get("/health").json() == {"ok": True}
        schema = client.get("/openapi.json").json()
        assert "/v1/next_term" in schema["paths"]
        assert client.post("/v1/next_term", json={"date": "2026-04-06"}).json()["name"] == "谷雨"
        assert client.post("/v1/bazi", json={"date": "2000-01-01"}).json() == bazi("2000-01-01")
        assert client.post("/v1/search", json={"query": "立春"}).json()["chunks"][0]["system"] == "custom"
        cast = {"values": [7] * 6, "day": "庚午"}
        assert client.post("/v1/liuyao", json=cast).json() == liuyao(**cast)
        for name, args in [
            ("liuyao", {"values": [7] * 6, "day": "乙子"}),
            ("liuyao", {"values": ["7"] * 6, "day": "甲子"}),
            ("search", {"query": "立春", "kb": "private-directory"}),
            ("ziwei", {"date": "2000-01-01"}),
            ("almanac", {"date": "2026-02-31"}),
        ]:
            response = client.post(f"/v1/{name}", json=args)
            assert response.status_code == 422
            assert response.json() == {"detail": "Invalid tool arguments."}


def test_mcp_stdio():
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "suanmin", "mcp", "--kb", str(EXAMPLES / "knowledge")],
        )
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert {tool.name for tool in tools} == {"bazi", "ziwei", "almanac", "liuyao", "search"}
                assert all(tool.annotations.readOnlyHint for tool in tools)
                result = await session.call_tool("bazi", {"date": "2000-01-01"})
                assert result.structuredContent == bazi("2000-01-01")
                cast = {"values": [7, 8, 9, 6, 8, 6], "day": "乙亥"}
                reply = await session.call_tool("liuyao", cast)
                assert reply.structuredContent == liuyao(**cast)
                assert (await session.call_tool("liuyao", {**cast, "day": "甲丑"})).isError
                custom = await session.call_tool("search", {"query": "立春"})
                assert custom.structuredContent["chunks"][0]["system"] == "custom"
                invalid = await session.call_tool("search", {"query": "立春", "kb": "private-directory"})
                assert invalid.isError and "private-directory" not in str(invalid.content)

    asyncio.run(asyncio.wait_for(exercise(), timeout=30))
