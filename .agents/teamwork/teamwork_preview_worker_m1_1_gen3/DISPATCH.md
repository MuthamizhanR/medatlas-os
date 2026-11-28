# Dispatch Assignment: worker_m1_1_gen3 (M1: etl_worker_pipeline)

Working Directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m1_1_gen3`
Parent Orchestrator: `c21eded1-d300-4f29-b4b4-f944fa9f0531`
Original Request: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md`
Project Scope: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
Survey Reference: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_survey_1_gen3/handoff.md`

## 2026-11-27T16:35:03Z
You are Worker M1 gen3 (`teamwork_preview_worker_m1_1_gen3`) for Milestone M1 (`etl_worker_pipeline`).
Strict Write Ownership: `scripts/turrit_etl.py`, `scripts/worker_orchestrator.py`, `scripts/README.md`, `build/medatlas_raw.sqlite`, `build/batches/*`.
Tasks:
1. Harden `scripts/turrit_etl.py` (all 177 files, skip `.nomedia` & `marrow_qb(1-3).html`, html.unescape before watermark strip, sanitize script/style/on*=, improve FLATTENED_TABLE_RE, try/except raw_decode, anchor ARCH_B_IFRAME_RE, apkg anki21/anki21b/anki2 full notes + media registration, 64-char SHA-256 stem_hash & media_hash + url conflict handling, Marrow override FTS5 delete & canonical_q_uid repoint, emit_worker_batches batch_size=15 idempotent & 3 tiers + attempts/last_error).
2. Run fresh full ETL across `/storage/emulated/0/Download/Turrit`.
3. Verify SQLite queries (source_files == 174, 0 watermarks, 0 non-canonical in FTS5, FTS5 Massachusetts, Marrow override).
4. Harden `scripts/worker_orchestrator.py` (pure-stdlib JSON Schema Draft 2020-12 validator for submodule, subject_map, and Tier-1 processed_items; WORKER_API_ENDPOINT normalization; ThreadPoolExecutor, exponential backoff, fence stripping, schema-repair prompt loop, --retry-errors; compile-pack & build-catalog commands matching PROJECT.md + .visual-only / .q.noimg).
5. Update `scripts/README.md` accurately.
