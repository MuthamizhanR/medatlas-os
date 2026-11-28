# Dispatch Assignment: worker_m3_1_gen3 (M3: pwa_offline_core)

Working Directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m3_1_gen3`
Parent Orchestrator: `c21eded1-d300-4f29-b4b4-f944fa9f0531`
Original Request: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md`
Project Scope: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
Survey Reference: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_survey_2_gen3/handoff.md`


## 2026-11-27T16:35:03Z
Worker M3 gen3 (`teamwork_preview_worker_m3_1_gen3`) for Milestone M3 (`pwa_offline_core`).
Strict write ownership: `app/manifest.webmanifest`, `app/sw.js`, `app/icons/*`, `app/js/storage.js`, `app/js/pack_manager.js`, `scripts/serve_pwa.py`.
Required tasks:
1. Verify/finalize `app/icons/*`, `app/manifest.webmanifest`, `app/sw.js`.
2. Create `app/js/storage.js` exporting `MedAtlasStorage` (OPFS + IDB `medatlas_os_v1` + localStorage/memory fallback).
3. Create `app/js/pack_manager.js` exporting `PackManager` (Tier 1/2/3 install, SHA-256 verify, remove, `renderPackModal`).
4. Create `scripts/serve_pwa.py` (127.0.0.1, `--port` default 8080, reject 45157/45158, explicit MIME types, `/api/search` FTS5).
5. Verify syntax (`node --check`, `python3 -m py_compile`, JSON parse) and smoke-test `serve_pwa.py` on `127.0.0.1:8080`.
