import re
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from app.config import (
    DEFAULT_CHUNK_OVERLAP_WORDS,
    DEFAULT_CHUNK_SIZE_WORDS,
    FINAL_TOP_K,
    GENERAL_EXPLANATION_LABEL,
    NOT_FOUND_MESSAGE,
    UNCERTAIN_MESSAGE,
)
from app.models.schemas import (
    ChatResponse,
    DocumentAnswerSection,
    EvidenceItem,
    GeneralExplanationSection,
    QueryMetrics,
)
from app.services.llm_service import llm_service
from app.services.metrics_service import get_process_memory_mb
from app.services.pdf_service import find_exact_term_pages
from app.services.retrieval_service import (
    RetrievalHit,
    query_content_terms,
    retrieval_service,
)

# --- Intent detection (deterministic, transparent routing) ---

_CONCEPT_PATTERNS = re.compile(
    r"^(what\s+is\s+(a|an|the)?\s*|what\s+are\s+(?!the\s+(subjects|courses|topics|units|credits|prerequisites|textbooks|objectives|outcomes))|"
    r"explain\s+|define\s+|how\s+does\s+|where\s+is\s+.+\s+used|why\s+do\s+we\s+use\s+|"
    r"difference\s+between\s+|tell\s+me\s+about\s+|meaning\s+of\s+)",
    re.IGNORECASE,
)

_GENERAL_KNOWLEDGE_PATTERNS = re.compile(
    r"^(who\s+invented|who\s+created|who\s+founded|who\s+is\s+the\s+(president|ceo|prime\s+minister|founder|father)|"
    r"when\s+was\s+.+\s+(invented|created|founded|born)|capital\s+of\s+|population\s+of\s+)",
    re.IGNORECASE,
)

_DOC_SPECIFIC_PATTERNS = re.compile(
    r"\b(syllabus|curriculum|document|pdf|page|pages|unit\s+[ivx\d]+|module\s+[ivx\d]+|"
    r"semester\s+[ivx\d]+|sem\s+[ivx\d]+|credit|credits|prerequisite|prerequisites|"
    r"subject|subjects|course|courses|code|codes|covered|included|mentioned|mentions|"
    r"textbook|textbooks|reference\s+book|outcomes|objectives|hours|periods|regulation|"
    r"department|elective|electives|lab|laboratory|practical|summarise|summarize|"
    r"this\s+unit|this\s+course|this\s+subject|this\s+syllabus|uploaded)\b",
    re.IGNORECASE,
)

_WHICH_PAGE_RE = re.compile(
    r"(?:which|what)\s+pages?\s+(?:mentions?|covers?|discusses?|contains?|talks?\s+about|has|have|list|lists)\s+(.+?)[\?\.\!]*$",
    re.IGNORECASE,
)


def classify_query(question: str) -> str:
    """
    Classify user query into:
      - 'doc_specific': explicitly asks about syllabus/curriculum/pages/credits/units
      - 'concept': asks to explain/define a technical concept (search doc first + general background)
      - 'general_knowledge': clearly external factual question (search doc first, likely abstain + general background)
      - 'mixed': ambiguous, check document first
    """
    q = question.strip()
    if _WHICH_PAGE_RE.search(q):
        return "doc_specific"
    if _GENERAL_KNOWLEDGE_PATTERNS.search(q) and not _DOC_SPECIFIC_PATTERNS.search(q):
        return "general_knowledge"
    if _DOC_SPECIFIC_PATTERNS.search(q) and not q.lower().startswith(("explain ", "define ", "what is rag", "what is cnn", "what is nlp")):
        return "doc_specific"
    if _CONCEPT_PATTERNS.search(q):
        return "concept"
    return "doc_specific"


def extract_highlight_snippet(passage: str, query: str, max_chars: int = 220) -> str:
    """Choose the best contiguous substring inside the passage for accurate PDF highlighting."""
    cleaned = re.sub(r"\s+", " ", passage).strip()
    if len(cleaned) <= max_chars:
        return cleaned

    q_terms = query_content_terms(query)
    sentences = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    best_sent = ""
    best_score = -1
    for s in sentences:
        s_strip = s.strip()
        if len(s_strip) < 12:
            continue
        s_low = s_strip.lower()
        sc = sum(1 for t in q_terms if t in s_low)
        if sc > best_score:
            best_score = sc
            best_sent = s_strip

    if best_sent and len(best_sent) <= max_chars:
        return best_sent
    if best_sent:
        return best_sent[:max_chars].rsplit(" ", 1)[0].strip()
    return cleaned[:max_chars].rsplit(" ", 1)[0].strip()


def _format_evidence(hits: list[RetrievalHit], query: str) -> list[EvidenceItem]:
    items: list[EvidenceItem] = []
    seen_keys: set[tuple[int, str]] = set()
    for i, h in enumerate(hits):
        c = h.chunk
        key = (c["page_number"], c["text"][:80])
        if key in seen_keys:
            continue
        seen_keys.add(key)
        items.append(
            EvidenceItem(
                id=f"ev_{i + 1}_{c['chunk_id']}",
                chunk_id=c["chunk_id"],
                page_number=int(c["page_number"]),
                page_numbers=list(c.get("page_numbers") or [c["page_number"]]),
                section_heading=c.get("section_heading"),
                passage=c["text"],
                highlight_text=extract_highlight_snippet(c["text"], query),
                dense_score=h.dense_score,
                bm25_score=h.bm25_score,
                rrf_score=h.rrf_score,
                keyword_overlap=h.keyword_overlap,
                char_start=int(c.get("char_start", 0)),
                char_end=int(c.get("char_end", 0)),
            )
        )
    return items


# --- Strict Grounded Prompt & Separate General Explanation Prompt ---

_DOC_SYSTEM_PROMPT = (
    "You are CampusLens, a strict academic document assistant.\n"
    "RULES:\n"
    "1. Answer ONLY using facts explicitly stated in the provided DOCUMENT EXCERPTS below.\n"
    "2. Do NOT use outside knowledge, do NOT guess, and do NOT fill in missing details.\n"
    "3. Cite exact page numbers in parentheses like (Page 12) ONLY from the excerpts provided.\n"
    "4. If the excerpts do NOT actually answer the question, respond EXACTLY with: "
    f"{NOT_FOUND_MESSAGE}\n"
    "5. Keep the answer concise, clear, structured, and accurate. Never invent course codes, "
    "credits, page numbers, or topics.\n"
)

_GENERAL_SYSTEM_PROMPT = (
    "You are CampusLens explaining a technical or general concept using general background knowledge.\n"
    "RULES:\n"
    "1. Do NOT reference any uploaded document, syllabus, PDF, or page number.\n"
    "2. Give a short, beginner-friendly explanation covering: what it means, where it is used, "
    "and one simple example when helpful.\n"
    "3. Be concise (4-6 sentences maximum). Do NOT fabricate citations.\n"
    "4. If you are genuinely unsure about the answer, reply EXACTLY with: "
    f"{UNCERTAIN_MESSAGE}\n"
)


def _check_llm_abstention(text: str) -> bool:
    low = text.lower().strip()
    phrases = [
        "couldn't find this information in the uploaded document",
        "could not find this information in the uploaded document",
        "not found in the uploaded document",
        "not mentioned in the provided excerpts",
        "not stated in the provided excerpts",
        "no information in the provided excerpts",
        "don't have enough reliable information",
        "do not have enough reliable information",
        "excerpts do not contain",
        "excerpts do not mention",
        "excerpts do not specify",
    ]
    return any(p in low for p in phrases)


def _sanitize_citations(answer: str, valid_pages: set[int]) -> str:
    """Remove or flag any hallucinated page number that is not in the retrieved evidence."""
    def _repl(match: re.Match) -> str:
        num = int(match.group(2))
        if num in valid_pages:
            return match.group(0)
        return ""

    cleaned = re.sub(r"\(\s*(Pages?|p\.)\s*(\d+)\s*\)", _repl, answer, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _build_document_context(evidence: list[EvidenceItem]) -> str:
    blocks = []
    # Keep top 3 excerpts (~850 chars each) so local CPU prompt processing stays fast (~5-12s)
    for i, ev in enumerate(evidence[:3], start=1):
        heading = f" | Heading: {ev.section_heading}" if ev.section_heading else ""
        passage = ev.passage[:850]
        blocks.append(f"[EXCERPT {i} | Page {ev.page_number}{heading}]\n{passage}")
    return "\n\n".join(blocks)


def answer_question(
    question: str,
    document: Optional[dict[str, Any]],
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    top_k: int = FINAL_TOP_K,
    generate_general: bool = True,
    message_id: Optional[str] = None,
) -> ChatResponse:
    t_total = time.perf_counter()
    msg_id = message_id or f"msg_{uuid.uuid4().hex[:12]}"
    q_clean = question.strip()
    intent = classify_query(q_clean)

    doc_id = document["id"] if document else None
    c_size = chunk_size or (document.get("chunk_size") if document else DEFAULT_CHUNK_SIZE_WORDS)
    c_overlap = chunk_overlap or (document.get("chunk_overlap") if document else DEFAULT_CHUNK_OVERLAP_WORDS)

    retrieval_ms = 0.0
    llm_ms = 0.0
    gate_decision = "no_document"
    gate_reason = "No document uploaded yet."
    top_dense = 0.0
    top_bm25 = 0.0
    top_overlap = 0.0

    doc_found = False
    doc_answer = NOT_FOUND_MESSAGE
    evidence_items: list[EvidenceItem] = []
    partial_support = False
    doc_note: Optional[str] = None

    # --- STEP 1: Handle "Which page mentions X?" precisely via exact PDF search + retrieval ---
    exact_page_match = _WHICH_PAGE_RE.search(q_clean)
    if exact_page_match and document and Path(document["file_path"]).exists():
        phrase = exact_page_match.group(1).strip().strip("\"'?.")
        # Strip trailing qualifiers like "in the syllabus" or "in this pdf"
        phrase = re.sub(
            r"\s+(?:in|from|of)\s+(?:the|this|uploaded)\s+(?:syllabus|curriculum|document|pdf)$",
            "",
            phrase,
            flags=re.IGNORECASE,
        ).strip()
        if phrase:
            t_ret = time.perf_counter()
            exact_hits = find_exact_term_pages(Path(document["file_path"]), phrase, max_hits=10)
            retrieval_ms = round((time.perf_counter() - t_ret) * 1000.0, 2)
            if exact_hits:
                doc_found = True
                gate_decision = "pass_exact_term"
                gate_reason = f"Exact phrase '{phrase}' found on {len(exact_hits)} page(s)."
                pages_list = [h["page_number"] for h in exact_hits]
                page_str = ", ".join(f"Page {p}" for p in pages_list)
                doc_answer = (
                    f'"{phrase}" is explicitly mentioned on {len(exact_hits)} '
                    f'page{"s" if len(exact_hits) != 1 else ""}: {page_str}.'
                )
                for idx_h, h in enumerate(exact_hits):
                    evidence_items.append(
                        EvidenceItem(
                            id=f"ev_exact_{idx_h + 1}_p{h['page_number']}",
                            chunk_id=f"{doc_id}_exact_p{h['page_number']}_{idx_h}",
                            page_number=h["page_number"],
                            page_numbers=[h["page_number"]],
                            section_heading=f"Exact match ({h['count']}x)",
                            passage=h["snippet"],
                            highlight_text=h["match_text"],
                            dense_score=1.0,
                            bm25_score=float(h["count"]),
                            rrf_score=1.0,
                            keyword_overlap=1.0,
                        )
                    )
                top_dense = 1.0
                top_bm25 = float(exact_hits[0]["count"])
                top_overlap = 1.0

                total_s = round(time.perf_counter() - t_total, 2)
                mem = get_process_memory_mb(llm_service.server_pid)
                return ChatResponse(
                    message_id=msg_id,
                    question=q_clean,
                    document_id=doc_id,
                    routing="document_only",
                    abstained=False,
                    from_document=DocumentAnswerSection(
                        found=True,
                        answer=doc_answer,
                        evidence=evidence_items,
                        evidence_count=len(evidence_items),
                        partial_support=False,
                        note="Verified via exact text search across all PDF pages.",
                    ),
                    general_explanation=GeneralExplanationSection(included=False),
                    metrics=QueryMetrics(
                        retrieval_time_ms=retrieval_ms,
                        llm_time_ms=0.0,
                        total_time_seconds=total_s,
                        peak_memory_mb=mem["total_app_rss_mb"],
                        gate_decision=gate_decision,
                        gate_reason=gate_reason,
                        top_dense_score=top_dense,
                        top_bm25_score=top_bm25,
                        top_overlap_ratio=top_overlap,
                    ),
                )

    # --- STEP 2: Hybrid Retrieval + Application-Level Evidence Gate ---
    if document and doc_id and retrieval_service.index_exists(doc_id, c_size, c_overlap):
        hits, retrieval_ms = retrieval_service.hybrid_search(
            doc_id=doc_id,
            query=q_clean,
            chunk_size=c_size,
            chunk_overlap=c_overlap,
            top_k=top_k,
        )
        gate = retrieval_service.evaluate_evidence_gate(q_clean, hits)
        gate_decision = gate["decision"]
        gate_reason = gate["reason"]
        top_dense = gate["top_dense"]
        top_bm25 = gate["top_bm25"]
        top_overlap = gate["top_overlap"]
        partial_support = gate["partial"]

        if gate["passed"] and gate["relevant_hits"]:
            candidate_evidence = _format_evidence(gate["relevant_hits"], q_clean)
            context = _build_document_context(candidate_evidence)
            user_prompt = (
                f"DOCUMENT EXCERPTS:\n{context}\n\n"
                f"QUESTION: {q_clean}\n\n"
                "Answer ONLY using the document excerpts above. Cite page numbers like (Page N). "
                f"If the excerpts do not actually answer the question, respond EXACTLY with: {NOT_FOUND_MESSAGE}"
            )
            raw_ans, llm_doc_ms = llm_service.generate(
                system_prompt=_DOC_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                max_tokens=280,
                temperature=0.05,
            )
            llm_ms += llm_doc_ms

            if _check_llm_abstention(raw_ans):
                doc_found = False
                doc_answer = NOT_FOUND_MESSAGE
                evidence_items = []
                gate_decision = "reject_llm_abstained"
                gate_reason = "Retrieved excerpts passed similarity gate, but model judged they did not answer the question."
            else:
                valid_pages = {ev.page_number for ev in candidate_evidence}
                doc_answer = _sanitize_citations(raw_ans, valid_pages)
                doc_found = True
                # Prioritize evidence whose pages were actually cited, while keeping top supporting passages
                cited_nums = {int(m) for m in re.findall(r"Pages?\s*(\d+)", doc_answer, flags=re.IGNORECASE)}
                if cited_nums:
                    cited_first = [ev for ev in candidate_evidence if ev.page_number in cited_nums]
                    others = [ev for ev in candidate_evidence if ev.page_number not in cited_nums]
                    evidence_items = cited_first + others[: max(0, 4 - len(cited_first))]
                else:
                    evidence_items = candidate_evidence[:4]
                if partial_support:
                    doc_note = (
                        "Partial match: only part of your question could be matched to the uploaded document."
                    )
        else:
            # Evidence gate blocked -> deterministic abstention (NO LLM call for document answer!)
            doc_found = False
            doc_answer = NOT_FOUND_MESSAGE
            evidence_items = []

    # --- STEP 3: Separate General Explanation Path (ONLY for concept or general questions) ---
    general_section = GeneralExplanationSection(included=False)
    if generate_general and intent in ("concept", "general_knowledge"):
        gen_prompt = (
            f"Explain or answer briefly using general background knowledge only:\n{q_clean}"
        )
        gen_text, llm_gen_ms = llm_service.generate(
            system_prompt=_GENERAL_SYSTEM_PROMPT,
            user_prompt=gen_prompt,
            max_tokens=260,
            temperature=0.2,
        )
        llm_ms += llm_gen_ms
        if gen_text.strip():
            general_section = GeneralExplanationSection(
                included=True,
                label=GENERAL_EXPLANATION_LABEL,
                content=gen_text.strip(),
            )

    # --- STEP 4: Determine routing & abstention ---
    if doc_found and general_section.included:
        routing = "document_and_general"
        abstained = False
    elif doc_found:
        routing = "document_only"
        abstained = False
    elif general_section.included:
        routing = "general_only"
        abstained = True  # abstained from answering FROM THE DOCUMENT
    else:
        routing = "not_found"
        abstained = True

    total_s = round(time.perf_counter() - t_total, 2)
    mem = get_process_memory_mb(llm_service.server_pid)

    return ChatResponse(
        message_id=msg_id,
        question=q_clean,
        document_id=doc_id,
        routing=routing,
        abstained=abstained,
        from_document=DocumentAnswerSection(
            found=doc_found,
            answer=doc_answer,
            evidence=evidence_items,
            evidence_count=len(evidence_items),
            partial_support=partial_support if doc_found else False,
            note=doc_note,
        ),
        general_explanation=general_section,
        metrics=QueryMetrics(
            retrieval_time_ms=retrieval_ms,
            llm_time_ms=round(llm_ms, 2),
            total_time_seconds=total_s,
            peak_memory_mb=mem["total_app_rss_mb"],
            gate_decision=gate_decision,
            gate_reason=gate_reason,
            top_dense_score=top_dense,
            top_bm25_score=top_bm25,
            top_overlap_ratio=top_overlap,
        ),
    )
