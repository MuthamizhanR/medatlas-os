# DISPATCH — teamwork_preview_worker_m1_overhaul
Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m1_overhaul`
Milestone: `M_OVERHAUL_1` (`corpus_sanitization_and_taxonomy`)
Read first:
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md`
- `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
- `/data/user/0/com.agy/files/.gemini/config/rules/tiered-model-orchestration.md`
- `/data/user/0/com.agy/files/.gemini/config/skills/turrit-medatlas-pipeline/SKILL.md`
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_1/handoff.md`
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_2/handoff.md`
Write ownership: `scripts/turrit_etl.py`, `scripts/cross_link_all_subjects.py`, `scripts/worker_orchestrator.py`, `config/subjects_registry.json`, `config/curriculum_taxonomy.json`, `prompts/tier2_gpt_oss_120b_submodule_writer.md`, `build/medatlas_raw.sqlite`, `build/sm_packets/*`, `scripts/README.md`, `prompts/README.md`.


## 2026-11-28T14:21:13Z
Full dispatch received from `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`:
- Milestone: `M_OVERHAUL_1` (`corpus_sanitization_and_taxonomy`)
- Strict write ownership: `scripts/turrit_etl.py`, `scripts/cross_link_all_subjects.py`, `scripts/worker_orchestrator.py`, `config/subjects_registry.json`, `config/curriculum_taxonomy.json` (NEW), `prompts/tier2_gpt_oss_120b_submodule_writer.md`, `build/medatlas_raw.sqlite`, `build/sm_packets/*` (NEW), `scripts/README.md`, `prompts/README.md`.
- Requirements:
  1. Harden `scripts/turrit_etl.py` & `config/subjects_registry.json` AND sanitize `build/medatlas_raw.sqlite` (`--sanitize-db`, spam/watermark strip preserving `@180`, clean unescaped plain UTF-8 in `stem_text`/`options_json`/`topic_hint`, collapse double-escaped entities in `explanation_html`, Rich Explanation Canonical Promotion, fix keyword collisions, rebuild `questions_fts`).
  2. Create `config/curriculum_taxonomy.json` for all 22 `subject_code`s with `U1..Uk` and `SM-01..SM-NN`, `allow_rx`, `topic_aliases`, weighted `keywords`, validated against `subjects_registry.json` and 0 forbidden tokens.
  3. Refactor `scripts/cross_link_all_subjects.py` & `scripts/worker_orchestrator.py` (remove mechanical templates, remove HTML in plaintext JSON, add `trim_clean()`, remove `is_negative_stem DESC` inversion, tighten `EPONYM_RE` & `normalize_concept_key()`, rebuild crosslink tables, implement `--extract-packets` -> `build/sm_packets/{slug}.json` and `--compile-all` with strict hygiene gate, do NOT overwrite `app/packs/` now, update `render_unit_module_html()` and `prompts/tier2_gpt_oss_120b_submodule_writer.md`, update `scripts/README.md` & `prompts/README.md`).
