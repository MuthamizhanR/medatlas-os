# Progress — teamwork_preview_explorer_overhaul_1

Last visited: 2026-11-28T14:19:00Z

- [x] Read `ORIGINAL_REQUEST.md`, `tiered-model-orchestration.md`, `HANDOVER_GPTOSS120B.md`
- [x] Read `scripts/turrit_etl.py`, `scripts/cross_link_all_subjects.py`, `scripts/worker_orchestrator.py`, `scripts/serve_pwa.py`
- [x] Read `schemas/*.json`, `config/subjects_registry.json`, `prompts/tier2_gpt_oss_120b_submodule_writer.md`
- [x] Read `app/js/study_view.js`, `app/js/map_view.js`, `app/js/decision_tree.js`, `app/js/graph.js`
- [x] Run read-only Python probe on all 22 `app/packs/*.pack.json` files
- [x] Run full-corpus read-only SQLite probe on `build/medatlas_raw.sqlite` (`questions`, `questions_fts`, `tests`, `concept_nodes`)
- [x] Check LLM env vars and localhost ports (`WORKER_API_ENDPOINT` unset; ports `11434`, `8000`, `1234` closed; `8080` live `serve_pwa.py`)
- [x] Write `handoff.md` and notify parent
