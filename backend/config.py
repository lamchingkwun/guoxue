"""Application configuration loader with Codex CLI config/auth inheritance.

Security:
- API keys are NEVER logged, returned to frontend, or written into git-tracked files.
- When explicitly enabled with `LLM_INHERIT_CODEX=true`, a local private server
  inherits `base_url`, `model`, `wire_api`, and `OPENAI_API_KEY` from `~/.codex/`.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _as_bool(val: str | None, default: bool) -> bool:
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _offline() -> bool:
    return _as_bool(os.getenv("APP_OFFLINE"), False)


if not _offline():
    load_dotenv(PROJECT_ROOT / ".env")


def _public() -> bool:
    return bool(os.getenv("RENDER")) or _as_bool(os.getenv("APP_PUBLIC"), False) or (
        os.getenv("APP_HOST", "127.0.0.1").lower() not in {"localhost", "127.0.0.1", "::1"}
    )


def _data_path(env_name: str, default: str) -> Path:
    # A single override isolates every writable database, cache, log and provider file.
    if base := os.getenv("APP_DATA_DIR"):
        return PROJECT_ROOT / base / Path(default).name
    return PROJECT_ROOT / (os.getenv(env_name) or default)


def load_codex_llm_config(codex_dir: Path | None = None) -> dict[str, str]:
    """Read provider endpoint, model, wire_api, and API key from local Codex config."""
    root = codex_dir or (Path.home() / ".codex")
    if not root.exists():
        return {}

    result: dict[str, str] = {}
    cfg_path = root / "config.toml"
    env_key_name = "OPENAI_API_KEY"
    if cfg_path.exists():
        try:
            cfg = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
            model = str(cfg.get("model") or "").strip()
            if model:
                result["model"] = model
            provider_name = str(cfg.get("model_provider") or "").strip()
            providers = cfg.get("model_providers") or {}
            p_cfg = providers.get(provider_name) if isinstance(providers, dict) else None
            if isinstance(p_cfg, dict):
                if p_cfg.get("base_url"):
                    result["base_url"] = str(p_cfg["base_url"]).strip()
                if p_cfg.get("wire_api"):
                    result["wire_api"] = str(p_cfg["wire_api"]).strip()
                if p_cfg.get("env_key"):
                    env_key_name = str(p_cfg["env_key"]).strip()
        except Exception:
            pass

    # API key lookup: env var named by provider -> ~/.codex/auth.json
    api_key = (os.getenv(env_key_name) or "").strip()
    if not api_key:
        auth_path = root / "auth.json"
        if auth_path.exists():
            try:
                auth = json.loads(auth_path.read_text(encoding="utf-8"))
                if isinstance(auth, dict):
                    api_key = str(auth.get(env_key_name) or auth.get("OPENAI_API_KEY") or "").strip()
            except Exception:
                pass
    if api_key:
        result["api_key"] = api_key
    return result


def _resolve_llm_defaults() -> dict[str, str]:
    if _offline():
        return {"source": "offline", "api_key": "", "base_url": "", "model": "offline", "wire_api": "chat"}
    env_api_key = os.getenv("LLM_API_KEY", "").strip()
    env_base_url = os.getenv("LLM_BASE_URL", "").strip()
    env_model = os.getenv("LLM_MODEL", "").strip()
    env_wire_api = os.getenv("LLM_WIRE_API", "").strip()
    inherit_codex = not _public() and _as_bool(os.getenv("LLM_INHERIT_CODEX"), False)

    codex = load_codex_llm_config() if (inherit_codex and not env_api_key) else {}

    if env_api_key:
        source = "env"
        api_key = env_api_key
        base_url = env_base_url or "https://api.deepseek.com"
        model = env_model or "deepseek-flash"
        wire_api = env_wire_api or "chat"
    elif codex.get("api_key"):
        source = "codex"
        api_key = codex["api_key"]
        base_url = env_base_url or codex.get("base_url") or "https://api.openai.com/v1"
        model = env_model or codex.get("model") or "gpt-4o-mini"
        wire_api = env_wire_api or codex.get("wire_api") or "responses"
    else:
        source = "offline"
        api_key = ""
        base_url = env_base_url or "https://api.deepseek.com"
        model = env_model or "deepseek-flash"
        wire_api = env_wire_api or "chat"

    return {
        "source": source,
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
        "wire_api": wire_api,
    }


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    offline: bool = field(default_factory=_offline)
    public: bool = field(default_factory=_public)
    sync_enabled: bool = field(default_factory=lambda: _as_bool(os.getenv("APP_ENABLE_SYNC"), False))
    requests_per_minute: int = field(default_factory=lambda: int(os.getenv("REQUESTS_PER_MINUTE", "120")))
    turns_per_minute: int = field(default_factory=lambda: int(os.getenv("TURNS_PER_MINUTE", "12")))
    daily_online_turns: int = field(default_factory=lambda: int(os.getenv("DAILY_ONLINE_TURNS", "300")))
    trace_include_content: bool = field(default_factory=lambda: _as_bool(os.getenv("TRACE_INCLUDE_CONTENT"), False))
    host: str = field(default_factory=lambda: os.getenv("APP_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT") or os.getenv("APP_PORT", "8788")))
    allowed_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8788,http://127.0.0.1:8788",
            ).split(",")
            if o.strip()
        ]
    )

    llm_source: str = field(default_factory=lambda: _resolve_llm_defaults()["source"])
    llm_base_url: str = field(default_factory=lambda: _resolve_llm_defaults()["base_url"])
    llm_api_key: str = field(default_factory=lambda: _resolve_llm_defaults()["api_key"], repr=False)
    llm_model: str = field(default_factory=lambda: _resolve_llm_defaults()["model"])
    llm_wire_api: str = field(default_factory=lambda: _resolve_llm_defaults()["wire_api"])
    llm_temperature: float = field(default_factory=lambda: float(os.getenv("LLM_TEMPERATURE", "0.2")))
    llm_max_tokens: int = field(default_factory=lambda: int(os.getenv("LLM_MAX_TOKENS", "1600")))
    llm_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
    )
    llm_price_input_per_1m: float = field(
        default_factory=lambda: float(os.getenv("LLM_PRICE_INPUT_PER_1M", "0.27"))
    )
    llm_price_output_per_1m: float = field(
        default_factory=lambda: float(os.getenv("LLM_PRICE_OUTPUT_PER_1M", "1.10"))
    )

    embedding_backend: str = field(
        default_factory=lambda: "hybrid_tfidf_svd" if _offline() else os.getenv("EMBEDDING_BACKEND", "hybrid_tfidf_svd")
    )
    embedding_base_url: str = field(default_factory=lambda: os.getenv("EMBEDDING_BASE_URL", ""))
    embedding_api_key: str = field(default_factory=lambda: "" if _offline() else os.getenv("EMBEDDING_API_KEY", ""), repr=False)
    embedding_model: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    )

    local_tool_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("LOCAL_TOOL_TIMEOUT_SECONDS", "5.0"))
    )
    network_tool_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("NETWORK_TOOL_TIMEOUT_SECONDS", "3.5"))
    )
    turn_hard_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("TURN_HARD_TIMEOUT_SECONDS", "85"))
    )
    enable_network_weather: bool = field(
        default_factory=lambda: not _offline() and _as_bool(os.getenv("ENABLE_NETWORK_WEATHER"), False)
    )
    enable_network_geocode: bool = field(
        default_factory=lambda: not _offline() and _as_bool(os.getenv("ENABLE_NETWORK_GEOCODE"), False)
    )

    app_db_path: Path = field(
        default_factory=lambda: _data_path("APP_DB_PATH", "data/suanmin_app.sqlite")
    )
    mock_db_path: Path = field(
        default_factory=lambda: _data_path("MOCK_DB_PATH", "data/mock_test_db.sqlite")
    )
    trace_log_path: Path = field(
        default_factory=lambda: _data_path("TRACE_LOG_PATH", "logs/trace_log.jsonl")
    )
    knowledge_dir: Path = field(default_factory=lambda: PROJECT_ROOT / os.getenv("KNOWLEDGE_DIR", "knowledge_base"))
    knowledge_index_dir: Path = field(
        default_factory=lambda: _data_path("KNOWLEDGE_INDEX_DIR", "knowledge_base/index")
    )
    providers_file: Path = field(
        default_factory=lambda: _data_path("PROVIDERS_FILE", "backend/config/providers.json")
    )
    frontend_dist: Path = field(default_factory=lambda: PROJECT_ROOT / "frontend" / "dist")
    admin_password: str = field(default_factory=lambda: os.getenv("ADMIN_PASSWORD", "").strip(), repr=False)

    def __post_init__(self) -> None:
        if min(self.requests_per_minute, self.turns_per_minute, self.daily_online_turns) <= 0:
            raise ValueError("服务请求配额必须为正整数。")
        for price in (self.llm_price_input_per_1m, self.llm_price_output_per_1m):
            if not math.isfinite(price) or price < 0:
                raise ValueError("模型估算单价必须为非负有限数。")
        if self.public:
            # Older deployments used 200k output tokens and zero to mean unlimited.
            for key, cap, fallback in (
                ("llm_max_tokens", 8192, 1600),
                ("turn_hard_timeout_seconds", 180, 85),
                ("llm_timeout_seconds", 120, 45),
            ):
                value = getattr(self, key)
                value = value if math.isfinite(value) and value > 0 else fallback
                object.__setattr__(self, key, min(value, cap))
            object.__setattr__(self, "llm_timeout_seconds", min(self.llm_timeout_seconds, self.turn_hard_timeout_seconds))
            object.__setattr__(self, "trace_include_content", False)

    @property
    def display_model(self) -> str:
        if self.public and not self.llm_api_key:
            return "offline"
        return self.llm_model


class ProviderStore:
    """Server-side provider registry; api_key is never returned to clients."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._path = settings.providers_file

    def _load_raw(self, *, for_update: bool = False) -> list[dict[str, Any]]:
        if self._settings.offline or not self._path.exists():
            return []
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, list) or not all(
                isinstance(entry, dict) and isinstance(entry.get("id"), str) for entry in data
            ):
                raise ValueError
            return data
        except (OSError, ValueError) as exc:
            if for_update:
                raise ValueError("模型配置无法读取，请先恢复已有文件。") from exc
            return []

    def _save_raw(self, items: list[dict[str, Any]]) -> None:
        if self._settings.offline:
            raise ValueError("离线模式下已停用模型配置。")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Keep the previous file intact if a write is interrupted.
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self._path.parent, delete=False
            ) as out:
                temp_path = Path(out.name)
                json.dump(items, out, ensure_ascii=False, indent=2)
                out.flush()
                os.fsync(out.fileno())
            temp_path.replace(self._path)
        except OSError as exc:
            raise ValueError("模型配置保存失败，请检查存储空间和目录权限。") from exc
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def list_public(self) -> list[dict[str, Any]]:
        if self._settings.public:
            # A client selects by ID. Only the server resolves connection details.
            return [
                {"id": "env-default", "model": self._settings.display_model},
                *({"id": p["id"], "model": p.get("model", "")} for p in self._load_raw()),
            ]
        if self._settings.llm_source == "codex":
            default_label = f"Codex 继承 ({self._settings.llm_model})"
        elif self._settings.llm_api_key:
            default_label = f"默认模型 ({self._settings.llm_model})"
        else:
            default_label = "离线确定性引擎 (未配置 API Key)"

        default_entry = {
            "id": "env-default",
            "label": default_label,
            "model": self._settings.llm_model,
            "wireApi": self._settings.llm_wire_api,
            "source": self._settings.llm_source,
            "hasApiKey": bool(self._settings.llm_api_key),
            "builtin": True,
        }
        custom = [
            {
                "id": p["id"],
                "label": p.get("label") or p["id"],
                "baseUrl": p.get("baseUrl", ""),
                "model": p.get("model", ""),
                "wireApi": p.get("wireApi", "chat"),
                "source": "custom",
                "hasApiKey": bool(p.get("apiKey")),
                "builtin": False,
            }
            for p in self._load_raw()
        ]
        return [default_entry, *custom]

    def get_raw(self, provider_id: str | None) -> dict[str, Any]:
        if not provider_id or provider_id == "env-default":
            return {
                "id": "env-default",
                "baseUrl": self._settings.llm_base_url,
                "apiKey": self._settings.llm_api_key,
                "model": self._settings.llm_model,
                "wireApi": self._settings.llm_wire_api,
                "source": self._settings.llm_source,
            }
        for p in self._load_raw():
            if p.get("id") == provider_id:
                return dict(p)
        return self.get_raw("env-default")

    def upsert(self, payload: dict[str, Any]) -> dict[str, Any]:
        pid = str(payload.get("id") or "").strip() or f"custom-{os.urandom(4).hex()}"
        label = str(payload.get("label") or pid).strip()
        base_url = str(payload.get("baseUrl") or "").strip()
        model = str(payload.get("model") or "").strip()
        wire_api = str(payload.get("wireApi") or "chat").strip()
        api_key = str(payload.get("apiKey") or "").strip()
        if not base_url or not model:
            raise ValueError("baseUrl 与 model 不能为空。")
        url = urlsplit(base_url)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError("请填写不含账号、口令或查询参数的模型服务地址。")
        if self._settings.public and url.scheme != "https":
            raise ValueError("公开服务的模型地址必须使用 HTTPS。")
        if pid == "env-default" or wire_api not in {"chat", "responses"}:
            raise ValueError("模型配置编号或接口类型无效。")
        items = self._load_raw(for_update=True)
        existing = next((x for x in items if x.get("id") == pid), None)
        if existing and not api_key:
            if existing.get("apiKey") and existing.get("baseUrl") != base_url:
                raise ValueError("更换服务地址时请重新填写模型密钥。")
            api_key = existing.get("apiKey", "")
        record = {
            "id": pid,
            "label": label,
            "baseUrl": base_url,
            "model": model,
            "wireApi": wire_api,
            "apiKey": api_key,
        }
        new_items = [x for x in items if x.get("id") != pid] + [record]
        self._save_raw(new_items)
        if self._settings.public:
            return {"id": pid, "model": model}
        return {
            "id": pid,
            "label": label,
            "baseUrl": base_url,
            "model": model,
            "wireApi": wire_api,
            "hasApiKey": bool(api_key),
            "builtin": False,
        }

    def remove(self, provider_id: str) -> bool:
        if provider_id == "env-default":
            raise ValueError("默认内置配置不可删除。")
        items = self._load_raw(for_update=True)
        remaining = [x for x in items if x.get("id") != provider_id]
        if len(remaining) == len(items):
            return False
        self._save_raw(remaining)
        return True


def get_settings() -> Settings:
    return Settings()
