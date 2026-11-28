# BRIEFING — 2026-11-27T16:31:00Z

## Mission
Harden `scripts/turrit_etl.py` and `scripts/worker_orchestrator.py`, run the complete 177-file Turrit streaming ETL into `build/medatlas_raw.sqlite` + `build/batches/*`, verify SQLite/FTS5/dedup invariants, and update `scripts/README.md`.

## 🔒 My Identity
- Archetype: implementer / qa / specialist
- Roles: implementer, qa, specialist
- Working directory: /data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m1_1_gen2
- Original parent: c21eded1-d300-4f29-b4b4-f944fa9f0531
- Milestone: M1 (etl_worker_pipeline)

## 🔒 Key Constraints
- STRICT WRITE OWNERSHIP: Own ONLY `scripts/turrit_etl.py`, `scripts/worker_orchestrator.py`, `scripts/README.md`, `build/medatlas_raw.sqlite`, `build/batches/*`.
- Do NOT write to `app/*`, `ui/*`, `build/packs/*`, or `tests/*`.
- Integrity: Genuine implementations only; no hardcoded/dummy outputs.
- Zero "7-Pillar" jargon in rendered output / schemas.

## Current Parent
- Conversation ID: c21eded1-d300-4f29-b4b4-f944fa9f0531
- Updated: 2026-11-27T16:31:00Z

## Task Summary
- **What to build**: Hardened ETL (`scripts/turrit_etl.py`), full Turrit corpus ingestion (`build/medatlas_raw.sqlite`, `build/batches/`), hardened orchestrator/validator/pack compiler (`scripts/worker_orchestrator.py`), and `scripts/README.md`.
- **Success criteria**:
  - `SELECT COUNT(*) FROM source_files;` == 174 (177 non-hidden minus 3 `marrow_qb(1-3).html` dupes; includes `.apkg`, excludes `.nomedia`)
  - Zero-width watermark count in `questions.stem_text` == 0
  - `questions_fts` orphan/non-canonical count == 0
  - FTS5 search for "Massachusetts" returns Marrow canonical results; Marrow overrides lower-weight dupes
  - Pure-stdlib JSON Schema Draft 2020-12 validator + concurrency/backoff/fence-strip/repair/resume + `compile-pack` & `build-catalog` in `worker_orchestrator.py`
- **Interface contracts**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
- **Code layout**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md` § Code Layout

## Key Decisions Made
- Initial context loaded from `ORIGINAL_REQUEST.md`, `PROJECT.md`, Survey 1 `handoff.md`, `schemas/*.json`, `prompts/*.md`, and `scripts/*`.

## Artifact Index
- `/data/user/0/com.agy/files/medatlas_engine/scripts/turrit_etl.py` — ETL script to harden
- `/data/user/0/com.agy/files/medatlas_engine/scripts/worker_orchestrator.py` — Worker orchestrator & pack compiler to harden
- `/data/user/0/com.agy/files/medatlas_engine/scripts/README.md` — Scripts documentation

## Change Tracker
- **Files modified**: None yet
- **Build status**: Not yet run
- **Pending issues**: Inspect Turrit edge cases (`.apkg` structure, Archetype B `div` wrappers, HTML entity/watermark cases) before editing `turrit_etl.py`.

## Quality Status
- **Build/test result**: Pending
- **Lint status**: Pending
- **Tests added/modified**: N/A (owned by T_E2E; we run verification scripts/SQLite queries directly)
