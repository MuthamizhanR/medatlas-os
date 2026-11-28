# DISPATCH — teamwork_preview_explorer_overhaul_2
Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_2`
Read `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md` first.
Scope: Read-only exploration of `config/subjects_registry.json`, `schemas/*.schema.json`, `prompts/*`, `/storage/emulated/0/5_6073660905659310645/modules/` editorial reference, and SQLite subject/topic distributions to design the canonical medical curriculum taxonomy across all 19 subjects + 3 vaults. Write findings to `handoff.md` in your working directory.

## 2026-11-28T14:10:57Z
Sender: ddbe74de-ad9c-4141-b70c-d518f8e7bb1a
Task:
1. Read `config/subjects_registry.json`, `schemas/submodule_output.schema.json`, `schemas/subject_map_output.schema.json`, and `prompts/*` in `/data/user/0/com.agy/files/medatlas_engine`.
2. Inspect `/storage/emulated/0/5_6073660905659310645/modules/` (list files and inspect 2-3 representative modules) to extract exact editorial standards.
3. Run a targeted read-only Python query on `build/medatlas_raw.sqlite` to inspect question counts per `subject_code`, top `topic_hint` values per subject (including the 3 vaults), and `institute` breakdown; identify why `cross_link_all_subjects.py` produced raw test/batch filenames as Units/Sub-Modules.
4. Check schema requirements and `scripts/worker_orchestrator.py` validators (`validate_submodule_payload` and `validate_subject_map_payload`).
5. Design a recommended canonical medical curriculum structure (Units & Sub-Modules + keyword/topic mapping strategy) for all 19 subjects + 3 vaults.
6. Update `progress.md` and write `handoff.md` in working directory; send completion message via `send_message`.
