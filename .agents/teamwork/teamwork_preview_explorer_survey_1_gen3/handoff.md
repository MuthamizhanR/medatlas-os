# Survey Explorer 1 (gen3) — Handoff Report

**Core Summary:** Python stdlib (`sqlite3`) is available while `jsonschema`, `bs4`, `lxml`, `aiohttp`, and `httpx` are absent; `WORKER_API_ENDPOINT` is unset and all 5 probed localhost ports (`11434`, `1234`, `8000`, `8081`, `8888`) are closed; `build/` contains only an empty `worker_outputs/` directory. Both `scripts/turrit_etl.py` and `scripts/worker_orchestrator.py` have concrete functional, schema, and resilience gaps against R1, R5, and the Acceptance Criteria (detailed below).

---

## 1. Observation

### A. Environment, Packages, Endpoint Probe & Workspace State
- **Python package probe** (`python -c ...` in `/data/user/0/com.agy/files/medatlas_engine`):
  - `PACKAGES: {'jsonschema': False, 'bs4': False, 'lxml': False, 'sqlite3': True, 'aiohttp': False, 'httpx': False}`
  - `WORKER_API_ENDPOINT: None`
  - Relevant `ENV`: only `ANTIGRAVITY_AGENTAPI_EXE = '/data/user/0/com.agy/files/runtime/bin/libloader.so'`
  - **Localhost port probe** (`127.0.0.1`, 1.0s timeout):
    - `PORT 11434: CLOSED (111)`
    - `PORT 1234: CLOSED (111)`
    - `PORT 8000: CLOSED (111)`
    - `PORT 8081: CLOSED (111)`
    - `PORT 8888: CLOSED (111)`
- **`build/` directory listing** (`/data/user/0/com.agy/files/medatlas_engine/build`):
  - Contains only `worker_outputs/` (directory). No `medatlas_raw.sqlite`, no `batches/`, no `packs/`.
- **Turrit corpus inventory** (`/storage/emulated/0/Download/Turrit`):
  - `TOTAL FILES: 178` — `{'': 1, '.html': 176, '.apkg': 1}`.
  - `NON-HTML: ['.nomedia', 'osmosis_step1_step2.apkg']`.
  - Exact Marrow duplicate filenames present: `marrow_qb(1).html`, `marrow_qb(2).html`, `marrow_qb(3).html`.
  - DAMS `(1)` filenames present: `DAMS_Online_Test_Series_GT_SWT__With_videos_solution(1).html`, `dams_DQB_-_GOAT_with_video_solutions(1).html`.
  - Archetype probe across all 176 `.html` files: `SRCDOC_OUTSIDE_96K: []`, `NEITHER_A_NOR_B: []` (every `.html` file has either `srcdoc=` in the first 96,000 bytes or matches Archetype A `TESTS_LIST`).

### B. Concrete Gaps & Bugs in `scripts/turrit_etl.py`
1. **Default `--filter *.html` skips `osmosis_step1_step2.apkg` (and `--filter *` ingests `.nomedia`)**:
   - `turrit_etl.py:600`: `ap.add_argument("--filter", default="*.html", ...)`
   - `turrit_etl.py:608`: `candidates = sorted(turrit_path.glob(args.filter))`
   - `turrit_etl.py:339-350`: Only `.apkg` suffix triggers `C_ANKI_APKG`; anything else enters HTML ingestion, so `--filter "*"` would insert `.nomedia` into `source_files` as `A_TESTS_LIST`.
2. **FTS5 index desync & dangling `canonical_q_uid` on Marrow priority override**:
   - `turrit_etl.py:608`: `sorted(...)` processes uppercase files (`CEREB ...`, `DAMS_...`, `DQB ...`, weight 85–86) *before* lowercase `marrow_qb.html` (weight 100).
   - `turrit_etl.py:398-402`: When `weight > prev_w`, `questions` updates `prev_uid` to `is_canonical = 0, canonical_q_uid = q_uid`, **but never deletes `prev_uid` from `questions_fts` (`lines 481-485`)**, nor updates earlier duplicates pointing to `prev_uid`.
3. **Watermark / entity / HTML sanitization gaps**:
   - `turrit_etl.py:73-77`: `strip_watermarks()` strips `ZW_WATERMARK_RE` (`[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]`) and `\xa0`, but does not decode HTML numeric/named entities (e.g., `&#8203;`, `&zwnj;`, `&nbsp;`) inside JSON stem/explanation HTML fields.
   - `turrit_etl.py:428`: `explanation_html` is stored without stripping `<script>`, `<style>`, or inline event handlers (`onload`/`onclick`), and `FLATTENED_TABLE_RE` (`lines 61-64`) misses `<table>` blocks lacking `<thead>` as well as flattened tables not starting with `Feature|Parameter|Characteristic|Type A|Vs.|Versus`.
4. **Archetype A & B parser hazards**:
   - `turrit_etl.py:48-50` (`ARCH_B_IFRAME_RE`): `<div[^>]+id=["']([^"']+)["'][^>]*>.*?<iframe[^>]+srcdoc=["'](.*?)["']` with `re.S` will match an earlier outer `<div id="...">` wrapper all the way across to `<iframe srcdoc="...">`, binding the wrong `div_id` and failing `nav_titles.get(div_id)` (`line 264`).
   - `turrit_etl.py:234`: `extract_archetype_a` calls `dec.raw_decode(txt, start)` without `try/except json.JSONDecodeError` (unlike `extract_archetype_b` at `line 260-263`).
   - `turrit_etl.py:228`: `filepath.read_text(...)` loads entire ~200 MiB files into memory at once.
5. **Anki `.apkg` extraction limitations (`extract_apkg_notes`, `turrit_etl.py:268-302`)**:
   - `LIMIT 50000` (`line 282`) caps extraction; `collection.anki21b` is not handled; `[sound:...]` / Anki media manifest entries are not registered in `media_assets`; `options` is a single synthetic `"Recall Flashcard Target"`.
6. **SHA-256 truncation & `media_assets` conflict handling**:
   - `turrit_etl.py:83` (`stem_hash`) and `turrit_etl.py:310` (`mhash`) truncate SHA-256 to `[:24]` (96 bits) instead of full 64-char SHA-256.
   - `turrit_etl.py:311-318`: `register_media` uses `ON CONFLICT(media_hash)` (ignoring `url` conflict edge cases and non-canonical question filtering), and drops relative image paths (`line 308`).
7. **Institute weight & subject inference discrepancies**:
   - `turrit_etl.py:86-112`: `classify_institute` hardcodes weights (`marrow_pyq` = 100, `marrow` = 100) rather than reading `config/subjects_registry.json`'s `institute_weights` (which lacks `marrow_pyq`, `cerebellum_ed`, `cerebellum_qb` exact splits).
   - `turrit_etl.py:115-125`: `infer_subject` returns the first keyword match in `subjects_registry.json` order (e.g., `"anatomy"` precedes `"ophthalmology"`), and defaults unmatched tests to `"GT_MOCK"`.
8. **`emit_worker_batches` & `worker_jobs` bugs (`turrit_etl.py:508-575`)**:
   - Signature default `batch_size: int = 25` (`line 509`) disagrees with CLI `--batch-size` default `15` (`line 602`).
   - `INSERT OR REPLACE INTO worker_jobs` (`line 566`) overwrites existing `DONE`/`ERROR` statuses and `output_path` on re-run, breaking idempotency/resume.
   - Only emits `("flash-3.8", "gpt-oss-120b")` (`line 562`) — **never registers `gemini-neon-hydrogen` jobs**.
   - Groups by `unit_slug = raw topic_hint[:48]` (`line 527`) without token-budget splitting or `unit_id`/`sm_id` job headers required by `prompts/tier2_gpt_oss_120b_submodule_writer.md:7`.

### C. Concrete Gaps & Bugs in `scripts/worker_orchestrator.py`
1. **Incomplete Schema Validation (`validate_submodule_payload`, `worker_orchestrator.py:32-61`, `408-411`)**:
   - Does not load or validate against `schemas/submodule_output.schema.json` or `schemas/subject_map_output.schema.json`.
   - `REQUIRED_SUBMODULE_KEYS` (`lines 32-44`) only checks **11 of 17** required keys — missing `cbme_codes`, `intro_paragraphs`, `clinical_bridge`, `food_for_thought`, `cross_references`, `discrimination_edges`.
   - No nested field/type/enum checks (`sm_id` regex `^SM-[0-9]{2}$`, `tone` enum, `pyq_traps` item keys, `mnemonic`, `clinical_scenario`, `discrimination_edges`).
   - **Zero validation** for `flash-3.8` (`processed_items`) or `gemini-neon-hydrogen` (`subject_map_output.schema.json`).
2. **No Concurrency, Retry, Backoff, Fence-Stripping, or Schema-Failure Auto-Repair (`dispatch_pending_jobs`, `worker_orchestrator.py:64-98`, `366-428`)**:
   - Strictly sequential synchronous `urllib.request.urlopen()` loop (`lines 394-426`) — no `ThreadPoolExecutor` / async concurrency.
   - `call_openai_compatible_worker` (`line 97`) runs `json.loads(content)` directly with no markdown fence stripping (` ```json ... ``` `) and no HTTP/timeout retry with exponential backoff.
   - On `validate_submodule_payload` failure (`lines 409-411`), immediately marks job `'ERROR'` with no repair prompt round-trip.
   - `worker_jobs` schema lacks `attempts` and `last_error` tracking.
3. **Incomplete Resume & Tier Wiring (`worker_orchestrator.py:372`, `398-407`, `439`)**:
   - Only selects `WHERE status = 'PENDING'` — no `--retry-errors` flag, no `'RUNNING'` claim/recovery, no skip-if-valid-file-exists check.
   - Sends raw `.jsonl` `batch_path` to `gpt-oss-120b` without `unit_id`/`sm_id` header or Tier-1 table-repair merge.
   - Has no Tier-3 input aggregator (compiling Sub-Module summaries + `discrimination_edges` per Subject for `gemini-neon-hydrogen`).
   - `--endpoint` defaults to `http://127.0.0.1:8000/v1/chat/completions` (`line 439`) without normalizing base URLs (e.g., if user sets `WORKER_API_ENDPOINT=http://127.0.0.1:11434`).
4. **Missing Subject Unified Map Renderer & Full Subject Pack Compiler (`worker_orchestrator.py:100-363`, `445-466`)**:
   - Only `compile-sample` exists (`line 445`) for a single pre-assembled `{unit_meta, submodules, questions}` JSON.
   - No `render_unified_map_html()` for `subject_map_output.schema.json` (`*_Unified_Map.html`).
   - No `compile-subject` / `compile-pack` command pulling canonical MCQs + `media_assets` from `build/medatlas_raw.sqlite`, generating `.pack.json` / `.pack.json.gz` + `.manifest.json` (Tier 1/2/3) into both `build/packs/` and `app/packs/`.
   - `render_unit_module_html()` does not tag `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`, `.xref` with `.visual-only` (needed for instant in-page Visual ↔ Rapid toggle verification in Acceptance Criteria) and does not emit `.q.noimg` offline fallback markers on figure-based MCQs.

---

## 2. Logic Chain
1. From the package/port/env probe, no external LLM endpoint (`WORKER_API_ENDPOINT` or localhost `11434`/`1234`/`8000`/`8081`/`8888`) is reachable and `jsonschema`/`bs4`/`lxml`/`aiohttp`/`httpx` are not installed. Therefore, all ETL hardening, JSON schema validation (pure-Python validator), orchestrator concurrency/retry/repair (`concurrent.futures.ThreadPoolExecutor` + `urllib.request`), and pilot Subject compilation (Pharmacology, Anatomy, General Medicine) must rely strictly on Python stdlib (plus subagent/direct synthesis for pilot packs per R5).
2. From inspecting `turrit_etl.py` against `/storage/emulated/0/Download/Turrit`, running the existing script unmodified violates R1 and the Acceptance Criteria because: (a) `--filter *.html` misses `osmosis_step1_step2.apkg`, (b) uppercase `CEREB`/`DQB` files are ingested before `marrow_qb.html` and remain orphaned in `questions_fts` after Marrow overrides `is_canonical`, and (c) `ARCH_B_IFRAME_RE` and unguarded `raw_decode` risk wrong test titles or mid-run crashes.
3. From inspecting `worker_orchestrator.py` against R5 and `schemas/*.json`, the orchestrator currently cannot enforce full schema compliance, cannot retry or self-repair failed worker outputs, cannot dispatch concurrently, and cannot compile complete Subject Packs + Unified Maps for `build/packs/` and `app/packs/`.

---

## 3. Caveats
- Did not inspect `ui/medatlas_design_system.css` or `ui/medatlas_app_shell.html` in detail (out of scope for this 2-minute ETL/orchestrator survey).
- Did not inspect the internal SQLite schema of `osmosis_step1_step2.apkg` (`collection.anki2` vs `collection.anki21` vs `collection.anki21b`) or test `ARCH_B_IFRAME_RE` directly on `cereb_mock_combined.html` to confirm whether outer `<div id=...>` wrappers exist in all 157 Archetype B files.
- `README.md` in `medatlas_engine/` is currently accurate for existing dirs except `build/` is undocumented.

---

## 4. Conclusion
1. **Local Environment Readiness**: No worker API endpoint is running locally and `WORKER_API_ENDPOINT` is unset; stdlib-only Python (`sqlite3`, `concurrent.futures`, `urllib.request`, `zlib`/`gzip`, `json`) must be used unless packages are installed via `pip`/`pkg`.
2. **Priority Fixes Before Running Full 177-File ETL (R1)**:
   - Include `.apkg` by default (skip `.nomedia`), wrap `extract_archetype_a` `raw_decode` in `try/except`, anchor `ARCH_B_IFRAME_RE` tightly to `<div[^>]+id=...>\s*<iframe` (or parse `<button onclick="showTest(...)">` + `<iframe srcdoc=...>` pairings safely), and add `DELETE FROM questions_fts WHERE q_uid = ?` + `canonical_q_uid` re-pointing when a higher-weight Marrow stem overrides an earlier duplicate.
   - Normalize entities before watermark stripping, use full 64-char SHA-256 for `media_hash`/`stem_hash`, fix `emit_worker_batches` to preserve `DONE` jobs (`ON CONFLICT DO UPDATE` only when needed or skip `DONE`), align default `batch_size=15`, and add `gemini-neon-hydrogen` job registration.
3. **Priority Fixes for Orchestrator & Pilot Packs (R5)**:
   - Replace partial `validate_submodule_payload()` with a stdlib JSON Schema validator covering all 17 `submodule_output.schema.json` fields, `subject_map_output.schema.json`, and Tier-1 output.
   - Add `ThreadPoolExecutor` concurrency, exponential-backoff retries, fence stripping, schema-repair prompt loop, and `--retry-errors` resume to `dispatch_pending_jobs`.
   - Implement Subject Pack compilation (`build/packs/` + `app/packs/`) attaching canonical Turrit MCQs + SHA-256 media manifests + `.visual-only` / `.q.noimg` classes, and synthesize the 3 Pilot Subjects (Pharmacology, Anatomy, General Medicine) directly/via lightweight subagents since no `WORKER_API_ENDPOINT` is up.

---

## 5. Verification Method
- Re-run environment probe:
  ```bash
  python3 -c "import sqlite3, os, socket; print('ENDPOINT:', os.environ.get('WORKER_API_ENDPOINT'))"
  ```
- Inspect referenced defects directly in:
  - `/data/user/0/com.agy/files/medatlas_engine/scripts/turrit_etl.py` (lines 48–50, 73–77, 234, 310, 398–405, 481–485, 509, 562–566, 600–608)
  - `/data/user/0/com.agy/files/medatlas_engine/scripts/worker_orchestrator.py` (lines 32–61, 64–98, 100–363, 366–428, 439–466)
- After future fixes are applied, verify R1 Acceptance Criteria on `build/medatlas_raw.sqlite`:
  - `SELECT COUNT(*) FROM source_files;` == `174` (177 total minus 3 `marrow_qb(1-3).html` exact dupes; includes `osmosis_step1_step2.apkg`, excludes `.nomedia`).
  - `SELECT COUNT(*) FROM questions WHERE stem_text GLOB '*[' || char(0x200b) || '-' || char(0x200f) || char(0xfeff) || ']*';` == `0`.
  - `SELECT COUNT(*) FROM questions_fts f LEFT JOIN questions q ON f.q_uid = q.q_uid WHERE q.is_canonical IS NULL OR q.is_canonical = 0;` == `0`.
