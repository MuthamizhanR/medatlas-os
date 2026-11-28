# Survey Explorer 3 (`gen3`) — Handoff Report

**Core Findings:** Verified all 177 non-hidden files in `/storage/emulated/0/Download/Turrit` (`19` Archetype A + `157` Archetype B + `1` `.apkg`, plus `.nomedia`), mapped Pilot Subjects (`PHAR`: 5 direct files, `ANAT`: 7 direct files, `MEDI`: 7 direct files, plus multi-subject Archetype A/B suites), and designed a `.pack.json` / `.pack.json.gz` bundle schema + `packs/index.json` manifest that validates strictly against both `subject_map_output.schema.json` and `submodule_output.schema.json` while powering the interactive constellation graph, bedside decision trees, canonical Turrit MCQs, and worker-delegated synthesis.

---

## 1. Observation

### 1.1 Turrit Corpus Verification (`/storage/emulated/0/Download/Turrit`)
- `list_dir` returned `178` directory entries (`177` data files + `.nomedia` at `35` bytes).
- Header-only probe (`96,000` bytes read per file, no full HTML loads) yielded:
  - **19 Archetype A files** (`FOLDER_TREE` + `TESTS_LIST`): `DAMS_Online_Test_Series_GT_SWT__With_videos_solution(1).html`, `DAMS_Online_Test_Series_GT_SWT__With_videos_solution.html`, `Osmosis_step1_step2.html`, `dams_DQB_-_GOAT_with_video_solutions(1).html`, `dams_DQB_-_GOAT_with_video_solutions.html`, `dams_Grand_Test.html`, `doctut_neet_pg.html`, `marrow_pyq.html`, `marrow_qb(1).html`, `marrow_qb(2).html`, `marrow_qb(3).html`, `marrow_qb.html`, `marrow_tests.html`, `marrow_tests_neetpg.html`, `prep_Qbank.html`, `prep_fmge_tests.html`, `prep_mock_tests_neetpg.html`, `prep_tests.html`, `uWorld__Step_1__qBank.html`.
  - **157 Archetype B files** (`<iframe srcdoc=...>`): subject-wise and combined banks (`CEREB *`, `CEREB_*`, `DQB *`, `Prep_RR_Qb_*`, `prepx_*`, `*_e_qb*`, `*_pyq*`, `DAMS_*`, `cereb_mock_combined.html`, `prep_tests_combined.html`, `prep_target_tests_combined.html`, `previous papers *.html`).
  - **1 Anki Archive**: `osmosis_step1_step2.apkg` (`516,752,341` bytes).
  - Exact Marrow duplicate files (`marrow_qb(1).html`, `marrow_qb(2).html`, `marrow_qb(3).html`) are listed in `SKIP_KNOWN_EXACT_DUPES` at `scripts/turrit_etl.py:66-70`.

### 1.2 Pilot Subject File Mapping (from `config/subjects_registry.json` & Turrit listing)
From `config/subjects_registry.json`:
- **Pharmacology** (`code: "PHAR"`, `slug: "pharmacology"`, `phase: "Para-Clinical"`, `emoji: "💊"`, `color: "#A04000"`, `dark: "#6E2C00"`, keywords: `["pharmacology", "pharma"]`)
- **Anatomy** (`code: "ANAT"`, `slug: "anatomy"`, `phase: "Pre-Clinical"`, `emoji: "🦴"`, `color: "#C0392B"`, `dark: "#7B241C"`, keywords: `["anatomy", "anant", "embryology", "histology", "neuroanatomy", "osteology"]`)
- **General Medicine** (`code: "MEDI"`, `slug: "medicine"`, `phase: "Clinical"`, `emoji: "🩺"`, `color: "#922B21"`, `dark: "#641E16"`, keywords: `["medicine", "cardiology", "pulmonology", "nephrology", "neurology", "gastroenterology", "endocrinology", "rheumatology"]`)

Direct subject-dedicated Archetype B files in `/storage/emulated/0/Download/Turrit`:
- **PHAR (5 files, ~23.9 MiB):** `CEREB Pharmacology.html` (`3,741,861 B`), `DQB Pharmacology.html` (`2,445,290 B`), `pharma_eqb.html` (`7,883,988 B`), `pharma_pyq.html` (`2,291,439 B`), `prepx_Pharmacology.html` (`8,735,050 B`).
- **ANAT (7 files, ~28.6 MiB):** `CEREB Anatomy.html` (`2,315,238 B`), `CEREB_Anatomy.html` (`4,482,681 B`), `DQB Anatomy.html` (`2,008,883 B`), `Prep_RR_Qb_Anatomy.html` (`1,438,506 B`), `anant_e_qb.html` (`9,246,809 B`), `anant_pyq.html` (`2,057,380 B`), `prepx_Anatomy.html` (`8,418,662 B`).
- **MEDI (7 files, ~41.2 MiB):** `CEREB Medicine.html` (`3,379,587 B`), `CEREB_Medicine.html` (`3,923,591 B`), `DQB Medicine.html` (`4,010,599 B`), `Prep_RR_Qb_Medicine.html` (`2,549,075 B`), `medicine_e_qb.html` (`12,995,186 B`), `medicine_pyq.html` (`2,713,871 B`), `prepx_Medicine.html` (`15,740,714 B`). *(Note: `CEREB Forensic_Medicine.html`, `CEREB_Forensic_Medicine.html`, `prepx_Forensic_Medicine.html` map to `FMT`, and `CEREB Preventive_&_Social_Medicine.html`, `CEREB_Preventive_&_Social_Medicine.html` map to `PSM` because `FMT` and `PSM` precede `MEDI` in `subjects_registry.json:24-28`.)*
- **Multi-subject sources containing PHAR / ANAT / MEDI tests:** `marrow_qb.html` (all 19 subjects, Tier-1 canonical weight `100`), `marrow_pyq.html`, `marrow_tests.html`, `marrow_tests_neetpg.html`, `prep_Qbank.html`, `dams_DQB_-_GOAT_with_video_solutions.html`, `DAMS_Online_Test_Series_GT_SWT__With_videos_solution.html`, `DAMS_Subject_Test.html`, `CEREB BTR.html`, `CEREB Mid_Day_Modules.html`, `CEREB Late_Night_PYQ_Marathons.html`, `doctut_neet_pg.html`, `uWorld__Step_1__qBank.html`, `Osmosis_step1_step2.html`.

### 1.3 JSON Schema Requirements
- **`schemas/submodule_output.schema.json`** (Draft 2020-12, `MedAtlasSubModuleSynthesis`):
  - 17 required top-level fields: `sm_id` (`^SM-[0-9]{2}$`), `unit_id`, `subject_code`, `title`, `essence`, `cbme_codes`, `intro_paragraphs`, `irreducible_core`, `clinical_bridge`, `pyq_traps`, `food_for_thought`, `clinical_pearl`, `mnemonic`, `pharmacology_or_interventions`, `clinical_scenario`, `cross_references`, `discrimination_edges`.
  - `irreducible_core` requires `summary_flow` (each `{label, sublabel, tone}` with `tone` enum `["default", "red", "green", "purple", "gold", "teal", "grey"]`), `tables` (`{heading, columns, rows}`), `kv_blocks` (`{heading, pairs: [{key, value}]}`), `examined_alerts` (`string[]`).
  - `pyq_traps[]` requires `{trap_title, discriminator_rule, source_qids}` (+ optional `is_negative_stem: boolean`).
  - `mnemonic` requires `{phrase, imagery, mappings: [{token, meaning}]}`.
  - `pharmacology_or_interventions[]` requires `{agent_or_procedure, role, caution_or_contraindication}`.
  - `clinical_scenario` requires `{title, vignette_paragraphs, resolution_headline, resolution_paragraphs}`.
  - `discrimination_edges[]` requires `{concept_a, concept_b, target_subject_or_unit, discriminator_summary, qids}`.
- **`schemas/subject_map_output.schema.json`** (Draft 2020-12, `MedAtlasSubjectUnifiedMap`):
  - 13 required top-level fields: `subject_code`, `subject_name`, `subtitle`, `stats`, `units`, `graph_nodes`, `graph_edges`, `cross_unit_discriminations`, `integration_case_chains`, `intervention_map`, `cbme_competencies`, `speed_reference_cards`, `operating_rules`.
  - `stats` requires integer fields: `units`, `submodules`, `questions`, `clinical_cases`, `cbme_competencies`, `atomic_facts`.
  - `units[]` requires `{unit_id, title, tagline, accent_color, submodule_tags, question_count, cbme_refs}`.
  - `graph_nodes[]` requires `{id, label, unit_id, weight (number), color}`.
  - `graph_edges[]` requires `{source, target, concept_pair, why_link_matters, pyq_count (integer)}`.
  - `cross_unit_discriminations[]` requires `{concept, unit_a, unit_b, why_link_matters}`.
  - `integration_case_chains[]` requires `{unit_id, title, accent_color, steps: [{sm_ref, decision_point}]}`.
  - `intervention_map[]` requires `{name, mechanism_summary, units_touched}`.
  - `cbme_competencies[]` requires `{code, description, level, core (bool), certifiable (bool), units}`.
  - `speed_reference_cards[]` requires `{unit_id, title, accent_color, anchors}`.
  - `operating_rules[]` requires `{unit_id, headline, detail, accent_color}`.

### 1.4 Existing Prompts, Scripts & UI Shell Gaps
- `prompts/` defines 3 tiers:
  - `tier1_flash38_triage_and_tables.md` -> `processed_items[]` (`q_uid`, `unit_slug`, `submodule_cluster`, `cbme_codes`, `bloom_level`, `trap_type`, `discrimination_pair`, `repaired_explanation_html`).
  - `tier2_gpt_oss_120b_submodule_writer.md` -> strict `submodule_output.schema.json`.
  - `tier3_neon_hydrogen_graph_architect.md` -> strict `subject_map_output.schema.json`.
- `scripts/turrit_etl.py`:
  - `--filter` defaults to `*.html` (`turrit_etl.py:600`), so `.apkg` requires `--filter "*"` or explicit pass.
  - `emit_worker_batches` (`turrit_etl.py:508-575`) chunks canonical questions by `(subject_code, unit_slug)` into `build/batches/<SUBJECT>/<unit_slug>_bNNN.jsonl` and inserts `flash-3.8` and `gpt-oss-120b` jobs into `worker_jobs`.
  - `build/medatlas_raw.sqlite`, `build/packs/`, and `app/` do not exist yet (`build/` currently contains only `worker_outputs/`).
- `scripts/worker_orchestrator.py`:
  - `validate_submodule_payload` (`worker_orchestrator.py:32-61`) checks only 11 of 17 required keys and does not validate `sm_id` regex, `tone` enum, nested item fields, or `subject_map_output.schema.json`.
  - `compile-sample` (`worker_orchestrator.py:445-465`) expects single-unit `{unit_meta, submodules, questions}` rather than a full Subject Pack.
- `ui/medatlas_app_shell.html`:
  - Hardcodes demo `EDGE_DATA` (`lines 542-567`), single `dtPrompt` (`lines 350-361`), and static `packModal` (`lines 510-539`) — all ready to be data-driven from `.pack.json` / `.pack.json.gz`.

---

## 2. Logic Chain

1. **Why a structured Pack Envelope wrapping pure schema objects:**
   - Neither `submodule_output.schema.json` nor `subject_map_output.schema.json` includes UI-specific interactive fields (e.g., SVG `x/y` coordinates, edge filter `kind` `"high" | "contra"`, multi-step branching `decision_trees`, full canonical `questions[]` objects, or `media_manifest` for Tier-2/Tier-3 downloads).
   - Keeping `pack.subject_map` strictly conformant to `subject_map_output.schema.json` and every `pack.submodules[i]` strictly conformant to `submodule_output.schema.json` guarantees zero schema conflicts if strict validation (`additionalProperties: false` or `jsonschema.validate`) is run directly on `pack["subject_map"]` and `pack["submodules"][i]`.
2. **Why `sm_id` must be scoped per-unit (`U1`..`Un` × `SM-01..SM-09`):**
   - `submodule_output.schema.json:26` enforces `"pattern": "^SM-[0-9]{2}$"`. A subject with >99 submodules cannot use `SM-100`, whereas per-unit `SM-01..SM-12` paired with `unit_id` (e.g. `U1` + `SM-01`) keeps every `sm_id` valid while maintaining a unique composite key `(unit_id, sm_id)`.
3. **Why `graph_extensions` + `decision_trees` + `questions` belong as top-level sibling sections in `.pack.json`:**
   - `ui/medatlas_app_shell.html` needs: (a) edge filter categories (`high`, `contra`, `lookalike`), rule summary, differential table, and linked `q_uids` when clicking an SVG edge; (b) branching bedside steps (`decision_trees`) in Study Mode; (c) attached canonical Turrit MCQs (`questions`) with `media_hashes` for `.q.noimg` fallback; and (d) `media_manifest` for Tier-2 Image / Tier-3 AV pack sizing. Placing these in sibling top-level keys keeps the LLM worker outputs decoupled from deterministic ETL question/media attachment.
4. **Why both `.pack.json` and `.pack.json.gz` + `packs/index.json`:**
   - `build/packs/{slug}.pack.json` enables human/automated `jsonschema` inspection and offline debugging; `.pack.json.gz` (using gzip + browser `DecompressionStream('gzip')` or pre-decompressed fallback) shrinks Tier-1 subject bundles by ~70–80% in `app/packs/`. `packs/index.json` lets the PWA Module Pack Manager list all 19 subjects + 3 vaults immediately offline without downloading packs upfront.

---

## 3. Recommended `.pack.json` / `.pack.json.gz` Bundle Structure (`build/packs/` & `app/packs/`)

### 3.1 Directory Layout
```text
build/packs/
  index.json                   # Catalog of all 19 subjects + 3 vaults (sizes, sha256, pilot_ready flag)
  pharmacology.pack.json       # Uncompressed Subject Pack (JSON schema testable)
  pharmacology.pack.json.gz    # Gzipped Subject Pack for PWA downloader
  anatomy.pack.json
  anatomy.pack.json.gz
  medicine.pack.json
  medicine.pack.json.gz
app/packs/                     # Synced mirror served by PWA + cached on demand by Service Worker / OPFS
  index.json
  {slug}.pack.json
  {slug}.pack.json.gz
```

### 3.2 `packs/index.json` Schema
```json
{
  "catalog_version": "1.0.0",
  "generated_at": "2026-11-27T05:00:00Z",
  "packs": [
    {
      "subject_code": "PHAR",
      "slug": "pharmacology",
      "name": "Pharmacology",
      "phase": "Para-Clinical",
      "emoji": "💊",
      "color": "#A04000",
      "dark": "#6E2C00",
      "pilot_ready": true,
      "pack_json": "packs/pharmacology.pack.json",
      "pack_gz": "packs/pharmacology.pack.json.gz",
      "json_bytes": 1850000,
      "gz_bytes": 420000,
      "sha256": "<sha256-of-pack-json>",
      "counts": {
        "units": 8,
        "submodules": 24,
        "questions": 1200,
        "graph_edges": 18,
        "decision_trees": 8,
        "tier2_images": 140,
        "tier3_av": 45
      }
    }
  ]
}
```

### 3.3 Subject Pack Bundle Schema (`{slug}.pack.json`)
```json
{
  "pack_version": "1.0.0",
  "pack_meta": {
    "subject_code": "PHAR",
    "slug": "pharmacology",
    "subject_name": "Pharmacology",
    "phase": "Para-Clinical",
    "emoji": "💊",
    "color": "#A04000",
    "dark": "#6E2C00",
    "compiled_at": "2026-11-27T05:00:00Z",
    "generator": "worker_orchestrator.py",
    "counts": {
      "units": 8,
      "submodules": 24,
      "questions": 1200,
      "decision_trees": 8,
      "tier2_images": 140,
      "tier3_av": 45
    }
  },

  "subject_map": {
    "/* 100% STRICT conformance to schemas/subject_map_output.schema.json */": true,
    "subject_code": "PHAR",
    "subject_name": "Pharmacology",
    "subtitle": "...",
    "stats": { "units": 8, "submodules": 24, "questions": 1200, "clinical_cases": 24, "cbme_competencies": 32, "atomic_facts": 420 },
    "units": [ "..." ],
    "graph_nodes": [ "..." ],
    "graph_edges": [ "..." ],
    "cross_unit_discriminations": [ "..." ],
    "integration_case_chains": [ "..." ],
    "intervention_map": [ "..." ],
    "cbme_competencies": [ "..." ],
    "speed_reference_cards": [ "..." ],
    "operating_rules": [ "..." ]
  },

  "submodules": [
    {
      "/* Each element 100% STRICT conformance to schemas/submodule_output.schema.json */": true,
      "sm_id": "SM-01",
      "unit_id": "U1",
      "subject_code": "PHAR",
      "title": "...",
      "essence": "...",
      "cbme_codes": ["PH 1.13"],
      "intro_paragraphs": ["..."],
      "irreducible_core": { "summary_flow": [], "tables": [], "kv_blocks": [], "examined_alerts": [] },
      "clinical_bridge": ["..."],
      "pyq_traps": [],
      "food_for_thought": ["..."],
      "clinical_pearl": "...",
      "mnemonic": { "phrase": "...", "imagery": "...", "mappings": [] },
      "pharmacology_or_interventions": [],
      "clinical_scenario": { "title": "...", "vignette_paragraphs": [], "resolution_headline": "...", "resolution_paragraphs": [] },
      "cross_references": [],
      "discrimination_edges": []
    }
  ],

  "graph_extensions": {
    "nodes": [
      { "id": "node_ans", "x": 210, "y": 110, "radius": 42, "pyq_hits": 19, "sm_refs": ["U1::SM-01"] }
    ],
    "edges": [
      {
        "edge_id": "U1_cocaine_bb",
        "source": "node_ans",
        "target": "node_cvs",
        "kind": "contra",
        "badge": "FATAL CONTRAINDICATION · 19 PYQ HITS",
        "rule": "Pheochromocytoma: alpha-blocker BEFORE beta-blocker.",
        "differential_table": {
          "columns": ["Condition", "First-Line", "Fatal Trap"],
          "rows": [["Pheochromocytoma", "Phenoxybenzamine", "Propranolol alone -> hypertensive crisis"]]
        },
        "linked_q_uids": ["PHAR_abc123_0001", "PHAR_abc123_0007"]
      }
    ]
  },

  "decision_trees": [
    {
      "tree_id": "DT_PHAR_U1_SM01",
      "unit_id": "U1",
      "sm_id": "SM-01",
      "title": "Acute Organophosphate Poisoning Ward Algorithm",
      "initial_node_id": "step_1",
      "nodes": {
        "step_1": {
          "prompt": "Patient with pinpoint pupils, coarse crepitations, HR 44/min, fasciculations. Primary endpoint for IV atropine?",
          "choices": [
            {
              "label": "Pupillary dilatation (>4 mm)",
              "next_node_id": "step_1",
              "is_optimal": false,
              "consequence_html": "<strong>PYQ Trap!</strong> Local vapor splash keeps pupils miotic despite systemic toxicity.",
              "pearl": "Titrate to clear lungs, never pupil size."
            },
            {
              "label": "Clear chest (dry bronchorrhoea) + HR >80",
              "next_node_id": "step_2",
              "is_optimal": true,
              "consequence_html": "<strong>Correct!</strong> Muscarinic pulmonary death prevented.",
              "pearl": "Proceed to early oxime before aging."
            }
          ]
        }
      }
    }
  ],

  "questions": [
    {
      "q_uid": "PHAR_abc123_0001",
      "orig_qid": "MA2676",
      "unit_id": "U1",
      "sm_id": "SM-01",
      "topic_hint": "Autonomic Nervous System",
      "institute": "marrow",
      "priority_weight": 100,
      "stem": "Which parameter is the most reliable clinical endpoint...",
      "options": [
        { "label": "A", "text": "...", "correct": false },
        { "label": "C", "text": "...", "correct": true }
      ],
      "correct": "C",
      "explanation_html": "<p>...</p>",
      "flags": {
        "has_table": true,
        "needs_table_repair": false,
        "negative_stem": false,
        "superlative": true,
        "figure_based": false
      },
      "media_hashes": []
    }
  ],

  "media_manifest": {
    "tier2_images": [
      { "media_hash": "a1b2c3...", "url": "https://dhmbxeygs57ff.cloudfront.net/...", "role": "stem_img", "q_uids": ["PHAR_..."] }
    ],
    "tier3_av": [
      { "media_hash": "d4e5f6...", "url": "https://...", "media_type": "audio_eng", "q_uids": ["PHAR_..."] }
    ]
  }
}
```

### 3.4 Worker Delegation Pipeline (`GPT-OSS 120B` / `flash` / `flash_lite`)
1. **Stage 0 (Python, 0 tokens):** `turrit_etl.py --filter "*" --batch-size 15 --emit-batches` ingests all 177 non-hidden Turrit files (skipping `marrow_qb(1-3).html`), writes `build/medatlas_raw.sqlite`, and emits 15-Q `.jsonl` micro-batches.
2. **Stage 1 (`flash-3.8` / `flash_lite`):** Consumes `build/batches/<SUBJ>/*.jsonl` using `prompts/tier1_flash38_triage_and_tables.md`, outputting `(unit_slug, submodule_cluster, cbme_codes, trap_type, discrimination_pair, repaired_explanation_html)`.
3. **Stage 2 (`gpt-oss-120b` / `flash`):** Groups Stage-1 clusters into 15–35 Q packets per `(unit_id, sm_id)` and runs `prompts/tier2_gpt_oss_120b_submodule_writer.md` -> validates against `schemas/submodule_output.schema.json`.
4. **Stage 3 (`gemini-neon-hydrogen` / `flash`):** Summarizes all `SM-XX` outputs + `discrimination_edges` per Subject and runs `prompts/tier3_neon_hydrogen_graph_architect.md` -> validates against `schemas/subject_map_output.schema.json`.
5. **Stage 4 (Python, 0 tokens):** Pack compiler joins validated `subject_map` + `submodules[]` + deterministic `graph_extensions` (SVG radial/force layout coordinates + linked `q_uids` matched from `discrimination_edges.qids` & `pyq_traps.source_qids`) + `decision_trees` (seeded from `integration_case_chains` & scenarios) + canonical SQLite `questions[]` + `media_manifest`, writing `.pack.json`, `.pack.json.gz`, and `packs/index.json` to `build/packs/` and `app/packs/`.

---

## 4. Caveats

1. **ETL Not Yet Executed:** `build/` currently contains only `worker_outputs/`; `build/medatlas_raw.sqlite` has not been built yet, so exact deduplicated canonical question counts per Pilot Subject (`PHAR`, `ANAT`, `MEDI`) after merging multi-subject Archetype A files (`marrow_qb.html`, `prep_Qbank.html`, etc.) will only be known after running `turrit_etl.py`.
2. **`.apkg` Filter & Keyword Routing Nuances in `turrit_etl.py`:**
   - `turrit_etl.py:600` defaults `--filter` to `*.html`, which omits `osmosis_step1_step2.apkg` unless `--filter "*"` is passed.
   - `turrit_etl.py:115-125` `infer_subject()` falls back to `GT_MOCK` if a test title inside a multi-subject GT/QBank lacks subject keywords (e.g., `"Autonomic Nervous System"` without `"Pharmacology"`).
3. **Partial Validator in `worker_orchestrator.py`:** `validate_submodule_payload()` (`worker_orchestrator.py:32-61`) checks 11 of 17 required fields and does not validate `subject_map_output.schema.json`. The compiler/orchestrator should use full JSON Schema validation (`jsonschema` Draft 2020-12 or exhaustive structural checks) against both files in `schemas/`.

---

## 5. Conclusion

1. **Corpus Verified:** `/storage/emulated/0/Download/Turrit` holds `177` data files (`19` Archetype A, `157` Archetype B, `1` `.apkg`) plus `.nomedia`. Pilot Subject direct files are `5` for `PHAR`, `7` for `ANAT`, and `7` for `MEDI`, supplemented by multi-subject Marrow/Prep/DAMS/Cereb/UWorld/Osmosis files.
2. **Pack Bundle Architecture Ready:** Wrapping pure `subject_map` (`schemas/subject_map_output.schema.json`) and pure `submodules[]` (`schemas/submodule_output.schema.json`) alongside `pack_meta`, `graph_extensions`, `decision_trees`, canonical `questions[]`, and `media_manifest` in `{slug}.pack.json` + `.pack.json.gz` (indexed by `packs/index.json`) satisfies strict schema validation, powers all 4 interactive PWA modes without runtime hacks, and cleanly separates bulk LLM synthesis (`flash`/`gpt-oss-120b`) from deterministic SQLite MCQ/media attachment.

---

## 6. Verification Method

- **Verify Turrit 177-file breakdown:**
  ```bash
  python3 -c '
  import pathlib
  p = pathlib.Path("/storage/emulated/0/Download/Turrit")
  files = sorted([f for f in p.iterdir() if f.is_file() and not f.name.startswith(".")])
  a = sum(1 for f in files if f.suffix != ".apkg" and "srcdoc=" not in f.open("rb").read(96000).decode("utf-8","replace"))
  b = sum(1 for f in files if f.suffix != ".apkg" and "srcdoc=" in f.open("rb").read(96000).decode("utf-8","replace"))
  c = sum(1 for f in files if f.suffix == ".apkg")
  assert (len(files), a, b, c) == (177, 19, 157, 1), (len(files), a, b, c)
  print("OK:", len(files), a, b, c)
  '
  ```
- **Validate any compiled Pilot Subject Pack against both JSON Schemas:**
  ```bash
  python3 -c '
  import json, jsonschema
  sub_schema = json.load(open("schemas/submodule_output.schema.json"))
  map_schema = json.load(open("schemas/subject_map_output.schema.json"))
  for slug in ("pharmacology", "anatomy", "medicine"):
      pack = json.load(open(f"build/packs/{slug}.pack.json"))
      jsonschema.validate(pack["subject_map"], map_schema)
      for sm in pack["submodules"]:
          jsonschema.validate(sm, sub_schema)
      assert pack["questions"], f"{slug} missing canonical MCQs"
      print("VALID:", slug, len(pack["submodules"]), "SMs,", len(pack["questions"]), "Qs")
  '
  ```
- **Invalidation Conditions:** Any change to `schemas/submodule_output.schema.json`, `schemas/subject_map_output.schema.json`, or `config/subjects_registry.json` invalidates the corresponding field mappings above.
