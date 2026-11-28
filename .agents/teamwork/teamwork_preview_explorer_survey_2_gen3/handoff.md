# Survey Explorer 2 gen3 — Handoff Report (UI Parity, Verification Tooling & R2/R3/R4 Contracts)

**Summary:** `ui/medatlas_design_system.css` accurately reproduces the verbatim Dark Unified Map and Light Study CSS from `/storage/emulated/0/5_6073660905659310645/modules/` (where Rapid Revision strips `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, and `#selftest` to hit **31.9%** word ratio), while `ui/medatlas_app_shell.html` is a single-file static prototype needing full R2–R4 wiring. No headless browser (`chromium`/`playwright`/`npm`) is installed locally; E2E verification on `127.0.0.1:8080` or `5173` must rely on `node v26.13.1` + `python3 3.14.10` (`sqlite3 3.54.1`) + `curl 8.22.0` (plus optional Android WebView/Chrome via `rish`).

---

## 1. Observation

### 1.1 Existing UI Files (`medatlas_engine/ui/`)
- `/data/user/0/com.agy/files/medatlas_engine/ui/medatlas_design_system.css` (428 lines):
  - **7 semantic box variables** (lines 9–15): `--core-{bg,border,head}`, `--bridge-*`, `--pyq-*`, `--food-*`, `--pearl-*`, `--mnemonic-*`, `--rx-*`.
  - **Dynamic subject accent** (lines 18–21): `--subject-color: #1A5276`, `--subject-dark: #0E2F44`, with backward-compatible aliases `--pillar-color` / `--pillar-dark`.
  - **Jewel-tone unit palette** (lines 24–25): `--u1: #C0392B` .. `--u7: #D35400`.
  - **Dark Unified Map tokens & classes** (lines 28–32, 343–406): `--map-bg: #0a0a14`, `--map-card: #14141f`, `--map-line: #26263a`, `--map-ink: #e6eaf0`, `--map-dim: #9aa5b4`; `.map-surface`, `.map-hero`, `.stats`, `.grid`, `.ucard` (aliased with `.pcard`), `.pill`, `.chain`, `.steps`, `.step`, `.rx`, `.rxc`, `.touch`, `.speed`, `.spc`.
  - **Light Study Surface tokens & classes** (lines 35–37, 50–340): `body.study-surface` (`#F8F9FA`), `#sidebar` (`290px`, `#12121f`, sticky), `#sidebar .pillar-title, #sidebar .subject-title`, `.sm-section` (with `content-visibility: auto`), `.sm-header`, `.sm-num-big`, `.sm-title`, `.sm-essence`, `.sm-intro`, `.box.{core,bridge,pyq,food,pearl,mnemonic,rx}` with `.box-header` & `.box-body`, `.flow`, `.flow-step.{green,red,purple,gold,teal,grey}`, `.flow-arrow`, `.kv`/`.k`, `.two-col`, `.scenario`/`.scenario-badge`/`.answer`, `.xref`, `.tag.{cbme,cert,rx}`, `.legacy`, `.quiz-wrap`/`.quiz-head`/`.quiz-bar`/`.quiz-score`/`.q`/`.q-top`/`.q-n`/`.q-stem`/`.q-tags`/`.q-opts`/`.lt`/`.q-ans`/`.expl`/`.q.noimg`.
  - **Offline fonts & print/responsive rules** (lines 40–43, 409–427): offline fallback stacks (`Georgia`, system sans, `ui-monospace`).
- `/data/user/0/com.agy/files/medatlas_engine/ui/medatlas_app_shell.html` (645 lines):
  - Single-file prototype with hardcoded Pharmacology demo data (`EDGE_DATA`, static `.ucard`s, 1 `#dtPrompt` decision step, 1 `#selftest-demo` question, static heatmap cells, `<dialog id="packModal">` that only toggles CSS `.installed` class without network/IDB/OPFS persistence).
  - External Google Fonts `<link>` on line 7 (must be optional/graceful offline with no SW/page failure).
  - View 1 (`#view-map`), View 2/3 (`#view-study`, toggling `.visual-only` display), View 4 (`#view-analytics`), and `subjectPicker` updating `--subject-color` / `--subject-dark`.
  - **Gaps vs R2–R4**: No `manifest.webmanifest`, no Service Worker (`sw.js`), no IndexedDB/OPFS store, no `.pack.json` fetch/verify/remove logic, no real FSRS v5 algorithm or persistence, hardcoded static SVG (`#constellationSvg`) with no zoom/pan or differential table/MCQ mini-drill in `#edgeInspector`, no working global search (`input.os-search` has no listener), and no `app/` directory yet.

### 1.2 Reference Archive (`/storage/emulated/0/5_6073660905659310645/modules/`)
- Directory listing (15 HTML files):
  - `Grand_Unified_Psychiatry_Map.html` (45,206 bytes)
  - `Pillar{1..7}_*_Visual.html` (7 files, 198 KB–384 KB)
  - `Pillar{1..7}_*_RAPID.html` (7 files, 91 KB–118 KB)
- `Grand_Unified_Psychiatry_Map.html` (lines 1–159):
  - Exact dark layout: `.hero` + `.stats` (6 metrics) → `.grid` of `.pcard` (renamed `.ucard` in MedAtlas) → `<svg viewBox="0 0 940 620">` network → `Cross-Pillar Connections` table (`#`, `Concept`, `Pillar`, `↔`, `Pillar`, `Why the link matters` with `.pill`) → `Integration Case Chains` (`.chain` + `.steps` + 4 `.step` cards) → `The Drug–Mechanism Map` (`.rx` + `.rxc` + `.touch` `.pill`s) → `CBME 2024 Competency Coverage` table → `Speed Reference` (`.speed` + `.spc` numbered `<ol>`) → `The Seven Rules` (`.speed` + `.spc` 1-liner principles) → `.foot`.
- `Pillar1_Structural_Metabolic_Visual.html` (1,378 lines, 286,581 bytes) vs `Pillar1_Structural_Metabolic_RAPID.html` (920 lines, 109,849 bytes):
  - Word count measurement via Python strip-tags check:
    - Visual: **29,414 words**
    - Rapid: **9,370 words**
    - Ratio: **31.9%**
  - Structural diff between Visual and Rapid:
    - **Kept in Rapid**: `.sm-header`, `.sm-essence`, `.box.core` (header shortened to `Core`, retains `.flow`, `table`, `.kv`, `.legacy`, `<mark>`), `.box.pyq` (header `Traps`), `.box.pearl` (header `Pearl`), `.box.mnemonic` (header `Mnemonic`), `.box.rx` (when present).
    - **Stripped in Rapid**: `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, and `#selftest` (Rapid has no self-test section in reference HTMLs; in MedAtlas interactive toggle, `#selftest` and `.decision-tree-box` are marked `.visual-only` or kept separate so Rapid study surface achieves ~32% word ratio).
  - `#selftest` JS in `Pillar1_Structural_Metabolic_Visual.html` (lines 1333–1377):
    - `IntersectionObserver` scrollspy (`threshold: .25, rootMargin: '-10% 0px -60% 0px'`) toggling `.active` on `#sidebar nav a`.
    - Quiz engine with `#qreveal`, `#qhide`, `#qreset`, `#qscore` (`Answered N · Correct OK · PCT%`), single-attempt lock per `.q` (`done` flag), `.correct`/`.wrong` classes on `.q-opts li`, `.show` class on `.q-ans`, and `.q.noimg` CSS `::after` fallback.
- **"7-Pillar" Jargon Audit**:
  - Reference `modules/` uses `Pillar 1..7`, `7-Pillar Mechanism Framework`, `Cross-Pillar Connections`, `.pcard`, `--pillar-color`, `.pillar-title`.
  - `config/subjects_registry.json` defines **19 standard medical subjects** (`ANAT`, `PHYS`, `BIOC`, `PATH`, `PHAR`, `MICR`, `FMT`, `PSM`, `ENT`, `OPHT`, `MEDI`, `SURG`, `OBGY`, `PEDI`, `ORTH`, `PSYC`, `DERM`, `RADI`, `ANES`) + **3 exam vaults** (`GT_MOCK`, `PYQ_VAULT`, `USMLE_VAULT`), explicitly stating `"Zero Pillar Jargon"`.
  - Note: `scripts/worker_orchestrator.py` line 301 still emits `<div class="pillar-title">` (invisible CSS class, aliased in `medatlas_design_system.css` line 71) and lines 293–294 emit `--pillar-color`/`--pillar-dark` alongside `--subject-color`/`--subject-dark`. No visible UI text in MedAtlas OS may say "Pillar" or "7-Pillar"; use **Subject**, **System Unit (`U1..UN`)**, **Sub-Module (`SM-01..NN`)**, and **Cross-Unit Discriminations**.

### 1.3 CLI & Browser Verification Environment
Command probe results in `/data/user/0/com.agy/files/medatlas_engine`:
- **Available**:
  - `node`: `v26.13.1` (`/data/user/0/com.agy/files/usr/bin/node`; `typeof fetch === 'function'`, `typeof CompressionStream === 'function'`)
  - `python3`: `Python 3.14.10` (`/data/user/0/com.agy/files/usr/bin/python3`; stdlib `sqlite3` SQLite `3.54.1`, `gzip`, `http.server`, `json`, `urllib`)
  - `pip3`: `pip 26.3`
  - `curl`: `8.22.0`
  - `rish`, `termux-adb` (`/data/user/0/com.agy/files/usr/bin/`)
- **NOT installed**:
  - `npm`, `npx`
  - `playwright` (CLI and Python module)
  - `chromium`, `chromium-browser`, `google-chrome`
  - `sqlite3` CLI, `jq`
  - Python packages: `jsonschema`, `bs4`, `lxml`, `pytest`, `aiohttp`, `fastapi`, `uvicorn`, `selenium`, `pyppeteer`
  - `pkg list` contains no Chromium/Playwright/WebKit browser binaries (only `nodejs`, `python`, `libsqlite`, `mujs`, etc.).

### 1.4 Existing Schemas & Compiler Contracts
- `schemas/submodule_output.schema.json` (165 lines):
  - Required top-level keys: `sm_id` (`^SM-[0-9]{2}$`), `unit_id`, `subject_code`, `title`, `essence`, `cbme_codes`, `intro_paragraphs`, `irreducible_core` (`summary_flow`, `tables`, `kv_blocks`, `examined_alerts`), `clinical_bridge`, `pyq_traps` (`trap_title`, `discriminator_rule`, `is_negative_stem`, `source_qids`), `food_for_thought`, `clinical_pearl`, `mnemonic` (`phrase`, `imagery`, `mappings`), `pharmacology_or_interventions` (`agent_or_procedure`, `role`, `caution_or_contraindication`), `clinical_scenario` (`title`, `vignette_paragraphs`, `resolution_headline`, `resolution_paragraphs`), `cross_references`, `discrimination_edges` (`concept_a`, `concept_b`, `target_subject_or_unit`, `discriminator_summary`, `qids`).
- `schemas/subject_map_output.schema.json` (169 lines):
  - Required top-level keys: `subject_code`, `subject_name`, `subtitle`, `stats` (`units`, `submodules`, `questions`, `clinical_cases`, `cbme_competencies`, `atomic_facts`), `units` (`unit_id`, `title`, `tagline`, `accent_color`, `submodule_tags`, `question_count`, `cbme_refs`), `graph_nodes` (`id`, `label`, `unit_id`, `weight`, `color`), `graph_edges` (`source`, `target`, `concept_pair`, `why_link_matters`, `pyq_count`), `cross_unit_discriminations`, `integration_case_chains`, `intervention_map`, `cbme_competencies`, `speed_reference_cards`, `operating_rules`.
- `scripts/worker_orchestrator.py` (471 lines):
  - `compile-sample` reads `{unit_meta, submodules, questions}` JSON and produces `{slug}_Visual.html`, `{slug}_RAPID.html`, and `{slug}.pack.json`. It does **not** yet generate a Subject Unified Map pack combining `subject_map_output` + units/submodules + questions + media manifest, nor a global pack catalog (`packs/catalog.json`).

---

## 2. Logic Chain

1. **CSS Parity & Rapid Density**: Measuring `Pillar1_Structural_Metabolic_Visual.html` vs `Pillar1_Structural_Metabolic_RAPID.html` confirms the exact 31.9% ratio (~32%) comes from omitting `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, and `#selftest`. In `medatlas_app_shell.html`, `#selftest-demo` lacked `.visual-only`, and `medatlas_design_system.css` lacked a CSS rule for `.rapid-mode .visual-only { display: none; }`. Adding a single body/container class `.rapid-mode` + marking `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, `.decision-tree-box`, and `#selftest` (when in pure Rapid Revision view) with `.visual-only` guarantees deterministic ~32% density without duplicating HTML DOM.
2. **Jargon Elimination**: Because `medatlas_design_system.css` already supports `--subject-color`, `--subject-dark`, `#sidebar .subject-title`, and `.ucard`, the PWA (`app/`) can eliminate all user-facing "Pillar" terminology (`Unit 1..N`, `Sub-Module SM-01..NN`, `Cross-Unit Discriminations`, `Operating Rules`) while retaining CSS backward compatibility if needed.
3. **Browser/E2E Verification Strategy**: Without `chromium`, `playwright`, or `npm`, automated verification cannot launch headless Chromium via Playwright. However, `python3 3.14.10` + `node v26.13.1` + `curl 8.22.0` allow full automated verification of:
   - Live HTTP serving on `127.0.0.1:8080` (or `5173`, avoiding `45157`/`45158`) with MIME checks (`application/manifest+json`, `application/javascript`, `application/json`, `application/gzip`),
   - Schema validation of all compiled packs (`submodule_output.schema.json` + `subject_map_output.schema.json`) and word-density ratio checks (`0.25 <= rapid_words / visual_words <= 0.40`),
   - Pure-Node JS execution tests (with a lightweight DOM/Storage/IndexedDB/Cache mock in Node `v26.13.1`) testing SW cache routing, Pack Manager install/verify/persist/remove lifecycle, FSRS v5 scheduling math, Graph Edge selection + Inspector + mini-drill loading, Rapid toggle DOM filtering, Decision Tree traversal, and Global Search,
   - Optional manual/ADB smoke test in Android Chrome/WebView via `rish` if Shizuku is active.

---

## 3. Caveats

- Only `Grand_Unified_Psychiatry_Map.html` and `Pillar1_Structural_Metabolic_{Visual,RAPID}.html` were inspected in `/storage/emulated/0/5_6073660905659310645/modules/`; Pillars 2–7 share the same generator structure (evidenced by uniform file sizes) and were not individually opened.
- `scripts/turrit_etl.py` and `prompts/*.md` were not read in full because this survey is scoped to UI parity, verification tooling, and R2/R3/R4 contracts.
- Android `rish` / Shizuku availability was not invoked (binary presence only was checked) so live Android browser launch capability depends on whether the Shizuku daemon is currently running.

---

## 4. Conclusion: Concrete Requirements & Interface Contracts for R2, R3, and R4

### R2 — Offline-First PWA (`app/`) & Granular Per-Subject Module Pack Manager

1. **Directory & Serving Contract (`app/`)**:
   - Serve cleanly from `127.0.0.1:8080` or `127.0.0.1:5173` (NEVER `45157` or `45158`).
   - Required files:
     - `app/index.html` — PWA shell referencing `manifest.webmanifest`, `css/medatlas_design_system.css`, and ES modules under `app/js/`.
     - `app/manifest.webmanifest` — `name`, `short_name`, `start_url: "./index.html"`, `display: "standalone"`, `background_color: "#0a0a14"`, `theme_color: "#1A5276"`, `icons` (SVG/PNG data or local `app/icons/` so zero 404s offline).
     - `app/sw.js` — Service Worker with:
       - **App-shell precache** (`install` event): `index.html`, `manifest.webmanifest`, CSS, all `app/js/*.js`, `packs/catalog.json`, `icons/*`. (External Google Fonts must NOT be in precache; handle with stale-while-revalidate/network-only fallback so offline install never fails.)
       - **Fetch strategy**: Cache-first for app shell & installed Tier 1/2 pack assets; network-first/cache-fallback for `catalog.json`; graceful offline JSON error or cached fallback for `/api/search` if backend FTS5 server is absent.
     - `app/packs/` — Mirrors compiled packs from `build/packs/`:
       - `app/packs/catalog.json` — Master index of all 19 subjects + 3 vaults from `config/subjects_registry.json`, indicating availability, SHA-256 checksum, byte sizes for Tier 1 / Tier 2 / Tier 3, and download URLs.
       - `app/packs/<SLUG>.pack.json` (and optional `.pack.json.gz` decoded via browser `DecompressionStream('gzip')`).
       - `app/packs/<SLUG>.media.manifest.json` (Tier 2 deduplicated SHA-256 image manifest).

2. **Subject Pack JSON Contract (`<SLUG>.pack.json`)**:
   Must unify `subject_map_output.schema.json` + `submodule_output.schema.json` + MCQs + optional Tier 2/3 manifests:
   ```json
   {
     "pack_version": "1.0.0",
     "subject_code": "PHAR",
     "slug": "pharmacology",
     "subject_meta": { "name": "...", "emoji": "💊", "color": "#A04000", "dark": "#6E2C00", "phase": "Para-Clinical" },
     "sha256": "<hex>",
     "subject_map": { /* conforms strictly to schemas/subject_map_output.schema.json */ },
     "units": [
       {
         "unit_id": "U1",
         "unit_slug": "phar_u1_ans",
         "title": "Autonomic Nervous System",
         "tagline": "...",
         "accent_color": "#C0392B",
         "submodules": [ /* items conforming strictly to schemas/submodule_output.schema.json */ ],
         "decision_trees": [ /* optional interactive Ward Cascade / Bedside trees per SM */ ]
       }
     ],
     "questions": [
       {
         "qid": "turrit_...",
         "unit_id": "U1",
         "sm_id": "SM-01",
         "institute": "marrow",
         "stem": "...",
         "options": [{"label": "a", "text": "..."}],
         "correct": "c",
         "explanation_html": "...",
         "topic_hint": "...",
         "media_hashes": ["<sha256>"],
         "flags": { "negative_stem": false, "superlative": true, "has_image": false }
       }
     ],
     "media_manifest": {
       "tier2_images": [ { "sha256": "...", "url": "...", "local_path": "media/<sha256>.webp", "bytes": 42100 } ],
       "tier3_streams": [ { "unit_id": "U1", "title": "...", "type": "hls|audio", "url": "...", "bytes": 0 } ]
     }
   }
   ```

3. **IndexedDB / OPFS Storage & Module Pack Manager Tiers 1/2/3**:
   - **Storage abstraction (`app/js/storage.js`)**:
     - Primary: **OPFS** (`navigator.storage.getDirectory()`) for binary/pack blobs (`packs/<slug>.pack.json`, `media/<sha256>`) + **IndexedDB (`medatlas_os_v1`)** for structured indexes (`installed_packs`, `search_index`, `fsrs_cards`, `review_logs`, `trap_stats`), with **automatic IndexedDB fallback** if OPFS is unavailable (e.g., non-secure context or older WebView).
   - **Pack Manager UI & API (`app/js/pack_manager.js`)**:
     - **Tier 1 (Text + SVG + Canonical MCQs)**: `installTier1(slug)` fetches `.pack.json` (or `.pack.json.gz`), verifies structure & SHA-256 (if provided in catalog), writes to OPFS/IDB, indexes submodules/pearls/traps/MCQs for offline global search, persists install state across page reload. `removeTier1(slug)` purges Tier 1 + cascades or warns on Tier 2/3.
     - **Tier 2 (Clinical Image Pack)**: `installTier2(slug)` caches images listed in `media_manifest.tier2_images` into Cache Storage / OPFS `media/<sha256>`. When Tier 2 is NOT installed (or offline without cache hit), any question with `flags.has_image === true` or `media_hashes.length > 0` MUST render with class `.q.noimg` so `medatlas_design_system.css:340` displays `[figure offline — load Image Pack or reason from stem]`.
     - **Tier 3 (HLS Video / Bilingual Audio)**: `pinTier3(slug, unitId)` / `streamTier3(...)` — streams online via URL or pins audio/media segment into Cache Storage/OPFS for offline playback, with explicit byte-size badge and remove button.

---

### R3 — Exact `modules/` CSS Parity, 4 Modes & FSRS v5

1. **CSS Parity & Zero "Pillar" Jargon**:
   - Reuse `ui/medatlas_design_system.css` in `app/css/medatlas_design_system.css`.
   - Add explicit Rapid toggle rule: `.rapid-mode .visual-only { display: none !important; }` and `.rapid-mode .box.core .box-header` / `.box.pyq` / `.box.pearl` / `.box.mnemonic` label shortening (`Core`, `Traps`, `Pearl`, `Mnemonic`) matching `Pillar1_Structural_Metabolic_RAPID.html`.
   - Zero visible "Pillar" / "7-Pillar" text anywhere in `app/` HTML, JS, or compiled packs.

2. **4 Modes Contract**:
   - **Mode 1 — Dark Unified Subject Map (`#0a0a14`, `.map-surface`)**:
     - Hero stats (6 counters from `subject_map.stats`), jewel-tone System Unit cards (`.ucard` clickable → opens Mode 2 filtered to that Unit), Interactive Constellation Graph (R4), Cross-Unit Discrimination Table (`<table>` with `.pill`), Integration Case Chains (`.chain` → `.steps` → `.step`), Intervention Touch Matrix (`.rx` → `.rxc` → `.touch` `.pill`s), CBME Competencies Table, 30-Second Speed Reference (`.speed` → `.spc`), and Subject Operating Rules (`.speed` → `.spc`).
   - **Mode 2 — Full Visual Study (`#F8F9FA` + sticky `#12121f` `#sidebar`)**:
     - Unit switcher + scrollspy (`IntersectionObserver`) over `#sm01..#smNN` + `#selftest`.
     - Renders all 7 semantic callout boxes (`.box.{core,bridge,pyq,food,pearl,mnemonic,rx}`), `.flow`/`.flow-step.*`/`.flow-arrow`, `.kv`/`.k`, `.legacy`, `.scenario`/`.answer`, `.xref`, interactive decision trees (R4), and full `#selftest` quiz (`Reveal all`, `Hide`, `Reset`, live `#qscore`, `.q.noimg` fallback).
   - **Mode 3 — Rapid Revision (~32% Density)**:
     - Instant 1-click toggle switching `.rapid-mode` on Mode 2 (or dedicated view tab) that hides `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref`, `.decision-tree-box`, and `#selftest` (via `.visual-only`), achieving **~30–40% word ratio** (reference: **31.9%**).
   - **Mode 4 — Mastery & Trap Lab (`#view-analytics`, `.map-surface`)**:
     - **FSRS v5 Engine (`app/js/fsrs.js`)**: Implements FSRS v5 card state `{ stability, difficulty, elapsed_days, scheduled_days, reps, lapses, state: 'New'|'Learning'|'Review'|'Relearning', due, last_review }` and 4-grade rating (`1: Again`, `2: Hard`, `3: Good`, `4: Easy`) using standard FSRS v5 19-parameter defaults (`w[0..18]`, target retention `0.90`). Answering MCQs in `#selftest` or Mini-Drills updates the Sub-Module & QID FSRS records in IndexedDB/localStorage.
     - **Mastery Heatmap**: Dynamically computed from installed subjects & `SM-XX` FSRS retrievability/accuracy (`--` when unreviewed, color-coded `#922B21` <60%, `#D4AC0D` 60–79%, `#1E8449` 80–89%, `#117A65` ≥90%); clicking a cell opens a review drill for that Sub-Module.
     - **Trap Radar & Confusion-Pair Drill Builder**: Computes accuracy on `flags.negative_stem` ("EXCEPT / FALSE / LEAST LIKELY") and `flags.superlative` ("MOST COMMON / BEST") vs baseline, lists confusion pairs from `discrimination_edges`, and launches a filtered mini-quiz sprint.

---

### R4 — Interactive Visual Maps, Discrimination Graphs, Clinical Decision Trees & Global Search

1. **Interactive SVG Concept Constellation & PYQ Discrimination Graph (`app/js/graph.js`)**:
   - Data-driven from `subject_map.graph_nodes`, `subject_map.graph_edges`, `subject_map.cross_unit_discriminations`, and linked `questions`.
   - **Capabilities**:
     - **Zoom & Pan**: Mouse wheel / +/- buttons / Reset view + pointer drag panning manipulating SVG `viewBox` (or inner `<g transform="translate(x,y) scale(k)">`).
     - **Filters**: `All Edges`, `High-Yield (pyq_count >= threshold)`, `Fatal Contraindications` (matched by edge kind/tag/rule), plus node/unit highlight on hover/click.
     - **Clickable Edges & Live Discrimination Inspector**: Clicking any `.edge-hit` (or node) highlights the active edge, updates `#edgeInspector` with:
       - PYQ hit badge & concept pair title,
       - `why_link_matters` / differential summary table (Concept A vs Concept B),
       - Actionable **"Launch Linked MCQ Mini-Drill (N Qs)"** button that renders the matching `qids` / unit questions right inside the inspector or jumps to an inline drill modal with live grading + FSRS update.
     - Note on schema enrichment: `subject_map_output.schema.json` `graph_edges` currently requires `source, target, concept_pair, why_link_matters, pyq_count`; optionally attach `kind` (`"high"|"contra"|"interaction"`), `differential_rows`, and `qids` (or resolve `qids` by joining `submodule.discrimination_edges` and `questions`).

2. **Interactive Bedside Clinical Decision Trees (`app/js/decision_tree.js`)**:
   - Embedded inside Sub-Modules (`.decision-tree-box.visual-only`) — supports multi-step branching ward cascades (`nodes: { [nodeId]: { prompt, vitals?, choices: [{ label, next_id, is_optimal, feedback }] } }`), progress breadcrumbs, trap explanation on wrong branch, and "Restart Cascade" button.

3. **Global Instant Search (`app/js/search.js`)**:
   - Bound to `.os-search` input with debounced instant results dropdown/overlay (`Ctrl+K` / `/` shortcut + click-outside close):
     - **Offline tier**: Searches all installed packs in IndexedDB/memory across `submodules` (title, essence, tables, pyq_traps, clinical_pearl, mnemonic), `subject_map.speed_reference_cards`, and `questions` (stem + options + explanation).
     - **Optional FTS5 API tier**: If served alongside a local Python FTS5 search endpoint (e.g., `/api/search?q=...`), merges/queries `build/medatlas_raw.sqlite` FTS5 results when packs aren't installed locally, and falls back silently to installed-pack offline search when disconnected.
     - Clicking a search result navigates directly to the matching Subject → Mode → Sub-Module `#smXX` or opens the matched Question.

---

## 5. Verification Method

Once R2, R3, and R4 are implemented in `app/` and Pilot Packs exist in `build/packs/` + `app/packs/`, verify independently via:

1. **Static & Schema Compliance Check**:
   - Validate every `app/packs/*.pack.json` against `schemas/subject_map_output.schema.json` and `schemas/submodule_output.schema.json`.
   - Assert zero occurrences of `"7-pillar"` / `"Pillar "` in visible text across `app/` and `app/packs/`.
   - Compute Visual vs Rapid visible word counts on rendered Sub-Modules and confirm ratio is ~`0.30–0.40` (target `~0.32`).
2. **Local HTTP & PWA Asset Check (Port `8080` or `5173`, never `45157`/`45158`)**:
   - Start `python3 -m http.server 8080 --bind 127.0.0.1 --directory app` (or custom Python server with `/api/search` FTS5 endpoint).
   - Verify with `curl -fsS`: `index.html` (200), `manifest.webmanifest` (valid JSON, `start_url`, `icons`), `sw.js` (200), `css/medatlas_design_system.css` (200), `packs/catalog.json` (200), and pilot `.pack.json` (200).
3. **Node `v26.13.1` Headless Logic & DOM Verification Harness**:
   - Run a Node test script (`node tests/verify_pwa.mjs` or similar) using a lightweight DOM + `localStorage`/`IndexedDB`/`Cache` mock (no npm required) to verify:
     - All ES modules parse and execute with zero uncaught errors;
     - Switching all 4 views (`map`, `visual`, `rapid`, `analytics`) updates DOM state properly;
     - Toggling `visual` ↔ `rapid` hides `.visual-only` blocks and reduces visible words to ~32%;
     - Clicking a `graph_edges` item updates `#edgeInspector` and loads linked `qids` mini-drill;
     - Decision tree advances/catches trap branches;
     - `fsrs.js` updates stability/difficulty/due across `Again/Hard/Good/Easy` and persists state;
     - `pack_manager.js` installs, verifies across simulated reload, and removes a real Pilot `.pack.json`;
     - `search.js` returns matching pearls/questions for watermark-free queries (e.g., `"Massachusetts"` or pharmacology queries).
4. **Invalidation Conditions**:
   - Any uncaught JS syntax/runtime error, missing `manifest.webmanifest` / `sw.js` 404, Rapid word ratio >45%, broken edge-to-question lookup, or visible "7-Pillar" string invalidates acceptance.
