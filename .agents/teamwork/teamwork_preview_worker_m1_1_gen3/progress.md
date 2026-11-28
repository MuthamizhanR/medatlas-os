# Progress — worker_m1_1_gen3 (M1: etl_worker_pipeline)
Last visited: 2026-11-27T16:45:45Z

## Completed Steps
- Hardened `scripts/turrit_etl.py` (all 177 files default ingestion, entity decode before watermark strip, `<script>`/`<style>`/`on*=`/`javascript:` sanitization, improved `FLATTENED_TABLE_RE`, `try/except raw_decode`, anchored `ARCH_B_IFRAME_RE`, full `.apkg` extraction + `[sound:...]`/image registration, full 64-char SHA-256 `stem_hash` & `media_hash`, Marrow override FTS5 delete + `canonical_q_uid` re-point, `emit_worker_batches` `batch_size=15` + 3 tiers + idempotent `ON CONFLICT` + `attempts`/`last_error`).
- Hardened `scripts/worker_orchestrator.py` (pure-stdlib JSON Schema Draft 2020-12 validator for `submodule_output`, `subject_map_output`, and Tier-1 `processed_items`; `WORKER_API_ENDPOINT` normalization; `ThreadPoolExecutor` concurrency; exponential backoff retries; markdown fence stripping; schema-repair prompt loop; `--retry-errors`; `compile-pack` & `build-catalog` + `.visual-only` / `.q.noimg` HTML compilation without "7-Pillar" jargon).
- Verified `worker_orchestrator.py` unit + mock HTTP repair loop tests pass (`calls=2`).
- Updated `scripts/README.md`.

## Current Step
- Waiting for full 177-file ETL run (`task-71`: `python3 scripts/turrit_etl.py --emit-batches --batch-size 15`) to complete, then running SQLite + `compile-pack` verification queries.
