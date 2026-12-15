"""Read-only HTTP adapter. No backend state or model provider is initialized."""

from collections.abc import Iterable
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .tools import Tool, registry


def _endpoint(tool: Tool):
    def invoke(payload: tool.inputs) -> dict:
        try:
            return tool.run(**payload.model_dump())
        except ValueError:
            raise HTTPException(422, "Invalid tool arguments.") from None
    return invoke


def create_app(kb: str | Path | None = None, *, extra_tools: Iterable[Tool] = ()) -> FastAPI:
    app = FastAPI(title="Suanmin offline tools", version="1", redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Validation errors normally echo fields from the request body.
        return JSONResponse(status_code=422, content={"detail": "Invalid tool arguments."})

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    for tool in registry(kb, extra_tools).values():
        app.add_api_route(
            f"/v1/{tool.name}", _endpoint(tool), methods=["POST"],
            name=tool.name, description=tool.description,
        )
    return app
