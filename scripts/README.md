# MedAtlas Pipeline & Server Scripts (`scripts/`)

## 1. `turrit_etl.py` — Zero-Token 177-File Streaming ETL & DB Sanitizer
Streams all 177 files (`2.88 GiB`) in `/storage/emulated/0/Download/Turrit` (`19` Archetype A `FOLDER_TREE` + `TESTS_LIST` HTMLs, `157` Archetype B `<iframe srcdoc>` HTMLs, and `1` `osmosis_step1_step2.apkg` Anki SQLite archive) into `build/medatlas_raw.sqlite`:
- Strips zero-width anti-scraping watermarks (`\u200b`–`\u200f`, `\ufeff`) and all Telegram/bot/channel promos (`@dams_new_robot`, `@neet_pg_bot`, `@*bot`, `t.me/...`) while preserving clinical axis notation (`@180`, `@90`, etc.).
- Normalizes `stem_text`, `options_json`, and `topic_hint` into clean unescaped plain UTF-8 and collapses double-escaped HTML entities in `explanation_html` while preserving semantic `<table>`/`<p>`/`<img>` markup.
- Skips exact duplicates (`marrow_qb(1-3).html`), deduplicates stems across institutes with **Rich Explanation Canonical Promotion** (`>=40` clean chars preferred over `<40`-char stubs, then Marrow Tier-1 priority `100`), prevents subspecialty routing collisions via two-tier `subjects_registry.json` keyword matching, indexes canonical rows into SQLite FTS5 (`questions_fts`), and supports in-place streaming cleanup via `--sanitize-db`.

## 2. `cross_link_all_subjects.py` — Global Cross-Linker, Curriculum Classifier, Packet Extractor & Pack Compiler
Pure-Python engine (zero mechanical template synthesis, zero HTML in plaintext JSON fields, sentence/word-boundary `trim_clean()`) that:
- `--rebuild-crosslinks`: Mines clean Medical Concepts (rejecting determiners, stopwords, and option-combo junk) and **Empirical PYQ Discrimination Pairs** (excluding negative stems from positive answer pairing) into `concept_nodes`, `concept_mcq_links`, and `concept_discrimination_pairs`.
- `--extract-packets`: Classifies 100% of canonical MCQs across all 22 subjects/vaults into canonical `config/curriculum_taxonomy.json` Units (`U1..Uk`) and Sub-Modules (`SM-01..SM-NN`) via normalized `topic_hint`/`tests.folder_path` + weighted keyword scoring, selects stratified top 8–12 high-quality MCQs per Sub-Module, and writes compact sanitized packets to `build/sm_packets/{slug}.json`.
- `--compile-all`: Merges `build/sm_packets/{slug}.json` + `build/synthesized/{slug}.json` with full canonical SQLite MCQs and `media_manifest`, enforces strict Draft 2020-12 schema validation + zero-tolerance hygiene assertions (0 spam, 0 HTML tags/entities in plaintext JSON, 0 mechanical phrases, 0 raw test filenames, `pharmacology_or_interventions == []` when `allow_rx == false`), and writes `build/packs/{slug}.pack.json` + `.pack.json.gz` + `catalog.json` mirrored to `app/packs/`.

## 3. `worker_orchestrator.py` — Worker Dispatcher, Schema Validator & HTML Compiler
- `dispatch`: Dispatches queued `worker_jobs` to `WORKER_API_ENDPOINT` (`--tier gpt-oss-120b`) with `ThreadPoolExecutor` concurrency, retries, fence stripping, and Draft 2020-12 JSON Schema repair loops.
- `compile-pack` / `build-catalog` / `compile-sample`: Validates and compiles worker JSON outputs into offline Subject Packs and standalone `Visual.html` / `RAPID.html` / `Unified_Map.html` files (escaping plaintext JSON fields via `html.escape()`).

## 4. `serve_pwa.py` — Local Offline-First PWA Server & SQLite API
Serves `app/` on `127.0.0.1:8080` (explicitly rejecting reserved ports `45157` and `45158`) with strict PWA MIME types and exposes:
- `GET /api/health`
- `GET /api/search?q=<query>&subject=<code?>&limit=<n>` (SQLite FTS5 `bm25` search)
- `GET /api/crosslinks?q_uid=<uid>&concept=<concept_id>` (Cross-subject concept & sibling MCQ graph lookup)
