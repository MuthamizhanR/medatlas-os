---
name: turrit-medatlas-pipeline
description: Extract, sanitize, deduplicate, and orchestrate offline-first medical study modules, interactive discrimination graphs, and Visual/Rapid dual-track HTML packs from Turrit QBank HTML/APKG archives (/storage/emulated/0/Download/Turrit) using the MedAtlas engine. Use whenever working on medical QBanks (Marrow, PrepLadder, DAMS/DQB, Cerebellum, UWorld, Osmosis, INI-CET/NEET-PG PYQs) or building editorial medical study UIs.
---

# Turrit QBank & MedAtlas Study Database Skill

## Core Architecture & UI Invariants
1. **Standard Medical Hierarchy Only (No "7-Pillar" Jargon):**
   - Always organize content as `19 Subjects (+ 3 Vaults) -> System Unit -> Sub-Module (SM-01..NN)` per `/data/user/0/com.agy/files/medatlas_engine/config/subjects_registry.json`.
   - Never apply Psychiatry-specific "7-Pillar" framing unless explicitly requested for Psychiatry alone.
2. **Canonical Design System (`medatlas_design_system.css`):**
   - Reuse `/data/user/0/com.agy/files/medatlas_engine/ui/medatlas_design_system.css` (`#0a0a14` dark Unified Map + `#F8F9FA` light editorial study surface with `#12121f` sticky sidebar, `Playfair Display` + `Inter` + `Fira Mono` + `Nunito`, and 7 `.box.{core,bridge,pyq,food,pearl,mnemonic,rx}` callouts).
   - Reference prototype: `/data/user/0/com.agy/files/medatlas_engine/ui/medatlas_app_shell.html`.
   - Maintain single-JSON dual compilation (`submodule_output.schema.json`): `Visual` (100% depth) vs `RAPID` (~32% density stripping `.sm-intro`, `.box.bridge`, `.box.food`, `.scenario`).

## Deterministic Turrit Extraction Rules (`/storage/emulated/0/Download/Turrit`)
1. **Archetype A (`FOLDER_TREE` + `TESTS_LIST`, 19 files):**
   - Match `r"^[ \t]*const\s+TESTS_LIST\s*=\s*\["` (multiline-anchored to avoid matching the `// sets const TESTS_LIST =` comment).
   - Skip verified full-copy duplicates `marrow_qb(1).html`, `marrow_qb(2).html`, `marrow_qb(3).html` (`marrow_qb.html` holds all 829 tests / 16,376 Qs).
2. **Archetype B (`<iframe srcdoc>`, 157 files):**
   - Unescape `srcdoc` and match `r"\bquestions\s*=\s*\[\s*\{"` (bypassing the empty `let questions = [];` stub).
   - Note: `CEREB <Subject>.html` (space = Mission E&D tests) and `CEREB_<Subject>.html` (underscore = Topic QBank) are distinct!
3. **Watermark & Table Hygiene:**
   - Strip invisible anti-scraping watermarks (`[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]`) before FTS5 indexing or LLM ingestion.
   - Strip Telegram/channel/bot spam handles (`@\w*bot\b`, `@dams\w*`, `t\.me/\S+`, `join\s+@\S+`, `downloaded\s+from\s+\S+`) from all stems and explanations, and exclude stub/empty explanations (`<40` clean chars) from study synthesis.
   - Preserve semantic `<table>` HTML and route flattened table text (`needs_table_repair=1`) to `Flash 3.8`.
4. **Content Integrity & Anti-Garbage Invariants (Mandatory Verification Gate):**
   - **No Double-Escaping:** Store clean plaintext (no raw `<mark>`, `<strong>`, `&mdash;`, `&rarr;`, or pre-escaped `&amp;`/`&lt;`) in JSON fields that frontend renderers pass through `escapeHtml()`.
   - **No Mechanical Template Synthesis:** Never synthesize `💊 Rx` tables, `summary_flow` chains, `clinical_pearl`, or `mnemonic` blocks by mechanically slotting raw MCQ stems/options into hardcoded templates. Every study module must contain genuine clinical synthesis (or omit optional sections like `Rx` when not applicable to a topic).
   - **Negative-Stem Awareness:** Never present the correct answer to a `NOT` / `EXCEPT` / `incorrect` stem as a positive clinical anchor or diagnostic rule without explicitly framing it as an exclusion/exception.
   - **Canonical Medical Taxonomy:** Never use raw QBank filenames or test names (`*_INICET_PYQ`, `Radiology Test`, `Grand Test *`, `Champion Batch`) as Unit or Sub-Module titles. Map questions into standard anatomical/systemic medical chapters before synthesis.
5. **Pipeline Commands:**
   - Streaming ETL & `15`-Q micro-batching: `python3 /data/user/0/com.agy/files/medatlas_engine/scripts/turrit_etl.py --emit-batches --batch-size 15`
   - Worker dispatch & pack compilation: `python3 /data/user/0/com.agy/files/medatlas_engine/scripts/worker_orchestrator.py --help`
