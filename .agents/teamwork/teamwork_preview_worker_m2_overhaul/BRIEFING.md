# BRIEFING — 2026-11-28T14:21:35Z

## Mission
Implement Milestone `M_OVERHAUL_2` (`frontend_pwa_server_overhaul`) in `/data/user/0/com.agy/files/medatlas_engine`: overhaul `scripts/serve_pwa.py`, `app/sw.js`, `app/js/*`, and `README.md` / `HANDOVER_GPTOSS120B.md` docs to eliminate HTML/entity leakage, stale SW/OPFS caches, OPFS image bugs, and mid-word truncation.

## 🔒 My Identity
- Archetype: implementer / qa / specialist
- Roles: implementer, qa, specialist
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m2_overhaul`
- Original parent: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Milestone: `M_OVERHAUL_2` (`frontend_pwa_server_overhaul`)

## 🔒 Key Constraints
- Strict write ownership: ONLY modify `scripts/serve_pwa.py`, `app/sw.js`, `app/js/app.js`, `app/js/study_view.js`, `app/js/map_view.js`, `app/js/graph.js`, `app/js/decision_tree.js`, `app/js/analytics_view.js`, `app/js/storage.js`, `app/js/pack_manager.js`, `app/js/search.js`, `app/index.html` (only if needed), `app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md`.
- DO NOT CHEAT: all implementations must be genuine; no dummy/hardcoded outputs.
- Keep `serve_pwa.py` bound strictly to `127.0.0.1:8080` (rejecting `45157` & `45158`).
- Do NOT break concurrently running `serve_pwa.py` (or if restarting cleanly, verify `127.0.0.1:8080/api/health` returns 200).
- M1 is concurrently modifying `build/medatlas_raw.sqlite`.

## Current Parent
- Conversation ID: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a`
- Updated: 2026-11-28T14:21:35Z

## Task Summary
- **What to build**: Hardened PWA server (`serve_pwa.py`), v2 Service Worker (`app/sw.js`), SHA-256 pack auto-refresh (`app.js`/`pack_manager.js`), `sanitizeRichHtml()` + OPFS Blob URL + entity decoding + clean trimming across `app/js/*`, and synced docs (`app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md`).
- **Success criteria**: Syntax checks pass on all modified files, live `serve_pwa.py` verified on `127.0.0.1:8080`, all Explorer 3 defects fixed cleanly.
- **Interface contracts**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md`
- **Code layout**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md` § Overhaul Write Ownership

## Key Decisions Made
- Added `_ReadOnlySQLitePool` (keyed by resolved path + DB/WAL inode/mtime/size) in `scripts/serve_pwa.py` because `ThreadingHTTPServer` spawns per-request threads, so a shared connection pool actually preserves open SQLite connections and page cache across requests.
- Used strict HTML tag regex `<(?:!doctype\b[^>]*|--[\s\S]*?--|/?[a-zA-Z][a-zA-Z0-9:-]*(?:\s+[^>]*)?/?)>` in `serve_pwa.py:strip_html_tags` and `storage.js:stripHtml` so clinical inequalities (`< 20`, `GCS<8`) are preserved after entity unescaping.
- Exported `escapeHtml`, `decodeHtmlEntities`, `trimClean`, `stripHtml`, and `sanitizeRichHtml` from `app/js/storage.js` for consistent use across all views (`study_view.js`, `graph.js`, `analytics_view.js`, `decision_tree.js`, `map_view.js`, `search.js`, `app.js`).
- Replaced `sw.js` `v1` caches with `v2`, routed all `/api/*` network-only with offline JSON fallbacks, and switched shell/pack requests to `networkFirstWithCache`.

## Artifact Index
- `DISPATCH.md` — Assignment log
- `skill_turrit_medatlas_pipeline.md` — Local copy of domain skill
- `progress.md` — Liveness & step progress
- `handoff.md` — Final 5-component Hard Handoff report

## Change Tracker
- **Files modified**:
  - `scripts/serve_pwa.py` — Iterative `html.unescape()` + strict `TAG_RE`, `trim_clean()`, `_ReadOnlySQLitePool`, `Cache-Control: no-cache` for shell/catalog/SW
  - `app/sw.js` — Bumped caches to `-v2`, excluded `/api/*` from `SHELL_CACHE`, switched shell/packs to `networkFirstWithCache`
  - `app/js/storage.js` — Added `escapeHtml`, `decodeHtmlEntities`, `trimClean`, upgraded `stripHtml`, added `sanitizeRichHtml`, word-boundary `makeSnippet`
  - `app/js/pack_manager.js` — Aligned caches to `-v2`, added `isPackStale()`, `refreshIfStale()`, modal Update button
  - `app/js/app.js` — Escaped `#subjectPicker` options, added automatic SHA-256 stale-pack refresh on startup / `refreshCatalogAndPicker()` / `loadSelectedPack()`
  - `app/js/study_view.js` — OPFS `Blob`/`File` `URL.createObjectURL()` rendering, `sanitizeRichHtml()` on explanations, `trimClean()` on `stem_preview`
  - `app/js/graph.js` — `sanitizeRichHtml()` on mini-drill explanations, `trimClean()` on node labels
  - `app/js/analytics_view.js` — `sanitizeRichHtml()` on drill explanations
  - `app/js/decision_tree.js` — `sanitizeRichHtml()` on `consequence_html`/feedback
  - `app/js/map_view.js` — Updated empty-state copy to reference all 19 subjects + 3 vaults
  - `app/js/search.js` — Reused shared `escapeHtml` from `storage.js`
  - `app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md` — Synced docs & removed inaccurate zero-watermark claim
- **Build status**: Passed (`py_compile`, `node --check`, Python & Node behavioral tests, live `127.0.0.1:8080` API/header verification)
- **Pending issues**: None

## Quality Status
- **Build/test result**: Pass (`py_compile`, `node --check` on 11 JS files, Python HTTP/unit test suite, Node ES-module behavioral test suite, live `127.0.0.1:8080` checks)
- **Lint status**: 0 syntax/check errors; no new lint issues introduced
- **Tests added/modified**: Verified via ephemeral Python & Node test runners (test suite ownership belongs to `M_OVERHAUL_4` / `tests/*`)

## Loaded Skills
- **Source**: `/data/user/0/com.agy/files/.gemini/config/skills/turrit-medatlas-pipeline/SKILL.md`
- **Local copy**: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_worker_m2_overhaul/skill_turrit_medatlas_pipeline.md`
- **Core methodology**: Standard 19+3 medical taxonomy, verbatim `modules/` CSS parity, aggressive watermark/bot-spam stripping, no double-escaping, no mechanical template synthesis, negative-stem exclusion framing.
