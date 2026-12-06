"""Build and verify the three isolated domain Hybrid RAG indices."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import get_settings
from backend.ontology.schemas import KnowledgeSystem
from backend.rag.retriever import HybridKnowledgeBase


def main() -> None:
    settings = get_settings()
    kb = HybridKnowledgeBase(settings.knowledge_dir, settings.knowledge_index_dir)
    stats = kb.build_and_save()
    print("Built Hybrid Knowledge Base Index:")
    for k, v in stats.items():
        print(f"  - {k}: {v} chunks")
    print(f"  Total: {sum(stats.values())} chunks")

    # Quick smoke queries verifying isolation & insufficient-evidence behavior
    tests = [
        (KnowledgeSystem.BAZI_CLASSICS, "己土生于巳月 调候用神 穷通宝典"),
        (KnowledgeSystem.HUANGLI_FOLKLORE, "立券 交易 签约 冲煞 协纪辨方书"),
        (KnowledgeSystem.ASTROLOGY_TAROT, "太阳金牛座 黄金黎明 塔罗 占星对应"),
        (KnowledgeSystem.BAZI_CLASSICS, "量子纠缠超导芯片光刻机参数"),
    ]
    for sys_k, q in tests:
        res = kb.search(system=sys_k, query=q, top_k=3)
        top = res["chunks"][0] if res["chunks"] else None
        print(
            f"\n[{sys_k.value}] Q={q!r}\n"
            f"  insufficient={res['insufficient_evidence']} bm25={res['max_bm25']} sem={res['max_semantic']}"
        )
        if top:
            print(f"  top1={top.chunk_id} {top.book} / {top.chapter} (score={top.score})")


if __name__ == "__main__":
    main()
