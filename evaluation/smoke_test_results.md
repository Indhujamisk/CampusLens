# Live End-to-End Smoke Test Results (Verified)

Executed locally on the real **222-page Anna University B.Tech. AI & DS (R2023)** curriculum PDF (`415` chunks at `250w / 40w` overlap) using:
- **LLM:** `Qwen3-1.7B-Q4_K_M.gguf` via `llama.cpp` `llama-server.exe` (CPU, 8 threads, `enable_thinking: false`)
- **Embeddings:** `BAAI/bge-small-en-v1.5` (384-d normalized, local `models/bge-small-en-v1.5/`)
- **Hardware:** Lenovo 82K2 — AMD Ryzen 7 5800H, ~14 GB usable RAM, CPU inference
- **Load Times:** Embeddings `114.13s` (first cold load) | LLM `21.97s` | PDF extraction `9.65s` | Hybrid index build `293.27s`

> **Status note:** The full 25-question evaluation and chunk-size experiment (`250w/40w` vs `150w/30w`) runner is implemented in [`scripts/run_evaluation.py`](../scripts/run_evaluation.py) and marked **pending** due to time constraints (~20–30 min CPU runtime for 50 local queries). No unexecuted evaluation metrics are claimed or fabricated.

| # | Question | Gate Decision | Found | Cited Pages | Time (s) | Peak RAM (MB) | Outcome |
|---:|---|---|---|---:|---:|---:|---|
| 1 | *What topics are covered in Machine Learning?* | `pass_strong` (`d=0.715, b=4.90, ov=1.00`) | Yes | `85, 84, 98, 215` | 74.79 | 2,878.6 | Grounded syllabus answer citing Pages 84 & 85 |
| 2 | *Which page mentions neural networks?* | `pass_exact_term` | Yes | `84, 85, 97, 98, 99, 100, 114, 115, 127, 144` | 4.74 | 2,895.0 | Exact 10-page match, zero LLM hallucination risk |
| 3 | *What is the annual hostel mess fee in Indian rupees?* | `reject_below_threshold` (`d=0.533, b=6.21, ov=0.17`) | No (`0/0`) | None | 28.21 | 3,008.3 | Correctly returned `Not found in the provided document.` (observation: `"What is the..."` also triggered the separate General Explanation block — documented for routing tightening) |
| 4 | *What is RAG?* | `reject_below_threshold` (`d=0.486, b=0.00, ov=0.00`) | No (`0/0`) | None | 26.20 | 3,008.1 | Correctly returned `Not found in the provided document.` + separated `General explanation (not from your syllabus)` |

## Observed Limitations & Proposed Fixes
1. **Over-broad concept trigger on factual absent questions (`Q3`):** `_CONCEPT_PATTERNS` matched `"What is the..."` for `"What is the annual hostel mess fee in Indian rupees?"`, causing a separate general-background block to be generated after correctly abstaining from the document. **Fix:** Restrict `_CONCEPT_PATTERNS` to technical/definitional phrasings (e.g. `"what is <short term>"` without institution-specific nouns like `fee`, `hostel`, `credit`, `salary`).
2. **Cold-start CPU latency:** Prompt evaluation of 3 retrieved chunks took ~74s on CPU (`Q1`). **Fix:** Enable optional GPU offloading (`--n-gpu-layers 99` with CUDA `llama.cpp` build on RTX 3050) and reduce `FINAL_TOP_K` / excerpt length further for faster interactive turnaround.
3. **Full 25-question eval & chunk-size experiment pending:** Run `.\.venv\Scripts\python.exe scripts\run_evaluation.py --pdf data\sample_curriculum.pdf --questions evaluation\questions.csv` to populate `results.csv` and `chunk_comparison.md`.
