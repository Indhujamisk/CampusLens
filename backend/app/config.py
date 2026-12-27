from pathlib import Path
import os

# Paths
BASE_DIR = Path(__file__).resolve().parents[2]
MODELS_DIR = BASE_DIR / "models"
BIN_DIR = BASE_DIR / "bin" / "llama"
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
INDEXES_DIR = DATA_DIR / "indexes"
EVALUATION_DIR = BASE_DIR / "evaluation"
DB_PATH = DATA_DIR / "campuslens.db"
SAMPLE_PDF_PATH = DATA_DIR / "sample_curriculum.pdf"

# Ensure directories exist
for _d in (MODELS_DIR, DATA_DIR, UPLOADS_DIR, INDEXES_DIR, EVALUATION_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Product metadata
PRODUCT_NAME = "CampusLens"
PRODUCT_TAGLINE = "Look closer. Understand better."

# Local LLM Configuration (strictly local, no cloud API)
LLM_MODEL_NAME = "Qwen3-1.7B"
LLM_MODEL_SOURCE = "unsloth/Qwen3-1.7B-GGUF (quantized from Qwen/Qwen3-1.7B)"
LLM_MODEL_FILE = os.getenv("CAMPUSLENS_LLM_FILE", "Qwen3-1.7B-Q4_K_M.gguf")
LLM_MODEL_PATH = MODELS_DIR / LLM_MODEL_FILE
LLM_QUANTIZATION = "Q4_K_M (4-bit k-quant)"
LLM_PARAMETER_COUNT = "1.7B (~1.4B non-embedding)"
LLM_LICENSE = "Apache 2.0"

LLAMA_SERVER_BIN = Path(
    os.getenv("CAMPUSLENS_LLAMA_BIN", str(BIN_DIR / "llama-server.exe"))
)
LLAMA_HOST = "127.0.0.1"
LLAMA_PORT = int(os.getenv("CAMPUSLENS_LLAMA_PORT", "8081"))
LLAMA_BASE_URL = f"http://{LLAMA_HOST}:{LLAMA_PORT}"
LLAMA_CTX_SIZE = int(os.getenv("CAMPUSLENS_CTX_SIZE", "4096"))
LLAMA_THREADS = int(
    os.getenv("CAMPUSLENS_THREADS", str(min(8, max(2, os.cpu_count() or 4))))
)
LLAMA_N_GPU_LAYERS = int(os.getenv("CAMPUSLENS_GPU_LAYERS", "0"))  # 0 = CPU default
LLAMA_MAX_TOKENS = int(os.getenv("CAMPUSLENS_MAX_TOKENS", "512"))
LLAMA_TEMPERATURE = float(os.getenv("CAMPUSLENS_TEMPERATURE", "0.1"))

# Local Embedding Configuration
EMBEDDING_MODEL_NAME = os.getenv("CAMPUSLENS_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_QUERY_INSTRUCTION = (
    "Represent this sentence for searching relevant passages: "
)
EMBEDDING_CACHE_DIR = DATA_DIR / "hf_cache"
EMBEDDING_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Chunking Configuration
DEFAULT_CHUNK_SIZE_WORDS = int(os.getenv("CAMPUSLENS_CHUNK_SIZE", "250"))
DEFAULT_CHUNK_OVERLAP_WORDS = int(os.getenv("CAMPUSLENS_CHUNK_OVERLAP", "40"))

# Hybrid Retrieval Configuration
BM25_TOP_K = 20
DENSE_TOP_K = 20
RRF_K = 60
FINAL_TOP_K = int(os.getenv("CAMPUSLENS_TOP_K", "5"))

# Application-level Evidence Gate Thresholds
# Calibrated against BGE-small-en-v1.5 normalized cosine similarity & BM25
EVIDENCE_MIN_DENSE_SCORE = float(os.getenv("CAMPUSLENS_MIN_DENSE", "0.56"))
EVIDENCE_STRONG_DENSE_SCORE = float(os.getenv("CAMPUSLENS_STRONG_DENSE", "0.66"))
EVIDENCE_MIN_OVERLAP_RATIO = float(os.getenv("CAMPUSLENS_MIN_OVERLAP", "0.25"))
EVIDENCE_MIN_BM25_SCORE = float(os.getenv("CAMPUSLENS_MIN_BM25", "1.5"))

# General Explanation Disclaimer
GENERAL_EXPLANATION_LABEL = (
    "General explanation (not from your syllabus) — generated using the local AI model "
    "and not independently verified."
)

# Standard Abstention Messages
NOT_FOUND_MESSAGE = "Not found in the provided document."
UNCERTAIN_MESSAGE = "I don't have enough reliable information to answer that."
