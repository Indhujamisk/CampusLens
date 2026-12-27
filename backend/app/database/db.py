import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import DB_PATH

_lock = threading.Lock()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    with _lock:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    page_count INTEGER DEFAULT 0,
                    chunk_count INTEGER DEFAULT 0,
                    chunk_size INTEGER DEFAULT 250,
                    chunk_overlap INTEGER DEFAULT 40,
                    indexing_time_seconds REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'indexing',
                    error TEXT,
                    is_active INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    document_id TEXT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    response_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents (id)
                );

                CREATE TABLE IF NOT EXISTS evaluation_runs (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    document_id TEXT,
                    chunk_size INTEGER,
                    chunk_overlap INTEGER,
                    metrics_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.commit()
        finally:
            conn.close()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def upsert_document(doc: dict[str, Any]) -> None:
    with _lock:
        conn = _connect()
        try:
            if doc.get("is_active"):
                conn.execute("UPDATE documents SET is_active = 0")
            conn.execute(
                """
                INSERT INTO documents (
                    id, filename, display_name, file_path, page_count, chunk_count,
                    chunk_size, chunk_overlap, indexing_time_seconds, status, error,
                    is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    display_name = excluded.display_name,
                    page_count = excluded.page_count,
                    chunk_count = excluded.chunk_count,
                    chunk_size = excluded.chunk_size,
                    chunk_overlap = excluded.chunk_overlap,
                    indexing_time_seconds = excluded.indexing_time_seconds,
                    status = excluded.status,
                    error = excluded.error,
                    is_active = excluded.is_active
                """,
                (
                    doc["id"],
                    doc["filename"],
                    doc["display_name"],
                    str(doc["file_path"]),
                    doc.get("page_count", 0),
                    doc.get("chunk_count", 0),
                    doc.get("chunk_size", 250),
                    doc.get("chunk_overlap", 40),
                    doc.get("indexing_time_seconds", 0.0),
                    doc.get("status", "indexing"),
                    doc.get("error"),
                    1 if doc.get("is_active") else 0,
                    doc.get("created_at", _now_iso()),
                ),
            )
            conn.commit()
        finally:
            conn.close()


def set_active_document(doc_id: str) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute("UPDATE documents SET is_active = 0")
            conn.execute("UPDATE documents SET is_active = 1 WHERE id = ?", (doc_id,))
            conn.commit()
        finally:
            conn.close()


def list_documents() -> list[dict[str, Any]]:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM documents ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_document(doc_id: str) -> Optional[dict[str, Any]]:
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_active_document() -> Optional[dict[str, Any]]:
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT * FROM documents WHERE is_active = 1 ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if not row:
            row = conn.execute(
                "SELECT * FROM documents WHERE status = 'ready' ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def add_message(
    msg_id: str,
    document_id: Optional[str],
    role: str,
    content: str,
    response_obj: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    created_at = _now_iso()
    resp_json = json.dumps(response_obj) if response_obj is not None else None
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO messages (id, document_id, role, content, response_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (msg_id, document_id, role, content, resp_json, created_at),
            )
            conn.commit()
        finally:
            conn.close()
    return {
        "id": msg_id,
        "document_id": document_id,
        "role": role,
        "content": content,
        "response": response_obj,
        "created_at": created_at,
    }


def get_messages(document_id: Optional[str] = None) -> list[dict[str, Any]]:
    conn = _connect()
    try:
        if document_id:
            rows = conn.execute(
                "SELECT * FROM messages WHERE document_id = ? ORDER BY created_at ASC",
                (document_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM messages ORDER BY created_at ASC"
            ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["response"] = json.loads(d["response_json"]) if d.get("response_json") else None
            d.pop("response_json", None)
            result.append(d)
        return result
    finally:
        conn.close()


def clear_messages(document_id: Optional[str] = None) -> None:
    with _lock:
        conn = _connect()
        try:
            if document_id:
                conn.execute("DELETE FROM messages WHERE document_id = ?", (document_id,))
            else:
                conn.execute("DELETE FROM messages")
            conn.commit()
        finally:
            conn.close()


def save_evaluation_run(
    run_id: str,
    label: str,
    document_id: Optional[str],
    chunk_size: int,
    chunk_overlap: int,
    metrics: dict[str, Any],
) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO evaluation_runs (id, label, document_id, chunk_size, chunk_overlap, metrics_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, label, document_id, chunk_size, chunk_overlap, json.dumps(metrics), _now_iso()),
            )
            conn.commit()
        finally:
            conn.close()
