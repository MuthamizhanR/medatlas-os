# Progress — M1 (`etl_worker_pipeline`)

Last visited: 2026-11-27T16:31:00Z

## Steps
- [x] Read `ORIGINAL_REQUEST.md`, `PROJECT.md`, Survey 1 `handoff.md`, `schemas/*.json`, `scripts/*`, `prompts/*`.
- [ ] Probe Turrit corpus edge cases (`.apkg` contents, Archetype B `<div id=...><iframe srcdoc=...>`, Archetype A `TESTS_LIST`, HTML entities/tables).
- [ ] Harden `scripts/turrit_etl.py`.
- [ ] Run full ETL across `/storage/emulated/0/Download/Turrit` and verify all SQLite/FTS5/batch invariants.
- [ ] Harden `scripts/worker_orchestrator.py` (Draft 2020-12 validator, concurrency/retry/repair/resume, `compile-pack` & `build-catalog`, `.visual-only` & `.q.noimg`).
- [ ] Test `worker_orchestrator.py` thoroughly (unit/smoke tests via python -c without writing to `tests/` or `build/packs/`).
- [ ] Update `scripts/README.md` and write `handoff.md`.
