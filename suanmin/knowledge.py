"""Literal, citation-preserving lookup in the shipped index or a private directory."""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator


def _markdown(root: Path) -> Iterator[dict[str, Any]]:
    """Read text only. Never follow links or expose an absolute path to a caller."""
    if not root.is_dir():
        raise ValueError("Expected a directory of UTF-8 Markdown files.")
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if (not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root)
                or any(part.startswith(".") for part in rel.parts)):
            continue
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        try:
            lines = raw.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError:
            raise ValueError("Custom Markdown must use UTF-8.") from None
        book = chapter = path.stem
        # Split on headings and keep each match tied to its original line.
        for number, line in enumerate(lines, 1):
            if heading := re.match(r"^(#{1,6})\s+(.+)", line):
                chapter = heading[2].strip()
                if heading[1] == "#":
                    book = chapter
            elif line.strip():
                key = f"{rel.as_posix()}:{number}".encode()
                yield {
                    "chunk_id": "MD-" + hashlib.sha256(key).hexdigest()[:16],
                    "system": "custom", "book": book, "chapter": chapter,
                    "source_file": rel.as_posix(), "line": number,
                    "sha256": digest, "excerpt": line.strip(),
                }


def _bundled() -> Iterator[dict[str, Any]]:
    path = Path(__file__).with_name("data") / "kb-index.json"
    if not path.exists():
        path = Path(__file__).resolve().parents[1] / "frontend/public/kb-index.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    sources = {doc["source"]["path"]: doc["source"] for doc in data["docs"]}
    for chunk in data["chunks"]:
        source = sources[chunk["p"]]
        yield {
            "chunk_id": chunk["id"], "system": chunk["s"], "book": chunk["b"],
            "chapter": chunk["c"], "source_file": chunk["p"], "line": chunk["l"],
            "sha256": source["sha256"], "review_status": source["review_status"],
            "excerpt": chunk["t"],
        }


class KnowledgeBase:
    """An in-memory snapshot. Passing a directory *replaces* the bundled collection."""

    def __init__(self, kb: str | Path | None = None):
        rows = _bundled() if kb is None else _markdown(Path(kb).resolve())
        self._chunks = list(rows)
        if not self._chunks:
            raise ValueError("No searchable Markdown text found.")

    def __len__(self) -> int:
        return len(self._chunks)

    def search(self, query: str, limit: int = 5) -> dict[str, Any]:
        """Find all whitespace-separated terms, preferring matches in headings."""
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("Use a non-empty query up to 200 characters.")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Expected a limit between 1 and 20.")
        terms = set(query.casefold().split())
        matches = []
        for row in self._chunks:
            title = f"{row['chunk_id']} {row['book']} {row['chapter']}".casefold()
            excerpt = row["excerpt"].casefold()
            if all(term in title or term in excerpt for term in terms):
                score = sum(3 * title.count(term) + excerpt.count(term) for term in terms)
                matches.append({**row, "score": score})
        matches.sort(key=lambda hit: (-hit["score"], hit["chunk_id"]))
        return {"chunks": matches[:limit], "insufficient_evidence": not matches}


@lru_cache(maxsize=1)
def _default_library() -> KnowledgeBase:
    return KnowledgeBase()


def search(query: str, limit: int = 5, *, kb: str | Path | None = None) -> dict[str, Any]:
    """Look up citations in the bundled collection or a separate Markdown directory."""
    library = _default_library() if kb is None else KnowledgeBase(kb)
    return library.search(query, limit)
