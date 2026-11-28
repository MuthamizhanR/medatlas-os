# MedAtlas Pipeline & Server Scripts (`scripts/`)

## 1. `turrit_etl.py` — Zero-Token 177-File Streaming ETL
Streams all 177 files (`2.88 GiB`) in `/storage/emulated/0/Download/Turrit` (`19` Archetype A `FOLDER_TREE` + `TESTS_LIST` HTMLs, `157` Archetype B `<iframe srcdoc>` HTMLs, and `1` `osmosis_step1_step2.apkg` Anki SQLite archive) into `build/medatlas_raw.sqlite`:
- Strips zero-width anti-scraping watermarks (`\u200b`–`\u200f`, `\ufeff`), skips exact duplicates (`marrow_qb(1-3).html`), deduplicates stems across institutes with Marrow Tier-1 canonical priority (`100`), indexes into SQLite FTS5 (`questions_fts`), builds SHA-256 `media_assets`, and emits `--batch-size 15` `.jsonl` micro-batches in `build/batches/`.

## 2. `cross_link_all_subjects.py` — Global Cross-Subject Concept & MCQ Linker + All-22-Packs Builder
Pure-Python deterministic engine (zero Google LLM calls) that:
- Mines reusable Medical Concepts (named syndromes/signs/triads/nerves/drugs and clean option targets) and **Empirical PYQ Discrimination Pairs** (option co-occurrence across canonical stems) across all 22 Subjects/Vaults.
- Populates `concept_nodes`, `concept_mcq_links`, and `concept_discrimination_pairs` in `build/medatlas_raw.sqlite`.
- Compiles schema-validated Subject Packs (`{slug}.pack.json` + `.pack.json.gz`) for **all 19 Medical Subjects + 3 Exam Vaults** with `concept_tags` and cross-subject `related_mcqs`, mirrored to `app/packs/catalog.json`.

## 3. `worker_orchestrator.py` — `GPT-OSS 120B` Batch Dispatcher & Schema Compiler
- `dispatch`: Dispatches queued `worker_jobs` to `WORKER_API_ENDPOINT` (`--tier gpt-oss-120b`) with `ThreadPoolExecutor` concurrency, retries, fence stripping, and Draft 2020-12 JSON Schema repair loops.
- `compile-pack` / `build-catalog` / `compile-sample`: Validates and compiles enriched worker JSON outputs into offline Subject Packs and standalone `Visual.html` / `RAPID.html` / `Unified_Map.html` files.

## 4. `serve_pwa.py` — Local Offline-First PWA Server & SQLite API
Serves `app/` on `127.0.0.1:8080` (explicitly rejecting reserved ports `45157` and `45158`) with strict PWA MIME types and exposes:
- `GET /api/health`
- `GET /api/search?q=<query>&subject=<code?>&limit=<n>` (SQLite FTS5 `bm25` search)
- `GET /api/crosslinks?q_uid=<uid>&concept=<concept_id>` (Cross-subject concept & sibling MCQ graph lookup)
