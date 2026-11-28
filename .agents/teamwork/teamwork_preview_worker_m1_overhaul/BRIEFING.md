# BRIEFING — 2026-11-28T14:22:00Z

## Mission
Execute Milestone M_OVERHAUL_1 (`corpus_sanitization_and_taxonomy`): sanitize `build/medatlas_raw.sqlite` + `turrit_etl.py`, create `config/curriculum_taxonomy.json` for all 22 subjects/vaults, refactor `cross_link_all_subjects.py` & `worker_orchestrator.py`, rebuild crosslink tables, and extract clean stratified `build/sm_packets/*.json` for M_OVERHAUL_3 synthesis.

## 🔒 My Identity
- Archetype: implementer / qa / specialist
- Roles: implementer, qa, specialist
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m1_overhaul`
- Original parent: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Milestone: `M_OVERHAUL_1` (`corpus_sanitization_and_taxonomy`)

## 🔒 Key Constraints
- Strict write ownership ONLY: `scripts/turrit_etl.py`, `scripts/cross_link_all_subjects.py`, `scripts/worker_orchestrator.py`, `config/subjects_registry.json`, `config/curriculum_taxonomy.json`, `prompts/tier2_gpt_oss_120b_submodule_writer.md`, `build/medatlas_raw.sqlite`, `build/sm_packets/*`, `scripts/README.md`, `prompts/README.md`.
- Preserve clinical `@180`, `@90`, `@120` (`@[0-9]+`) while stripping all Telegram/bot/channel promos.
- Store clean unescaped plain UTF-8 everywhere except `questions[].explanation_html` and `decision_trees...consequence_html`.
- Do NOT run `--compile-all` to overwrite `app/packs/` with unsynthesized content yet; only generate `build/sm_packets/*.json` and verify `--compile-all` on a dry-run/unit test.
- Never promote `is_negative_stem == 1` answers into positive anchors, `summary_flow`, `Rx`, or `clinical_pearl`.

## Current Parent
- Conversation ID: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Updated: `2026-11-28T14:22:00Z`

## Task Summary
- **What to build**: Sanitized ETL & DB, 22-subject canonical curriculum taxonomy, refactored cross-linker/packet-extractor/compiler, clean `build/sm_packets/*.json`, updated `worker_orchestrator.py` HTML renderer and Tier-2 prompt.
- **Success criteria**: 0 spam in canonical `questions` & `questions_fts`, rich duplicates promoted, 0 double-escaped stems/options, valid `curriculum_taxonomy.json` across 22 codes, clean crosslinks, 22 stratified `build/sm_packets/*.json` verified with 0 hygiene violations, `--compile-all` verified via dry-run/test.
- **Interface contracts**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
- **Code layout**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md` § Overhaul Write Ownership

## Key Decisions Made
- Read mandatory docs and explorer handoffs; proceeding to inspect SQLite DB edge cases (spam patterns, subject misrouting, topic_hint/folder_path patterns) before editing.

## Change Tracker
- **Files modified**: (pending)
- **Build status**: not yet run
- **Pending issues**: none

## Quality Status
- **Build/test result**: pending
- **Lint status**: pending
- **Tests added/modified**: pending

## Loaded Skills
- **Source**: `/data/user/0/com.agy/files/.gemini/config/skills/turrit-medatlas-pipeline/SKILL.md`
- **Local copy**: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m1_overhaul/skill_turrit_medatlas_pipeline.md`
- **Core methodology**: Streaming Turrit QBank ETL, zero-width & Telegram watermark stripping, Marrow priority dedup, standard 19+3 taxonomy, plain UTF-8 contract, negative-stem exclusion rules, and anti-template synthesis gates.

## Artifact Index
- `progress.md` — liveness heartbeat and step tracker
- `handoff.md` — final 5-component handoff report
