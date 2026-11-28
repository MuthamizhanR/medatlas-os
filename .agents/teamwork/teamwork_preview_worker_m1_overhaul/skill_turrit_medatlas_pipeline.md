# Local Copy: turrit-medatlas-pipeline SKILL.md
Source: `/data/user/0/com.agy/files/.gemini/config/skills/turrit-medatlas-pipeline/SKILL.md`

- Standard Medical Hierarchy Only (No "7-Pillar" Jargon): `19 Subjects (+ 3 Vaults) -> System Unit -> Sub-Module (SM-01..NN)`.
- Zero-Token Deterministic Pre-Processing: strip `[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]`, Telegram/bot/channel promos (`@\w*bot\b`, `@dams\w*`, `t\.me/\S+`, `join\s+@\S+`, `downloaded\s+from\s+\S+`), exclude `<40` clean char stubs from study synthesis, preserve `<table>`.
- Content Integrity: No double-escaping (plain UTF-8 in JSON fields escaped by frontend), no mechanical template synthesis, explicit negative-stem exclusion framing, canonical medical taxonomy (no raw filenames).
