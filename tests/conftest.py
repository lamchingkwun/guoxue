"""Keep collection, API tests and knowledge-base edits off the developer's state."""

import os
from pathlib import Path
import shutil
import sys
import tempfile

import pytest


# backend.main builds stores at module import, before any pytest fixture runs.
_sandbox = tempfile.TemporaryDirectory(prefix="suanmin-tests-")
_root = Path(_sandbox.name)
os.environ.update(
    APP_OFFLINE="true",
    APP_PUBLIC="false",
    APP_ENABLE_SYNC="false",
    TRACE_INCLUDE_CONTENT="false",
    APP_HOST="127.0.0.1",
    APP_DATA_DIR=str(_root),
    KNOWLEDGE_DIR=str(_root / "knowledge_base"),
    LLM_INHERIT_CODEX="false",
    ENABLE_NETWORK_WEATHER="false",
    ENABLE_NETWORK_GEOCODE="false",
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
)
for name in ("RENDER", "ADMIN_PASSWORD", "LLM_API_KEY", "OPENAI_API_KEY", "EMBEDDING_API_KEY"):
    os.environ.pop(name, None)

shutil.copytree(
    Path(__file__).resolve().parents[1] / "knowledge_base",
    _root / "knowledge_base",
    ignore=shutil.ignore_patterns("index", "__pycache__"),
)


def pytest_unconfigure(config):
    _sandbox.cleanup()


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    if "backend.main" not in sys.modules:
        return
    from backend import main

    # Keep the same objects captured by FastAPI routers, the orchestrator and write gate.
    for store in (main.app_store, main.mock_db):
        monkeypatch.setattr(store, "db_path", tmp_path / store.db_path.name)
        store._init_schema()
    monkeypatch.setattr(main.admin_service, "app_db_path", main.app_store.db_path)
    monkeypatch.setattr(main.admin_service, "mock_db_path", main.mock_db.db_path)
    monkeypatch.setattr(main.admin_service, "project_root", tmp_path)
    monkeypatch.setattr(main.admin_service, "_trace_cache_mtime", -1)
    monkeypatch.setattr(main.state_store, "_sessions", {})
    monkeypatch.setattr(main.admin_auth, "_active_tokens", {})
    assert main.settings.trace_log_path.is_relative_to(_root)
    main.settings.trace_log_path.unlink(missing_ok=True)
