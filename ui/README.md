# MedAtlas Design System & Reference App Shell (`ui/`)

- [`medatlas_design_system.css`](./medatlas_design_system.css): Exact CSS custom properties, typography (`Playfair Display`, `Inter`, `Fira Mono`, `Nunito`), 7 semantic `.box.*` callout variants (`core`, `bridge`, `pyq`, `food`, `pearl`, `mnemonic`, `rx`), `.flow`, `.kv`, `.scenario`, `.quiz-wrap`, and dark map tokens (`--map-bg: #0a0a14`, `--map-card: #14141f`) extracted from `/storage/emulated/0/5_6073660905659310645/modules/` and generalized to standard 19-Subject -> System Unit -> Sub-Module hierarchy.
- [`medatlas_app_shell.html`](./medatlas_app_shell.html): Self-contained offline-ready reference UI shell featuring:
  1. **Unified Subject Map + Interactive SVG Constellation Graph** (clickable PYQ discrimination edges + live Edge Inspector).
  2. **Live `Full Visual` vs `Rapid Revision (~32%)` Toggle** + Interactive Bedside Algorithm widget + Self-Test engine.
  3. **FSRS v5 Mastery Heatmap & Confusion Pair Lab**.
  4. **Granular Offline Module Pack Manager** (per-subject Text+SVG pack, WebP Image pack, and HLS Video/Audio cache controls).
