"""Export canonical offline static assets for Browser Local-First Engine (<5ms UX).

Generates:
1. frontend/src/data/cities.json       — Offline 340+ China & global cities (eliminates /api/tools/cities RTT)
2. frontend/public/kb-index.json       — Clean 668-chunk Knowledge Base + 50 doc index for <5ms offline BM25 search & hover citation preview
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.ontology.schemas import KnowledgeSystem
from backend.rag.chunker import load_all_chunks
from backend.rag.provenance import source_record
from backend.tools.bazi_tool import _CITIES as OFFLINE_CITIES


def export_cities() -> int:
    hot_names = {
        "北京", "上海", "广州", "深圳", "杭州", "成都", "重庆", "武汉",
        "南京", "西安", "苏州", "天津", "长沙", "郑州", "厦门", "青岛",
        "香港", "澳门", "台北",
    }
    province_order = [
        "直辖市", "广东", "浙江", "江苏", "山东", "四川", "河南", "湖北", "湖南",
        "福建", "河北", "安徽", "江西", "陕西", "山西", "辽宁", "吉林", "黑龙江",
        "云南", "贵州", "广西", "甘肃", "内蒙古", "新疆", "海南", "宁夏", "青海",
        "西藏", "港澳台", "海外",
    ]
    items = []
    seen_display: set[str] = set()
    seen_provinces: set[str] = set()
    for name, info in OFFLINE_CITIES.items():
        disp = info.get("display_name") or name
        if disp in seen_display:
            continue
        seen_display.add(disp)
        lon = float(info.get("lon", 120.0))
        lat = float(info.get("lat", 0.0))
        tz = str(info.get("tz", "Asia/Shanghai"))
        offset_min = round((lon - 120.0) * 4.0, 1) if tz == "Asia/Shanghai" else None
        province = str(
            info.get("province")
            or (
                "港澳台"
                if tz in {"Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei"}
                else ("国内城市" if tz == "Asia/Shanghai" else "海外")
            )
        )
        seen_provinces.add(province)
        is_hot = name in hot_names
        if is_hot:
            group = "热门城市"
        elif tz == "Asia/Shanghai":
            group = "国内城市"
        elif tz in {"Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei"}:
            group = "港澳台"
        else:
            group = "海外城市"
        items.append(
            {
                "name": name,
                "display_name": disp,
                "province": province,
                "lon": round(lon, 2),
                "lat": round(lat, 2),
                "tz": tz,
                "offset_min": offset_min,
                "is_hot": is_hot,
                "group": group,
            }
        )
    ordered_provinces = [p for p in province_order if p in seen_provinces] + [
        p for p in sorted(seen_provinces) if p not in province_order
    ]

    out_path = ROOT / "frontend" / "src" / "data" / "cities.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"cities": items, "provinces": ordered_provinces, "total": len(items)}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return len(items)


def export_kb_index() -> tuple[int, int]:
    kb_dir = ROOT / "knowledge_base"
    by_sys = load_all_chunks(kb_dir)

    chunks_out = []
    chunk_counts_by_file: dict[str, int] = {}
    for sys_enum, chunks in by_sys.items():
        for c in chunks:
            chunks_out.append(
                {
                    "id": c["chunk_id"],
                    "s": c["system"],
                    "b": c["book"],
                    "c": c["chapter"],
                    "f": c["source_file"],
                    "p": c["source"]["path"],
                    "l": c["section_line"],
                    "t": c["excerpt"],
                }
            )
            key = c["source"]["path"]
            chunk_counts_by_file[key] = chunk_counts_by_file.get(key, 0) + 1

    docs_out = []
    for sys_key in ("bazi_classics", "huangli_folklore", "astrology_tarot"):
        folder = kb_dir / sys_key
        if not folder.exists():
            continue
        for md in sorted(folder.rglob("*.md")):
            rel = md.relative_to(folder).as_posix()
            raw = md.read_text(encoding="utf-8")
            source = source_record(md, raw, KnowledgeSystem(sys_key))
            docs_out.append(
                {
                    "system": sys_key,
                    "filename": rel,
                    "basename": md.name,
                    "title": source.title,
                    "source": source.model_dump(),
                    "content": raw,
                    "size_bytes": len(raw.encode("utf-8")),
                    "chunk_count": chunk_counts_by_file.get(source.path, 0),
                }
            )

    payload = {
        "version": 2,
        "total_docs": len(docs_out),
        "total_chunks": len(chunks_out),
        "counts": {k.value: len(v) for k, v in by_sys.items()},
        "docs": docs_out,
        "chunks": chunks_out,
    }
    out_path = ROOT / "frontend" / "public" / "kb-index.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return len(docs_out), len(chunks_out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--knowledge-only", action="store_true", help="Leave the city data unchanged.")
    args = parser.parse_args()
    if not args.knowledge_only:
        n_cities = export_cities()
        c_size = (ROOT / "frontend" / "src" / "data" / "cities.json").stat().st_size
        print(f"Exported cities.json: {n_cities} cities ({c_size / 1024:.1f} KB)")
    n_docs, n_chunks = export_kb_index()
    kb_size = (ROOT / "frontend" / "public" / "kb-index.json").stat().st_size
    print(f"Exported kb-index.json: {n_docs} docs, {n_chunks} chunks ({kb_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
