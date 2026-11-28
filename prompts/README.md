# Worker Model System Prompts (`prompts/`)

| File | Target Worker Model | Input Budget | Output Contract |
| :--- | :--- | :---: | :--- |
| `tier1_flash38_triage_and_tables.md` | **Flash 3.8** | ~6K–10K tokens (`25` Qs) | Topic cluster, CBME 2024 code, Trap type, 1-line discrimination pair, and reconstructed HTML `<table>` markup for corrupted explanations. |
| `tier2_gpt_oss_120b_submodule_writer.md` | **GPT-OSS 120B** | ~8K–14K tokens (`15–35` Qs) | Strict `submodule_output.schema.json` payload that deterministically compiles into both `Visual` (100%) and `RAPID` (~32%) study modules. |
| `tier3_neon_hydrogen_graph_architect.md` | **Gemini Neon Hydrogen** | ~12K–24K tokens (Subject summary) | Strict `subject_map_output.schema.json` payload powering the Subject Unified Map, SVG Constellation Graph, Case Chains, Intervention Matrix, and Speed Reference. |
