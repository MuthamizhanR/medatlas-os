# Worker Model System Prompts (`prompts/`)

| File | Target Worker Model | Input Budget | Output Contract |
| :--- | :--- | :---: | :--- |
| `tier1_flash38_triage_and_tables.md` | **Flash 3.8** | ~6K–10K tokens (`25` Qs) | Topic cluster, CBME 2024 code, Trap type, 1-line discrimination pair, and reconstructed HTML `<table>` markup for corrupted explanations. |
| `tier2_gpt_oss_120b_submodule_writer.md` | **GPT-OSS 120B / Flash** | Compact `build/sm_packets/{slug}.json` (8–12 Qs/SM) | Strict `submodule_output.schema.json` payload in **clean unescaped plain UTF-8** (no `<mark>`/`<strong>`/HTML entities), with conditional `pharmacology_or_interventions: []` when `allow_rx: false` and negative stems framed as Exclusion/Contraindication Rules. |
| `tier3_neon_hydrogen_graph_architect.md` | **Gemini Neon Hydrogen** | ~12K–24K tokens (Subject summary) | Strict `subject_map_output.schema.json` payload powering the Subject Unified Map, SVG Constellation Graph, Case Chains, Intervention Matrix, and Speed Reference. |
