# MedAtlas Engine — Full 19-Subject + 3-Vault Offline Medical Study OS

Offline-first medical study database, cross-subject concept & MCQ graph engine, deterministic HTML/APKG streaming ETL, `GPT-OSS 120B` orchestration suite, and 4-mode Progressive Web App styled identically to `/storage/emulated/0/5_6073660905659310645/modules/` (zero "7-Pillar" framing).

## Directory Map

| Module | Purpose |
| :--- | :--- |
| [`HANDOVER_GPTOSS120B.md`](./HANDOVER_GPTOSS120B.md) | **Master Handover & Wave Schedule** for running `GPT-OSS 120B` (`Model: "inherit"`) subagents across all 19 subjects + 3 vaults and tracking overhaul status. |
| [`app/`](./app/README.md) | Offline-first PWA (`OPFS` + IndexedDB + Service Worker `v2`), Tiers 1–3 Module Pack Downloader with SHA-256 auto-refresh, sanitized rich HTML rendering, Interactive SVG Constellation Graph, Decision Trees, Cross-Linked MCQs, and FSRS v5 Mastery Lab. |
| [`config/`](./config/subjects_registry.json) | Canonical 19-Subject + 3-Vault registry, jewel-tone CSS palettes, and institute priority weights (`Marrow = 100`). |
| [`schemas/`](./schemas/) | Strict Draft 2020-12 JSON Schemas (`submodule_output.schema.json`, `subject_map_output.schema.json`). |
| [`scripts/`](./scripts/README.md) | 177-file streaming ETL (`turrit_etl.py`), Global Cross-Linker & All-22-Packs Builder (`cross_link_all_subjects.py`), `GPT-OSS 120B` dispatcher (`worker_orchestrator.py`), and local PWA/FTS5/Crosslinks server (`serve_pwa.py` with persistent RO SQLite pool & `no-cache` shell headers). |
| [`prompts/`](./prompts/README.md) | System prompts for table reconstruction, Sub-Module synthesis, and Unified Map/Graph synthesis. |
| [`ui/`](./ui/README.md) | Canonical extracted CSS design system (`medatlas_design_system.css`) and standalone UI reference shell. |

## Quickstart Commands

```bash
# 1. Stream all 177 Turrit files (2.88 GiB) into SQLite + FTS5 + 15-Q micro-batches
python3 /data/user/0/com.agy/files/medatlas_engine/scripts/turrit_etl.py --emit-batches --batch-size 15

# 2. Build Global Cross-Subject Concept/MCQ Graph & compile all 22 Subject/Vault Packs
python3 /data/user/0/com.agy/files/medatlas_engine/scripts/cross_link_all_subjects.py

# 3. Serve Offline-First PWA + FTS5 + Crosslinks API on http://127.0.0.1:8080
python3 /data/user/0/com.agy/files/medatlas_engine/scripts/serve_pwa.py --port 8080
```
