"""Source records for local notes. Bibliographic assertions come only from the files."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from backend.ontology.schemas import KnowledgeSystem, SourceRecord


def source_record(path: Path, text: str, system: KnowledgeSystem) -> SourceRecord:
    # Physical location may differ from the retrieval system. Never publish absolute paths.
    root = next((p for p in path.parents if p.name in {s.value for s in KnowledgeSystem}), None)
    relative = path.relative_to(root.parent).as_posix() if root else f"{system.value}/{path.name}"
    first = text.splitlines()[:8]
    header = "\n".join(first)
    # Preserve qualifications such as 传 and 旧题. These describe cited works, not the editor.
    author = period = edition = None
    if "清·余春台编订《穷通宝典》" in header:
        author, period = "余春台编订", "清"
    elif "明·万民英《三命通会》" in header and "徐升编" in header:
        author, period = "万民英、刘基（传）、任铁樵评注、徐子平（传）、徐升编", "宋、明、清"
    elif "清·沈孝瞻《子平真诠》" in header and "旧题唐·张果" in header:
        author, period = "沈孝瞻、韦千里、官修、张楠、张果（旧题）", "唐（旧题）、明、清、民国"
    elif "Waite《The Pictorial Key to the Tarot》(1911)" in header:
        author, period = "Waite", "1911"
        edition = "The Pictorial Key to the Tarot（文中所列参考书）"
    elif "春秋繁露" in header and "（董仲舒）" in header:
        author = "董仲舒"
    links = re.findall(r"https?://[a-zA-Z0-9._~:/?#@!$&'*+,;=%-]+", text)
    return SourceRecord(
        path=relative,
        title=next((s[2:].strip() for s in first if s.startswith("# ")), path.stem),
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        author=author, period=period, edition=edition,
        links=list(dict.fromkeys(link.rstrip(".,;") for link in links)),
        rights_note="文档称所引古籍属公有领域，整理稿授权待核实" if "公有领域" in header else None,
    )
