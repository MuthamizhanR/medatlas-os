# Worker M3 gen3 Handoff Report — `pwa_offline_core`

## 1. Observation

- **Existing M3 assets verified**:
  - `app/icons/icon-192.svg` (1,711 bytes) and `app/icons/icon-512.svg` (1,952 bytes) exist as valid SVG icons.
  - `app/manifest.webmanifest` (677 bytes) parses as valid JSON with `start_url: "./index.html"`, `display: "standalone"`, `background_color: "#0a0a14"`, `theme_color: "#1A5276"`, and local icon paths `./icons/icon-192.svg` and `./icons/icon-512.svg` (zero 404s).
  - `app/sw.js` (5,793 bytes) precaches shell assets gracefully with `Promise.allSettled(...cache.add(url).catch(() => null))`, routes `/packs/catalog.json` network-first with cache/empty-catalog fallback, routes `.pack.json` / `.pack.json.gz` / `.media.manifest.json` cache-first in `medatlas-packs-v1`, routes external Google Fonts gracefully offline, and returns `{ query, offline: true, db_ready: false, results: [] }` on `/api/search` network failure or non-OK response (refined lines 94–138).
- **Created `app/js/storage.js`** (33,313 bytes):
  - Exports `MedAtlasStorage` (named & default export, supporting both static singleton methods `MedAtlasStorage.*` and `new MedAtlasStorage()` instances).
  - Storage hierarchy: OPFS (`navigator.storage.getDirectory()`, `packs/` and `media/` subdirectories) + IndexedDB (`medatlas_os_v1` with 7 object stores: `installed_packs`, `pack_blobs`, `tier2_assets`, `tier2_packs`, `tier3_pins`, `kv_state`, `search_index`), with automatic `localStorage` (`medatlas_os_v1::*`) and in-memory fallback.
  - Implements all 17 required methods: `init()`, `savePack(slug, packObj, meta)`, `getPack(slug)`, `listInstalledPacks()`, `removePack(slug)`, `saveTier2Asset(hash, blobOrMeta)`, `getTier2Asset(hash)`, `hasTier2Pack(slug)`, `removeTier2Pack(slug)`, `pinTier3Asset(slug, unitId, meta)`, `getTier3Pins(slug)`, `unpinTier3Asset(slug, unitId)`, `getFSRSState()`, `saveFSRSState(state)`, `getTrapStats()`, `saveTrapStats(stats)`, and `searchInstalled(query, options)`.
- **Created `app/js/pack_manager.js`** (33,187 bytes):
  - Exports `PackManager` (named & default export, supporting both static and instance usage).
  - Implements `loadCatalog()`, `installTier1(slug, onProgress)`, `verifyPack(slug)`, `removeTier1(slug)`, `installTier2(slug, onProgress)`, `removeTier2(slug)`, `pinTier3(slug, unitId, onProgress)`, `streamTier3(url)`, `unpinTier3(slug, unitId)`, and `renderPackModal(container, { onPackChanged })`.
  - Decompresses `.pack.json.gz` via `DecompressionStream('gzip')` (with `.pack.json` fallback), verifies SHA-256 via `crypto.subtle.digest('SHA-256', ...)` (plus pure-JS SHA-256 fallback), validates `subject_map` & `submodules` presence, persists via `MedAtlasStorage` + Cache Storage, and renders per-subject cards for all 19 subjects + 3 vaults with Tier 1/2/3 status badges, byte sizes, Install/Verify/Remove/Cache/Pin buttons, and live progress bar.
- **Created `scripts/serve_pwa.py`** (9,890 bytes):
  - Python stdlib `ThreadingHTTPServer` binding strictly `127.0.0.1` on `--port` (default `8080`), explicitly rejecting `45157` and `45158` (`validate_port`, exit code `2`).
  - Explicit MIME types: `.webmanifest -> application/manifest+json`, `.js/.mjs -> application/javascript`, `.json -> application/json`, `.gz -> application/gzip` (served raw without `Content-Encoding: gzip` so `DecompressionStream` receives compressed bytes), `.svg -> image/svg+xml`, `.css -> text/css`, `.html -> text/html; charset=utf-8`.
  - Exposes `GET /api/search?q=<query>&subject=<code?>&limit=<n>` querying `build/medatlas_raw.sqlite` (`questions_fts` joined with `questions`), returning graceful `{ query, subject, db_ready: false, count: 0, results: [] }` when the DB is absent, plus `GET /api/health`.
- **Verification commands observed**:
  - `node --check app/sw.js && node --check app/js/storage.js && node --check app/js/pack_manager.js && python3 -m py_compile scripts/serve_pwa.py` -> exit 0, `SYNTAX_AND_MANIFEST_OK 2`.
  - Node v26 functional harness (mocked `localStorage` + `caches` + `fetch`, real `zlib` + `DecompressionStream('gzip')` + `crypto.subtle`) -> `ALL_STORAGE_AND_PACK_MANAGER_TESTS_PASSED`.
  - Node v26 OPFS + IndexedDB + Service Worker mock harness -> `OPFS_IDB_AND_SW_TESTS_PASSED`.
  - Live `scripts/serve_pwa.py --port 8080` smoke test + port rejection + temporary SQLite FTS5 query test -> `PORT_REJECT_OK 45157`, `PORT_REJECT_OK 45158`, HTTP 200 MIME checks on all 7 endpoints, `SERVER_SHUTDOWN_OK 0`, `FTS5_QUERY_OK 1 1`.
  - Jargon audit across all 7 M3 files -> `ZERO_PILLAR_JARGON_OK 7`.

## 2. Logic Chain

1. Matching `PROJECT.md § Interface Contracts` (line 98) and `turrit_etl.py` FTS5 schema (`questions_fts` lines 186–192) ensures `MedAtlasStorage` works both as static methods (`MedAtlasStorage.searchInstalled(q)`) and as `new MedAtlasStorage()` instances, while `serve_pwa.py` queries the exact `questions_fts` and `questions` columns.
2. Serving `.gz` files in `serve_pwa.py` with `Content-Type: application/gzip` and without `Content-Encoding: gzip` avoids double-decompression issues, while `PackManager.installTier1` also guards against transparently decompressed JSON payloads (`gzBytes[0] === 0x7b`).
3. Layered persistence in `MedAtlasStorage` (OPFS -> IndexedDB `medatlas_os_v1` -> `localStorage` -> shared `MEMORY_STORE`) guarantees full operation in real browsers and in Node `v26.13.1` DOM/Storage mocks, surviving simulated reloads across fresh ES module re-imports.
4. `build/medatlas_raw.sqlite` and `app/packs/catalog.json` are owned by M1/M2 and were not yet present on disk; `serve_pwa.py`, `sw.js`, and `PackManager` degrade gracefully when either is absent and were verified against both missing-DB states and realistic mock/temporary SQLite + compiled pack payloads.

## 3. Caveats

- Browser-engine verification in Chromium/Playwright was not performed because no headless browser (`chromium`/`playwright`/`npm`) is installed in this environment (per `explorer_survey_2_gen3/handoff.md`); verification used `node v26.13.1` DOM/Storage/SW mocks and live `python3` HTTP/SQLite tests.
- `app/index.html`, `app/css/*`, `app/js/{app,graph,fsrs,decision_tree,search,map_view,study_view,analytics_view}.js`, and `app/packs/*` belong to M4/M2 and were left untouched per strict write ownership.

## 4. Conclusion

Milestone M3 (`pwa_offline_core`) is complete and verified within strict write ownership:
- `app/icons/icon-192.svg`, `app/icons/icon-512.svg`, `app/manifest.webmanifest`, `app/sw.js`
- `app/js/storage.js` (`MedAtlasStorage`)
- `app/js/pack_manager.js` (`PackManager`)
- `scripts/serve_pwa.py`

## 5. Verification Method

Run from `/data/user/0/com.agy/files/medatlas_engine`:
1. Syntax & manifest:
   ```bash
   node --check app/sw.js && node --check app/js/storage.js && node --check app/js/pack_manager.js && python3 -m py_compile scripts/serve_pwa.py
   python3 -c "import json, pathlib; m=json.loads(pathlib.Path('app/manifest.webmanifest').read_text()); print(m['start_url'], [p for p in (i['src'] for i in m['icons']) if not (pathlib.Path('app')/p.lstrip('./')).is_file()])"
   ```
2. Port guard & live server check:
   ```bash
   python3 scripts/serve_pwa.py --port 45157   # exits non-zero
   python3 scripts/serve_pwa.py --port 8080    # serves app/ on 127.0.0.1:8080 + /api/search
   ```
3. Invalidation conditions:
   - Any syntax error, missing icon 404, non-rejected `45157`/`45158` port bind, wrong MIME type on `.webmanifest`/`.js`/`.json`/`.gz`/`.svg`, or uncaught error on `/api/search` when `build/medatlas_raw.sqlite` is absent.
