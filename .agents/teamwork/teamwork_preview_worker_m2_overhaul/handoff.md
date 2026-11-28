# Handoff Report — `teamwork_preview_worker_m2_overhaul` (`M_OVERHAUL_2`)

**Handoff Type:** Hard  
**Milestone:** `M_OVERHAUL_2` (`frontend_pwa_server_overhaul`)  
**Scope:** Hardened `scripts/serve_pwa.py`, `app/sw.js` (`v2`), `app/js/*` (SHA-256 pack auto-refresh, `sanitizeRichHtml`, full entity decoding, OPFS `Blob` image rendering, word-boundary trimming, `#subjectPicker` escaping, `map_view.js` copy), and synced `app/README.md`, `README.md`, and `HANDOVER_GPTOSS120B.md`.

---

## 1. Observation

1. **PWA Server (`scripts/serve_pwa.py`):**
   - `strip_html_tags()` previously stripped `<[^>]+>` without `html.unescape()`, leaking `&gt;`, `&lt;`, `&amp;`, `&#x27;`, `&mdash;` in `/api/search` (`stem`, `snippet`) and `/api/crosslinks` (`stem`), and sliced strings mid-word with `[:180]` / `[:220]`.
   - `end_headers()` previously set `Cache-Control: no-cache` only on `/sw.js` and `/catalog.json`, omitting `/`, `/index.html`, `/js/*`, and `/css/*`.
   - Each request opened a new `sqlite3.connect(..., mode=ro)` connection inside `ThreadingHTTPServer`, causing cold-open latency on `/api/search`.
   - **Changes implemented (`scripts/serve_pwa.py`):**
     - Added `_ReadOnlySQLitePool` (thread-safe `LifoQueue` pool keyed by resolved DB path + `(st_ino, st_mtime_ns, st_size, wal_mtime_ns, wal_size)`), with 1-connection warm-up in `main()` and `close_all()` on shutdown.
     - Updated `strip_html_tags()` to iteratively run `html.unescape()`, strip `<script>`/`<style>` blocks, strip HTML tags using strict `TAG_RE = r"<(?:!doctype\b[^>]*|--[\s\S]*?--|/?[a-zA-Z][a-zA-Z0-9:-]*(?:\s+[^>]*)?/?)>"`, and strip zero-width characters (`[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]`).
     - Added `trim_clean(text, max_len)` word-boundary trimmer used in `/api/search` (`snippet`) and `/api/crosslinks` (`stem`).
     - Updated `end_headers()` to send `Cache-Control: no-cache` on `/`, `/index.html`, `/js/*`, `/css/*`, `/packs/catalog.json`, `/sw.js` (while excluding `/api/*`, which keeps `Cache-Control: no-store` via `_send_json()`).
     - Preserved strict `127.0.0.1:8080` binding and explicit rejection of `RESERVED_PORTS = {45157, 45158}`.

2. **Service Worker (`app/sw.js`) & Pack Manager Cache Alignment (`app/js/pack_manager.js`):**
   - Bumped `SHELL_CACHE`, `PACK_CACHE`, `MEDIA_CACHE` in `app/sw.js` (and `PACK_CACHE_NAME`, `MEDIA_CACHE_NAME` in `app/js/pack_manager.js`) from `-v1` to `-v2` so `activate` automatically deletes all `-v1` caches.
   - Excluded all `/api/*` paths from `SHELL_CACHE` (`isApiRequest(url)` -> network-only `handleSearchApi`, `handleHealthApi`, `handleGenericApi` with `Cache-Control: no-store` offline JSON fallbacks).
   - Switched same-origin shell assets (`/`, `/index.html`, `/js/*.js`, `/css/*.css`, `/packs/catalog.json`, etc.) and pack bundles (`isPackBundleRequest`) to `networkFirstWithCache`.

3. **Controller & Pack Auto-Refresh (`app/js/app.js`, `app/js/pack_manager.js`):**
   - Imported `escapeHtml` from `./storage.js` in `app/js/app.js` and escaped `slug`, `s.emoji`, `s.name || slug`, and `status` in `#subjectPicker` `<option>` rendering (`app.js`).
   - Added `_isInstalledPackStale()` and `_autoRefreshPackIfStale()` in `app/js/app.js` (and `isPackStale()` / `refreshIfStale()` + modal Update button in `app/js/pack_manager.js`): on startup / `refreshCatalogAndPicker()` / `loadSelectedPack()`, when online with a live `catalog.json`, any installed pack whose `installedMeta.sha256` differs from `catalogEntry.sha256` is automatically re-downloaded via `packManager.installTier1(slug)`.

4. **Frontend Sanitization, Entity Decoding, OPFS Images & Clean Text (`app/js/storage.js`, `study_view.js`, `graph.js`, `analytics_view.js`, `decision_tree.js`, `map_view.js`, `search.js`):**
   - Exported `escapeHtml`, `decodeHtmlEntities`, `trimClean`, `stripHtml`, and `sanitizeRichHtml` from `app/js/storage.js`.
   - `sanitizeRichHtml()` collapses double-escaped entities (`&amp;lt;` -> `&lt;`, `&amp;gt;` -> `&gt;`, `&amp;amp;` -> `&amp;`, etc.), strips zero-width chars and Telegram/bot spam (`@dams_new_robot`, `@*bot`, `t.me/`, `Join @...`, `Downloaded from ...`, preserving clinical `@180`), removes `<script>`, `<iframe>`, `<style>`, `<object>`, `<embed>`, `<svg>`, `on*` attributes, and `javascript:`/`vbscript:`/`data:text/html` URIs (via `DOMParser` allowlist walk when available + regex allowlist fallback in non-DOM environments), and replaces unresolvable relative `<img src="<hash>.jpg">` (or remote `http(s)://` images when offline) with `<span class="q-img-fallback">[Clinical figure offline — refer to stem or load Image Pack]</span>`.
   - Applied `sanitizeRichHtml()` to every DOM insertion of `explanation_html` (`study_view.js`, `graph.js`, `analytics_view.js`) and `consequence_html` / `feedback` (`decision_tree.js`).
   - Updated `study_view.js` to resolve OPFS `File`/`Blob` (and `Uint8Array`/`ArrayBuffer`/`asset.blob`) Tier 2 assets via `URL.createObjectURL()` (revoking prior render URLs to avoid leaks), and replaced `(rm.stem_preview || '').slice(0, 52)` with `trimClean(rm.stem_preview || '', 52)`.
   - Upgraded `storage.js` `stripHtml()` & `makeSnippet()` with full HTML entity decoding and word-boundary trimming using strict `tagRe` so inequalities (`< 20`, `GCS<8`) are preserved.
   - Updated `map_view.js` empty-state copy to reference all 19 standard medical subjects + 3 exam vaults.

5. **Documentation Sync (`app/README.md`, `README.md`, `HANDOVER_GPTOSS120B.md`):**
   - Updated `app/README.md` with `index.html`, `manifest.webmanifest`, `sw.js` `v2` caching, SHA-256 auto-refresh, and `sanitizeRichHtml` / OPFS image details.
   - Updated `README.md` directory map and `HANDOVER_GPTOSS120B.md` (removed inaccurate premature `"0 remaining watermarks"` claim and documented overhaul status).

6. **Verification Results Observed:**
   - `python3 -m py_compile scripts/serve_pwa.py`: exit code `0`.
   - `node --check` on `app/sw.js` and all 10 `app/js/*.js` files: exit code `0` (`OK` for all 11 files).
   - Python unit + live HTTP test against temporary FTS5 DB: `ALL PYTHON SERVE_PWA TESTS PASSED`.
   - Node.js ES-module behavioral test across `storage.js`, `pack_manager.js`, `app.js`, `study_view.js`, `map_view.js`, `graph.js`, `decision_tree.js`, `analytics_view.js`, `search.js`: `ALL JS BEHAVIORAL TESTS PASSED`.
   - Restarted `scripts/serve_pwa.py --port 8080` in a detached session and verified live `127.0.0.1:8080`:
     - `Cache-Control: no-cache` confirmed on `/`, `/index.html`, `/js/app.js`, `/sw.js`, `/css/medatlas_design_system.css`, `/packs/catalog.json`.
     - `/api/health` -> `200`, `Cache-Control: no-store`, `{"ok": true, "db_ready": true}`.
     - `/api/search?q=contrast&limit=3` -> `200`, `Cache-Control: no-store`, `1.884s`, `count=3`, `db_ready=True`.
     - `/api/crosslinks?q_uid=GT_MOCK_a899a81d58f13d917edd_0289` -> `200`, `Cache-Control: no-store`, `0.025s`, `concepts=1`, `related=1`.

---

## 2. Logic Chain

1. **Why strict HTML tag matching (`TAG_RE`) was required alongside `html.unescape()`:**
   - Initial naive `<[^>]+>` tag stripping after `html.unescape()` caused strings like `"Contrast &lt; 20</p>"` to unescape to `"Contrast < 20</p>"` and match `< 20</p>` as a tag, deleting `"20"`. Switching both `serve_pwa.py:TAG_RE` and `storage.js:stripHtml` to `<(?:!doctype\b[^>]*|--[\s\S]*?--|/?[a-zA-Z][a-zA-Z0-9:-]*(?:\s+[^>]*)?/?)>` strips real/escaped HTML tags while preserving clinical inequalities (`< 20`, `GCS<8`).
2. **Why `serve_pwa.py` needed `_ReadOnlySQLitePool` instead of `threading.local()`:**
   - `http.server.ThreadingHTTPServer` spawns a new thread per incoming HTTP request (`process_request_thread`), so `threading.local()` would still open a fresh SQLite connection on every request. A thread-safe `LifoQueue` pool (`_ReadOnlySQLitePool`) keyed by resolved DB path + file/WAL inode/mtime/size safely reuses warm read-only connections across requests while invalidating immediately if M1 updates `build/medatlas_raw.sqlite`.
3. **Why `sw.js` + `app.js` SHA-256 auto-refresh eliminates stale assets & packs:**
   - Moving shell and pack bundles to `networkFirstWithCache` under bumped `-v2` caches + `Cache-Control: no-cache` ensures browsers always fetch updated JS/CSS/HTML/`catalog.json` when online and delete `-v1` caches on SW activation. Comparing `installedMeta.sha256` against `catalogEntry.sha256` in `app.js` automatically replaces stale OPFS/IDB packs when rebuilt packs are published in `M_OVERHAUL_3`.

---

## 3. Caveats

- No headless browser (Playwright/Chromium) was invoked during `M_OVERHAUL_2`; DOM rendering was verified using Node.js ES-module behavioral tests with mock DOM objects and live HTTP checks against `127.0.0.1:8080`. Full live browser DOM verification is scheduled in `M_OVERHAUL_4`.
- `app/packs/*.pack.json` data content itself is owned and rebuilt by `M_OVERHAUL_1` / `M_OVERHAUL_3`; until `M_OVERHAUL_3` finishes rebuilding packs, existing packs' plaintext fields (e.g. `pyq_traps`, `tables`) remain as compiled by the prior builder, though `explanation_html`, `consequence_html`, `/api/search`, `/api/crosslinks`, and offline search now sanitize/unescape cleanly at runtime.

---

## 4. Conclusion

Milestone `M_OVERHAUL_2` (`frontend_pwa_server_overhaul`) is complete. All server, Service Worker, storage, pack auto-refresh, sanitization, OPFS image rendering, and documentation fixes are implemented within strict write ownership, syntax-validated, behaviorally tested, and live on `http://127.0.0.1:8080`.

---

## 5. Verification Method

1. **Syntax checks:**
   ```bash
   python3 -m py_compile scripts/serve_pwa.py
   for f in app/sw.js app/js/*.js; do node --check "$f"; done
   ```
2. **Live server checks (`127.0.0.1:8080`):**
   ```bash
   curl -s http://127.0.0.1:8080/api/health
   curl -sI http://127.0.0.1:8080/js/app.js
   curl -sI http://127.0.0.1:8080/sw.js
   curl -s "http://127.0.0.1:8080/api/search?q=contrast&limit=3"
   curl -s "http://127.0.0.1:8080/api/crosslinks?q_uid=GT_MOCK_a899a81d58f13d917edd_0289"
   ```
3. **Invalidation conditions:**
   - Live server verification assumes `scripts/serve_pwa.py --port 8080` remains running on `127.0.0.1:8080` and `build/medatlas_raw.sqlite` is not corrupted by concurrent writes.
