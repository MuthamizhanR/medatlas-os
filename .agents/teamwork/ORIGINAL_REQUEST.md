# Original User Request

## Initial Request — 2026-11-27T04:31:00Z

Build MedAtlas OS, a complete offline-first Progressive Web App (PWA) and medical study database compiled from the 177-file (2.88 GiB) Turrit QBank archive (/storage/emulated/0/Download/Turrit), matching the exact CSS design system, dark unified map, and light dual-track (Full Visual / Rapid Revision ~32%) editorial feel of /storage/emulated/0/5_6073660905659310645/modules/ — structured strictly around the 19 standard medical subjects + 3 exam vaults (zero "7-Pillar" psychiatric framing) with interactive concept/discrimination graphs, clinical decision trees, FSRS mastery analytics, and a granular per-subject offline Module Pack Downloader.

Requested team: Full multi-agent team (including GPT-OSS 120B worker batch orchestration)
Working directory: /data/user/0/com.agy/files/medatlas_engine
Integrity mode: development

## Reference Material & Existing Scaffolding
- Master Architecture Blueprint: /data/user/0/com.agy/files/.gemini/antigravity-app/brain/c6568b33-ef3a-4004-8560-750de3af2b84/medatlas_master_architecture_plan.md
- Verified 177-File Ground-Truth Reconnaissance: /data/user/0/com.agy/files/.gemini/antigravity-app/brain/c6568b33-ef3a-4004-8560-750de3af2b84/turrit_qbank_analysis.md
- Reference UI/CSS Source: /storage/emulated/0/5_6073660905659310645/modules/
- Existing Engine & Prototype in Working Directory:
  - config/subjects_registry.json, schemas/submodule_output.schema.json, schemas/subject_map_output.schema.json
  - scripts/turrit_etl.py, scripts/worker_orchestrator.py
  - prompts/tier1_flash38_triage_and_tables.md, prompts/tier2_gpt_oss_120b_submodule_writer.md, prompts/tier3_neon_hydrogen_graph_architect.md
  - ui/medatlas_design_system.css, ui/medatlas_app_shell.html

## Requirements

### R1. Complete 177-File Turrit Corpus ETL, Sanitization & Worker Queue
Run and harden the zero-token streaming ETL across all 177 files (19 Archetype A FOLDER_TREE + TESTS_LIST HTMLs, 157 Archetype B <iframe srcdoc> HTMLs, and 1 osmosis_step1_step2.apkg Anki archive) into build/medatlas_raw.sqlite (SQLite + FTS5), stripping zero-width Unicode watermarks (\u200b–\u200f, \ufeff), skipping verified exact duplicates (marrow_qb(1-3).html), deduplicating stems with Marrow prioritized as Tier-1 canonical source, cataloging all deduplicated media URLs by SHA-256, and emitting 15-question .jsonl micro-batches ready for overnight GPT-OSS 120B / Flash 3.8 / Gemini Neon Hydrogen sweeps.

### R2. Offline-First PWA & Granular Per-Subject Module Pack Downloader
Build a production-grade offline-first PWA (app/ served cleanly on localhost 127.0.0.1:8080 or 5173, never 45157/45158) with manifest.webmanifest, Service Worker offline caching, and IndexedDB/OPFS storage. Implement a functional Module Pack Download Manager allowing the user to install, verify, and remove per-subject packs independently:
- Tier 1 (Text + SVG + Canonical MCQs): Compact downloadable .pack.json / .pack.json.gz per subject.
- Tier 2 (Clinical Image Pack): Deduplicated media manifest with graceful .q.noimg offline fallback when not downloaded.
- Tier 3 (HLS Video / Bilingual Audio): On-demand streaming or per-unit offline pinning.

### R3. Verbatim modules/ CSS Parity & Dual-Track Study Engine (Zero "Pillar" Jargon)
Use the exact CSS design system (ui/medatlas_design_system.css extracted from /storage/emulated/0/5_6073660905659310645/modules/) across all 4 modes:
1. Dark Unified Subject Map (#0a0a14): Hero stats, jewel-tone System Unit cards (.ucard), Cross-Unit Discrimination Table, Integration Case Chains (.chain), Intervention Touch Matrix (.rx/.rxc), and 30-Second Speed Reference (.speed/.spc).
2. Full Visual Study (#F8F9FA + sticky #12121f scrollspy sidebar): All 7 semantic callout boxes (.box.{core,bridge,pyq,food,pearl,mnemonic,rx}), .flow, .kv, .legacy, .scenario, and interactive #selftest quiz.
3. Rapid Revision (~32% density): Instant 1-click toggle stripping .sm-intro, .box.bridge, .box.food, .scenario, and .xref.
4. Mastery & Trap Lab: FSRS v5 spaced-repetition mastery heatmap, negative-stem/superlative trap radar, and confusion-pair drill builder persisted locally in IndexedDB/localStorage.

### R4. Interactive Visual Maps, Discrimination Graphs & Clinical Decision Widgets
Upgrade the static visuals into genuinely interactive data-driven widgets powered by pack JSON:
- Interactive SVG Concept Constellation & PYQ Discrimination Graph with zoom/pan, yield/contraindication filters, and clickable edges that open a live Discrimination Inspector showing the differential table and launching a linked MCQ mini-drill.
- Interactive Bedside Clinical Decision Trees & Branching Ward Cascade Scenarios inside Sub-Modules.
- Global Instant Search across installed subject packs + FTS5 API/offline index.

### R5. End-to-End Pilot Subjects & GPT-OSS 120B Worker Orchestration
Compile 2–3 complete Pilot Subjects (Pharmacology, Anatomy, and General Medicine) end-to-end into live downloadable Subject Packs (both rich synthesized Sub-Modules + Unified Map + Graph JSON + real canonical Turrit MCQs). Wire worker_orchestrator.py cleanly for WORKER_API_ENDPOINT (GPT-OSS 120B / Flash 3.8 / Gemini Neon Hydrogen) with concurrency, retry/repair on schema failure, and resume support — if no external worker endpoint is currently reachable, synthesize the 2–3 pilot subjects directly and leave the full 19-subject batch queue verified and ready for overnight GPT-OSS 120B execution.

## Acceptance Criteria

### Data & ETL Verification
- [ ] build/medatlas_raw.sqlite ingests all non-duplicate Turrit files cleanly (logging exact counts per institute and 0 unhandled crashes) and SELECT COUNT(*) FROM questions WHERE stem_text GLOB '*[\u200b-\u200f\ufeff]*' returns 0.
- [ ] Automated test confirms FTS5 search works on previously watermarked Marrow stems (e.g. Massachusetts), Marrow canonical priority overrides lower-weight duplicates, and build/batches/ contains valid 15-question .jsonl packets + populated worker_jobs table.

### Pilot Subject Packs & Schema Compliance
- [ ] At least 3 Pilot Subjects (Pharmacology, Anatomy, and General Medicine) have compiled downloadable packs in build/packs/ + app/packs/ that pass strict programmatic validation against schemas/submodule_output.schema.json and schemas/subject_map_output.schema.json, with real Turrit MCQs attached.

### Offline PWA, UI Parity & Interactive Graph Verification
- [ ] Headless browser or automated verification script loads the PWA on 127.0.0.1, verifies manifest.webmanifest + Service Worker registration + zero uncaught JS/console errors across all 4 views (Unified Map & Graph, Full Visual, Rapid Revision, Mastery & Trap Lab).
- [ ] Automated check verifies clicking a graph discrimination edge updates the Edge Inspector and loads linked MCQs, toggling Full Visual ↔ Rapid Revision hides .visual-only blocks (~30–40% word density), and the Module Pack Manager installs, persists across reload, and removes a real compiled Subject Pack.
- [ ] All modules/subdirectories maintain accurate README.md documentation and no temporary junk files pollute the working directory.

## Follow-up — 2026-11-27T04:35:48Z

USER PRIORITY INSTRUCTION: Maximize delegation of all heavy lifting (bulk Sub-Module synthesis, table reconstruction, Subject Map/Graph data generation, and repetitive code/pack compilation) to GPT-OSS 120B (if an endpoint is reachable via WORKER_API_ENDPOINT / localhost) and/or lighter worker subagents (`flash` / `flash_lite`) rather than running bulk content synthesis on heavy frontier models. Ensure all 5 Requirements and Acceptance Criteria are driven to full completion.

## Follow-up — 2026-11-28T14:08:33Z

Overhaul the **MedAtlas OS** study content pipeline, medical taxonomy mapping, and frontend text rendering in `/data/user/0/com.agy/files/medatlas_engine` so that every subject pack contains clean, medically accurate, properly mapped study modules with zero Telegram/bot spam (`@dams_new_robot`), zero raw/double-escaped HTML (`<mark>`, `<strong>`, `&mdash;`), zero mechanical template filler, and zero raw test-filename sub-modules (`Radiology_INICET_PYQ`, `Radiology Test`).

Working directory: `/data/user/0/com.agy/files/medatlas_engine`
Integrity mode: `development`

## Reference Material & Existing Codebase
- Live PWA server: `scripts/serve_pwa.py` (serves `app/` on `127.0.0.1:8080`, never `45157`/`45158`)
- SQLite Corpus (`284,629` canonical questions): `build/medatlas_raw.sqlite`
- Current buggy pack builder: `scripts/cross_link_all_subjects.py` (contains mechanical fallback templates, unstripped `@dams_new_robot` spam, pre-escaped HTML tags, and raw `topic_hint` filename grouping)
- Frontend views: `app/js/study_view.js`, `app/js/map_view.js`, `app/js/graph.js`, `app/js/decision_tree.js`
- Schemas & Subject Registry: `schemas/submodule_output.schema.json`, `schemas/subject_map_output.schema.json`, `config/subjects_registry.json`
- Reference editorial quality & CSS: `/storage/emulated/0/5_6073660905659310645/modules/`

## Requirements

### R1. Aggressive Spam & Watermark Sanitization + Explanation Quality Hygiene
Sanitize all question stems, options, and explanations across `build/medatlas_raw.sqlite` and all compiled packs:
- Strip all Telegram/bot handles, channel promos, and piracy watermarks (e.g., `@dams_new_robot`, `@\w*bot\b`, `t.me/\S+`, `Join @...`, `Downloaded from ...`, zero-width Unicode chars).
- Prefer rich, high-quality canonical explanations (Marrow / PrepLadder / UWorld / Osmosis) over stub explanations; never use empty or `<40`-char stub explanations as study-module reasoning or table cells.

### R2. Eliminate HTML Double-Escaping & Broken Truncation Across Data and UI
Ensure zero raw HTML tags or HTML entities (`<mark>`, `<strong>`, `&amp;`, `&mdash;`, `&rarr;`, `&lt;`, `&gt;`) ever appear as literal text in the rendered PWA:
- Store clean, unescaped plain UTF-8 text in JSON fields rendered via `escapeHtml()` (or explicitly sanitize/render allowed inline formatting cleanly without double-escaping).
- Never cut sentences mid-word (e.g., `...pneumoni`, `...nephro`, `...A`); always trim cleanly on sentence/word boundaries with complete thoughts.

### R3. True Medical Curriculum Taxonomy & Accurate Question-to-Sub-Module Mapping
Replace raw QBank filenames and test batch names (`Radiology_INICET_PYQ`, `Radiology Test (The Champion Batch Hyderabad)`, `Test 1`, `Grand Test`, etc.) with proper standard medical curriculum Units and Sub-Modules for every subject (e.g., for Radiology: *Physics & Radiation Safety*, *Chest & Thoracic Imaging*, *Neuroradiology & Head/Neck Trauma*, *GI, Hepatobiliary & Renal Imaging*, *Musculoskeletal & Pediatric Radiology*, *Contrast Media, Interventional & Nuclear Medicine*):
- Map every canonical MCQ into its true clinical/anatomical Unit and Sub-Module using topic normalization + stem/explanation medical keyword classification (never dumping test filenames as Sub-Module titles).
- Ensure every Sub-Module's tables, anchors, scenarios, and linked MCQs belong coherently to that specific medical topic.

### R4. Replace Mechanical Template Junk with Genuine Medical Synthesis & Negative-Stem Awareness
Completely eliminate mechanical template filler (`ANCHOR TRIAD`, `"anchor immediately on X — it resolves the majority of lookalike stems"`, arbitrary MCQ options stuffed into `💊 Rx` tables, unrelated MCQs chained in `summary_flow`):
- Synthesize genuine, medically coherent, exam-focused study content for each Sub-Module (matching the editorial rigor of `/storage/emulated/0/5_6073660905659310645/modules/`): real clinical pathways in `summary_flow`, real high-yield differential/reference tables, accurate `💊 Rx` / interventions (only genuine drugs, contrast protocols, or procedures — omit `Rx` if a topic is purely diagnostic/anatomical), real clinical pearls, and real medical mnemonics.
- Handle negative stems (`NOT`, `EXCEPT`, `incorrect`, `false`, `contraindicated`) accurately: never promote an excluded option (e.g., `Obesity` for CIN, `Pulmonary stenosis` for LA enlargement, `CT upper limb` for whole-body trauma CT) as a positive clinical anchor; frame negative-stem traps explicitly as **Exclusion / Contraindication Rules**.

### R5. Rebuild All Subject Packs, Verify End-to-End & Refresh Live PWA
Recompile all 22 packs (`19` subjects + `3` vaults) in `build/packs/` and mirror to `app/packs/` + `catalog.json`, then verify the live PWA served on `127.0.0.1:8080`.

## Acceptance Criteria

### Programmatic Content Hygiene Audit (Zero Tolerance)
- [ ] An automated audit script scanning 100% of compiled `app/packs/*.pack.json` files asserts **0 occurrences** of:
  - Telegram/bot spam (`@dams_new_robot`, `@[a-z0-9_]*bot`, `t.me/`)
  - Raw/double-escaped HTML tags or entities in plaintext study fields (`<mark>`, `<strong>`, `&mdash;`, `&rarr;`, `&amp;`, `&lt;`, `&gt;` inside non-HTML fields)
  - Mechanical template phrases (`ANCHOR TRIAD`, `anchor immediately on`, `resolves the majority of lookalike stems`)
  - Raw test/batch filenames in Unit or Sub-Module titles (`INICET_PYQ`, `Radiology Test`, `Champion Batch`, `Grand Test`, `Test \d+`, underscores in Sub-Module titles)
  - Mid-word truncated strings ending in broken fragments.

### Medical Accuracy & Negative-Stem Verification
- [ ] Every `pharmacology_or_interventions` (`Rx`) table row across audited packs contains a genuine drug, contrast protocol, or clinical procedure (never a question stem as `role` and never an excluded MCQ option as `agent_or_procedure`).
- [ ] Spot-check of Radiology (`radiology.pack.json`), Pharmacology (`pharmacology.pack.json`), Medicine (`medicine.pack.json`), and Anatomy (`anatomy.pack.json`) confirms proper anatomical/clinical Unit & Sub-Module names, coherent `summary_flow` pathways, and accurate handling of negative-stem traps (e.g., whole-body trauma CT excluding upper limb, CIN risk factors excluding obesity).
- [ ] Independent agent-as-judge audit scores a random sample of 10 Sub-Modules across 5 subjects ≥ 4.5/5 on medical accuracy, topic coherence, and editorial clarity.

### Live PWA & Schema Verification
- [ ] All 22 packs pass `validate_submodule_payload` and `validate_subject_map_payload` with 0 schema errors.
- [ ] Automated check against `http://127.0.0.1:8080` confirms `/api/health`, `/api/search`, `/api/crosslinks`, `catalog.json`, and rendered DOM for `radiology.pack.json` display clean formatted text with zero literal HTML tags, zero spam, and zero console errors.
