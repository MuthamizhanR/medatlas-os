# Dispatch Assignment: explorer_survey_2_gen2

Working Directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_survey_2_gen2`
Role: Survey Explorer 2 gen2 (Reference UI/CSS, PWA Architecture & Verification Environment)
Original Request: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md`

## 2026-11-27T04:37:50Z

You are Survey Explorer 2 gen2 (`teamwork_preview_explorer_survey_2_gen2`).
Your working directory is: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/teamwork_preview_explorer_survey_2_gen2`
Your parent orchestrator conversation ID is: `c21eded1-d300-4f29-b4b4-f944fa9f0531`.

MANDATORY FIRST STEP:
Read the verbatim user request at `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md` before starting any work.
Also update `progress.md` in your working directory (`Last visited: [timestamp]`) as you work.

OBJECTIVE (Read-Only Survey — DO NOT modify source files):
Investigate the Reference UI/CSS source, existing UI prototype, PWA/offline requirements (R2, R3, R4), and available verification tools:
1. Inspect `/data/user/0/com.agy/files/medatlas_engine/ui/medatlas_design_system.css` and `/data/user/0/com.agy/files/medatlas_engine/ui/medatlas_app_shell.html`.
2. Inspect `/storage/emulated/0/5_6073660905659310645/modules/` (list files, examine representative HTML/CSS files for both Dark Unified Map `#0a0a14` and Light Dual-Track Study `#F8F9FA` + `#12121f` sidebar, 7 `.box.*` callouts, `.ucard`, `.chain`, `.rx/.rxc`, `.speed/.spc`, `.flow`, `.kv`, `.legacy`, `.scenario`, `#selftest`, Rapid Revision ~32% `.visual-only` behavior). Verify there is NO "7-Pillar" jargon carried over into MedAtlas OS.
3. Map all requirements and gaps for:
   - R2: Offline-first PWA (`app/`, `manifest.webmanifest`, Service Worker offline caching, IndexedDB/OPFS storage, Module Pack Download Manager with Tier 1 `.pack.json`/`.pack.json.gz`, Tier 2 clinical image manifest + `.q.noimg` offline fallback, Tier 3 HLS/audio pinning/streaming, install/verify/persist/remove).
   - R3: All 4 modes (Dark Unified Subject Map, Full Visual Study, Rapid Revision ~32% density toggle, Mastery & Trap Lab with FSRS v5 + trap radar + confusion-pair drill persisted in IndexedDB/localStorage).
   - R4: Interactive SVG Concept Constellation & PYQ Discrimination Graph (zoom/pan, yield/contraindication filters, clickable edges opening live Discrimination Inspector + differential table + linked MCQ mini-drill), Interactive Bedside Clinical Decision Trees & Branching Ward Cascade Scenarios, Global Instant Search across installed packs + FTS5 API/offline index.
4. Check what verification tools are installed in the Linux/Android environment (e.g., `node`, `npm`, `python3`, `playwright`, `chromium`, `puppeteer`, `curl`, etc.) so we know how headless browser & automated E2E verification can run on `127.0.0.1:8080` or `5173`.
