# DISPATCH — teamwork_preview_worker_m2_overhaul
Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m2_overhaul`
Milestone: `M_OVERHAUL_2` (`frontend_pwa_server_overhaul`)
Read first:
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md`
- `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
- `/data/user/0/com.agy/files/.gemini/config/skills/turrit-medatlas-pipeline/SKILL.md`
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_overhaul_3/handoff.md`
Write ownership: `scripts/serve_pwa.py`, `app/sw.js`, `app/js/*.js`, `app/index.html`, `app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md`.

## 2026-11-28T14:21:14Z

Parent conversation ID: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
Milestone: `M_OVERHAUL_2` (`frontend_pwa_server_overhaul`) in `/data/user/0/com.agy/files/medatlas_engine`.

Requirements:
1. `scripts/serve_pwa.py`:
   - Iterative `html.unescape()` + tag stripping in `strip_html_tags()`
   - Word-boundary trimming (`trim_clean`) instead of mid-word `[:180]` slicing
   - `Cache-Control: no-cache` for `/js/*`, `/css/*`, `/index.html`, `/packs/catalog.json`, `/sw.js` (keeping `/api/*` as `no-store`)
   - Reuse thread-local/persistent read-only SQLite connection
   - Bind strictly to `127.0.0.1:8080` (rejecting `45157` & `45158`)
2. `app/sw.js`:
   - Bump `SHELL_CACHE`, `PACK_CACHE`, `MEDIA_CACHE` from `-v1` to `-v2`
   - Exclude `/api/*` from `cacheFirst` (`SHELL_CACHE`)
   - `networkFirstWithCache` for shell assets (`/`, `/index.html`, `/js/*.js`, `/css/*.css`, `/packs/catalog.json`)
3. `app/js/app.js` & `app/js/pack_manager.js`:
   - `escapeHtml()` in `app.js` `#subjectPicker` `<option>` text
   - SHA-256 comparison (`installedMeta.sha256` vs `catalogEntry.sha256`) on startup / `loadSelectedPack()` / `refreshCatalogAndPicker()` to auto-refresh stale packs
4. Frontend Sanitization, OPFS Image Rendering & Clean Text (`storage.js`, `study_view.js`, `graph.js`, `analytics_view.js`, `decision_tree.js`, `map_view.js`, `search.js`):
   - Export shared `sanitizeRichHtml(rawHtml)` helper
   - Apply `sanitizeRichHtml()` everywhere `explanation_html` or `consequence_html` is inserted into DOM
   - Fix `study_view.js` Tier 2 OPFS `File`/`Blob` image rendering (`URL.createObjectURL`)
   - Fix `study_view.js` `stem_preview` word-boundary trim
   - Fix `storage.js` `stripHtml()` offline search helper to fully decode entities
   - Update `map_view.js` empty-state copy
5. Documentation Sync (`app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md`)
