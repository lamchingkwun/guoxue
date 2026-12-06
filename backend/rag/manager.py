"""Knowledge Base Document Manager (Safe CRUD + Live Hybrid Reindex).

SECURITY:
- Strictly confines every read/write/delete to the three known domain folders
  under `knowledge_base/` (`bazi_classics`, `huangli_folklore`, `astrology_tarot`).
- Filenames are validated against a strict allowlist (no `/`, `\\`, `..`, or null bytes).
- Every mutation immediately rebuilds the in-memory & persisted HybridKnowledgeBase
  index so subsequent chats and test searches see updates immediately.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.ontology.schemas import KnowledgeSystem
from backend.rag.chunker import BOOK_TITLE_MAP, chunk_markdown_file
from backend.rag.retriever import HybridKnowledgeBase

SYSTEM_DIRS: dict[KnowledgeSystem, str] = {
    KnowledgeSystem.BAZI_CLASSICS: "bazi_classics",
    KnowledgeSystem.HUANGLI_FOLKLORE: "huangli_folklore",
    KnowledgeSystem.ASTROLOGY_TAROT: "astrology_tarot",
}

SYSTEM_LABELS: dict[KnowledgeSystem, str] = {
    KnowledgeSystem.BAZI_CLASSICS: "八字典籍",
    KnowledgeSystem.HUANGLI_FOLKLORE: "黄历民俗",
    KnowledgeSystem.ASTROLOGY_TAROT: "占星塔罗",
}

# Allow alphanumeric, Chinese characters, hyphens, underscores; optional nested subdir for astrology_tarot
_SAFE_REL_PATH_RE = re.compile(r"^(?:[a-zA-Z0-9_-]+/)?[\u4e00-\u9fa5a-zA-Z0-9_-]{1,64}\.md$")


class KnowledgeBaseManager:
    """Safe CRUD manager synchronized with HybridKnowledgeBase."""

    def __init__(self, kb: HybridKnowledgeBase) -> None:
        self.kb = kb
        self.knowledge_dir = kb.knowledge_dir

    def _system_root(self, system: KnowledgeSystem | str) -> tuple[KnowledgeSystem, Path]:
        sys_enum = system if isinstance(system, KnowledgeSystem) else KnowledgeSystem(system)
        root = (self.knowledge_dir / SYSTEM_DIRS[sys_enum]).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return sys_enum, root

    def _safe_doc_path(self, system: KnowledgeSystem | str, rel_name: str) -> tuple[KnowledgeSystem, Path, str]:
        sys_enum, root = self._system_root(system)
        normalized = rel_name.strip().replace("\\", "/")
        if not normalized.endswith(".md"):
            normalized += ".md"
        if ".." in normalized or normalized.startswith("/") or not _SAFE_REL_PATH_RE.match(normalized):
            raise ValueError("文档名仅支持中英文、数字、连字符与下划线（如 custom-notes.md），禁止包含路径穿越字符。")
        target = (root / normalized).resolve()
        if root not in target.parents:
            raise ValueError("非法路径：超出领域知识库目录边界。")
        return sys_enum, target, normalized

    def list_documents(self, system: str | None = None) -> dict[str, Any]:
        systems = [KnowledgeSystem(system)] if system else list(KnowledgeSystem)
        docs: list[dict[str, Any]] = []
        counts_by_system: dict[str, dict[str, int]] = {}

        # Count chunks per (system, source_file)
        chunk_counts: dict[tuple[str, str], int] = {}
        for c in self.kb.chunk_lookup.values():
            key = (c["system"], c["source_file"])
            chunk_counts[key] = chunk_counts.get(key, 0) + 1

        for sys_enum in systems:
            _, root = self._system_root(sys_enum)
            sys_docs = 0
            for md in sorted(root.rglob("*.md")):
                rel = md.relative_to(root).as_posix()
                stat = md.stat()
                title = BOOK_TITLE_MAP.get(md.name, (f"《{md.stem}》", ""))[0]
                # Try reading first H1 heading as display title for custom files
                try:
                    first_line = md.read_text(encoding="utf-8", errors="ignore").splitlines()[:5]
                    for ln in first_line:
                        if ln.startswith("# "):
                            title = ln[2:].strip()
                            break
                except OSError:
                    pass
                c_cnt = chunk_counts.get((sys_enum.value, md.name), 0)
                docs.append({
                    "system": sys_enum.value,
                    "system_label": SYSTEM_LABELS[sys_enum],
                    "filename": rel,
                    "basename": md.name,
                    "title": title,
                    "bytes": stat.st_size,
                    "chunk_count": c_cnt,
                    "updated_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                })
                sys_docs += 1
            counts_by_system[sys_enum.value] = {
                "label": SYSTEM_LABELS[sys_enum],
                "docs": sys_docs,
                "chunks": self.kb.stats().get(sys_enum.value, 0),
            }

        return {
            "systems": counts_by_system,
            "total_docs": len(docs),
            "total_chunks": sum(self.kb.stats().values()),
            "documents": docs,
        }

    def read_document(self, system: str, rel_name: str) -> dict[str, Any]:
        sys_enum, target, normalized = self._safe_doc_path(system, rel_name)
        if not target.is_file():
            raise FileNotFoundError(f"未找到文档：{normalized}")
        content = target.read_text(encoding="utf-8", errors="ignore")
        chunks = chunk_markdown_file(target, sys_enum)
        stat = target.stat()
        return {
            "system": sys_enum.value,
            "system_label": SYSTEM_LABELS[sys_enum],
            "filename": normalized,
            "content": content,
            "bytes": stat.st_size,
            "chunk_count": len(chunks),
            "chunks": chunks,
            "updated_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        }

    def create_document(self, system: str, filename: str, content: str, overwrite: bool = False) -> dict[str, Any]:
        sys_enum, target, normalized = self._safe_doc_path(system, filename)
        if target.exists() and not overwrite:
            raise FileExistsError(f"文档「{normalized}」已存在，请更换名称或选择编辑。")
        body = (content or "").strip()
        if len(body) < 10:
            raise ValueError("文档内容过短（至少需要 10 个字符）。")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body + "\n", encoding="utf-8")
        index_stats = self.kb.build_and_save()
        doc = self.read_document(sys_enum.value, normalized)
        return {"ok": True, "document": doc, "index_stats": index_stats}

    def update_document(self, system: str, rel_name: str, content: str) -> dict[str, Any]:
        sys_enum, target, normalized = self._safe_doc_path(system, rel_name)
        if not target.is_file():
            raise FileNotFoundError(f"未找到文档：{normalized}")
        body = (content or "").strip()
        if len(body) < 10:
            raise ValueError("文档内容过短（至少需要 10 个字符）。")
        target.write_text(body + "\n", encoding="utf-8")
        index_stats = self.kb.build_and_save()
        doc = self.read_document(sys_enum.value, normalized)
        return {"ok": True, "document": doc, "index_stats": index_stats}

    def delete_document(self, system: str, rel_name: str) -> dict[str, Any]:
        sys_enum, target, normalized = self._safe_doc_path(system, rel_name)
        if not target.is_file():
            raise FileNotFoundError(f"未找到文档：{normalized}")
        target.unlink()
        index_stats = self.kb.build_and_save()
        return {"ok": True, "deleted": normalized, "system": sys_enum.value, "index_stats": index_stats}

    def reindex(self) -> dict[str, Any]:
        stats = self.kb.build_and_save()
        return {"ok": True, "index_stats": stats, "total_chunks": sum(stats.values())}
