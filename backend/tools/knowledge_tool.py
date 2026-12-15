"""Read-Only Tool 6: System-Routed Knowledge Retrieval Tool."""

from __future__ import annotations

from typing import Any

from backend.ontology.schemas import KnowledgeSystem
from backend.rag.retriever import HybridKnowledgeBase


def search_knowledge(
    *,
    kb: HybridKnowledgeBase,
    system: KnowledgeSystem | str,
    query: str,
    top_k: int = 4,
) -> dict[str, Any]:
    """Search strictly inside the specified domain knowledge library."""
    sys_enum = system if isinstance(system, KnowledgeSystem) else KnowledgeSystem(system)
    res = kb.search(system=sys_enum, query=query, top_k=top_k)
    chunks = res["chunks"]
    return {
        "system": sys_enum.value,
        "query": query,
        "insufficient_evidence": res["insufficient_evidence"],
        "max_bm25": res["max_bm25"],
        "max_semantic": res["max_semantic"],
        "hit_count": len(chunks),
        "chunks": [c.model_dump() for c in chunks],
        "warnings": (
            [f"在「{sys_enum.value}」知识库中未检索到足够相关的典籍依据，应如实告知资料不足。"]
            if res["insufficient_evidence"]
            else []
        ),
    }
