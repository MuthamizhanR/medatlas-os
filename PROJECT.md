# Project: MedAtlas OS

## Architecture
MedAtlas OS is an offline-first Progressive Web App (PWA) and medical study database compiled from the 177-file (2.88 GiB) Turrit QBank archive (`/storage/emulated/0/Download/Turrit`), organized strictly around **19 standard medical subjects + 3 exam vaults** (zero "7-Pillar" jargon).

Data & build flow:
1. **Zero-Token Streaming ETL (`scripts/turrit_etl.py`)**: Streams 19 Archetype A (`FOLDER_TREE` + `TESTS_LIST`), 157 Archetype B (`<iframe srcdoc>`), and 1 Anki archive (`osmosis_step1_step2.apkg`), skipping `marrow_qb(1-3).html` and `.nomedia`, stripping Unicode watermarks + entities, deduplicating by full 64-char SHA-256 with Marrow Tier-1 canonical priority (and pruning stale `questions_fts` entries), cataloging media URLs by SHA-256, and writing `build/medatlas_raw.sqlite` + 15-Q `.jsonl` micro-batches in `build/batches/` + idempotent `worker_jobs` (`flash-3.8`, `gpt-oss-120b`, `gemini-neon-hydrogen`).
2. **Tiered Worker Orchestrator & Pack Compiler (`scripts/worker_orchestrator.py`)**: Dispatches pending jobs to `WORKER_API_ENDPOINT` (GPT-OSS 120B / Flash 3.8 / Neon Hydrogen) with `ThreadPoolExecutor` concurrency, exponential backoff, fence stripping, schema-repair prompt loops, and `--retry-errors` resume. Validates outputs strictly against `schemas/submodule_output.schema.json` and `schemas/subject_map_output.schema.json` (stdlib JSON Schema Draft 2020-12 validator) and compiles Subject Packs (`build/packs/{slug}.pack.json` + `.pack.json.gz` + `catalog.json`) mirrored to `app/packs/`.
3. **Offline-First PWA (`app/`)**: Served on `127.0.0.1:8080` (or `5173`, never `45157/45158`) via `scripts/serve_pwa.py` (which also exposes `/api/search` backed by `build/medatlas_raw.sqlite` FTS5). Uses `manifest.webmanifest`, `sw.js`, OPFS + IndexedDB (`medatlas_os_v1`), a granular Tier 1/2/3 Module Pack Manager, verbatim `modules/` CSS (`app/css/medatlas_design_system.css`) across all 4 study modes (Dark Unified Map, Full Visual Study, Rapid Revision ~32%, Mastery & Trap Lab with FSRS v5), interactive SVG Constellation & PYQ Discrimination Graph with live Edge Inspector + MCQ mini-drill, branching Bedside Decision Trees, and Global Instant Search.

## Feature Inventory
Every required feature and acceptance criterion is assigned to an implementation milestone:

| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| F1 | 177-File Turrit Streaming ETL | Ingest 19 Archetype A + 157 Archetype B + 1 `.apkg` (skip `marrow_qb(1-3).html`, `.nomedia`), strip watermarks & entities, full SHA-256 stem/media hashes, Marrow priority dedup + FTS5 cleanup | M1 | R1, AC-1, AC-2 |
| F2 | Micro-Batches & Worker Queue | Emit 15-Q `.jsonl` batches in `build/batches/`, idempotent `worker_jobs` table for `flash-3.8`, `gpt-oss-120b`, `gemini-neon-hydrogen` | M1 | R1, R5, AC-2 |
| F3 | Hardened Worker Orchestrator & Pack Compiler | Concurrency, retry/backoff, fence stripping, schema-repair loop, `--retry-errors`, strict validator for both JSON schemas, `compile-pack` into `.pack.json` + `.pack.json.gz` + `catalog.json` | M1 | R5, AC-3 |
| F4 | 3 End-to-End Pilot Subject Packs | Synthesize Pharmacology (`PHAR`), Anatomy (`ANAT`), and General Medicine (`MEDI`) via `flash`/`flash_lite` (or GPT-OSS 120B if reachable) + real canonical Turrit MCQs into `build/packs/` & `app/packs/` | M2 | R5, AC-3 |
| F5 | Offline-First PWA Shell & Storage | `app/manifest.webmanifest`, `app/sw.js` offline precache & cache routing, local `app/icons/*`, OPFS + IndexedDB (`medatlas_os_v1`) persistence, `scripts/serve_pwa.py` (`127.0.0.1:8080`) | M3 | R2, AC-4 |
| F6 | Granular Module Pack Downloader (Tiers 1–3) | Install, SHA-256 verify, persist across reload, and remove per-subject Tier 1 packs; Tier 2 image manifest caching + `.q.noimg` offline fallback; Tier 3 HLS/audio pinning/streaming | M3 | R2, AC-5 |
| F7 | Verbatim `modules/` CSS Parity & Zero-Pillar Taxonomy | Sync `medatlas_design_system.css` + `.rapid-mode .visual-only`, strictly 19 subjects + 3 vaults (`U1..UN`, `SM-01..NN`), zero visible "7-Pillar" jargon | M4 | R3, AC-4 |
| F8 | 4-Mode Study Engine & FSRS v5 Mastery Lab | Dark Unified Map (`#0a0a14`), Full Visual Study (`#F8F9FA` + `#12121f` scrollspy + 7 `.box.*` + `#selftest`), Rapid Revision (~32% density toggle), Mastery & Trap Lab (FSRS v5, heatmap, trap radar, confusion-pair drill) | M4 | R3, AC-4, AC-5 |
| F9 | Interactive Graphs, Decision Trees & Global Search | SVG Constellation & Discrimination Graph (zoom/pan, filters, clickable edge -> Inspector + differential table + MCQ mini-drill), Bedside Decision Trees, Global Search (offline + `/api/search` FTS5) | M4 | R4, AC-5 |
| F10 | Documentation & Tree Hygiene | Accurate `README.md` in root and all subdirectories; zero temporary junk files | M4 / M5 | AC-6 |

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | `etl_worker_pipeline` | Harden `scripts/turrit_etl.py` & `scripts/worker_orchestrator.py`; run full 177-file ETL into `build/medatlas_raw.sqlite` + `build/batches/` + `worker_jobs`; verify FTS5 & Marrow dedup | none | IN_PROGRESS |
| M2 | `pilot_subject_packs` | Synthesize & compile 3 Pilot Subject Packs (`pharmacology`, `anatomy`, `medicine`) into `build/packs/` and `app/packs/` with real Turrit MCQs + strict schema compliance | M1 | PLANNED |
| M3 | `pwa_offline_core` | Build `app/manifest.webmanifest`, `app/sw.js`, `app/icons/*`, `app/js/storage.js`, `app/js/pack_manager.js`, and `scripts/serve_pwa.py` (`127.0.0.1:8080` + `/api/search` FTS5) | none | IN_PROGRESS |
| M4 | `study_ui_graphs_fsrs` | Build `app/index.html`, `app/css/medatlas_design_system.css` (and sync `ui/medatlas_design_system.css`), 4-mode UI views, `fsrs.js`, `graph.js`, `decision_tree.js`, `search.js`, and module `README.md`s | none | IN_PROGRESS |
| T_E2E | `e2e_testing_track` | Opaque-box requirement-driven E2E test suite (`tests/` Tiers 1–4) covering ETL, schemas, PWA, CSS parity/Rapid ratio, Pack Manager, Graph Inspector, Decision Trees, FSRS, Search; publishes `TEST_READY.md` | none (parallel) | IN_PROGRESS |
| M5 | `final_e2e_hardening` | Final Milestone: Phase 1 pass 100% of E2E Tiers 1–4; Phase 2 Tier 5 adversarial coverage hardening; final cleanup & `README.md` check | M1, M2, M3, M4, T_E2E (`TEST_READY.md`) | PLANNED |

## Interface Contracts

### 1. Pack Catalog Contract (`build/packs/catalog.json` & `app/packs/catalog.json`)
- Top-level JSON object:
  ```json
  {
    "catalog_version": "1.0.0",
    "generated_at": "ISO-8601",
    "subjects": [
      {
        "subject_code": "PHAR",
        "slug": "pharmacology",
        "name": "Pharmacology",
        "phase": "Para-Clinical",
        "emoji": "💊",
        "color": "#A04000",
        "dark": "#6E2C00",
        "pilot_ready": true,
        "pack_url": "packs/pharmacology.pack.json",
        "pack_gz_url": "packs/pharmacology.pack.json.gz",
        "json_bytes": 123456,
        "gz_bytes": 34567,
        "sha256": "<64-char hex SHA-256 of .pack.json>",
        "counts": {
          "units": 4,
          "submodules": 8,
          "questions": 120,
          "graph_edges": 8,
          "decision_trees": 4,
          "tier2_images": 10,
          "tier3_av": 2
        }
      }
    ]
  }
  ```
- Lists all **19 standard medical subjects + 3 exam vaults** from `config/subjects_registry.json` (`pilot_ready: true` for `pharmacology`, `anatomy`, `medicine`; `false` with `counts` from `medatlas_raw.sqlite` for the remaining 19 entries).

### 2. Subject Pack Bundle Contract (`{slug}.pack.json` / `{slug}.pack.json.gz`)
Every compiled `.pack.json` MUST satisfy:
- `pack_version`: `"1.0.0"`
- `subject_code`, `slug`, `subject_meta` (`name`, `phase`, `emoji`, `color`, `dark`), `sha256` (computed over canonical content or verified against `catalog.json`)
- `subject_map`: **100% strict conformance** to `schemas/subject_map_output.schema.json`
- `submodules`: array of Sub-Module objects, **each 100% strict conformance** to `schemas/submodule_output.schema.json` (`sm_id` pattern `^SM-[0-9]{2}$`, scoped per `unit_id`, e.g., `(U1, SM-01)`)
- `graph_extensions`:
  - `nodes`: `[{ id, x, y, radius, pyq_hits, sm_refs }]`
  - `edges`: `[{ edge_id, source, target, kind ("high"|"contra"|"lookalike"), badge, rule, differential_table: { columns, rows }, linked_q_uids: [...] }]`
- `decision_trees`: `[{ tree_id, unit_id, sm_id, title, initial_node_id, nodes: { [node_id]: { prompt, vitals?, choices: [{ label, next_node_id, is_optimal, consequence_html, pearl }] } } }]`
- `questions`: array of real canonical Turrit MCQs from `build/medatlas_raw.sqlite`:
  `[{ q_uid, orig_qid, unit_id, sm_id, topic_hint, institute, priority_weight, stem, options: [{ label, text, correct }], correct, explanation_html, media_hashes: [...], flags: { negative_stem, superlative, has_image, has_table } }]`
- `media_manifest`:
  - `tier2_images`: `[{ media_hash, url, role, q_uids, bytes }]`
  - `tier3_av`: `[{ media_hash, unit_id, title, media_type, url, q_uids, bytes }]`

### 3. PWA ES Module & DOM Contract (`app/js/*` ↔ `app/index.html`)
- `app/js/storage.js`: Exports `MedAtlasStorage` (`init()`, `savePack(slug, packObj, meta)`, `getPack(slug)`, `listInstalledPacks()`, `removePack(slug)`, `saveTier2Asset(hash, blobOrMeta)`, `getTier2Asset(hash)`, `pinTier3Asset(slug, unitId, meta)`, `getFSRSState()`, `saveFSRSState(state)`, `getTrapStats()`, `saveTrapStats(stats)`, `searchInstalled(query)`). Uses OPFS + IndexedDB (`medatlas_os_v1`) with graceful localStorage/memory fallback.
- `app/js/pack_manager.js`: Exports `PackManager` (`loadCatalog()`, `installTier1(slug, onProgress)`, `verifyPack(slug)`, `removeTier1(slug)`, `installTier2(slug)`, `pinTier3(slug, unitId)`, `renderPackModal(container)`).
- `app/js/fsrs.js`: Exports `FSRS_V5` (`createCard(id)`, `reviewCard(card, rating 1..4, now)`, `retrievability(card, now)`).
- `app/js/graph.js`: Exports `renderConstellationGraph(svgEl, inspectorEl, pack, opts)` supporting zoom/pan, filters (`all`, `high`, `contra`), clickable `.edge-hit` updating `#edgeInspector` with differential table and launching inline linked MCQ mini-drill.
- `app/js/decision_tree.js`: Exports `renderDecisionTree(containerEl, tree)` with step progression, trap explanation, and restart.
- `app/js/search.js`: Exports `GlobalSearch` bound to `.os-search` querying `MedAtlasStorage.searchInstalled(q)` + optional `/api/search?q=...`.
- Required DOM IDs/Classes in `app/index.html`:
  - Top bar: `#subjectPicker`, `.os-search`, `#btnPackManager`, mode tabs `[data-view="map"]`, `[data-view="visual"]`, `[data-view="rapid"]`, `[data-view="analytics"]`, `#rapidToggleBtn`
  - Views: `#view-map` (`.map-surface`), `#view-study` (`body.study-surface` or `.study-surface` with `#sidebar` + `#studyContent` + `#selftest`), `#view-analytics` (`#heatmapGrid`, `#trapRadar`, `#confusionDrills`)
  - Graph: `#constellationSvg`, `#edgeInspector`
  - Pack Modal: `#packModal`
  - Rapid Revision: toggling `.rapid-mode` hides `.visual-only` (`.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, `.decision-tree-box`, `#selftest`).

### 4. Local Server & FTS5 Search Endpoint (`scripts/serve_pwa.py`)
- Binds `127.0.0.1` on port `8080` (configurable via `--port`, default `8080`, explicitly rejecting `45157` and `45158`).
- Serves `app/` static files with strict MIME types (`.webmanifest` -> `application/manifest+json`, `.js` -> `application/javascript`, `.json` -> `application/json`, `.gz` -> `application/gzip`).
- Exposes `GET /api/search?q=<query>&subject=<code?>&limit=<n>` querying `build/medatlas_raw.sqlite` (`questions_fts`), returning JSON `{ query, results: [{ q_uid, subject_code, topic_hint, institute, stem, snippet }] }`.

## Code Layout (Strict Write Ownership)
- **M1 owns**: `scripts/turrit_etl.py`, `scripts/worker_orchestrator.py`, `scripts/README.md`, `build/medatlas_raw.sqlite`, `build/batches/*`
- **M2 owns**: `build/packs/*`, `app/packs/*`
- **M3 owns**: `app/manifest.webmanifest`, `app/sw.js`, `app/icons/*`, `app/js/storage.js`, `app/js/pack_manager.js`, `scripts/serve_pwa.py`
- **M4 owns**: `app/index.html`, `app/css/medatlas_design_system.css`, `ui/medatlas_design_system.css`, `app/js/app.js`, `app/js/map_view.js`, `app/js/study_view.js`, `app/js/analytics_view.js`, `app/js/fsrs.js`, `app/js/graph.js`, `app/js/decision_tree.js`, `app/js/search.js`, `README.md` (root & module `README.md` sync)
- **T_E2E owns**: `tests/*`, `TEST_INFRA.md`, `TEST_READY.md`

---

## MedAtlas OS Overhaul (2026-11-28 Follow-Up)

### Overhaul Feature Inventory (All Assigned)

| # | Requirement / AC | Description | Milestone |
|---|---|---|---|
| OH-1 | R1 (Spam & Rich Explanation Hygiene) | Strip all `@dams_new_robot`, `@neet_pg_bot`, `@*bot`, `t.me/`, `Join @`, `Downloaded from` spam (preserving clinical `@180` axis) across `build/medatlas_raw.sqlite` + `questions_fts` + `turrit_etl.py`; promote rich (`>=40` char) non-canonical duplicates over stub canonical rows | M_OVERHAUL_1 |
| OH-2 | R2 (Data-Side Plain UTF-8 & Word-Boundary Trim) | Store unescaped plain UTF-8 in all non-HTML JSON fields; collapse double-escaped entities in `explanation_html`; replace fixed `[:N]` mid-word slicing with word/sentence-boundary trimming | M_OVERHAUL_1 |
| OH-3 | R3 (Canonical Medical Taxonomy & Classifier) | Define `config/curriculum_taxonomy.json` (19 subjects + 3 vaults -> clinical/anatomical Units + `SM-01..SM-NN`); fix `subjects_registry.json` routing collisions; classify every MCQ by normalized `topic_hint`/`folder_path` + stem/explanation keywords; fix `build_global_crosslinks` concept filters | M_OVERHAUL_1 |
| OH-4 | R2 & Live PWA Rendering Overhaul | Fix `serve_pwa.py` (`html.unescape()` in `strip_html_tags()`, word-boundary snipping, `Cache-Control`, persistent read connection), `app/sw.js` (`v2` cache bump, exclude `/api/*`), `app.js` (`escapeHtml` `<option>`, SHA-256 pack auto-refresh), `study_view.js`/`graph.js`/`analytics_view.js`/`decision_tree.js`/`storage.js` (HTML allowlist sanitizer, OPFS `File` `createObjectURL`, offline `<img>` fallback), and sync `README.md`s + `HANDOVER_GPTOSS120B.md` | M_OVERHAUL_2 |
| OH-5 | R4 & R5 (Genuine 22-Pack Medical Synthesis & Negative-Stem Framing) | Synthesize genuine medical study content (aligned with `/storage/emulated/0/5_6073660905659310645/modules/`) for all 22 packs via `flash` worker batches (`build/sm_packets/{slug}.json` -> `build/synthesized/{slug}.json`), omitting `Rx` (`[]`) on non-Rx topics, framing negative stems strictly as Exclusion/Contraindication Rules, and compiling all 22 packs into `build/packs/` + `app/packs/` + `catalog.json` | M_OVERHAUL_3 |
| OH-6 | All Acceptance Criteria (Hygiene, Judge >=4.5/5, Schema, Live PWA) | Zero-tolerance hygiene test suite across 100% of `app/packs/*.pack.json`, `validate_*_payload` 0 errors across 22 packs, negative-stem/Rx spot-checks, independent Agent-as-Judge scoring 10 random Sub-Modules across 5 subjects >= 4.5/5, live `127.0.0.1:8080` API & DOM verification, and Forensic Auditor approval | M_OVERHAUL_4 |

### Overhaul Milestones

| # | Name | Scope | Dependencies | Status |
|---|---|---|---|---|
| M_OVERHAUL_1 | `corpus_sanitization_and_taxonomy` | Sanitize SQLite + FTS5 + `turrit_etl.py`; promote rich dupes; create `config/curriculum_taxonomy.json`; refactor `cross_link_all_subjects.py` & `worker_orchestrator.py`; extract `build/sm_packets/*.json` | none | IN_PROGRESS |
| M_OVERHAUL_2 | `frontend_pwa_server_overhaul` | Fix `serve_pwa.py`, `app/sw.js`, `app/js/*`, and `README.md` / `HANDOVER_GPTOSS120B.md` docs | none | IMPLEMENTED (awaiting M4 gate) |
| M_OVERHAUL_3 | `all_22_packs_medical_synthesis` | Parallel `flash` synthesis across all 22 packs -> `build/synthesized/*.json` -> compile `build/packs/` + `app/packs/` + `catalog.json` | M_OVERHAUL_1 | PLANNED |
| M_OVERHAUL_4 | `hygiene_judge_schema_pwa_gate` | Automated hygiene & schema tests (`tests/`), live `127.0.0.1:8080` DOM verification, 2x Reviewer, Challenger, Agent-as-Judge (`>=4.5/5`), Forensic Auditor | M_OVERHAUL_1, M_OVERHAUL_2, M_OVERHAUL_3 | PLANNED |

### Overhaul Write Ownership
- **M_OVERHAUL_1 owns**: `scripts/turrit_etl.py`, `scripts/cross_link_all_subjects.py`, `scripts/worker_orchestrator.py`, `config/subjects_registry.json`, `config/curriculum_taxonomy.json`, `prompts/tier2_gpt_oss_120b_submodule_writer.md`, `build/medatlas_raw.sqlite`, `build/sm_packets/*`, `scripts/README.md`, `prompts/README.md`
- **M_OVERHAUL_2 owns**: `scripts/serve_pwa.py`, `app/sw.js`, `app/js/*.js`, `app/index.html`, `app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md`
- **M_OVERHAUL_3 owns**: `build/synthesized/*`, `build/packs/*`, `app/packs/*`
- **M_OVERHAUL_4 owns**: `tests/*`

### Plain UTF-8 JSON Contract (Overhaul Addendum)
- Every non-HTML string field in `subject_map`, `submodules`, `graph_extensions`, `questions[].stem`, `questions[].options[].text`, `questions[].topic_hint`, and `decision_trees` (except `consequence_html`) MUST store **clean unescaped plain UTF-8** (no `<mark>`, `<strong>`, `&mdash;`, `&rarr;`, `&amp;`, `&lt;`, `&gt;`, `&#x27;`). Frontend views (`study_view.js`, `map_view.js`, `graph.js`, `decision_tree.js`, `search.js`) pass all plaintext fields through `escapeHtml()`.
- `pharmacology_or_interventions` MUST be `[]` when a Sub-Module is purely diagnostic/anatomical/physics (`allow_rx: false`).
- `questions[].explanation_html` and `decision_trees...consequence_html` contain clean single-escaped semantic HTML sanitized by `sanitizeRichHtml()` before DOM insertion.

