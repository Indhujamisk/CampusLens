# CampusLens — Three-Minute Vice Chancellor Pitch

**Target Audience:** University Vice Chancellor (non-technical decision-maker)  
**Product:** CampusLens — *Look closer. Understand better.*

---

## Speaking Outline

### 0:00 – 0:30 — The Problem
- University curricula, handbooks, and regulation PDFs regularly run 60 to 150+ pages.
- Students repeatedly dig through dense tables and scanned/formatted units just to verify credits, prerequisites, or whether a topic like reinforcement learning is actually taught.
- Generic chatbots answer fluently, but they guess — and a wrong curriculum answer erodes academic trust.

### 0:30 – 1:30 — Product Demonstration
1. Open **CampusLens** with the university's **B.Tech AI & Data Science** curriculum already visible on the right panel.
2. Ask **"Which topics are covered in Machine Learning?"** (or an exact curriculum question from the loaded syllabus).
   - Point out the document-grounded answer in **From your document**.
   - Click a citation — the PDF viewer jumps straight to the exact page and highlights the supporting passage.
   - Use the **WhatsApp-style `1 / 4` arrows** to cycle cleanly between cited passages.
3. Ask **"What is RAG?"**
   - Show that CampusLens checks the syllabus first and reports honestly if it is not found (`0 / 0`).
   - Then show the **General explanation** section clearly separated with its disclaimer label so a student never confuses general background with official university policy.

### 1:30 – 2:15 — Trust and Privacy
- CampusLens runs a **small 1.7B open-source language model (`Qwen3-1.7B`, Apache 2.0)** directly on the laptop after setup.
- **No paid cloud AI APIs, no external LLM calls.** Academic documents stay on the local device during extraction, search, and answer generation.
- *Important nuance:* CampusLens reduces external data exposure, though standard device security and responsible document handling remain necessary.

### 2:15 – 2:45 — University Value
- Helps students find accurate, verifiable answers inside official curricula in seconds.
- Reduces repetitive routine syllabus inquiries for faculty coordinators and academic offices.
- Every citation opens the original university document so accuracy is always auditable.

### 2:45 – 3:00 — Closing & Pilot Proposal
- We do not propose a campus-wide rollout on day one.
- **Low-risk pilot:** start with **one department's curriculum PDF** (e.g., B.Tech AI & DS), gather student feedback and citation accuracy metrics, and expand to other departments only after verified success.

---

## Live Demo Checklist
- [ ] Run `scripts/start_campuslens.ps1` and confirm status badge shows **`Qwen3-1.7B · Ready`** and **`LOCAL INFERENCE — NO CLOUD MODEL API`**.
- [ ] Upload/open the 40+ page B.Tech AI & DS curriculum PDF.
- [ ] Test a syllabus-specific question → verify highlighted citation & `1/N` arrows.
- [ ] Test a `"Which page mentions neural networks?"` question → verify exact page hits.
- [ ] Test `"What is RAG?"` → verify `0/0` document result + separately labelled General explanation.
- [ ] Disconnect Wi-Fi / internet to demonstrate offline local execution if requested.
