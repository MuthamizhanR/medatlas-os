# BRIEFING — 2026-11-27T16:43:30Z

## Mission
Implement Milestone M4 (`study_ui_graphs_fsrs`) for MedAtlas OS: CSS parity, offline-first PWA HTML/JS shell, 4 study modes, interactive SVG Constellation Graph + Edge Inspector + MCQ mini-drill, Bedside Decision Trees, FSRS v5 Mastery & Trap Lab, Global Search, and README sync.

## 🔒 My Identity
- Archetype: implementer/qa/specialist
- Roles: implementer, qa, specialist
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m4_1_gen2`
- Original parent: `c21eded1-d300-4f29-b4b4-f944fa9f0531`
- Milestone: `M4 (study_ui_graphs_fsrs)`

## 🔒 Key Constraints
- Strict write ownership ONLY: `app/index.html`, `app/css/medatlas_design_system.css`, `ui/medatlas_design_system.css`, `app/js/app.js`, `app/js/map_view.js`, `app/js/study_view.js`, `app/js/analytics_view.js`, `app/js/fsrs.js`, `app/js/graph.js`, `app/js/decision_tree.js`, `app/js/search.js`, and `README.md` files (`README.md`, `app/README.md`, `config/README.md`, `prompts/README.md`, `schemas/README.md`, `ui/README.md`, `build/README.md`).
- Do NOT write to `app/manifest.webmanifest`, `app/sw.js`, `app/icons/*`, `app/js/storage.js`, `app/js/pack_manager.js`, `app/packs/*`, `scripts/*`, or `tests/*`.
- Zero visible "Pillar" / "7-Pillar" jargon in UI HTML/JS/CSS copy (19 Subjects + 3 Exam Vaults + System Units `U1..UN` + Sub-Modules `SM-01..NN`).
- Offline-first PWA: no blocking external requests, graceful font stack, `.q.noimg` when `has_image` / `media_hashes.length > 0` and Tier 2 not cached.
- Rapid Revision hides `.visual-only` (`.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, `.decision-tree-box`, `#selftest`) and shortens box headers (`Core`, `Traps`, `Pearl`, `Mnemonic`) achieving ~32% word density.
- All implementations genuine; verify with `node --check` and Node ES-module/DOM harness against mock pack.

## Current Parent
- Conversation ID: `c21eded1-d300-4f29-b4b4-f944fa9f0531`
- Updated: 2026-11-27T16:43:30Z

## Task Summary
- **What to build**: Complete M4 frontend (CSS, HTML, 8 JS modules) + README documentation sync.
- **Success criteria**: Exact `PROJECT.md` DOM/ES module contracts, 4 working modes, interactive graph/decision-tree/FSRS/search, zero Pillar jargon, passing Node DOM verification.
- **Interface contracts**: `PROJECT.md § Interface Contracts`
- **Code layout**: `PROJECT.md § Code Layout`

## Key Decisions Made
- Dual-support pack formats: `pack.submodules` (top-level) OR `pack.units[].submodules` (nested), matching both `PROJECT.md § 2` and `explorer_survey_2_gen3` schema, as `storage.js` and `pack_manager.js` already support both!
- Dual-support question IDs: `q.q_uid || q.qid` and stem `q.stem || q.stem_text`, matching both `PROJECT.md` and `storage.js`.
- Dual-support `decision_trees`: top-level `pack.decision_trees` AND unit-level `unit.decision_trees` AND node choice properties (`next_node_id || next_id`, `consequence_html || feedback`), so any pilot pack format works seamlessly.
- Dual-support `graph_extensions`: read `pack.graph_extensions` (nodes + edges with `differential_table` & `linked_q_uids`) AND enrich/fallback from `subject_map.graph_nodes`, `subject_map.graph_edges`, `subject_map.cross_unit_discriminations`, and `submodule.discrimination_edges`.

## Artifact Index
- `app/css/medatlas_design_system.css` & `ui/medatlas_design_system.css` — Canonical design system CSS
- `app/index.html` & `app/js/app.js` — PWA shell & controller
- `app/js/{map_view,study_view,analytics_view,fsrs,graph,decision_tree,search}.js` — M4 ES modules
- `README.md` (root & subdirs) — Documentation sync

## Change Tracker
- **Files modified**: (pending)
- **Build status**: not yet run
- **Pending issues**: none

## Quality Status
- **Build/test result**: not yet run
- **Lint status**: not yet run
- **Tests added/modified**: temporary Node verification test in `/tmp` or memory (no writes to `tests/`)
