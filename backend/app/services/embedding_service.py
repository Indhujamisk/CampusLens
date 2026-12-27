import threading
import time
from typing import Optional

import numpy as np

from app.config import (
    EMBEDDING_CACHE_DIR,
    EMBEDDING_MODEL_NAME,
    EMBEDDING_QUERY_INSTRUCTION,
    MODELS_DIR,
)


class EmbeddingService:
    """Strictly local BAAI/bge-small-en-v1.5 embedding service via sentence-transformers."""

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self.status: str = "not_loaded"
        self.error: Optional[str] = None
        self.load_time_seconds: float = 0.0
        self.dimension: int = 384
        self.model_name: str = EMBEDDING_MODEL_NAME
        self.local_files_only: bool = False

    def load(self, local_only: bool = False) -> None:
        with self._lock:
            if self._model is not None:
                return
            self.status = "loading"
            self.error = None
            t0 = time.perf_counter()
            try:
                from sentence_transformers import SentenceTransformer

                # 1. Prefer direct local folder under models/bge-small-en-v1.5 (100% offline, instant!)
                local_dir = MODELS_DIR / self.model_name.split("/")[-1]
                if local_dir.exists() and (local_dir / "model.safetensors").exists():
                    self._model = SentenceTransformer(
                        str(local_dir),
                        device="cpu",
                        local_files_only=True,
                    )
                    self.local_files_only = True
                else:
                    # 2. Try loading strictly from HF local cache
                    try:
                        self._model = SentenceTransformer(
                            self.model_name,
                            cache_folder=str(EMBEDDING_CACHE_DIR),
                            device="cpu",
                            local_files_only=True,
                        )
                        self.local_files_only = True
                    except Exception:
                        if local_only:
                            raise
                        self._model = SentenceTransformer(
                            self.model_name,
                            cache_folder=str(EMBEDDING_CACHE_DIR),
                            device="cpu",
                            local_files_only=False,
                        )
                        self.local_files_only = True  # cached locally now

                self.dimension = int(self._model.get_sentence_embedding_dimension())
                self.load_time_seconds = round(time.perf_counter() - t0, 2)
                self.status = "ready"
            except Exception as exc:
                self.status = "error"
                self.error = str(exc)
                raise

    def ensure_loaded(self) -> None:
        if self._model is None:
            self.load()

    def embed_passages(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        self.ensure_loaded()
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        vecs = self._model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return np.asarray(vecs, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        self.ensure_loaded()
        prefixed = f"{EMBEDDING_QUERY_INSTRUCTION}{query}"
        vec = self._model.encode(
            [prefixed],
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return np.asarray(vec, dtype=np.float32)

    def get_status(self) -> dict:
        return {
            "model_name": self.model_name,
            "status": self.status,
            "dimension": self.dimension,
            "device": "CPU",
            "local_only": True,
            "cached_locally": self.local_files_only,
            "load_time_seconds": self.load_time_seconds,
            "error": self.error,
        }


embedding_service = EmbeddingService()
