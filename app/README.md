# MedAtlas OS — Offline-First PWA (`app/`)

Production offline-first Progressive Web App implementing the exact editorial CSS tokens of `/storage/emulated/0/5_6073660905659310645/modules/` across **all 19 standard medical subjects + 3 exam vaults** (zero "7-Pillar" framing).

## App Shell & Offline Caching
- [`index.html`](./index.html): 4-mode PWA shell (`#view-map`, `#view-study`, `#view-analytics`, `#packModal`, `#subjectPicker`, `.os-search`).
- [`manifest.webmanifest`](./manifest.webmanifest): Standalone PWA manifest (`start_url: ./index.html`, SVG icons `192`/`512`).
- [`sw.js`](./sw.js): Service Worker (`medatlas-shell-v2`, `medatlas-packs-v2`, `medatlas-media-v2`). Automatically purges legacy `v1` caches on activate, routes `/api/*` (`/api/health`, `/api/search`, `/api/crosslinks`) strictly network-only with offline JSON fallbacks, and uses `networkFirstWithCache` for shell assets (`/`, `/index.html`, `/js/*.js`, `/css/*.css`, `/packs/catalog.json`) and `.pack.json[.gz]` bundles so online updates apply immediately while keeping 100% offline support.

## Modules (`app/js/`)
- [`app.js`](./js/app.js): Main ES module controller, theme switcher, mode router, Global Search binder, escaped `#subjectPicker` rendering, automatic SHA-256 stale-pack refresh (`installedMeta.sha256` vs `catalog.json`), and cross-subject MCQ jump handler (`data-action="jump-cross-mcq"`).
- [`storage.js`](./js/storage.js): Origin Private File System (`OPFS`) + IndexedDB (`medatlas_os_v1`) + fallback storage for Subject Packs, Tier-2 images, Tier-3 audio/video pins, FSRS v5 cards, Trap Radar stats, full HTML-entity decoding (`stripHtml`), word-boundary trimming (`trimClean`), and `sanitizeRichHtml()` (allowlist sanitizer collapsing double-escaped entities, stripping `<script>`/`<iframe>`/`<style>`/`on*`/`javascript:`/spam handles, and replacing unresolvable relative `<img>` tags with `.q-img-fallback`).
- [`pack_manager.js`](./js/pack_manager.js): Granular Tiers 1–3 Module Pack Downloader (`medatlas-packs-v2` / `medatlas-media-v2`) with SHA-256 verification, stale-pack detection (`isPackStale`, `refreshIfStale`), and `.pack.json.gz` `DecompressionStream` support.
- [`map_view.js`](./js/map_view.js) & [`graph.js`](./js/graph.js): Dark (`#0a0a14`) Unified Subject Map + Interactive SVG Concept Constellation & PYQ Discrimination Graph (zoom/pan, yield/contraindication filters, live Edge Inspector + sanitized inline MCQ mini-drill).
- [`study_view.js`](./js/study_view.js) & [`decision_tree.js`](./js/decision_tree.js): Light (`#F8F9FA`) Dual-Track Study Engine (`Full Visual` ↔ `Rapid Revision ~32%`), sticky `#12121f` scrollspy sidebar, 7 `.box.*` callouts, OPFS `File`/`Blob` `URL.createObjectURL()` image rendering, sanitized interactive Bedside Decision Trees, Cross-Subject Concept Pills, and Cross-Linked Sibling MCQs.
- [`analytics_view.js`](./js/analytics_view.js) & [`fsrs.js`](./js/fsrs.js): FSRS v5 spaced-repetition mastery heatmap, negative-stem/superlative Trap Radar, and confusion-pair drill builder with sanitized explanations.
- [`search.js`](./js/search.js): Instant search merging clean offline installed-pack results with `/api/search` SQLite FTS5 results.
