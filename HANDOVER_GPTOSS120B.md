# MedAtlas OS — `GPT-OSS 120B` Full-Corpus Handover & Heavy-Lifting Guide

## 1. Critical Subagent Model Routing Rule (Zero Google Models)
In Antigravity's `invoke_subagent` tool:
- Passing `Model: "flash"`, `"flash_lite"`, or `"pro"` **forces Google Gemini models** — **NEVER USE THEM**.
- Passing `Model: "inherit"` (or omitting `Model`) **inherits the active model selected in the chat UI dropdown**.
- **Action Required Before Spawning Subagents:** Ensure the chat UI **Model Selection** dropdown is set to **`GPT-OSS 120B (Medium)`** (or desired `GPT-OSS 120B` tier). Once selected, every `invoke_subagent(..., Model="inherit")` call and `teamwork_preview` worker runs **100% natively on `GPT-OSS 120B`** with zero Google models!
- Alternatively, for direct HTTP batch synthesis via `scripts/worker_orchestrator.py`, point `WORKER_API_ENDPOINT` to any OpenAI-compatible `GPT-OSS 120B` server (`--tier gpt-oss-120b --model-override gpt-oss-120b`).

---

## 2. Baseline Architecture & Overhaul Status

1. **Full 177-File (`2.88 GiB`) Streaming ETL (`scripts/turrit_etl.py` -> `build/medatlas_raw.sqlite`):**
   - **177/177 files processed** (`174` distinct HTML + `.apkg` archives ingested, `3` verified identical `marrow_qb(1-3)` duplicates skipped).
   - **703,927 raw questions** extracted across 12 institute tiers $\rightarrow$ **284,629 unique canonical questions** deduplicated (`Marrow = 100` priority), zero-width Unicode watermarks stripped, and **219,845 unique SHA-256 media assets** cataloged.
   - **24,347 `gpt-oss-120b` worker jobs** queued in `build/batches/<SUBJECT_CODE>/`.
   - *Overhaul Note:* Follow-up hygiene passes (`M_OVERHAUL_1` & `M_OVERHAUL_3`, see `PROJECT.md`) strip residual Telegram/bot spam handles (`@dams_new_robot`, `t.me/`), eliminate HTML double-escaping and mechanical templates, and map all MCQs into canonical clinical/anatomical Units (`config/curriculum_taxonomy.json`).
2. **Global Cross-Subject Concept & MCQ Cross-Linker (`scripts/cross_link_all_subjects.py`):**
   - Mined **29,344 reusable medical concepts** (`23,489` cross-subject bridges), **191,924 concept-MCQ links**, and **3,869 empirical PYQ discrimination pairs** across all 22 Subjects/Vaults.
   - Compiles all 22 Subject & Vault Packs (`build/packs/*.pack.json[.gz]` mirrored to `app/packs/catalog.json`) with `concept_tags` and cross-subject `related_mcqs`.
3. **Hardened Offline-First PWA (`app/` + `scripts/serve_pwa.py`):**
   - Exact `modules/` CSS (`app/css/medatlas_design_system.css`), zero "7-Pillar" jargon.
   - 4 Interactive Modes: `1 · Unified Map & Graph` (SVG Constellation + PYQ Edge Inspector), `2 · Full Visual Study` (7 `.box.*` callouts + Decision Trees + Cross-Linked Self-Test), `3 · Rapid (~32%)`, and `4 · Mastery & Trap Lab` (FSRS v5 heatmap + Trap Radar).
   - Granular Tiers 1–3 Offline Module Pack Manager (`OPFS` + IndexedDB + Service Worker `sw.js` `v2` network-first shell caching + automatic SHA-256 stale-pack refresh).
   - Frontend `sanitizeRichHtml()` allowlist sanitization, full HTML entity decoding, OPFS `Blob` image objectURL rendering, and `.q-img-fallback` offline image placeholders.
   - SQLite API endpoints in `scripts/serve_pwa.py`: `/api/health`, `/api/search`, and `/api/crosslinks` backed by a persistent read-only SQLite connection pool, iterative `html.unescape()` stripping, word-boundary trimming, and `Cache-Control: no-cache` for shell/catalog/SW files.

---

## 3. Exact `GPT-OSS 120B` Heavy-Lifting Execution Protocol (All 19 Subjects + 3 Vaults)

Once **Model Selection** is switched to **`GPT-OSS 120B`**, run deep prose & table enrichment across **all 22 Subjects/Vaults** (no pilot-only restriction!) using **staggered waves of 2–3 `Model: "inherit"` subagents** per wave:

### Wave Schedule for `GPT-OSS 120B` Subagents (`Model: "inherit"` ONLY)
- **Wave 1 (Pre-Clinical):** `ANAT` (Anatomy), `PHYS` (Physiology), `BIOC` (Biochemistry)
- **Wave 2 (Para-Clinical):** `PATH` (Pathology), `PHAR` (Pharmacology), `MICR` (Microbiology), `FMT` (Forensic Medicine)
- **Wave 3 (Core Medicine & Allied):** `MEDI` (General Medicine), `PEDI` (Paediatrics), `DERM` (Dermatology), `PSYC` (Psychiatry)
- **Wave 4 (Core Surgery & Allied):** `SURG` (General Surgery), `ORTH` (Orthopaedics), `ANES` (Anaesthesia), `RADI` (Radiology)
- **Wave 5 (Head/Neck, OBGYN & Community):** `OBGY` (OBGYN), `OPHT` (Ophthalmology), `ENT` (ENT), `PSM` (Community Medicine)
- **Wave 6 (Cross-Cutting Exam Vaults):** `PYQ_VAULT` (INI-CET/NEET-PG/FMGE), `GT_MOCK` (Grand Tests), `USMLE_VAULT` (UWorld/Osmosis Step 1 & 2)

### Per-Subject Subagent Task Contract (`Model: "inherit"`)
Each `GPT-OSS 120B` subagent assigned a `SUBJECT_CODE`:
1. Reads canonical micro-batches in `/data/user/0/com.agy/files/medatlas_engine/build/batches/<SUBJECT_CODE>/` and cross-subject concept bridges from `concept_discrimination_pairs` / `concept_nodes` in `build/medatlas_raw.sqlite`.
2. Reconstructs any explanation flagged with `needs_table_repair = 1` into clean semantic HTML `<table>` markup.
3. Synthesizes rich clinical textbook prose, spatial/story mnemonics, multi-step Indian ward vignettes (`.scenario`), cross-subject `.xref` bridges, and branching Bedside Decision Trees into `/data/user/0/com.agy/files/medatlas_engine/build/worker_outputs/<SUBJECT_CODE>_pack_input.json` conforming strictly to `schemas/subject_map_output.schema.json` and `schemas/submodule_output.schema.json`.
4. Compiles and verifies the pack (preserving `concept_tags` and cross-subject `related_mcqs`):
   ```bash
   python3 /data/user/0/com.agy/files/medatlas_engine/scripts/worker_orchestrator.py compile-pack \
     --subject <SUBJECT_CODE> \
     --input-json /data/user/0/com.agy/files/medatlas_engine/build/worker_outputs/<SUBJECT_CODE>_pack_input.json \
     --mirror-dir /data/user/0/com.agy/files/medatlas_engine/app/packs \
     --question-limit 250 \
     --update-catalog
   ```
