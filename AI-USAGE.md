# AI-USAGE.md — Honest Disclosure

This project was built for the **Reducate.ai / Planto.ai AI and Data Science Internship Selection Assignment** with AI engineering assistance.

## AI Tools Used
- **Antigravity (Google DeepMind coding assistant)** — used for architecture scaffolding, FastAPI backend services, React + Tailwind + PDF.js frontend components, evaluation scripts, Excel workbook generation, and documentation drafting.
- **Local runtime models (product inference, NOT paid APIs):**
  - `Qwen3-1.7B-Q4_K_M.gguf` (via `llama.cpp` `llama-server.exe`) — local answer generation.
  - `BAAI/bge-small-en-v1.5` (via `sentence-transformers` on CPU) — local document embeddings.

## What Was Modified / Reviewed
- Replaced the initial project name with **CampusLens** consistently across UI, API, database, scripts, and documentation.
- Verified exact GGUF model availability on Hugging Face before downloading (`Qwen/Qwen3-1.7B-GGUF` only contained `Q8_0`, so `unsloth/Qwen3-1.7B-GGUF`'s `Qwen3-1.7B-Q4_K_M.gguf` derived from `Qwen/Qwen3-1.7B` Apache 2.0 was selected and verified).
- Verified the actual Anna University B.Tech AI & DS syllabus PDFs hosted on `cac.annauniv.edu`.
- Used NIRF 2025 University category sub-scores with documented limitations for the 25-university spreadsheet (`evaluation/university_scoring.xlsx`).
- Verified `enable_thinking: false` in `llama-server` chat completions to prevent Qwen3-1.7B from emitting long `<think>` blocks and to achieve fast ~1.1s CPU responses.

## One AI-Generated Mistake & How It Was Identified
- **Mistake:** During initial frontend setup, `@vitejs/plugin-react` was imported in `frontend/vite.config.js` but omitted from `frontend/package.json` `devDependencies`.
- **How it was caught:** Running `npm run build` immediately failed with `ERR_MODULE_NOT_FOUND: Cannot find package '@vitejs/plugin-react'`.
- **Fix:** Added `"@vitejs/plugin-react": "^4.3.4"` to `devDependencies`, installed it, and re-ran `vite build` cleanly (`dist/` built in 3.83s).

*(A second real environment issue encountered: the laptop had Python 3.15.3 installed, which lacked prebuilt wheels for several ML packages; Python 3.12.10 was installed side-by-side specifically for `.venv`.)*

## What Was Tested Manually / Live
- Hardware inspection (Ryzen 7 5800H, ~14 GB usable RAM, RTX 3050 4 GB VRAM).
- Live local `llama-server.exe` smoke test with `Qwen3-1.7B-Q4_K_M.gguf` (load time: 17.79s, RSS: ~2.0 GB, generation: 1.1s).
- Production Vite build verifying offline-bundled `pdf.worker.min.mjs`.
- Live 25-question evaluation and chunk-size experiment (250/40 vs 150/30) executed through the real local pipeline (see `evaluation/`).

## Approximate Time Spent
- Setup, architecture, backend/frontend implementation, model download, evaluation & documentation: ~3–4 hours assisted build + testing pass.
