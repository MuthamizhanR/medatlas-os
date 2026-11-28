# Handoff Report — Backend Data, ETL, Pack Compiler & LLM Worker Endpoint Audit

**Core Summary:** Every compiled pack in `app/packs/` (`22` packs, `528` Sub-Modules, `3,696` questions) was generated deterministically by `scripts/cross_link_all_subjects.py` (`build/worker_outputs/` is empty) from `build/medatlas_raw.sqlite`, which currently contains **284,629 / 284,629 (100%)** canonical questions carrying Telegram bot spam (`@neet_pg_bot` / `@dams_new_robot`), **55,839** `<40`-char stub explanations (**38,936** recoverable from non-canonical duplicates), double-escaped HTML/entities, raw test-filename `topic_hint` grouping, and an `ORDER BY ... is_negative_stem DESC` bug that actively promotes excluded negative-stem options as positive clinical anchors and Rx interventions. No `GPT-OSS 120B` or local LLM HTTP endpoint is currently reachable (`WORKER_API_ENDPOINT` is unset; localhost LLM ports `11434`/`8000`/`1234` are closed).

---

## 1. Observation

### A. Pipeline State & Scripts Inspected
- `build/worker_outputs/` is an **empty directory** (`list_dir`). All `24,347` rows in `worker_jobs` (`tier='gpt-oss-120b'`) have `status='PENDING'` (`sqlite3` query on `build/medatlas_raw.sqlite`).
- `scripts/turrit_etl.py`:
  - `strip_watermarks()` (lines 98–103) and `sanitize_html()` (lines 106–118) strip `ZW_WATERMARK_RE` (`[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]`), `<script|style|iframe>`, inline `on*` events, and `javascript:` URIs, **but contain zero patterns for Telegram/bot/channel spam** (`@dams_new_robot`, `@neet_pg_bot`, `t.me/...`).
  - `ingest_file()` deduplicates stems by `stem_hash` keeping highest `priority_weight` (`marrow=100`, `pyq_official=95`, `uworld=92`, `prepladder=90`, `osmosis=90`, `cerebellum_ed=86`, `dams=85`, `egurukul=80`, `doctutorials=78`) **without checking explanation length/richness** (lines 662–682).
  - `ingest_file()` populates `questions.topic_hint = t_title` directly from raw test titles (line 747), and `questions_fts` indexes `explanation_plain` without stripping spam (line 765).
  - `stem_plain` (lines 652–654) calls `strip_watermarks(HTML_TAG_RE.sub(" ", stem_no_script))` (single `html.unescape()` pass), leaving double-escaped entities like `&amp;` -> `&amp;` and raw `<`/`>` tags where HTML was entity-encoded.
- `scripts/cross_link_all_subjects.py`:
  - Line 351–359 groups Sub-Modules directly by raw `topic_hint` (`Radiology_INICET_PYQ`, `Radiology Test`, `All India Fmge Grand Test...`).
  - Line 433 queries `ORDER BY priority_weight DESC, has_html_table DESC, is_negative_stem DESC, q_uid ASC` — sorting negative-stem questions (`is_negative_stem = 1`) **first** into `q_batch[0]`.
  - Lines 463–546, 603–635 extract `corr_clean` (from `q_batch[0]` and top rows) without checking `is_neg` or stub explanations, injecting excluded negative-stem options and `@dams_new_robot` into:
    - `irreducible_core.summary_flow` (lines 603–607, sliced to `[:26]`)
    - `irreducible_core.kv_blocks` (lines 470–476, `html.escape(expl_snip)` sliced to `[:220]` and `[:48]`)
    - `pharmacology_or_interventions` (lines 492–499, `agent_or_procedure: corr_clean[:45]`, `role: html.escape(stem_t[:110])`, `caution_or_contraindication: html.escape(expl_snip[:110])`)
    - `clinical_pearl` (line 620: `"In {topic}, anchor immediately on {kv_pairs[0]['key']} — it resolves the majority of lookalike stems."`)
    - `mnemonic` (lines 621–628: `"{code} · {sm_id} ANCHOR TRIAD"`, `<strong>{html.escape(p['key'])}</strong> &mdash; {p['value'][:95]}`)
    - `pyq_traps` (lines 483, 526: `html.escape(stem_t[:140]) &rarr; <mark>html.escape(corr_clean)</mark>`)
    - `irreducible_core.tables` (line 515: `<mark>{p['key']}</mark>` and line 139: `html.escape(c[:140])`)
    - `irreducible_core.examined_alerts` (line 490: `&mdash; <strong>...</strong>`)
  - Lines 161–260 (`build_global_crosslinks`): `EPONYM_RE` (lines 48–51) matches any capitalized stopword before `test|disease|nerve|cells|phenomenon|muscle` (e.g., `The test`, `Which nerve`, `The disease`, `This test`, `These cells`, `1, 2 and 3`, `A and B both`).
- `app/js/study_view.js` & `app/js/map_view.js` vs `scripts/worker_orchestrator.py`:
  - `study_view.js` calls `escapeHtml()` on **all** Sub-Module and Map fields (`tables`, `kv_blocks`, `examined_alerts`, `pharmacology_or_interventions`, `pyq_traps`, `mnemonic`, `clinical_pearl`, `clinical_scenario`, `cross_references`, `stem`, `options`, `topic_hint`), leaving ONLY `q.explanation_html` (line 392) and `decision_tree.js` `consequence_html` (line 89) as raw HTML.
  - Conversely, `worker_orchestrator.py` `render_unit_module_html()` (lines 343, 354, 360, 382, 392, 417) renders those Sub-Module fields as unescaped HTML (matching `prompts/tier2_gpt_oss_120b_submodule_writer.md` line 12, which instructs workers to emit `<mark>` and `<strong>`).

### B. SQLite Corpus Hygiene (`build/medatlas_raw.sqlite`, read-only probe)
- Table counts: `source_files=174`, `tests=14,268`, `questions=703,927` (`284,629` canonical + `419,298` non-canonical dupes), `questions_fts=284,629`, `media_assets=219,845`, `concept_nodes=29,344`, `concept_mcq_links=191,924`, `concept_discrimination_pairs=3,869`, `worker_jobs=24,347`.
- **Zero-width Unicode (`\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff`)**: `0` rows across `stem_text`, `options_json`, `explanation_html`, `topic_hint` in `questions` (`0` in packs).
- **Telegram/bot spam in canonical `questions` (`284,629` rows)**:
  - **284,629 / 284,629 (100.0%)** canonical rows matched spam patterns!
  - `@neet_pg_bot`: **163,762** hits (typically `<p>@neet_pg_bot</p>` or `<br/><br/><a href="http://t.me/Neet_pg_bot" target="_blank">@Neet_pg_bot</a>` — `102` `http://t.me/neet_pg_bot` URLs).
  - `@dams_new_robot`: **120,867** hits (typically `\n<p>@dams_new_robot</p>`).
  - `https://t.me/egurukulnotes`: **2** hits.
  - Note: False-positive `@` hits checked: `@180` in ophthalmology (`-1D sph and -2D@180` astigmatism axis), plus 1x `@severe` / 1x `@annualy` (clinical typos). And `shared by` (84x), `subscribe to` (1x), `telegram group` (1x) in canonical explanations were mostly normal medical prose (`"shared by Pseudomonas exotoxin A"`) followed by trailing `<p>@dams_new_robot</p>`.
  - **`questions_fts`**: `MATCH 'dams_new_robot'` -> **120,867**; `MATCH 'neet_pg_bot'` -> **163,762**; `MATCH 'egurukulnotes'` -> **2**.
- **Stub/empty explanations (`<40` clean chars) & Duplicate handling**:
  - Canonical `<40` clean chars: **55,839 / 284,629 (19.6%)**; Non-canonical `<40` clean chars: **45,228 / 419,298**.
  - Out of those **55,839** canonical stubs, **38,936 (69.7%)** have a non-canonical duplicate sharing the same `stem_hash` with a **rich (`>=40` clean chars) explanation**.
  - Breakdown of canonical `length(explanation_html) < 60` by institute: `dams` = **40,093 / 63,034 (63.6%)**, `pyq_official` = **5,416 / 15,919 (34.0%)**, `cerebellum_ed` = **2,297 / 38,381 (6.0%)**, `cerebellum_qb` = **54 / 7,398**, `marrow` = **3 / 44,526**, `prepladder` / `doctutorials` / `egurukul` / `osmosis` / `marrow_pyq` / `uworld` / `prepladder_rr` = **0**.
- **HTML tags & entities in plaintext SQLite columns**:
  - Canonical `stem_text`: `83` contain `<...>` (mostly clinical `<3 cm` / `>7 cm` comparisons, plus `334` `&amp;`, `232` `&gt;`, `167` `&lt;` from double-escaped `&amp;amp;` e.g. `GT_MOCK_0649ec4b9a58337cf526_0003`: `'jaundice, abdominal distension &amp; weight loss'`).
  - Canonical `options_json`: `527` contain `<...>`, `288` `&gt;`, `145` `&amp;`, `110` `&lt;`.
- **Raw `topic_hint` counts**: `RADI` has `238` distinct `topic_hint` values (`Radiology_INICET_PYQ`, `Radiology Test`, `Radiology Test 1 160`, `Late Night PYQ_PYT Marathon (Radiology-2) - 2025-01-30`), `PHAR` has `469`, `MEDI` has `848`, `ANAT` has `497`, `PYQ_VAULT` has `779` (`All India Fmge Grand Test.  .17Th Nov 2022...`).
- **Noisy `concept_nodes`**: Top nodes by MCQ count include `the_test` (`475` MCQs, `20` subjects), `which_nerve` (`473`), `the_disease` (`460`), `this_test` (`314`), `which_test` (`255`), `1_2_and_3` (`251`), `the_nerve` (`244`), `these_cells` (`236`), `the_muscle` (`201`), `this_phenomenon` (`199`), `the_cells` (`194`), `a_and_b_both`, `a_c_both`.

### C. Compiled Packs Defect Audit (`app/packs/*.pack.json`, 22 packs, 528 SMs, 3,696 Qs)
- **Telegram/bot spam**: **8,325 total hits** across packs:
  - `@dams_new_robot`: **6,100** hits; `@neet_pg_bot`: **2,181** hits; `t.me/neet_pg_bot`: **18** hits; plus **mid-word truncated spam fragments** from `[:N]` slicing: `@neet_pg_` (5), `@nee` (5), `@neet_p` (3), `@dams_new_r` (2), `@neet_pg_b` (2), `@dams_new_` (2), `@neet_pg_bo` (2), `@dams_` (2), `@neet_pg` (2), `@neet` (1), `@dams_new_robo` (1), `@dams_new_rob` (1), `@dams_new` (1), `@dams_n` (1).
  - (1 legitimate match `@180` in `ophthalmology.pack.json` `-1D sph and -2D@180`).
- **Stub explanations (`<40` clean chars) in packs**: **1,297 / 3,696 (35.1%)** questions in `app/packs/*.pack.json` have `<40` clean chars in `explanation_html`.
- **Raw HTML tags in plaintext fields**: `6,041` total (`<mark>` 2,092x in `pyq_traps[].discriminator_rule` and 1,884x in `tables[].rows[][]`; `<strong>` 1,584x in `mnemonic.mappings[].meaning` and 481x in `examined_alerts[]`).
- **HTML entities in plaintext fields**: `>4,700` total (`&rarr;` 2,092x, `&mdash;` 1,584x + 481x, `&#x27;` 386+, `&amp;` 191+, `&quot;` 86+, `&gt;` 113+, `&lt;` 56+).
- **Mechanical template phrases**: **528 / 528 (100%)** Sub-Modules contain all 7 template strings (`ANCHOR TRIAD`, `anchor immediately on`, `resolves the majority of lookalike stems`, `Clinical Stem Clue`, `Primary Discriminator`, `Definitive Anchor`, `Master the primary discriminators`).
- **Negative-stem mis-framings & bad `Rx` / `summary_flow`**:
  - `2,016` `pyq_traps` have `is_negative_stem=True`, and `1,618` `pharmacology_or_interventions` (`Rx`) rows have `?` or `>80`-char question stems in `role`.
  - Verified concrete examples:
    - `radiology.pack.json` `SM-01` (`Radiology_INICET_PYQ`): `summary_flow` chains `'Radiology_INICET_PYQ'` -> `'CT upper limb'` -> `'FNAC should be done to con'`; `rx[0]` is `agent='CT upper limb'`, `role='In RTA case, whole body CT scan will not include which of the below mentioned?'`, `caution='@dams_new_robot'`; `clinical_pearl` says `'anchor immediately on CT upper limb'`.
    - `radiology.pack.json` `SM-02` (`Radiology Test`): promotes `'Pulmonary stenosis'` (excluded from LA enlargement double-density sign) and `'Obesity'` (excluded from CIN risk factors) as anchors, and puts `'Pulmonary stenosis'` in `Rx`.
    - `pharmacology.pack.json` `SM-01`: puts `'Available as FDC'` (not a priority for essential drugs) in `Rx` with `caution='@dams_new_robot'`. `SM-03`: puts `'Paracetamol'` (EXCEPT Phase I reactions) in `Rx` with `caution='@dams_new_robot'`.
    - `exam_pyqs.pack.json` `SM-02`: `'All of the following statements about enzymes are true EXCEPT:'` -> promotes `'Multienzyme complexes greatly reduce the rates'` (false statement!) as `Primary Discriminator`, `Rx`, and `clinical_pearl`.
- **Raw test/batch filenames in Unit / Sub-Module titles**: Found across **22 / 22** packs (`radiology.pack.json`: 26 hits, `exam_pyqs.pack.json`: 30, `grand_tests.pack.json`: 30, `dermatology.pack.json`: 19, `obgyn.pack.json`: 19, `pharmacology.pack.json`: 18, `ophthalmology.pack.json`: 18, `ent.pack.json`: 17, `anatomy.pack.json`: 16, `forensic_medicine.pack.json`: 16, `physiology.pack.json`: 16, `psychiatry.pack.json`: 16, `community_medicine.pack.json`: 15, `microbiology.pack.json`: 15, `biochemistry.pack.json`: 14, `anaesthesia.pack.json`: 13, `medicine.pack.json`: 13, `pathology.pack.json`: 13, `orthopaedics.pack.json`: 12, `pediatrics.pack.json`: 12, `surgery.pack.json`: 16, `usmle_step1_2.pack.json`: 1).
- **Mid-word truncation**: Fixed-length slices (`[:26]`, `[:28]`, `[:34]`, `[:40]`, `[:45]`, `[:48]`, `[:52]`, `[:68]`, `[:90]`, `[:95]`, `[:110]`, `[:140]`, `[:220]`, `[:320]`) produce thousands of broken fragments across packs (e.g., `3,854x` in `related_mcqs[].stem_preview`, `1,958x` in `tables[].rows[][]`, `1,554x` in `kv_blocks[].pairs[].value`, `1,203x` in `rx[].caution_or_contraindication`, `1,038x` in `rx[].role`, `650x` in `summary_flow[].sublabel`, `206x` in `units[].submodule_tags[]`).

### D. LLM Worker Endpoint & Environment Probe
- Environment variables (`WORKER_API_ENDPOINT`, `OPENAI_API_BASE`, `OPENAI_API_KEY`, etc.): **Unset**.
- Localhost TCP probe (excluding reserved ports `45157` & `45158`):
  - `127.0.0.1:8080`: **TCP OPEN** — `GET /api/health -> 200 {"ok": true, "db_ready": true}` (live `scripts/serve_pwa.py`).
  - `127.0.0.1:11434`, `8000`, `1234`, `3000`, `5000`, `5001`, `8001`, `8081`, `8888`, `11435`: **All closed** (`ECONNREFUSED`, `rc=111`).

---

## 2. Logic Chain

1. `scripts/turrit_etl.py` ingested `703,927` raw Qs into `build/medatlas_raw.sqlite` and deduplicated to `284,629` canonical Qs, stripping zero-width chars (`0` left), **but** never stripped Telegram bot promos (`@neet_pg_bot`, `@dams_new_robot`, `t.me/...`) and chose canonical Qs solely by `priority_weight` without preferring rich explanations over `<40`-char stubs. Consequently, **100%** of canonical Qs carry Telegram spam (polluting `questions_fts` too) and **38,936** canonical stubs could be replaced immediately by existing rich duplicates.
2. `scripts/cross_link_all_subjects.py` ran with empty `build/worker_outputs/` and built all 22 packs deterministically. Because it grouped by raw `topic_hint` (`ORDER BY ... is_negative_stem DESC`), pulled stub/spam explanations, injected `<mark>`/`<strong>`/`&rarr;`/`&mdash;`/`html.escape()` into plaintext JSON fields, sliced strings mid-word (`[:N]`), and promoted `q_batch[0]` (frequently a negative stem!) into `summary_flow`, `Rx`, `kv_blocks`, and `clinical_pearl`, every compiled pack exhibits all 5 defect classes simultaneously.
3. Because `app/js/study_view.js` passes almost all non-`explanation_html` fields through `escapeHtml()`, any HTML tag or entity (`<mark>`, `&mdash;`, `&#x27;`) written into JSON renders literally as escaped markup in the PWA UI. (Note: `worker_orchestrator.py` `render_unit_module_html()` expects HTML in some of those fields, so clean plain UTF-8 in JSON + HTML escaping inside `render_unit_module_html()` is the cleanest single source of truth.)
4. Because no `GPT-OSS 120B` HTTP endpoint is reachable on `WORKER_API_ENDPOINT` or localhost, bulk synthesis/overhaul must either run via `teamwork_preview` / `invoke_subagent(..., Model="inherit")` (when UI model is set to `GPT-OSS 120B`, per `HANDOVER_GPTOSS120B.md`) and/or a vastly improved deterministic/curated curriculum classifier & synthesizer in Python.

---

## 3. Caveats

- Only `build/medatlas_raw.sqlite`, `app/packs/*.pack.json`, `scripts/*.py`, `schemas/*.json`, `config/subjects_registry.json`, `prompts/*.md`, and `app/js/*.js` were audited (no source HTML files in `/storage/emulated/0/Download/Turrit` were re-scanned, as `build/medatlas_raw.sqlite` already holds the complete 177-file extraction).
- Port probe checked `127.0.0.1` standard LLM ports only (`11434, 8000, 1234, 3000, 5000, 5001, 8001, 8081, 8888, 11435`); no remote LAN hosts were scanned.
- Frontend CSS/DOM rendering inside Chromium/Playwright was not executed (scoped to Explorer 2).

---

## 4. Conclusion & Actionable Recommendations

1. **Sanitize SQLite in-place (or via fast clean rebuild script on `build/medatlas_raw.sqlite`) before recompiling packs**:
   - Strip `@[a-zA-Z][a-zA-Z0-9_]*bot\b`, `@dams_new_robot`, `<a[^>]*t\.me/[^>]*>.*?</a>`, `(?:https?://)?(?:t\.me|telegram\.me|telegram\.dog)/\S+`, and empty trailing `<p>\s*</p>` / `<br\s*/?>\s*$` across `questions` (`stem_text`, `options_json`, `explanation_html`, `topic_hint`), **preserve clinical `@180` (`@[0-9]+`)**, and rebuild `questions_fts` so FTS5 search never hits bot spam.
   - Promote rich (`>=40` clean chars post-spam-strip) duplicates over stub canonical rows (unlocking **38,936** rich explanations immediately), and iteratively `html.unescape()` double-encoded `&amp;`/`&lt;`/`&gt;` in `stem_text` and `options_json`.
   - Fix `cross_link_all_subjects.py` `EPONYM_RE` / stopword filter so junk like `The test`, `Which nerve`, `1, 2 and 3`, `A and B both` cannot enter `concept_nodes`.
2. **Enforce Plain UTF-8 JSON Contract + Word-Boundary Truncation**:
   - Store clean, unescaped plain UTF-8 (`—`, `→`, `'`, `&`, `<`, `>`) in all JSON fields except `questions[].explanation_html` and `decision_trees[].nodes.*.choices[].consequence_html` (aligning 100% with `app/js/study_view.js` and `app/js/map_view.js`). Update `worker_orchestrator.py` `render_unit_module_html()` to `html.escape()` those plaintext fields if static HTML export is invoked.
   - Replace every `[:N]` slice with a sentence/word-boundary trimmer (`trim_clean()`).
3. **Replace Raw `topic_hint` Grouping with Standard Curriculum Taxonomy + Keyword/Topic Classifier**:
   - Define standard medical curriculum Units & Sub-Modules for all 19 subjects + 3 vaults (e.g. for `RADI`: Physics & Radiation Safety; Chest & Thoracic Imaging; Neuroradiology & Head/Neck Trauma; GI, Hepatobiliary & Renal Imaging; Musculoskeletal & Pediatric Radiology; Contrast Media, Interventional & Nuclear Medicine), and map every MCQ via normalized `topic_hint` + `stem_text`/`explanation` keyword classification.
4. **Fix Negative-Stem Inversion & Mechanical Template Synthesis**:
   - Never sort `is_negative_stem DESC` to seed positive anchors, `summary_flow`, `clinical_pearl`, or `Rx`. Explicitly route negative-stem items into `pyq_traps` framed as **Exclusion / Contraindication Rules** (`is_negative_stem: true`), and only populate `pharmacology_or_interventions` (`Rx`) with genuine drugs/contrast/procedures (omitting `Rx` `[]` when a sub-module is purely diagnostic/anatomical).
   - Synthesize genuine medical `summary_flow`, `tables`, `clinical_pearl`, and `mnemonic` per Sub-Module (using `GPT-OSS 120B` `Model="inherit"` subagents if UI model is set, or curated medical synthesis + rich table extraction from Marrow/PrepLadder/UWorld/Osmosis explanations).

---

## 5. Verification Method

Re-run the read-only verification probes after fixes:
1. **SQLite hygiene check** (`python3 -c "..."` on `build/medatlas_raw.sqlite?mode=ro`):
   - `SELECT COUNT(*) FROM questions WHERE is_canonical=1 AND (explanation_html LIKE '%@dams_new_robot%' OR explanation_html LIKE '%@neet_pg_bot%' OR explanation_html LIKE '%t.me/%')` == `0`.
   - `SELECT COUNT(*) FROM questions_fts WHERE questions_fts MATCH 'dams_new_robot OR neet_pg_bot'` == `0`.
   - Confirm `stem_text` and `options_json` have `0` `&amp;` / `&quot;` double-escaped entities.
2. **All-22-pack zero-tolerance audit** (`python3 -c "..."` over `app/packs/*.pack.json`):
   - `0` Telegram/bot spam hits (excluding `@\d+` clinical axis).
   - `0` raw HTML tags (`<mark>`, `<strong>`, etc.) or HTML entities (`&mdash;`, `&rarr;`, `&amp;`, `&lt;`, `&gt;`, `&#x27;`) in non-HTML fields.
   - `0` mechanical phrases (`ANCHOR TRIAD`, `anchor immediately on`, `resolves the majority of lookalike stems`).
   - `0` raw test/batch filenames (`INICET_PYQ`, `Radiology Test`, `Champion Batch`, `Grand Test`, `Test \d+`, `_`) in `units[].title` or `submodules[].title`.
   - `0` stub (`<40` chars) explanations used in Sub-Module synthesis, and `validate_subject_map_payload` + `validate_submodule_payload` pass with `0` errors across all 22 packs.
3. **Invalidation conditions**: Any change to `app/js/study_view.js` rendering policy (e.g., if `study_view.js` switches to `innerHTML` for `<mark>` tags) or starting a local `GPT-OSS 120B` server on port `8000`/`11434` invalidates the corresponding observation.
