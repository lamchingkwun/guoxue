"""Lightweight zero-dependency HMAC-SHA256 Admin Session Authenticator.

Security model:
- In restricted mode:
  * Requires `ADMIN_PASSWORD` env var to be configured. If unset, admin access is locked.
  * Password verified via constant-time `hmac.compare_digest`.
- On local loopback dev (`127.0.0.1` / `localhost` / `::1`):
  * If `ADMIN_PASSWORD` is configured, verifies against it.
  * If `ADMIN_PASSWORD` is unset, allows convenient localhost login (default dev passcode
    `suanmin-admin` or one-click localhost unlock) while warning to set `ADMIN_PASSWORD`
    before public deployment.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from typing import Any


class AdminAuthManager:
    """Issues and verifies signed short-lived admin tokens with server-side revocation."""

    TOKEN_TTL_SECONDS = 24 * 3600

    def __init__(self, password: str = "") -> None:
        self._password = (password or "").strip()
        # Ephemeral per-process HMAC signing secret + active token set
        self._secret = secrets.token_bytes(32)
        self._active_tokens: dict[str, tuple[float, str]] = {}

    @property
    def password_configured(self) -> bool:
        return bool(self._password or os.getenv("ADMIN_PASSWORD", "").strip())

    def _effective_password(self) -> str:
        return (os.getenv("ADMIN_PASSWORD", "").strip() or self._password).strip()

    def _prune(self) -> None:
        now = time.time()
        expired = [tok for tok, (exp, _) in self._active_tokens.items() if exp <= now]
        for tok in expired:
            self._active_tokens.pop(tok, None)

    def _issue_token(self, role: str = "admin") -> tuple[str, float]:
        self._prune()
        nonce = secrets.token_hex(18)
        exp = time.time() + self.TOKEN_TTL_SECONDS
        payload = f"{nonce}.{int(exp)}"
        sig = hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
        token = f"adm_{payload}.{sig}"
        self._active_tokens[token] = (exp, role)
        return token, exp

    def verify_token(self, token: str | None) -> bool:
        if not token:
            return False
        self._prune()
        return self.role_for(token) == "admin"

    def role_for(self, token: str | None) -> str | None:
        self._prune()
        entry = self._active_tokens.get((token or "").strip())
        return entry[1] if entry else None

    def revoke_token(self, token: str | None) -> None:
        if token:
            self._active_tokens.pop(token.strip(), None)

    def auth_status(self, *, token: str | None, is_local_dev: bool) -> dict[str, Any]:
        configured = self.password_configured
        cloud_locked = (not is_local_dev) and (not configured)
        role = self.role_for(token)
        authenticated = role is not None
        return {
            "authenticated": authenticated,
            "role": role,
            "is_local_dev": is_local_dev,
            "password_configured": configured,
            "cloud_locked": cloud_locked,
            "local_quick_unlock": is_local_dev and (not configured),
            "default_local_hint": "suanmin-admin" if (is_local_dev and not configured) else None,
        }

    def login(
        self,
        *,
        password: str | None,
        is_local_dev: bool,
        quick_local: bool = False,
    ) -> dict[str, Any]:
        eff = self._effective_password()
        if not is_local_dev and not eff:
            raise PermissionError("云端环境未设置 ADMIN_PASSWORD 环境变量，管理后台已自动锁定以保护访客数据。")

        role = "admin"
        if eff:
            candidate = (password or "").strip()
            if not candidate or not hmac.compare_digest(candidate.encode("utf-8"), eff.encode("utf-8")):
                viewer = os.getenv("OVERVIEW_PASSWORD", "").strip()
                if not viewer or not hmac.compare_digest(candidate.encode("utf-8"), viewer.encode("utf-8")):
                    raise PermissionError("管理员口令不正确，请重新输入。")
                role = "overview"
        else:
            # Local loopback dev with no ADMIN_PASSWORD set: allow quick unlock or default dev password
            if not quick_local:
                candidate = (password or "").strip()
                if not hmac.compare_digest(candidate.encode("utf-8"), b"suanmin-admin"):
                    raise PermissionError("本机开发默认口令为 suanmin-admin，或点击「本机一键免密进入」。")

        token, exp = self._issue_token(role)
        return {
            "ok": True,
            "token": token,
            "role": role,
            "expires_at": int(exp),
            "is_local_dev": is_local_dev,
            "password_configured": bool(eff),
        }
