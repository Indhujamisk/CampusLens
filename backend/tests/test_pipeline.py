from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.answer_service import classify_query, extract_highlight_snippet  # noqa: E402
from app.services.chunking_service import chunk_pages  # noqa: E402
from app.services.llm_service import strip_thinking  # noqa: E402
from app.services.pdf_service import PageData  # noqa: E402
from app.services.retrieval_service import RetrievalHit, RetrievalService, compute_overlap_ratio  # noqa: E402


def test_strip_thinking():
    raw = "<think>internal reasoning</think>\nFinal concise answer."
    assert strip_thinking(raw) == "Final concise answer."


def test_classify_query():
    assert classify_query("What subjects are included in this curriculum?") == "doc_specific"
    assert classify_query("Which page mentions neural networks?") == "doc_specific"
    assert classify_query("What is RAG?") == "concept"
    assert classify_query("Explain gradient descent in simple terms.") == "concept"
    assert classify_query("Who invented Python?") == "general_knowledge"


def test_chunk_preserves_page_metadata():
    p1 = PageData(
        page_number=12,
        text="UNIT II MACHINE LEARNING\n\n" + ("Decision trees and support vector machines are covered. " * 25),
        headings=["UNIT II MACHINE LEARNING"],
    )
    chunks = chunk_pages("doc1", [p1], chunk_size_words=100, chunk_overlap_words=20)
    assert len(chunks) >= 2
    for c in chunks:
        assert c.page_number == 12
        assert c.doc_id == "doc1"
        assert c.section_heading == "UNIT II MACHINE LEARNING"


def test_evidence_gate_rejects_weak_hits():
    rs = RetrievalService()
    weak = RetrievalHit(
        chunk={"chunk_id": "c1", "page_number": 5, "text": "Engineering graphics and drafting basics."},
        dense_score=0.31,
        bm25_score=0.0,
        bm25_norm=0.0,
        rrf_score=0.016,
        keyword_overlap=0.0,
        bm25_rank=None,
        dense_rank=1,
    )
    res = rs.evaluate_evidence_gate("Who is the CEO of Apple?", [weak])
    assert res["passed"] is False
    assert res["relevant_hits"] == []


def test_highlight_snippet():
    passage = "Course objectives introduce students to basics. Neural networks and backpropagation are studied in Unit III."
    snip = extract_highlight_snippet(passage, "Where are neural networks studied?")
    assert "Neural networks" in snip
    assert compute_overlap_ratio("neural networks unit", passage) > 0.6
