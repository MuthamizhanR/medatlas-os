# Handoff Report — Survey Explorer 3 (`teamwork_preview_explorer_overhaul_3`)

**Summary**: Literal `<mark>`, `<strong>`, `&mdash;`, `&rarr;`, `&gt;`, `&lt;`, and `&#x27;` appear in the rendered MedAtlas PWA because `cross_link_all_subjects.py` wrote HTML tags/entities into plaintext `.pack.json` fields while `app/js/*` wraps all plaintext fields in `escapeHtml()` before `innerHTML` insertion (plus `serve_pwa.py`'s `strip_html_tags()` omits `html.unescape()` and 3 packs contain `&amp;gt;`/`&amp;lt;` inside `explanation_html`). Additionally, `app/sw.js` caches JS/packs/API routes (`v1`, `cacheFirst`) and `storage.js`/OPFS lacks auto-invalidation on `catalog.json` checksum changes, meaning users will see stale JS and stale packs unless cache versions are bumped and installed packs are refreshed.

---

## 1. Observation

### A. PWA Server (`scripts/serve_pwa.py`) & Live `127.0.0.1:8080` Status
- **Live endpoints probed at `2026-11-28T14:11:50Z–14:12:03Z`**:
  - `GET http://127.0.0.1:8080/api/health` → `200`, `Content-Type: application/json; charset=utf-8`, `Cache-Control: no-store`, body: `{"ok": true, "db_ready": true}`.
  - `GET http://127.0.0.1:8080/api/search?q=contrast&limit=3` → **first request timed out after 3s** (`TimeoutError('timed out')`); immediate retry succeeded in `0.11s` (`200`, `count: 3`), and `?q=atropine&limit=3` succeeded in `0.40s` (`200`, `count: 3`).
  - `GET http://127.0.0.1:8080/api/crosslinks?concept=C_0001` → `200`, `{"ok": true, "concepts": [], "related_mcqs": []}` (because `concept_nodes` uses slug IDs like `0_001_iu_ml`). `GET http://127.0.0.1:8080/api/crosslinks?q_uid=GT_MOCK_a899a81d58f13d917edd_0289` → `200`, returned `concepts` and `related_mcqs`.
  - `GET http://127.0.0.1:8080/packs/catalog.json` → `200`, `Content-Type: application/json`, `Cache-Control: no-cache`, `catalog_version: "1.0.0"`, `generated_at: "2026-11-27T21:18:31Z"`, 22 `subjects` all with `"pilot_ready": true`.
- **HTML/Entity & Cache-Control behavior in `scripts/serve_pwa.py`**:
  - `strip_html_tags` (`serve_pwa.py:65-68`) runs `re.sub(r"\s+", " ", TAG_RE.sub(" ", text)).strip()` without `html.unescape()`. Used for `/api/search` `stem` & `snippet` (`serve_pwa.py:152-153`) and `/api/crosslinks` `stem` (`serve_pwa.py:270`, also slices mid-word `[:180]`).
  - `end_headers` (`serve_pwa.py:198-202`) sets `Cache-Control: no-cache` **only** on `/sw.js` and `/catalog.json`, not on `/js/*.js`, `/css/*.css`, `/index.html`, or `/packs/*.pack.json[.gz]`.
  - `serve_pwa.py:24` rejects `RESERVED_PORTS = {45157, 45158}` and defaults to `127.0.0.1:8080`.
  - `app/js/` has **zero calls** to `/api/crosslinks` (`grep_search` for `/api/` across `app/` matched only `/api/search` in `search.js:16` and `sw.js:173`).

### B. Service Worker (`app/sw.js`), Manifest (`app/manifest.webmanifest`), & Pack Persistence
- `app/manifest.webmanifest` (`1-26`): valid manifest (`start_url: "./index.html"`, `scope: "./"`, `display: "standalone"`, SVG icons `192`/`512`).
- `app/sw.js`:
  - Cache names (`sw.js:4-7`): `SHELL_CACHE = 'medatlas-shell-v1'`, `PACK_CACHE = 'medatlas-packs-v1'`, `MEDIA_CACHE = 'medatlas-media-v1'`.
  - `PRECACHE_URLS` (`sw.js:9-27`): caches `./`, `./index.html`, `./manifest.webmanifest`, `./css/medatlas_design_system.css`, all 10 `./js/*.js` files, `./packs/catalog.json`, `./icons/*.svg`.
  - Routing (`sw.js:162-212`):
    - `/api/search`: network-only (`handleSearchApi`, offline JSON fallback).
    - `/packs/catalog.json`: `networkFirstWithCache(..., PACK_CACHE)`.
    - `/packs/*.pack.json[.gz]` & `.media.manifest.json`: **`cacheFirst(request, PACK_CACHE)`** (`sw.js:190-193`).
    - All other same-origin `GET` requests (`index.html`, `js/*.js`, `css/*.css`, **plus `/api/health` and `/api/crosslinks`**): **`cacheFirst(request, SHELL_CACHE)`** (`sw.js:195-198`).
- **OPFS / IndexedDB Stale Pack Persistence**:
  - `app/js/app.js:71-121` (`refreshCatalogAndPicker` → `loadSelectedPack`) fetches `catalog.json`, lists `storage.listInstalledPacks()`, and loads `this.storage.getPack(slug)` from OPFS/IndexedDB **without comparing `installedMeta.sha256` against `catalogEntry.sha256`**. Only manual `PackManager.verifyPack(slug)` (`pack_manager.js:493-500`) checks `catEntry.sha256 !== meta.sha256`.

### C. Every DOM Insertion Path Across `app/index.html` and All 10 `app/js/*.js` Modules

| File & Lines | Data Source / Field | DOM Mechanism | Escaping Applied | Observed Defect / Risk |
|---|---|---|---|---|
| `app/index.html:1-56` | Static shell (`#subjectPicker`, `.os-search`, `#view-map`, `#view-study`, `#view-analytics`, `#packModal`) | Static HTML | Static entities | Shell OK; loads `./css/medatlas_design_system.css` & `./js/app.js` |
| `app/js/app.js:67,335,340` | Online badge & install status messages | `.textContent` | Safe | Safe |
| `app/js/app.js:99-108` | `catalog.json` / `installedList`: `s.slug`, `s.emoji`, `s.name`, `status`, `qCount` | `picker.innerHTML` | **NONE** (`escapeHtml` absent in `app.js`) | Unescaped `<option>` interpolation |
| `app/js/map_view.js:31-49` | Empty state: `subjEmoji`, `subjName`, `slug` | `containerEl.innerHTML` | `escapeHtml()` | Copy at line 38 still mentions `(Pharmacology, Anatomy, or General Medicine)` only |
| `app/js/map_view.js:60-189` | `subject_map`: `units[]`, `cross_unit_discriminations[]`, `integration_case_chains[]`, `intervention_map[]`, `cbme_competencies[]`, `speed_reference_cards[]`, `operating_rules[]`, `subject_name`, `subtitle` | `containerEl.innerHTML` | `escapeHtml()` on all text & style attrs | All `subject_map` fields in current 22 packs have `0` HTML tags/entities, so safe if kept plain UTF-8 |
| `app/js/graph.js:418-452` | `subject_map.graph_nodes`, `graph_edges`, `graph_extensions`: `n.id`, `n.unit_id`, `n.label`, `hubTitle`, `e.*` | `svgEl.innerHTML` (SVG `<text>`, attributes) | `escapeHtml()` | `0` tags/entities in current `graph_extensions`; safe if kept plain UTF-8 |
| `app/js/graph.js:381-401` | Edge Inspector: `badgeText`, `edge.concept_pair`, `why_link_matters`, `ruleText`, `differential_table` | `inspectorEl.innerHTML` | `escapeHtml()` | Same as above |
| `app/js/graph.js:306-315` | Graph Mini-Drill: `q.stem`, `o.label`, `o.text`, `uid`, `correct` | `drillContainer.innerHTML` | `escapeHtml()` | Stems/options containing `&gt;`/`&lt;` (8 packs) render literally as `&gt;`/`&lt;` |
| `app/js/graph.js:318` | Graph Mini-Drill: `q.explanation_html` | `drillContainer.innerHTML` | **RAW HTML (none)** | Double-escaped `&amp;gt;`/`&amp;lt;` renders as literal `&gt;`/`&lt;`; relative `<img src="hash.jpg">` 404s; unsanitized HTML |
| `app/js/study_view.js:105-144` | Unit pills, sidebar nav, `cbme_codes`, `intro_paragraphs`, `summary_flow` (`label`, `sublabel`, `tone`) | `containerEl.innerHTML` | `escapeHtml()` | Safe if plain UTF-8 (currently `summary_flow` has mechanical template text, no tags) |
| `app/js/study_view.js:146-154` | `irreducible_core.tables`: `heading`, `columns`, `rows[][]` | `containerEl.innerHTML` | `escapeHtml()` | **BROKEN**: `rows[][]` in packs contain `<mark>...</mark>` & `&gt;`/`&lt;`/`&#x27;` → renders literal `<mark>Omeprazole</mark>` and `Urine sodium &gt;40 mEq/L` |
| `app/js/study_view.js:156-163` | `irreducible_core.kv_blocks`: `heading`, `pairs[].key`, `pairs[].value` | `containerEl.innerHTML` | `escapeHtml()` | **BROKEN**: `pairs[].value` contains `&gt;`, `&#x27;` (e.g., `DeBakey&#x27;s`) → renders literally |
| `app/js/study_view.js:165-167` | `irreducible_core.examined_alerts[]` | `containerEl.innerHTML` | `escapeHtml()` | **BROKEN**: strings contain `&mdash; <strong>...</strong>` → renders literal `&mdash; <strong>Hepatic adenoma</strong>.` |
| `app/js/study_view.js:169-200` | `pharmacology_or_interventions[]`, `clinical_bridge[]` | `containerEl.innerHTML` | `escapeHtml()` | Safe against HTML if data is plain UTF-8 |
| `app/js/study_view.js:202-219` | `pyq_traps[]`: `trap_title`, `discriminator_rule` | `containerEl.innerHTML` | `escapeHtml()` | **BROKEN**: `discriminator_rule` contains `&rarr; <mark>...</mark>` & `&lt;` → renders literal `&rarr; <mark>Pulmonary stenosis</mark>` and `&lt;20` |
| `app/js/study_view.js:221-240` | `food_for_thought[]`, `clinical_pearl` | `containerEl.innerHTML` | `escapeHtml()` | Safe if data is plain UTF-8 |
| `app/js/study_view.js:241-258` | `mnemonic`: `phrase`, `imagery`, `mappings[].token`, `mappings[].meaning` | `containerEl.innerHTML` | `escapeHtml()` | **BROKEN**: `mappings[].meaning` contains `<strong>...</strong> &mdash;` & `&#x27;` → renders literally |
| `app/js/study_view.js:260-277` | `clinical_scenario` (`title`, `vignette_paragraphs`, `resolution_*`), `cross_references` | `containerEl.innerHTML` | `escapeHtml()` | Safe if data is plain UTF-8 |
| `app/js/study_view.js:353-358` | Tier 2 image figure: `asset = await storage.getTier2Asset(h); src = asset?.url` | `<img src="${escapeHtml(src)}">` | `escapeHtml()` | **BUG**: When OPFS is active (`storage.js:763-786, 817-820`), `getTier2Asset()` returns an OPFS `File` object which has **no `.url` property** (`URL.createObjectURL` never called) |
| `app/js/study_view.js:361-387` | Self-Test MCQs: `q.stem`, `o.label`, `o.text`, `q.topic_hint`, `q.institute`, `q.concept_tags`, `q.related_mcqs` | `containerEl.innerHTML` | `escapeHtml()` | Stems/options with `&gt;`/`&lt;` (8 packs) render literally; `related_mcqs` slice at line 379 truncates `stem_preview` at 52 chars (mid-word) |
| `app/js/study_view.js:392` | Self-Test MCQs: `q.explanation_html` | `containerEl.innerHTML` | **RAW HTML (none)** | Double-escaped `&amp;gt;`/`&amp;lt;` renders as `&gt;`/`&lt;`; `<img src="<hash>.jpg">` breaks offline; unsanitized |
| `app/js/study_view.js:506,509` | `#qscore` quiz score | `.textContent` | Safe | Safe |
| `app/js/decision_tree.js:11-29,43,58,65,76,85,97,102` | `tree.title`, `node.vitals`, `node.prompt`, `c.label`, `choice.pearl` | `containerEl.innerHTML` | `escapeHtml()` | Safe if plain UTF-8 |
| `app/js/decision_tree.js:89,115` | `choice.consequence_html \|\| choice.feedback` | `containerEl.innerHTML` | **RAW HTML (none)** | Currently contains `<strong>...</strong>` (and `@dams_new_robot` in `pharmacology`); unsanitized |
| `app/js/analytics_view.js:144-205,287-312` | Heatmap, Trap Radar, Confusion Drills (`cp.*`, `q.stem`, `o.text`) | `containerEl.innerHTML` | `escapeHtml()` | Stems/options with `&gt;`/`&lt;` render literally |
| `app/js/analytics_view.js:315` | Analytics Drill `q.explanation_html` | `containerEl.innerHTML` | **RAW HTML (none)** | Same raw HTML / `&amp;gt;` / `<img src>` issues as `study_view.js:392` |
| `app/js/search.js:95,121-135` | Search dropdown (`payload.query`, `typeLabel`, `loc`, `item.institute`, `item.title`, `item.snippet`) | `dropdownEl.innerHTML` | `escapeHtml()` | Offline results (`storage.js:31-41`) unescape only `&nbsp;,&amp;,&lt;,&gt;` (not `&#x27;,&quot;,&mdash;,&rarr;`). Online `/api/search` results (`serve_pwa.py:65-68`) do **no** HTML unescaping, so `&gt;`/`&lt;`/`&#x27;` render literally |
| `app/js/pack_manager.js:772-842` | `catalog.json` entries & byte counts | `container.innerHTML` | `escapeHtml()` | Safe |
| `app/js/pack_manager.js:868,896,925` | Progress & verify status | `.textContent` | Safe | Safe |
| `app/js/fsrs.js` | Pure math engine (`FSRS_V5`) | None (no DOM) | N/A | N/A |

### D. Pack JSON Audit Across All 22 `app/packs/*.pack.json`
- Python scan of all 22 packs (`168` Qs each = `3,696` pack questions):
  - **`subject_map` & `graph_extensions`**: `0` HTML tag/entity hits across all 22 packs.
  - **`submodules` plaintext fields** (`tables[].rows`, `kv_blocks[].pairs[].value`, `examined_alerts`, `pyq_traps[].discriminator_rule`, `mnemonic.mappings[].meaning`): systematically contain `<mark>`, `<strong>`, `&mdash;`, `&rarr;`, `&gt;`, `&lt;`, `&#x27;` (confirmed in `radiology.pack.json`, `pharmacology.pack.json`, `medicine.pack.json`).
  - **`questions[].stem` with HTML entities**: `anatomy` (2), `medicine` (1), `pathology` (5), `pediatrics` (5), `pharmacology` (1), `surgery` (4).
  - **`questions[].options[].text` with HTML entities**: `medicine` (1), `obgyn` (1), `pharmacology` (2 — e.g. `'Urine sodium &gt;40 mEq/L'`), `physiology` (1).
  - **`questions[].explanation_html` with double-escaped entities (`&amp;lt;` / `&amp;gt;`)**: `pathology` (`PATH_25f8fc077bd50584d65b_0185`, `PATH_25f8fc077bd50584d65b_0212`), `pediatrics` (`PEDI_1552a09ef393edbb43f0_0074`: `'testicular enlargement &amp;gt; 3 mL'`), `surgery` (`SURG_a46d5400116238ca4575_0011`: `'<span>(</span><span>GCS</span><span>)</span><span> </span><span>&amp;lt;</span><span> </span><span>8</span>'`).
  - **`questions[].explanation_html` with relative `<img src="<sha1>.jpg">`**: observed in `PATH_25f8fc077bd50584d65b_0212` and `PEDI_1552a09ef393edbb43f0_0074`.

### E. Documentation (`README.md`) Accuracy Check
- Found 5 `README.md` files: root `README.md`, `app/README.md`, `scripts/README.md`, `prompts/README.md`, `ui/README.md`.
- Verified `ui/medatlas_design_system.css` and `app/css/medatlas_design_system.css` are byte-for-byte identical (`diff -u` empty).
- Verified all 10 `app/js/*` files in `app/README.md`, all 3 prompt files in `prompts/README.md`, and all script CLI flags/subcommands in `scripts/README.md` (`turrit_etl.py --emit-batches --batch-size`, `serve_pwa.py --port`, `worker_orchestrator.py dispatch/compile-sample/compile-pack/build-catalog`) match code.
- **Discrepancies**:
  - Root `README.md` links to `HANDOVER_GPTOSS120B.md` as the master handover, while `HANDOVER_GPTOSS120B.md:16,20` inaccurately claims `"0 remaining watermarks"` and clean compiled packs across all 22 subjects (contradicted by `@dams_new_robot`, HTML tags/entities, and test-filename submodules in `app/packs/*.pack.json`).
  - `PROJECT.md` lists `M2` and `M5` as `PLANNED` and `T_E2E` (`tests/*`) as `IN_PROGRESS`, though no `tests/` directory exists at repo root.
  - `app/README.md` omits `index.html`, `manifest.webmanifest`, and `sw.js` cache-versioning notes.

---

## 2. Logic Chain

1. **Why literal `<mark>`, `<strong>`, `&mdash;`, `&rarr;`, `&lt;`, `&gt;`, `&#x27;` appear in the UI**:
   - In `study_view.js`, `tables` (`:150`), `kv_blocks` (`:159`), `examined_alerts` (`:166`), `pyq_traps` (`:214`), and `mnemonic.mappings` (`:243`) are designed as **plain-text** fields and therefore always passed through `escapeHtml()`.
   - Because `cross_link_all_subjects.py` wrote raw HTML (`<mark>`, `<strong>`) and HTML entities (`&mdash;`, `&rarr;`) into those fields—and copied un-unescaped entities (`&gt;`, `&lt;`, `&#x27;`) from SQLite—`escapeHtml()` turns `<mark>` into `&lt;mark&gt;` and `&rarr;` into `&amp;rarr;`. The browser parses `&lt;` and `&amp;` back once, displaying literal `<mark>`, `<strong>`, `&mdash;`, `&rarr;`, `&gt;`, `&lt;`, `&#x27;`.
   - Meanwhile, in `explanation_html` (inserted via raw `innerHTML` at `study_view.js:392`, `graph.js:318`, `analytics_view.js:315`), double-escaped strings in the source corpus (`&amp;gt;`, `&amp;lt;`) are decoded once by the browser into literal `&gt;` and `&lt;`.
   - In `search.js:125-126`, `/api/search` results go through `escapeHtml()`, while `serve_pwa.py:65-68` strips `<[^>]+>` without calling `html.unescape()`, causing literal `&gt;`/`&lt;`/`&#x27;` in search dropdowns whenever SQLite stems/explanations contain HTML entities.
2. **Why users will see stale JS and stale packs after the overhaul**:
   - `app/sw.js` caches all JS/CSS/HTML in `medatlas-shell-v1` (`cacheFirst`) and all `.pack.json[.gz]` in `medatlas-packs-v1` (`cacheFirst`). Without bumping those cache names in `sw.js`, the Service Worker serves old `v1` files indefinitely even when files on disk change.
   - Furthermore, `app.js:71-121` loads installed packs from OPFS/IndexedDB without checking `installedMeta.sha256 === catalogEntry.sha256`, so previously installed packs stay stale in client storage even if `sw.js` is bumped.

---

## 3. Caveats

- Read-only investigation; no files outside `.agents/teamwork/teamwork_preview_explorer_overhaul_3/` were modified, and no headless browser DOM run was executed (DOM rendering was traced statically across all JS templates and verified against actual `.pack.json` payloads and live HTTP API responses).
- `build/medatlas_raw.sqlite` was probed selectively for schema columns and `concept_nodes` entities; full 284,629-row `explanation_html` scan in SQLite was skipped to avoid slow full-table scans (the 22 compiled `.pack.json` files were scanned exhaustively instead).
- Ports `45157` and `45158` were not touched.

---

## 4. Conclusion & Actionable Recommendations

1. **Data Pipeline (Primary Fix)**:
   - Store **pure unescaped UTF-8 plain text** (call `html.unescape()`, strip all `<mark>`, `<strong>`, etc.) in every plaintext JSON field (`stem`, `options[].text`, `summary_flow`, `tables`, `kv_blocks`, `examined_alerts`, `pyq_traps`, `mnemonic`, `clinical_pearl`, `clinical_scenario`, `subject_map`, `graph_extensions`).
   - Normalize `explanation_html` and `consequence_html` by collapsing double-escaped entities (`&amp;lt;` → `&lt;`, `&amp;gt;` → `&gt;`, `&amp;amp;` → `&amp;`) and sanitizing/rewriting embedded `<img>` tags.
2. **PWA Server (`scripts/serve_pwa.py`)**:
   - Add `html.unescape()` inside `strip_html_tags()` (`serve_pwa.py:65-68`) so `/api/search` and `/api/crosslinks` return clean UTF-8 without HTML entities.
   - Add `Cache-Control: no-cache` for `/js/*`, `/css/*`, `/index.html`, or rely on SW cache bump.
   - Consider keeping a persistent read-only SQLite connection (or thread-local connection) rather than opening a new connection per `/api/search` request to avoid cold open latency.
3. **Frontend (`app/js/*`) & Service Worker (`app/sw.js`)**:
   - Keep `escapeHtml()` on all plaintext fields once JSON is clean UTF-8, and add `escapeHtml()` to `app.js:106` (`#subjectPicker` `<option>` rendering).
   - Add an allowlist HTML sanitizer (e.g. stripping `<script>`, `on*`, `javascript:`, broken `<img>` or mapping local image hashes) before injecting `q.explanation_html` (`study_view.js:392`, `graph.js:318`, `analytics_view.js:315`) and `choice.consequence_html` (`decision_tree.js:89`).
   - Fix `study_view.js:353-358` OPFS Tier 2 image rendering (`File`/`Blob` needs `URL.createObjectURL()` when `asset?.url` is absent).
   - Bump `SHELL_CACHE`, `PACK_CACHE`, `MEDIA_CACHE` in `app/sw.js` (e.g., to `-v2`), exclude `/api/*` from `cacheFirst` (`SHELL_CACHE`), and consider `networkFirstWithCache` (or stale-while-revalidate) for `.js`/`.css`/`.html`.
   - In `app.js` / `pack_manager.js`, compare `installedMeta.sha256` with `catalog.json` `sha256` on startup so updated packs auto-refresh or prompt for update instead of serving stale OPFS/IDB data.
4. **Documentation**:
   - Update `HANDOVER_GPTOSS120B.md` (remove inaccurate `"0 remaining watermarks"` claim until overhaul completes), add `sw.js` & `index.html` notes to `app/README.md`, and keep `scripts/README.md` / `PROJECT.md` aligned after refactoring `cross_link_all_subjects.py`.

---

## 5. Verification Method

To independently verify every observation in this report:
1. **Verify live server & `/api/search` / `/api/crosslinks` entity leakage**:
   ```bash
   curl -s http://127.0.0.1:8080/api/health
   curl -s "http://127.0.0.1:8080/api/search?q=contrast&limit=3"
   curl -s "http://127.0.0.1:8080/api/crosslinks?q_uid=GT_MOCK_a899a81d58f13d917edd_0289"
   curl -sI http://127.0.0.1:8080/packs/catalog.json
   ```
2. **Verify HTML tags/entities in compiled `.pack.json` files**:
   ```bash
   python3 -c "import json, re; d=json.load(open('app/packs/radiology.pack.json')); print(d['submodules'][1]['pyq_traps'][0]); print(d['submodules'][1]['irreducible_core']['examined_alerts'][0])"
   ```
   (Expected pre-overhaul: `&rarr; <mark>Pulmonary stenosis</mark>.` and `&mdash; <strong>Hepatic adenoma</strong>.`)
3. **Verify frontend `escapeHtml()` & `sw.js` inspection**:
   - Inspect `app/js/study_view.js:146-258,352-395`, `app/js/graph.js:306-322`, `app/js/analytics_view.js:303-315`, `app/js/decision_tree.js:80-118`, `app/js/app.js:99-108`, `app/sw.js:4-7,162-212`, `scripts/serve_pwa.py:65-68,198-202`.
4. **Invalidation conditions**:
   - Findings on `.pack.json` contents become invalidated once `cross_link_all_subjects.py` / the pack compiler is updated and all 22 packs in `app/packs/` are rebuilt.
   - `sw.js` cache staleness finding is invalidated once `SHELL_CACHE`/`PACK_CACHE` versions are bumped and `/api/*` is excluded from `cacheFirst`.
