# BRIEFING — 2026-11-28T14:18:00Z

## Mission
Read-only survey of medical curriculum taxonomy, schemas, prompts, reference editorial modules, and SQLite topic distributions to design the canonical 19-subject + 3-vault medical curriculum structure and mapping strategy for MedAtlas OS overhaul.

## 🔒 My Identity
- Archetype: Explorer (Survey Explorer 2)
- Roles: Investigation, Synthesis
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_2`
- Original parent: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Milestone: MedAtlas OS Overhaul — Curriculum Taxonomy & Editorial Standards

## 🔒 Key Constraints
- Read-only investigation — do NOT modify any project source/data files
- Write only to own working directory (`progress.md`, `BRIEFING.md`, `DISPATCH.md`, `handoff.md`, supporting analysis files if needed)
- Follow tiered-model orchestration rules: use targeted Python probes for SQLite corpus rather than inline dumps

## Current Parent
- Conversation ID: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Updated: 2026-11-28T14:18:00Z

## Investigation State
- **Explored paths**: `ORIGINAL_REQUEST.md`, `config/subjects_registry.json`, `schemas/submodule_output.schema.json`, `schemas/subject_map_output.schema.json`, `prompts/*`, `scripts/worker_orchestrator.py`, `scripts/cross_link_all_subjects.py`, `scripts/turrit_etl.py`, `app/js/{study_view,map_view,graph,decision_tree}.js`, `build/packs/radiology.pack.json`, `/storage/emulated/0/5_6073660905659310645/modules/` (5 HTML modules), `build/medatlas_raw.sqlite` (read-only probes).
- **Key findings**:
  - `cross_link_all_subjects.py` groups top 24 raw `topic_hint` values by count -> DAMS/DocTutorials/Cereb E&D test titles outrank granular Marrow/Prep chapters.
  - 100% of 284,629 canonical rows in `medatlas_raw.sqlite` still contain `@neet_pg_bot` (163,762) or `@dams_new_robot` (120,867) in `explanation_html`.
  - `app/js/study_view.js` calls `escapeHtml()` on every Sub-Module field, so `<mark>`, `<strong>`, `&mdash;` in JSON cause literal HTML tags in PWA DOM.
  - `submodule_output.schema.json` requires `pharmacology_or_interventions` key, allows `[]` (no `minItems`), and `study_view.js` omits the Rx box when empty.
  - Designed canonical Units & Sub-Modules + keyword/topic mapping strategy for all 19 subjects + 3 vaults.
- **Unexplored areas**: None within assigned scope.

## Key Decisions Made
- Recommend top-down `config/curriculum_taxonomy.json` for all 22 subjects/vaults + bottom-up cleaned-topic & weighted keyword classifier + plain UTF-8 JSON text + explicit `is_negative_stem` exclusion framing.

## Artifact Index
- `DISPATCH.md` — Received task instructions
- `BRIEFING.md` — Persistent working memory
- `progress.md` — Liveness heartbeat (all steps complete)
- `handoff.md` — Full 5-component handoff report
