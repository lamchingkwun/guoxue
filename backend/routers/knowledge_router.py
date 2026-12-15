"""Knowledge Base CRUD, Chunk Retrieval & Live Hybrid Search APIRouter."""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.ontology.schemas import KnowledgeSystem
from backend.tools.knowledge_tool import search_knowledge


class KnowledgeDocCreateRequest(BaseModel):
    system: KnowledgeSystem
    filename: str
    content: str
    overwrite: bool = False


class KnowledgeDocUpdateRequest(BaseModel):
    content: str


class KnowledgeSearchRequest(BaseModel):
    system: KnowledgeSystem
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=50)


def build_knowledge_router(
    *,
    kb: Any,
    kb_manager: Any,
    require_admin: Callable[[Request], None],
) -> APIRouter:
    router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

    @router.get("/chunk/{chunk_id}")
    async def get_knowledge_chunk(chunk_id: str) -> dict[str, Any]:
        chunk = kb.get_chunk(chunk_id)
        if not chunk:
            raise HTTPException(status_code=404, detail="未找到对应典籍片段")
        return chunk

    @router.get("/docs")
    async def list_knowledge_docs(system: str | None = None) -> dict[str, Any]:
        try:
            return kb_manager.list_documents(system=system)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/docs/{system}/{filename:path}")
    async def read_knowledge_doc(system: str, filename: str) -> dict[str, Any]:
        try:
            return kb_manager.read_document(system, filename)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/docs")
    async def create_knowledge_doc(req: KnowledgeDocCreateRequest, request: Request) -> dict[str, Any]:
        require_admin(request)
        try:
            return kb_manager.create_document(
                system=req.system.value,
                filename=req.filename,
                content=req.content,
                overwrite=req.overwrite,
            )
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.put("/docs/{system}/{filename:path}")
    async def update_knowledge_doc(
        system: str,
        filename: str,
        req: KnowledgeDocUpdateRequest,
        request: Request,
    ) -> dict[str, Any]:
        require_admin(request)
        try:
            return kb_manager.update_document(system, filename, req.content)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/docs/{system}/{filename:path}")
    async def delete_knowledge_doc(system: str, filename: str, request: Request) -> dict[str, Any]:
        require_admin(request)
        try:
            return kb_manager.delete_document(system, filename)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/search")
    async def test_knowledge_search(req: KnowledgeSearchRequest) -> dict[str, Any]:
        return search_knowledge(kb=kb, system=req.system, query=req.query, top_k=req.top_k)

    @router.post("/reindex")
    async def reindex_knowledge(request: Request) -> dict[str, Any]:
        require_admin(request)
        return kb_manager.reindex()

    return router
