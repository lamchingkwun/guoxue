"""System-Routed Hybrid Retriever (BM25 + Dense Semantic Vector + RRF Fusion).

Guarantees:
1. Strict per-system partitioning: a query to `bazi_classics` NEVER returns
   chunks from `huangli_folklore` or `astrology_tarot`.
2. Hybrid recall: combines jieba-tokenized BM25Okapi (exact terms, stems,
   classics, shensha) with dense SVD semantic vectors (or OpenAI embeddings)
   via Reciprocal Rank Fusion (RRF, k=60).
3. Calibrated insufficient-evidence detection so out-of-corpus queries return
   `insufficient_evidence=True` instead of forcing irrelevant citations.
"""

from __future__ import annotations

import json
import pickle
import re
import threading
from pathlib import Path
from typing import Any

from backend.ontology.schemas import CitationChunk, KnowledgeSystem
from backend.rag.chunker import load_all_chunks
from backend.rag.lookup import matching_entry

# Load the domain dictionary when retrieval first needs it.
_DOMAIN_TERMS = [
    "穷通宝典", "三命通会", "滴天髓", "渊海子平", "子平真诠", "千里命稿",
    "协纪辨方书", "神峰通考", "果老星宗", "调候用神", "喜用神", "日主强弱",
    "天乙贵人", "文昌贵人", "正官格", "七杀格", "伤官格", "食神格", "正财格",
    "偏财格", "正印格", "偏印格", "枭神夺食", "官杀混杂", "伤官见官", "大运流年",
    "早晚子时", "真太阳时", "立春", "建除十二神", "彭祖百忌", "二十八宿", "廿八宿",
    "诸事不宜", "馀事勿取", "冲煞", "月破", "四废", "往亡", "归忌", "天德", "月德",
    "天赦", "梅花易数", "体用生克", "黄金黎明", "太阳星座", "月亮星座", "上升星座",
    "必然尊贵", "偶然尊贵", "整宫制", "太阳弧", "次限推运", "比较盘", "组合盘",
    "大阿卡纳", "小阿卡纳", "正逆位", "白羊座", "金牛座", "双子座", "巨蟹座",
    "狮子座", "处女座", "天秤座", "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座",
]
_JIEBA_READY = False
_JIEBA_LOCK = threading.Lock()


def _get_jieba() -> Any:
    global _JIEBA_READY
    import jieba  # Lazy import: avoids loading 350k dict at ASGI port-bind time

    if not _JIEBA_READY:
        with _JIEBA_LOCK:
            if not _JIEBA_READY:
                for _term in _DOMAIN_TERMS:
                    jieba.add_word(_term)
                _JIEBA_READY = True
    return jieba


_STOPWORDS = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个",
    "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好",
    "自己", "这", "什么", "怎么", "请问", "帮我", "一下", "可以", "吗", "呢", "啊",
}


def tokenize_zh(text: str) -> list[str]:
    cleaned = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]+", " ", text or "").strip()
    if not cleaned:
        return []
    jb = _get_jieba()
    tokens = [t.strip().lower() for t in jb.cut_for_search(cleaned)]
    return [t for t in tokens if len(t) >= 1 and t not in _STOPWORDS and not t.isspace()]


class _SystemIndex:
    """Single-system isolated BM25 + dense semantic index."""

    def __init__(self, system: KnowledgeSystem, chunks: list[dict[str, Any]]) -> None:
        import numpy as np
        from rank_bm25 import BM25Okapi
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import normalize

        self.system = system
        self.chunks = chunks
        self.corpus_texts = [
            f"{c['book']} {c['chapter']} {c['excerpt']}" for c in chunks
        ]
        self.tokenized = [tokenize_zh(t) for t in self.corpus_texts]
        self.bm25 = BM25Okapi(self.tokenized) if self.tokenized else None

        # Semantic dense representation: char/word n-gram TF-IDF -> TruncatedSVD -> L2 unit sphere
        self.vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 4),
            min_df=1,
            max_features=12000,
            sublinear_tf=True,
        )
        if self.corpus_texts:
            tfidf = self.vectorizer.fit_transform(self.corpus_texts)
            n_comp = min(128, max(2, min(tfidf.shape[0] - 1, tfidf.shape[1] - 1)))
            self.svd: Any = TruncatedSVD(n_components=n_comp, random_state=42)
            dense = self.svd.fit_transform(tfidf)
            self.dense_matrix = normalize(dense).astype(np.float32)
            self.tfidf_matrix = tfidf
        else:
            self.svd = None
            self.dense_matrix = np.zeros((0, 2), dtype=np.float32)
            self.tfidf_matrix = None

    def search(
        self,
        query: str,
        top_k: int = 5,
        rrf_k: int = 60,
        min_bm25: float = 1.8,
        min_semantic: float = 0.22,
    ) -> dict[str, Any]:
        import numpy as np
        from sklearn.preprocessing import normalize

        if not self.chunks or self.bm25 is None:
            return {"chunks": [], "insufficient_evidence": True, "max_bm25": 0.0, "max_semantic": 0.0}

        # A title mentioned in passing in another document is not attribution.
        titles = set(re.findall(r"《([^《》]+)》", query))
        topic = re.sub(r"《[^《》]+》|是什么意思|什么是|什么|怎么|如何|请问|解释一下|介绍一下|原文|记载|有哪些|中的|里的|代表|性格怎么样", " ", query)
        anchors = {m.group(1) or m.group() for m in re.finditer(r"(?=([\u4e00-\u9fff]{2}))|[A-Za-z]{2,}", topic)}
        min_hits = 2 if len(anchors) >= 6 else 1
        if not anchors and not titles:
            return {"chunks": [], "insufficient_evidence": True, "max_bm25": 0.0, "max_semantic": 0.0}

        q_tokens = tokenize_zh(query)
        bm25_scores = (
            np.asarray(self.bm25.get_scores(q_tokens), dtype=np.float32)
            if q_tokens
            else np.zeros(len(self.chunks), dtype=np.float32)
        )

        # Combine direct TF-IDF cosine + SVD latent semantic cosine for robust colloquial recall
        q_tfidf = self.vectorizer.transform([query])
        if q_tfidf.nnz > 0 and self.svd is not None and self.tfidf_matrix is not None:
            q_dense = normalize(self.svd.transform(q_tfidf)).astype(np.float32)
            svd_cos = (self.dense_matrix @ q_dense.T).ravel()
            lex_cos = (self.tfidf_matrix @ q_tfidf.T).toarray().ravel().astype(np.float32)
            sem_scores = 0.45 * svd_cos + 0.55 * lex_cos
            max_lex = float(np.max(lex_cos)) if len(lex_cos) else 0.0
        else:
            sem_scores = np.zeros(len(self.chunks), dtype=np.float32)
            max_lex = 0.0

        bm25_order = np.argsort(-bm25_scores)
        sem_order = np.argsort(-sem_scores)

        bm25_rank = {int(idx): rank + 1 for rank, idx in enumerate(bm25_order[: max(top_k * 5, 25)])}
        sem_rank = {int(idx): rank + 1 for rank, idx in enumerate(sem_order[: max(top_k * 5, 25)])}

        exact = {idx for idx, c in enumerate(self.chunks)
                 if matching_entry(query, c["chapter"], c["excerpt"])}
        candidate_ids = set(bm25_rank) | set(sem_rank) | exact
        scored: list[tuple[float, int]] = []
        for idx in candidate_ids:
            r_b = bm25_rank.get(idx, 9999)
            r_s = sem_rank.get(idx, 9999)
            rrf = (1.0 / (rrf_k + r_b) if r_b < 9999 else 0.0) + (
                1.0 / (rrf_k + r_s) if r_s < 9999 else 0.0
            )
            scored.append((rrf + (0.04 if idx in exact else 0.0), idx))

        # A query like "book section" should prefer the actual section over a
        # preface mentioning both terms. Preserve the normal evidence thresholds.
        phrases = [p for part in query.split() if len(p := part.lower().strip("《》")) >= 2]

        def rank_key(item: tuple[float, int]) -> tuple[float, float, int]:
            rrf, idx = item
            chapter = self.chunks[idx]["chapter"].lower()
            heading_hits = sum(term.lower() in chapter for term in anchors)
            scoped = (len(phrases) >= 2 and phrases[0] in self.chunks[idx]["book"].lower()
                      and all(p in chapter for p in phrases[1:]))
            section = re.sub(r"^\s*§?[0-9.]+\s*", "", chapter.split(" / ")[-1])
            section = re.split(r"[（(]", section, 1)[0].strip()
            named = len(section) >= 3 and section == query.strip().lower()
            boost = 1 + 0.035 * min(heading_hits, 6) + (0.35 if scoped or named else 0)
            return (-rrf * boost, -float(bm25_scores[idx]), idx)

        scored.sort(key=rank_key)

        max_bm25 = float(np.max(bm25_scores)) if len(bm25_scores) else 0.0
        max_sem = float(np.max(sem_scores)) if len(sem_scores) else 0.0

        # Threshold check for insufficient evidence
        insufficient = (max_bm25 < min_bm25) and (max_lex < 0.08 or max_sem < min_semantic)

        results: list[CitationChunk] = []
        for rrf_score, idx in scored:
            if insufficient or len(results) >= top_k:
                break
            b_val = float(bm25_scores[idx])
            s_val = float(sem_scores[idx])
            if idx not in exact and b_val < 0.35 and (max_lex < 0.06 or s_val < 0.16):
                continue
            c = self.chunks[idx]
            label = c["book"] + " " + c["chapter"]
            if titles and not any(t in label for t in titles):
                continue
            content = self.corpus_texts[idx].lower()
            if idx not in exact and anchors and sum(term.lower() in content for term in anchors) < min_hits:
                continue
            results.append(
                CitationChunk(
                    **c,
                    title=c["chapter"],
                    score=round(float(rrf_score), 5),
                    bm25_score=round(b_val, 3),
                    semantic_score=round(s_val, 3),
                )
            )

        if not results or any(not any(t in c.book + " " + c.chapter for c in results) for t in titles):
            results = []
            insufficient = True

        return {
            "chunks": results,
            "insufficient_evidence": insufficient,
            "max_bm25": round(max_bm25, 3),
            "max_semantic": round(max_sem, 3),
        }


class HybridKnowledgeBase:
    """Manages isolated per-system hybrid indices with lazy startup & disk persistence."""

    INDEX_FILENAME = "hybrid_index_v2.pkl"
    MANIFEST_FILENAME = "chunks_manifest.json"

    def __init__(self, knowledge_dir: Path, index_dir: Path) -> None:
        self.knowledge_dir = Path(knowledge_dir)
        self.index_dir = Path(index_dir)
        self._indices: dict[KnowledgeSystem, _SystemIndex] = {}
        self._chunk_lookup: dict[str, dict[str, Any]] = {}
        self._loaded = False
        self._lock = threading.Lock()
        self._manifest_counts: dict[str, int] | None = self._read_manifest_counts()

    def _read_manifest_counts(self) -> dict[str, int] | None:
        manifest_path = self.index_dir / self.MANIFEST_FILENAME
        if not manifest_path.exists():
            return None
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            counts = data.get("counts")
            if isinstance(counts, dict) and counts:
                return {str(k): int(v) for k, v in counts.items()}
        except Exception:
            return None
        return None

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if not self._loaded:
                self._load_or_build()
                self._loaded = True

    @property
    def indices(self) -> dict[KnowledgeSystem, _SystemIndex]:
        self.ensure_loaded()
        return self._indices

    @property
    def chunk_lookup(self) -> dict[str, dict[str, Any]]:
        self.ensure_loaded()
        return self._chunk_lookup

    def build_and_save(self) -> dict[str, int]:
        by_system = load_all_chunks(self.knowledge_dir)
        new_indices: dict[KnowledgeSystem, _SystemIndex] = {}
        new_lookup: dict[str, dict[str, Any]] = {}
        stats: dict[str, int] = {}

        for system, chunks in by_system.items():
            new_indices[system] = _SystemIndex(system, chunks)
            stats[system.value] = len(chunks)
            for c in chunks:
                if c["chunk_id"] in new_lookup:
                    raise ValueError(f"切片编号重复：{c['chunk_id']}")
                new_lookup[c["chunk_id"]] = c

        self._indices = new_indices
        self._chunk_lookup = new_lookup
        self._manifest_counts = stats
        self._loaded = True

        self.index_dir.mkdir(parents=True, exist_ok=True)
        with (self.index_dir / self.INDEX_FILENAME).open("wb") as f:
            pickle.dump({"indices": self._indices, "chunk_lookup": self._chunk_lookup}, f)
        (self.index_dir / self.MANIFEST_FILENAME).write_text(
            json.dumps(
                {
                    "counts": stats,
                    "total_chunks": sum(stats.values()),
                    "sample_ids": list(self._chunk_lookup.keys())[:20],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return stats

    def _load_or_build(self) -> None:
        pkl_path = self.index_dir / self.INDEX_FILENAME
        if pkl_path.exists():
            try:
                with pkl_path.open("rb") as f:
                    data = pickle.load(f)
                # IDs persist across edits. Reject stale content and bibliographic metadata.
                current = {c["chunk_id"]: c for group in load_all_chunks(self.knowledge_dir).values() for c in group}
                if current != data["chunk_lookup"]:
                    raise ValueError("知识库内容已变更")
                self._indices = data["indices"]
                self._chunk_lookup = data["chunk_lookup"]
                self._manifest_counts = {sys_key.value: len(idx.chunks) for sys_key, idx in self._indices.items()}
                return
            except Exception:
                pass
        self.build_and_save()

    def search(
        self,
        *,
        system: KnowledgeSystem,
        query: str,
        top_k: int = 5,
    ) -> dict[str, Any]:
        self.ensure_loaded()
        idx = self._indices.get(system)
        if idx is None:
            return {
                "system": system.value,
                "chunks": [],
                "insufficient_evidence": True,
                "max_bm25": 0.0,
                "max_semantic": 0.0,
            }
        res = idx.search(query=query, top_k=top_k)
        return {"system": system.value, **res}

    def get_chunk(self, chunk_id: str) -> dict[str, Any] | None:
        self.ensure_loaded()
        return self._chunk_lookup.get(chunk_id)

    def cached_stats(self) -> dict[str, int]:
        """Read already available counts without building a search index."""
        return self.stats() if self._loaded or self._manifest_counts else {}

    def stats(self) -> dict[str, int]:
        if self._loaded:
            return {sys_key.value: len(idx.chunks) for sys_key, idx in self._indices.items()}
        if self._manifest_counts is not None:
            return dict(self._manifest_counts)
        self.ensure_loaded()
        return {sys_key.value: len(idx.chunks) for sys_key, idx in self._indices.items()}
