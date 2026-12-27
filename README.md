# CampusLens — On-Device AI Academic Document Assistant

> **Look closer. Understand better.**

CampusLens is a local, privacy-focused academic document assistant built for the **Reducate.ai / Planto.ai AI and Data Science Internship Selection Assignment**. It runs **100% locally on your laptop after setup** using **`Qwen3-1.7B` (Q4_K_M GGUF, Apache 2.0)** via `llama.cpp`, local **`BAAI/bge-small-en-v1.5`** embeddings, **BM25 + FAISS + Reciprocal Rank Fusion (RRF)** hybrid retrieval, and a **React + Vite + Tailwind + PDF.js** split-screen workspace.

---

## Key Features

- **Simple Split-Screen Workspace:** ~25% AI Assistant panel on the left, ~75% scrollable PDF Reader on the right (responsive tabbed interface on smaller screens).
- **Document-Grounded Answers & Exact Citations:** Every document-grounded answer cites exact PDF page numbers and supporting passages.
- **PDF Highlighting & WhatsApp-Style Evidence Navigation:** Clicking a citation jumps to the page, highlights matching text inside the PDF.js text layer, and lets you cycle through multiple cited passages using `↑` / `↓` and a **`1 / 4`** counter (**`0 / 0`** when unsupported). If exact text-position matching fails for a specific layout, CampusLens shows an honest fallback passage preview rather than a fake highlight.
- **Strict Separation & Hallucination Control:**
  - **From your document** — strictly grounded in retrieved PDF passages, gated in code before calling the LLM. When evidence is below threshold, returns **`Not found in the provided document.`** with **`0 / 0`**.
  - **General explanation (not from your syllabus)** — generated via a separate prompt path with no PDF citations and clearly labelled.
- **100% Local After Setup:** No OpenAI, Gemini, Claude, or cloud embedding API. All PDF extraction, chunking, indexing, retrieval, and inference run on `127.0.0.1`.

---

## Architecture

```text
PDF Upload -> PyMuPDF (page-aware text + headings)
           -> Paragraph/sentence-aware chunking (250w / 40w baseline; 150w / 30w experiment)
           -> Local BAAI/bge-small-en-v1.5 (FAISS IndexFlatIP) + BM25Okapi
           -> Persisted locally in data/indexes/
           -> Query: Hybrid Search -> Reciprocal Rank Fusion (RRF) -> Code Evidence Gate
              ├── Pass: Qwen3-1.7B (llama-server.exe, 127.0.0.1:8081) -> Cited Answer + Highlights
              └── Fail: Deterministic "Not found in the provided document." (0 / 0)
           -> Concept/general queries: Separate general-background prompt (no citations)
```

---

## Model & License Verification

| Component | Exact Identity | Params / Size | Quantization / Dim | License |
|---|---|---:|---|---|
| Local LLM | `Qwen3-1.7B` (`unsloth/Qwen3-1.7B-GGUF`, quantized from `Qwen/Qwen3-1.7B`) | 1.7B (~1.4B non-embedding) | `Q4_K_M` (~1.05 GB) | Apache 2.0 |
| Inference Runtime | `llama.cpp` (`llama-server.exe`, CPU x64 build `b13733`) | — | CPU (optional GPU layers) | MIT |
| Embeddings | `BAAI/bge-small-en-v1.5` (`sentence-transformers`) | ~33M | 384-d normalized | MIT |
| Sample Academic PDF | Anna University B.Tech. AI & Data Science Curriculum & Syllabi (public `cac.annauniv.edu`) | 40+ pages | — | Public university document |

---

## Measured Local Hardware & Performance

Tested on:
- **Machine:** Lenovo 82K2
- **CPU:** AMD Ryzen 7 5800H (8 cores / 16 logical threads)
- **RAM:** ~14 GB usable (16 GB physical minus iGPU reservation)
- **GPU:** NVIDIA GeForce RTX 3050 Laptop GPU (4 GB VRAM; default runtime uses CPU for zero-dependency portability)
- **LLM smoke test (`Qwen3-1.7B-Q4_K_M.gguf`, CPU, 8 threads, `enable_thinking: false`):**
  - Model load time: **21.97 s** (17.79 s standalone)
  - App total RSS memory (backend + `llama-server` + embeddings): **2,878–3,008 MB** (~2.9 GB)
  - Standalone short generation: **1.1 s**
- **222-page Anna University B.Tech AI & DS (R2023) live end-to-end test (`evaluation/smoke_test_results.md`):**
  - PyMuPDF extraction: **9.65 s** (222 pages → 415 chunks at 250w/40w overlap)
  - Hybrid FAISS + BM25 index build: **293.27 s** (one-time; persisted locally)
  - `What topics are covered in Machine Learning?` → **Found (Pages 84, 85, 98, 215)**, `74.79 s`
  - `Which page mentions neural networks?` → **Found (10 exact pages)**, `4.74 s`
  - `What is the annual hostel mess fee in Indian rupees?` → **`Not found in the provided document.` (`0/0`)**, `28.21 s`
  - `What is RAG?` → **`Not found in the provided document.` (`0/0`)** + separate **`General explanation (not from your syllabus)`**, `26.20 s`
  - *Unit tests:* **5 / 5 passed** (`backend/tests/test_pipeline.py`)
  - *Full 25-question evaluation & chunk-size experiment:* Runner ready (`scripts/run_evaluation.py`), marked **pending** (not fabricated).

*Note: CPU performance depends on laptop CPU speed and available RAM. Universal laptop compatibility is not claimed.*

---

## Setup & Running Locally

### 1. Prerequisites
- Python **3.12** (recommended — Python 3.15+ may lack prebuilt ML wheels)
- Node.js 18+ and npm
- ~2 GB free disk space for the GGUF model, `llama-server`, and embedding cache

### 2. Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\pip install --extra-index-url https://download.pytorch.org/whl/cpu torch
.\.venv\Scripts\pip install -r backend\requirements.txt
cd frontend
npm install
cd ..
```

### 3. Download Local Models (one-time)
*(Disclosed separately from the <10 minute setup target because `Qwen3-1.7B-Q4_K_M.gguf` is ~1.05 GB.)*
```powershell
.\scripts\download_llama.ps1
.\scripts\download_model.ps1
.\scripts\download_embeddings.ps1
```
All three scripts download directly into `bin/llama/` and `models/` so CampusLens loads **100% offline** with no Hugging Face Hub lock issues.

### 4. Launch CampusLens
```powershell
.\scripts\start_campuslens.ps1
```
Or run separately:
```powershell
.\scripts\start_backend.ps1    # FastAPI + llama-server on http://127.0.0.1:8000
.\scripts\start_frontend.ps1   # Vite dev server on http://localhost:5173
```
Open **http://localhost:5173**, upload a syllabus PDF (or use the pre-indexed sample PDF), and ask questions.

### 5. Reproducing the Evaluation & Chunk-Size Experiment
```powershell
.\.venv\Scripts\python.exe scripts\run_evaluation.py --pdf data\sample_curriculum.pdf --questions evaluation\questions.csv
```
Outputs are written to `evaluation/results.csv`, `evaluation/results_experiment_150_30.csv`, `evaluation/chunk_comparison.md`, and `evaluation/metrics_comparison.json`.

---

## Submission Files

- `backend/` — FastAPI server, PyMuPDF extractor, page-aware chunker, BGE + FAISS + BM25 + RRF hybrid retriever, code-level evidence gate, `llama.cpp` manager, SQLite storage
- `frontend/` — React + Vite + Tailwind + PDF.js split-screen UI (25% assistant / 75% PDF viewer)
- `scripts/` — Setup, startup, evaluation, and Excel generator scripts
- `evaluation/smoke_test_results.md` — Verified 4-query live end-to-end results + measured timings/RAM + observed limitations
- `evaluation/university_scoring.xlsx` & `evaluation/university_scoring.csv` — Part C: 25 private universities in India (NIRF 2025 + AI bonus)
- `docs/part_c_university_report.md` — Concise Part C report
- `docs/vc_pitch.md` — Part D: Three-minute Vice Chancellor pitch outline & live demo checklist
- `AI-USAGE.md` — Honest disclosure of AI tools used

---

## Known Limitations
- Scanned image-only PDFs without an embedded text layer require OCR (not included).
- Complex multi-column or heavily formatted table PDFs may occasionally fall back from inline text-layer highlighting to the extracted-passage preview bar.
- Small 1.7B models can occasionally paraphrase inaccurately or over-abstain on very terse tables; automated heuristic evaluation scores should always be human-reviewed.
- `CampusLens` reduces external cloud exposure by running locally, but standard device security and responsible document handling remain necessary.
