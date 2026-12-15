"""Auth-Protected Admin Operations Console APIRouter."""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from backend.runtime import MinuteQuota


class AdminLoginRequest(BaseModel):
    password: str | None = Field(default=None, max_length=512)
    quick_local: bool = False


def build_admin_router(
    *,
    settings: Any,
    kb: Any,
    provider_store: Any,
    state_store: Any,
    admin_auth: Any,
    admin_service: Any,
    admin_token_from: Callable[[Request], str | None],
    require_admin: Callable[[Request], None],
    is_local_dev_request: Callable[[Request], bool],
) -> APIRouter:
    router = APIRouter(prefix="/api/admin", tags=["admin"])

    logins = MinuteQuota()

    @router.get("/auth/status")
    async def admin_auth_status(request: Request) -> dict[str, Any]:
        return admin_auth.auth_status(
            token=admin_token_from(request),
            is_local_dev=is_local_dev_request(request),
        )

    @router.post("/login")
    async def admin_login(req: AdminLoginRequest, request: Request) -> dict[str, Any]:
        if settings.public:
            wait = logins.retry_after(request.client.host if request.client else "unknown", 6)
            if wait:
                raise HTTPException(status_code=429, detail="请稍后再尝试登录。", headers={"Retry-After":str(wait)})
        try:
            return admin_auth.login(
                password=req.password,
                is_local_dev=is_local_dev_request(request),
                quick_local=req.quick_local,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    @router.post("/logout")
    async def admin_logout(request: Request) -> dict[str, Any]:
        admin_auth.revoke_token(admin_token_from(request))
        return {"ok": True}

    @router.get("/overview")
    async def admin_overview(request: Request) -> dict[str, Any]:
        read_only = admin_auth.role_for(admin_token_from(request)) == "overview"
        if not read_only:
            require_admin(request)
        data = admin_service.get_overview(
            settings=settings,
            kb=kb,
            provider_store=provider_store,
            active_session_count=len(getattr(state_store, "_sessions", {})),
        )

        if read_only:
            data["runtime"] = {k: data["runtime"][k] for k in ("is_cloud", "uptime_sec", "llm_max_tokens")}
            data["storage"] = {"app_db": {k: data["storage"]["app_db"].get(k, 0)
                                         for k in ("profiles", "visitors", "reports")}}
            data["block_reasons"] = []
        return data

    @router.get("/traces")
    async def admin_traces(
        request: Request,
        status: str = "all",
        q: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        require_admin(request)
        return admin_service.list_traces(status=status, query=q, limit=limit, offset=offset)

    @router.get("/traces/export")
    async def admin_export_traces(request: Request) -> FileResponse:
        require_admin(request)
        if not settings.trace_log_path.exists():
            raise HTTPException(status_code=404, detail="尚无推演轨迹日志文件。")
        return FileResponse(
            path=str(settings.trace_log_path),
            media_type="application/x-ndjson",
            filename="suanmin_trace_log.jsonl",
        )

    @router.get("/database/{table}")
    async def admin_database_table(request: Request, table: str, limit: int = 80) -> dict[str, Any]:
        require_admin(request)
        try:
            return admin_service.list_database_table(table=table, limit=limit)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/database/{table}/{record_id}")
    async def admin_database_delete(request: Request, table: str, record_id: str) -> dict[str, Any]:
        require_admin(request)
        try:
            ok = admin_service.delete_database_record(table=table, record_id=record_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=404, detail="记录不存在或已删除。")
        return {"ok": True}

    @router.get("/evals")
    async def admin_evals(request: Request) -> dict[str, Any]:
        require_admin(request)
        return admin_service.get_eval_summary()

    return router
