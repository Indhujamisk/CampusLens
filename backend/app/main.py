import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import PRODUCT_NAME, PRODUCT_TAGLINE
from app.database.db import init_db
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service


def _startup_models() -> None:
    # Load local embedding model and start local llama.cpp server in background
    # so the API responds immediately and UI shows live Loading -> Ready status.
    t_emb = threading.Thread(target=_safe_load_embeddings, daemon=True)
    t_llm = threading.Thread(target=llm_service.start, daemon=True)
    t_emb.start()
    t_llm.start()


def _safe_load_embeddings() -> None:
    try:
        embedding_service.load()
    except Exception as exc:
        print(f"[CampusLens] Embedding model load error: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _startup_models()
    yield
    llm_service.stop()


app = FastAPI(
    title=f"{PRODUCT_NAME} API",
    description=f"{PRODUCT_NAME} — {PRODUCT_TAGLINE} (On-Device Academic Document Assistant)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
