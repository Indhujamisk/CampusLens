import json
import pickle
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from app.config import (
    BM25_TOP_K,
    DENSE_TOP_K,
    EMBEDDING_MODEL_NAME,
    EVIDENCE_MIN_BM25_SCORE,
    EVIDENCE_MIN_DENSE_SCORE,
    EVIDENCE_MIN_OVERLAP_RATIO,
    EVIDENCE_STRONG_DENSE_SCORE,
    FINAL_TOP_K,
    INDEXES_DIR,
    RRF_K,
)
from app.services.chunking_service import Chunk
from app.services.embedding_service import embedding_service

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "of", "to", "for", "with", "by", "from", "as", "into",
    "about", "and", "or", "but", "if", "then", "than", "that", "this", "these",
    "those", "it", "its", "they", "them", "their", "we", "our", "you", "your",
    "i", "me", "my", "what", "which", "who", "whom", "where", "when", "why",
    "how", "does", "do", "did", "can", "could", "should", "would", "will",
    "shall", "may", "might", "must", "have", "has", "had", "not", "no",
    "yes", "any", "some", "all", "many", "much", "more", "most", "very",
    "tell", "explain", "describe", "give", "list", "show", "find", "mention",
    "mentioned", "mentions", "covered", "cover", "include", "includes",
    "included", "document", "syllabus", "curriculum", "pdf", "page", "pages",
    "uploaded", "simple", "terms", "briefly", "please", "summarise", "summarize",
    "summary", "details", "information", "topics", "subject", "subjects",
    "course", "courses",
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9\-+#]*")


def tokenize(text: str, remove_stopwords: bool = False) -> list[str]:
    tokens = [t.lower() for t in _TOKEN_RE.findall(text)]
    if remove_stopwords:
        return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]
    return [t for t in tokens if len(t) > 1 or t.isdigit()]


def query_content_terms(query: str) -> list[str]:
    return tokenize(query, remove_stopwords=True)


def compute_overlap_ratio(query: str, text: str) -> float:
    q_terms = query_content_terms(query)
    if not q_terms:
        return 0.0
    text_lower = text.lower()
    text_tokens = set(tokenize(text, remove_stopwords=False))
    matched = 0
    for term in q_terms:
        if term in text_tokens:
            matched += 1
        elif len(term) >= 4 and term in text_lower:
            matched += 1
        elif len(term) >= 5 and any(tok.startswith(term[:5]) for tok in text_tokens):
            matched += 0.7
    return min(1.0, matched / len(q_terms))


def _index_dir(doc_id: str, chunk_size: int, chunk_overlap: int) -> Path:
    return INDEXES_DIR / f"{doc_id}_c{chunk_size}_o{chunk_overlap}"


@dataclass
class RetrievalHit:
    chunk: dict[str, Any]
    dense_score: float
    bm25_score: float
    bm25_norm: float
    rrf_score: float
    keyword_overlap: float
    bm25_rank: Optional[int]
    dense_rank: Optional[int]


@dataclass
class LoadedIndex:
    doc_id: str
    chunk_size: int
    chunk_overlap: int
    chunks: list[dict[str, Any]]
    faiss_index: faiss.IndexFlatIP
    bm25: BM25Okapi
    tokenized_corpus: list[list[str]]
    meta: dict[str, Any]


class RetrievalService:
    """Hybrid BM25 + FAISS dense vector retrieval with RRF fusion and persistent local indexes."""

    def __init__(self) -> None:
        self._cache: dict[str, LoadedIndex] = {}

    def _cache_key(self, doc_id: str, chunk_size: int, chunk_overlap: int) -> str:
        return f"{doc_id}_c{chunk_size}_o{chunk_overlap}"

    def index_exists(self, doc_id: str, chunk_size: int, chunk_overlap: int) -> bool:
        d = _index_dir(doc_id, chunk_size, chunk_overlap)
        return (
            (d / "faiss.index").exists()
            and (d / "chunks.json").exists()
            and (d / "bm25.pkl").exists()
        )

    def build_and_persist_index(
        self,
        doc_id: str,
        chunks: list[Chunk],
        chunk_size: int,
        chunk_overlap: int,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        d = _index_dir(doc_id, chunk_size, chunk_overlap)
        d.mkdir(parents=True, exist_ok=True)

        chunk_dicts = [c.to_dict() for c in chunks]
        texts = [c["text"] for c in chunk_dicts]

        # 1. Dense embeddings via local BAAI/bge-small-en-v1.5
        embeddings = embedding_service.embed_passages(texts)
        dim = embeddings.shape[1] if embeddings.shape[0] > 0 else embedding_service.dimension
        index = faiss.IndexFlatIP(dim)
        if embeddings.shape[0] > 0:
            index.add(embeddings)

        # 2. BM25 lexical index
        tokenized_corpus = [tokenize(t, remove_stopwords=False) for t in texts]
        bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

        # 3. Persist locally
        faiss.write_index(index, str(d / "faiss.index"))
        with open(d / "chunks.json", "w", encoding="utf-8") as f:
            json.dump(chunk_dicts, f, ensure_ascii=False)
        with open(d / "bm25.pkl", "wb") as f:
            pickle.dump({"bm25": bm25, "tokenized_corpus": tokenized_corpus}, f)

        elapsed = round(time.perf_counter() - t0, 2)
        meta = {
            "doc_id": doc_id,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "chunk_count": len(chunk_dicts),
            "embedding_model": EMBEDDING_MODEL_NAME,
            "embedding_dim": int(dim),
            "indexing_time_seconds": elapsed,
        }
        with open(d / "meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

        if bm25 is not None:
            self._cache[self._cache_key(doc_id, chunk_size, chunk_overlap)] = LoadedIndex(
                doc_id=doc_id,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                chunks=chunk_dicts,
                faiss_index=index,
                bm25=bm25,
                tokenized_corpus=tokenized_corpus,
                meta=meta,
            )
        return meta

    def load_index(
        self, doc_id: str, chunk_size: int, chunk_overlap: int
    ) -> LoadedIndex:
        key = self._cache_key(doc_id, chunk_size, chunk_overlap)
        if key in self._cache:
            return self._cache[key]

        d = _index_dir(doc_id, chunk_size, chunk_overlap)
        if not self.index_exists(doc_id, chunk_size, chunk_overlap):
            raise FileNotFoundError(
                f"Persisted index not found for {doc_id} (c={chunk_size}, o={chunk_overlap})"
            )

        index = faiss.read_index(str(d / "faiss.index"))
        with open(d / "chunks.json", "r", encoding="utf-8") as f:
            chunks = json.load(f)
        with open(d / "bm25.pkl", "rb") as f:
            bm25_data = pickle.load(f)
        meta = {}
        if (d / "meta.json").exists():
            with open(d / "meta.json", "r", encoding="utf-8") as f:
                meta = json.load(f)

        loaded = LoadedIndex(
            doc_id=doc_id,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            chunks=chunks,
            faiss_index=index,
            bm25=bm25_data["bm25"],
            tokenized_corpus=bm25_data["tokenized_corpus"],
            meta=meta,
        )
        self._cache[key] = loaded
        return loaded

    def hybrid_search(
        self,
        doc_id: str,
        query: str,
        chunk_size: int,
        chunk_overlap: int,
        top_k: int = FINAL_TOP_K,
    ) -> tuple[list[RetrievalHit], float]:
        """Run BM25 + FAISS dense search and fuse with Reciprocal Rank Fusion (RRF)."""
        t0 = time.perf_counter()
        idx = self.load_index(doc_id, chunk_size, chunk_overlap)
        n = len(idx.chunks)
        if n == 0:
            return [], 0.0

        # 1. BM25 lexical search
        q_tokens = tokenize(query, remove_stopwords=True)
        if not q_tokens:
            q_tokens = tokenize(query, remove_stopwords=False)
        bm25_scores = np.asarray(idx.bm25.get_scores(q_tokens), dtype=np.float32)
        max_bm25 = float(bm25_scores.max()) if bm25_scores.size > 0 else 0.0
        bm25_order = np.argsort(-bm25_scores)[: min(BM25_TOP_K, n)]
        bm25_ranks: dict[int, int] = {}
        for rank, ci in enumerate(bm25_order, start=1):
            if bm25_scores[int(ci)] > 0:
                bm25_ranks[int(ci)] = rank

        # 2. Dense vector search
        q_vec = embedding_service.embed_query(query)
        k_dense = min(DENSE_TOP_K, n)
        dense_vals, dense_idxs = idx.faiss_index.search(q_vec, k_dense)
        dense_score_map: dict[int, float] = {}
        dense_ranks: dict[int, int] = {}
        for rank, (ci, sc) in enumerate(zip(dense_idxs[0], dense_vals[0]), start=1):
            if ci >= 0:
                dense_score_map[int(ci)] = float(sc)
                dense_ranks[int(ci)] = rank

        # Also compute exact dense cosine for any BM25 candidate not in dense top-k
        candidate_ids = set(bm25_ranks.keys()) | set(dense_ranks.keys())
        for ci in candidate_ids:
            if ci not in dense_score_map:
                vec = idx.faiss_index.reconstruct(int(ci))
                dense_score_map[ci] = float(np.dot(q_vec[0], vec))

        # 3. Reciprocal Rank Fusion
        hits: list[RetrievalHit] = []
        for ci in candidate_ids:
            rrf = 0.0
            if ci in bm25_ranks:
                rrf += 1.0 / (RRF_K + bm25_ranks[ci])
            if ci in dense_ranks:
                rrf += 1.0 / (RRF_K + dense_ranks[ci])
            b_sc = float(bm25_scores[ci])
            b_norm = (b_sc / max_bm25) if max_bm25 > 0 else 0.0
            d_sc = float(dense_score_map[ci])
            overlap = compute_overlap_ratio(query, idx.chunks[ci]["text"])
            hits.append(
                RetrievalHit(
                    chunk=idx.chunks[ci],
                    dense_score=round(d_sc, 4),
                    bm25_score=round(b_sc, 4),
                    bm25_norm=round(b_norm, 4),
                    rrf_score=round(rrf, 6),
                    keyword_overlap=round(overlap, 4),
                    bm25_rank=bm25_ranks.get(ci),
                    dense_rank=dense_ranks.get(ci),
                )
            )

        hits.sort(key=lambda h: (h.rrf_score, h.dense_score, h.bm25_score), reverse=True)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return hits[:top_k], elapsed_ms

    def evaluate_evidence_gate(
        self,
        query: str,
        hits: list[RetrievalHit],
        min_dense: float = EVIDENCE_MIN_DENSE_SCORE,
        strong_dense: float = EVIDENCE_STRONG_DENSE_SCORE,
        min_overlap: float = EVIDENCE_MIN_OVERLAP_RATIO,
        min_bm25: float = EVIDENCE_MIN_BM25_SCORE,
    ) -> dict[str, Any]:
        """
        Application-level evidence gate (enforced in code, independent of LLM prompt).
        Determines whether retrieved passages genuinely support answering from the PDF.
        """
        if not hits:
            return {
                "passed": False,
                "decision": "reject_no_hits",
                "reason": "No passages retrieved from the index.",
                "relevant_hits": [],
                "top_dense": 0.0,
                "top_bm25": 0.0,
                "top_overlap": 0.0,
                "partial": False,
            }

        top = hits[0]
        max_dense = max(h.dense_score for h in hits)
        max_bm25 = max(h.bm25_score for h in hits)
        max_overlap = max(h.keyword_overlap for h in hits)
        q_terms = query_content_terms(query)

        # Keep only genuinely relevant passages so unrelated pages are never highlighted
        relevant: list[RetrievalHit] = []
        for h in hits:
            is_rel = False
            if h.dense_score >= strong_dense and h.keyword_overlap >= 0.15:
                is_rel = True
            elif (
                h.dense_score >= min_dense
                and (h.keyword_overlap >= min_overlap or h.bm25_score >= min_bm25 * 1.5)
            ):
                is_rel = True
            elif (
                len(q_terms) >= 1
                and h.keyword_overlap >= 0.50
                and h.bm25_score >= min_bm25
                and h.dense_score >= (min_dense - 0.10)
            ):
                is_rel = True
            if is_rel:
                relevant.append(h)

        # Primary gate decision
        strong_semantic = max_dense >= strong_dense and max_overlap >= 0.20
        hybrid_support = (
            max_dense >= min_dense
            and max_bm25 >= min_bm25
            and max_overlap >= min_overlap
        )
        strong_lexical = (
            max_overlap >= 0.55
            and max_bm25 >= max(min_bm25 * 1.4, 3.0)
            and max_dense >= (min_dense - 0.08)
        )

        # Check for single-term acronyms (e.g., "RAG", "LLM", "CNN", "SVM")
        # Require exact term presence if query is mostly a short technical term/entity
        passed = False
        decision = "reject_below_threshold"
        reason = (
            f"Below threshold (dense={max_dense:.3f}, bm25={max_bm25:.2f}, "
            f"overlap={max_overlap:.2f})."
        )
        partial = False

        if strong_semantic or hybrid_support or strong_lexical:
            passed = True
            if not relevant:
                relevant = [top]
            # Check if only partial terms matched for multi-term queries
            best_overlap = max(h.keyword_overlap for h in relevant)
            if len(q_terms) >= 3 and best_overlap < 0.55:
                partial = True
                decision = "pass_partial"
                reason = (
                    f"Partial evidence match (dense={max_dense:.3f}, bm25={max_bm25:.2f}, "
                    f"overlap={best_overlap:.2f})."
                )
            else:
                decision = "pass_strong" if strong_semantic else "pass_hybrid"
                reason = (
                    f"Sufficient evidence (dense={max_dense:.3f}, bm25={max_bm25:.2f}, "
                    f"overlap={best_overlap:.2f})."
                )

        # Sort relevant hits in document order or RRF order (keep top RRF first for best evidence #1)
        return {
            "passed": passed,
            "decision": decision,
            "reason": reason,
            "relevant_hits": relevant if passed else [],
            "top_dense": round(max_dense, 4),
            "top_bm25": round(max_bm25, 4),
            "top_overlap": round(max_overlap, 4),
            "partial": partial,
        }


retrieval_service = RetrievalService()
