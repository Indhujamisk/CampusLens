from typing import Any, Optional
from pydantic import BaseModel, Field


class DocumentInfo(BaseModel):
    id: str
    filename: str
    display_name: str
    page_count: int
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    indexing_time_seconds: float
    status: str
    error: Optional[str] = None
    is_active: bool = False
    created_at: str


class EvidenceItem(BaseModel):
    id: str
    chunk_id: str
    page_number: int
    page_numbers: list[int] = Field(default_factory=list)
    section_heading: Optional[str] = None
    passage: str
    highlight_text: str
    dense_score: float
    bm25_score: float
    rrf_score: float
    keyword_overlap: float = 0.0
    char_start: int = 0
    char_end: int = 0


class DocumentAnswerSection(BaseModel):
    found: bool
    answer: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    evidence_count: int = 0
    partial_support: bool = False
    note: Optional[str] = None


class GeneralExplanationSection(BaseModel):
    included: bool = False
    label: str = ""
    content: Optional[str] = None


class QueryMetrics(BaseModel):
    retrieval_time_ms: float
    llm_time_ms: float
    total_time_seconds: float
    peak_memory_mb: float
    gate_decision: str
    gate_reason: str
    top_dense_score: float = 0.0
    top_bm25_score: float = 0.0
    top_overlap_ratio: float = 0.0


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    document_id: Optional[str] = None


class ChatResponse(BaseModel):
    message_id: str
    question: str
    document_id: Optional[str] = None
    routing: str
    abstained: bool
    from_document: DocumentAnswerSection
    general_explanation: GeneralExplanationSection
    metrics: QueryMetrics


class SystemStatus(BaseModel):
    product_name: str
    tagline: str
    local_inference_only: bool
    llm: dict[str, Any]
    embeddings: dict[str, Any]
    memory: dict[str, Any]
    active_document: Optional[dict[str, Any]] = None
    retrieval_config: dict[str, Any]
