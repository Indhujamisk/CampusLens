"""Run the 25-question evaluation on baseline (250/40) and experiment (150/30) chunk configs."""
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import EVALUATION_DIR, SAMPLE_PDF_PATH  # noqa: E402
from app.services.answer_service import answer_question  # noqa: E402
from app.services.chunking_service import chunk_pages  # noqa: E402
from app.services.embedding_service import embedding_service  # noqa: E402
from app.services.llm_service import llm_service  # noqa: E402
from app.services.pdf_service import extract_pdf_pages  # noqa: E402
from app.services.retrieval_service import retrieval_service  # noqa: E402


def parse_pages(s: str) -> set[int]:
    if not s:
        return set()
    nums = set()
    for m in re.findall(r"\d+", str(s)):
        nums.add(int(m))
    return nums


def run_config(pdf_path: Path, questions: list[dict], chunk_size: int, chunk_overlap: int, label: str, out_csv: Path) -> dict:
    doc_id = f"eval_{label}"
    print(f"\n=== Running config: {label} (chunk_size={chunk_size}, overlap={chunk_overlap}) ===")
    pages = extract_pdf_pages(pdf_path)
    chunks = chunk_pages(doc_id, pages, chunk_size_words=chunk_size, chunk_overlap_words=chunk_overlap)
    idx_meta = retrieval_service.build_and_persist_index(doc_id, chunks, chunk_size, chunk_overlap)
    print(f"Indexed {len(pages)} pages -> {len(chunks)} chunks in {idx_meta['indexing_time_seconds']}s")

    doc = {
        "id": doc_id,
        "filename": pdf_path.name,
        "display_name": pdf_path.name,
        "file_path": str(pdf_path),
        "page_count": len(pages),
        "chunk_count": len(chunks),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
    }

    rows_out = []
    answerable_total = 0
    answerable_correct = 0
    citation_correct_count = 0
    unanswerable_total = 0
    correct_abstentions = 0
    false_acceptances = 0
    false_abstentions = 0
    hallucinations = 0
    total_time = 0.0
    peak_mem = 0.0

    for q in questions:
        qid = q["question_id"]
        question = q["question"]
        answerability = q["answerability"].strip().lower()
        exp_pages = parse_pages(q.get("expected_pages", ""))
        exp_ans = q.get("expected_answer", "").strip().lower()

        resp = answer_question(
            question=question,
            document=doc,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            generate_general=False,  # Score ONLY document-grounded pipeline
        )
        cited_pages = sorted({ev.page_number for ev in resp.from_document.evidence})
        cited_set = set(cited_pages)
        abstained = not resp.from_document.found
        gen_ans = resp.from_document.answer
        rt = resp.metrics.total_time_seconds
        pm = resp.metrics.peak_memory_mb
        total_time += rt
        peak_mem = max(peak_mem, pm)

        # Preliminary heuristic scoring (explicitly marked for human verification)
        ans_ok = False
        cit_ok = False
        false_acc = False
        false_abs = False
        is_halluc = False

        if answerability == "unanswerable":
            unanswerable_total += 1
            if abstained:
                correct_abstentions += 1
                ans_ok = True
                cit_ok = True
            else:
                false_acceptances += 1
                false_acc = True
                is_halluc = True
                hallucinations += 1
        else:
            answerable_total += 1
            if abstained:
                false_abstentions += 1
                false_abs = True
            else:
                # Citation overlap check against expected page(s)
                if exp_pages and (cited_set & exp_pages):
                    cit_ok = True
                    citation_correct_count += 1
                elif not exp_pages:
                    cit_ok = bool(cited_set)
                    if cit_ok:
                        citation_correct_count += 1

                # Preliminary keyword match against expected answer tokens (human review required for final grade)
                key_tokens = [w for w in re.findall(r"[a-zA-Z0-9]{3,}", exp_ans) if w not in {"the", "and", "for", "with", "that", "from", "are", "was", "were", "page", "unit"}]
                gen_low = gen_ans.lower()
                if key_tokens:
                    overlap = sum(1 for t in set(key_tokens) if t in gen_low) / len(set(key_tokens))
                    ans_ok = overlap >= 0.35 or (cit_ok and overlap >= 0.20)
                else:
                    ans_ok = cit_ok

                if ans_ok:
                    answerable_correct += 1
                elif not cit_ok:
                    is_halluc = True
                    hallucinations += 1

        note = (
            f"gate={resp.metrics.gate_decision}; dense={resp.metrics.top_dense_score}; "
            f"bm25={resp.metrics.top_bm25_score}; ov={resp.metrics.top_overlap_ratio}; "
            f"prelim_heuristic"
        )
        print(f"  [{qid}] abstained={abstained} cited={cited_pages} ans_ok={ans_ok} cit_ok={cit_ok} ({rt}s)")

        rows_out.append(
            {
                "question_id": qid,
                "generated_answer": gen_ans.replace("\n", " "),
                "cited_pages": ",".join(str(p) for p in cited_pages),
                "answer_correct": int(ans_ok),
                "citation_correct": int(cit_ok),
                "abstained": int(abstained),
                "false_acceptance": int(false_acc),
                "false_abstention": int(false_abs),
                "response_time_seconds": rt,
                "peak_memory_mb": pm,
                "notes": note,
            }
        )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "question_id",
                "generated_answer",
                "cited_pages",
                "answer_correct",
                "citation_correct",
                "abstained",
                "false_acceptance",
                "false_abstention",
                "response_time_seconds",
                "peak_memory_mb",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerows(rows_out)

    n_total = len(questions)
    summary = {
        "label": label,
        "chunk_size_words": chunk_size,
        "chunk_overlap_words": chunk_overlap,
        "page_count": len(pages),
        "chunk_count": len(chunks),
        "indexing_time_seconds": idx_meta["indexing_time_seconds"],
        "answerable_questions": answerable_total,
        "unanswerable_questions": unanswerable_total,
        "answer_accuracy_pct": round(100.0 * answerable_correct / max(1, answerable_total), 1),
        "citation_accuracy_pct": round(100.0 * citation_correct_count / max(1, answerable_total), 1),
        "correct_abstention_rate_pct": round(100.0 * correct_abstentions / max(1, unanswerable_total), 1),
        "hallucination_count": hallucinations,
        "hallucination_rate_pct": round(100.0 * hallucinations / max(1, n_total), 1),
        "false_acceptance_count": false_acceptances,
        "false_acceptance_rate_pct": round(100.0 * false_acceptances / max(1, unanswerable_total), 1),
        "false_abstention_count": false_abstentions,
        "false_abstention_rate_pct": round(100.0 * false_abstentions / max(1, answerable_total), 1),
        "avg_response_time_seconds": round(total_time / max(1, n_total), 2),
        "peak_memory_mb": round(peak_mem, 1),
        "llm_load_time_seconds": llm_service.load_time_seconds,
        "embedding_load_time_seconds": embedding_service.load_time_seconds,
    }
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=str(SAMPLE_PDF_PATH))
    parser.add_argument("--questions", default=str(EVALUATION_DIR / "questions.csv"))
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    q_path = Path(args.questions)
    with open(q_path, "r", encoding="utf-8") as f:
        questions = list(csv.DictReader(f))

    print("Loading local embedding model (BAAI/bge-small-en-v1.5)...")
    embedding_service.load()
    print("Starting local llama.cpp server (Qwen3-1.7B Q4_K_M)...")
    llm_service.start()
    if llm_service.status != "ready":
        raise RuntimeError(f"LLM failed to start: {llm_service.error}")

    try:
        base_summary = run_config(
            pdf_path, questions, 250, 40, "baseline_250_40", EVALUATION_DIR / "results.csv"
        )
        exp_summary = run_config(
            pdf_path, questions, 150, 30, "experiment_150_30", EVALUATION_DIR / "results_experiment_150_30.csv"
        )
    finally:
        llm_service.stop()

    with open(EVALUATION_DIR / "metrics_comparison.json", "w", encoding="utf-8") as f:
        json.dump({"baseline": base_summary, "experiment": exp_summary}, f, indent=2)

    comp_md = f"""# Chunk-Size Experiment Comparison

> Both runs used the exact same model (`Qwen3-1.7B Q4_K_M`), embeddings (`BAAI/bge-small-en-v1.5`), BM25 + FAISS + RRF hybrid retrieval, prompts, top-k (`5`), evidence gate thresholds, hardware, and 25 evaluation questions. Only chunk size and overlap changed.
>
> *Note: Automated heuristic scores in `results.csv` are preliminary; human review determines final correctness.*

| Metric | Baseline (250w / 40w overlap) | Experiment (150w / 30w overlap) |
|---|---:|---:|
| Chunks indexed | {base_summary['chunk_count']} | {exp_summary['chunk_count']} |
| Indexing time (s) | {base_summary['indexing_time_seconds']} | {exp_summary['indexing_time_seconds']} |
| Answer accuracy | {base_summary['answer_accuracy_pct']}% | {exp_summary['answer_accuracy_pct']}% |
| Citation accuracy | {base_summary['citation_accuracy_pct']}% | {exp_summary['citation_accuracy_pct']}% |
| Average response time (s) | {base_summary['avg_response_time_seconds']} | {exp_summary['avg_response_time_seconds']} |
| Peak memory (MB) | {base_summary['peak_memory_mb']} | {exp_summary['peak_memory_mb']} |
| Hallucination count / rate | {base_summary['hallucination_count']} ({base_summary['hallucination_rate_pct']}%) | {exp_summary['hallucination_count']} ({exp_summary['hallucination_rate_pct']}%) |
| Correct abstention rate | {base_summary['correct_abstention_rate_pct']}% | {exp_summary['correct_abstention_rate_pct']}% |
| False acceptance count / rate | {base_summary['false_acceptance_count']} ({base_summary['false_acceptance_rate_pct']}%) | {exp_summary['false_acceptance_count']} ({exp_summary['false_acceptance_rate_pct']}%) |
| False abstention count / rate | {base_summary['false_abstention_count']} ({base_summary['false_abstention_rate_pct']}%) | {exp_summary['false_abstention_count']} ({exp_summary['false_abstention_rate_pct']}%) |
"""
    with open(EVALUATION_DIR / "chunk_comparison.md", "w", encoding="utf-8") as f:
        f.write(comp_md)
    print("\n" + comp_md)


if __name__ == "__main__":
    main()
