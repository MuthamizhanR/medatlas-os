# BRIEFING — 2026-11-28T14:19:00Z

## Mission
Read-only investigation of MedAtlas OS ETL (`turrit_etl.py`), SQLite corpus (`build/medatlas_raw.sqlite`), pack compiler (`cross_link_all_subjects.py`, `worker_orchestrator.py`), compiled packs (`app/packs/*.pack.json`), and local/worker LLM endpoint reachability (`WORKER_API_ENDPOINT`, localhost ports).

## 🔒 My Identity
- Archetype: Survey Explorer 1
- Roles: explorer, synthesizer
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_1`
- Original parent: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Milestone: MedAtlas OS Overhaul Investigation

## 🔒 Key Constraints
- Read-only investigation — do NOT modify any project source files or SQLite database
- Never inline-process multi-MB corpora in frontier context — use targeted Python probes (`python3 -c "..."`)
- NEVER touch reserved ports `45157` or `45158`

## Current Parent
- Conversation ID: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Updated: 2026-11-28T14:19:00Z

## Investigation State
- **Explored paths**:
  - `ORIGINAL_REQUEST.md`, `HANDOVER_GPTOSS120B.md`, `tiered-model-orchestration.md`
  - `scripts/turrit_etl.py`, `scripts/cross_link_all_subjects.py`, `scripts/worker_orchestrator.py`, `scripts/serve_pwa.py`
  - `schemas/submodule_output.schema.json`, `schemas/subject_map_output.schema.json`, `config/subjects_registry.json`, `prompts/tier2_gpt_oss_120b_submodule_writer.md`
  - `app/js/study_view.js`, `app/js/map_view.js`, `app/js/decision_tree.js`, `app/js/graph.js`
  - `build/medatlas_raw.sqlite`, `build/worker_outputs/`, `app/packs/*.pack.json`
- **Key findings**:
  - 100% of canonical SQLite questions (284,629 / 284,629) have Telegram bot spam (`@neet_pg_bot`: 163,762; `@dams_new_robot`: 120,867; `t.me/` URLs: 104) indexed into `questions_fts` and leaked into `app/packs/*.pack.json` (8,325 hits incl. truncated `@dams_new_r`, `@neet_pg_`, `@nee`). Zero-width chars = 0.
  - 55,839 canonical Qs have `<40`-char stub explanations (`dams` alone has 40,093 with `len<60`), and 38,936 of those have a rich non-canonical duplicate available in SQLite!
  - `cross_link_all_subjects.py` wrote `<mark>`, `<strong>`, `&rarr;`, `&mdash;`, and `html.escape()` (`&amp;`, `&#x27;`, `&quot;`, `&lt;`, `&gt;`) into plaintext fields that `study_view.js` wraps in `escapeHtml()`.
  - `cross_link_all_subjects.py:433` sorts `is_negative_stem DESC`, promoting excluded options (`CT upper limb`, `Pulmonary stenosis`, `Obesity`, `Oligemia`, `Available as FDC`, `Paracetamol`) as positive anchors/Rx/pearls.
  - 528/528 submodules use identical mechanical templates (`ANCHOR TRIAD`, `anchor immediately on`, etc.) and raw `topic_hint` test filenames (`Radiology_INICET_PYQ`, `All India Fmge Grand Test...`).
  - No local LLM endpoint or `WORKER_API_ENDPOINT` is reachable (`11434`, `8000`, `1234` closed; only `8080` is live `serve_pwa.py`).
- **Unexplored areas**: None within backend/ETL/pack/endpoint scope (frontend CSS/DOM rendering details left to Explorer 2).

## Key Decisions Made
- Completed full read-only audit with exact counts and file:line evidence; delivering `handoff.md` to parent.

## Artifact Index
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_1/BRIEFING.md` — Working memory
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_1/progress.md` — Liveness heartbeat
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_1/handoff.md` — Final 5-component report
