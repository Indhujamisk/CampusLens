import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from app.config import (
    DEFAULT_CHUNK_OVERLAP_WORDS,
    DEFAULT_CHUNK_SIZE_WORDS,
    EVIDENCE_MIN_BM25_SCORE,
    EVIDENCE_MIN_DENSE_SCORE,
    EVIDENCE_MIN_OVERLAP_RATIO,
    EVIDENCE_STRONG_DENSE_SCORE,
    FINAL_TOP_K,
    PRODUCT_NAME,
    PRODUCT_TAGLINE,
    RRF_K,
    UPLOADS_DIR,
)
from app.database import db
from app.models.schemas import ChatRequest, ChatResponse, SystemStatus
from app.services.answer_service import answer_question
from app.services.chunking_service import chunk_pages
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service
from app.services.metrics_service import get_process_memory_mb
from app.services.pdf_service import extract_pdf_pages
from app.services.retrieval_service import retrieval_service

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {
        "status": "ok",
        "product": PRODUCT_NAME,
        "llm_status": llm_service.status,
        "embedding_status": embedding_service.status,
    }


@router.get("/status", response_model=SystemStatus)
def system_status():
    active = db.get_active_document()
    return SystemStatus(
        product_name=PRODUCT_NAME,
        tagline=PRODUCT_TAGLINE,
        local_inference_only=True,
        llm=llm_service.get_status(),
        embeddings=embedding_service.get_status(),
        memory=get_process_memory_mb(llm_service.server_pid),
        active_document=active,
        retrieval_config={
            "chunk_size_words": DEFAULT_CHUNK_SIZE_WORDS,
            "chunk_overlap_words": DEFAULT_CHUNK_OVERLAP_WORDS,
            "rrf_k": RRF_K,
            "final_top_k": FINAL_TOP_K,
            "evidence_min_dense": EVIDENCE_MIN_DENSE_SCORE,
            "evidence_strong_dense": EVIDENCE_STRONG_DENSE_SCORE,
            "evidence_min_overlap": EVIDENCE_MIN_OVERLAP_RATIO,
            "evidence_min_bm25": EVIDENCE_MIN_BM25_SCORE,
        },
    )


@router.get("/documents")
def list_documents():
    return {"documents": db.list_documents()}


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    chunk_size: int = Query(DEFAULT_CHUNK_SIZE_WORDS, ge=50, le=1000),
    chunk_overlap: int = Query(DEFAULT_CHUNK_OVERLAP_WORDS, ge=0, le=200),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    safe_name = Path(file.filename).name
    save_path = UPLOADS_DIR / f"{doc_id}_{safe_name}"

    try:
        with open(save_path, "wb") as out:
            shutil.copyfileobj(file.file, out)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded PDF: {exc}")

    record = {
        "id": doc_id,
        "filename": safe_name,
        "display_name": safe_name,
        "file_path": str(save_path),
        "page_count": 0,
        "chunk_count": 0,
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "indexing_time_seconds": 0.0,
        "status": "indexing",
        "error": None,
        "is_active": True,
    }
    db.upsert_document(record)

    t0 = time.perf_counter()
    try:
        pages = extract_pdf_pages(save_path)
        page_count = len(pages)
        chunks = chunk_pages(
            doc_id=doc_id,
            pages=pages,
            chunk_size_words=chunk_size,
            chunk_overlap_words=chunk_overlap,
        )
        if not chunks:
            raise ValueError(
                "No extractable text found in this PDF. Scanned image-only PDFs require OCR."
            )
        meta = retrieval_service.build_and_persist_index(
            doc_id=doc_id,
            chunks=chunks,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        total_time = round(time.perf_counter() - t0, 2)
        record.update(
            {
                "page_count": page_count,
                "chunk_count": len(chunks),
                "indexing_time_seconds": total_time,
                "status": "ready",
                "error": None,
                "is_active": True,
            }
        )
        db.upsert_document(record)
        return {"document": record, "index_meta": meta}
    except Exception as exc:
        record.update({"status": "error", "error": str(exc), "is_active": False})
        db.upsert_document(record)
        raise HTTPException(status_code=500, detail=f"PDF indexing failed: {exc}")


@router.post("/documents/{doc_id}/activate")
def activate_document(doc_id: str):
    doc = db.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    db.set_active_document(doc_id)
    doc["is_active"] = 1
    return {"document": doc}


@router.get("/documents/{doc_id}/pdf")
def get_document_pdf(doc_id: str):
    doc = db.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = Path(doc["file_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk.")
    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=doc["filename"],
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/documents/{doc_id}/messages")
def get_document_messages(doc_id: str):
    return {"messages": db.get_messages(doc_id)}


@router.delete("/documents/{doc_id}/messages")
def clear_document_messages(doc_id: str):
    db.clear_messages(doc_id)
    return {"status": "cleared"}


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    doc = None
    if req.document_id:
        doc = db.get_document(req.document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Selected document not found.")
    else:
        doc = db.get_active_document()

    doc_id = doc["id"] if doc else None

    # Save user message
    user_msg_id = f"usr_{uuid.uuid4().hex[:10]}"
    db.add_message(user_msg_id, doc_id, "user", req.question.strip())

    try:
        resp = answer_question(question=req.question, document=doc)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Local AI inference error: {exc}",
        )

    # Save assistant message
    db.add_message(
        resp.message_id,
        doc_id,
        "assistant",
        resp.from_document.answer,
        response_obj=resp.model_dump(),
    )
    return resp
