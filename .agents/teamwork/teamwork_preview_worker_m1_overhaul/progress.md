# Progress — teamwork_preview_worker_m1_overhaul (M_OVERHAUL_1)
Last visited: 2026-11-28T14:36:00Z

- [x] Read ORIGINAL_REQUEST.md, PROJECT.md, rules, SKILL.md, Explorer 1 & 2 handoffs
- [x] Read `turrit_etl.py`, `cross_link_all_subjects.py`, `worker_orchestrator.py`, `subjects_registry.json`, schemas, prompts
- [x] Probe SQLite edge cases (spam patterns, double-escaping, misrouted tests, topic_hint/folder_path samples)
- [x] Implement `turrit_etl.py` (`--sanitize-db`, spam stripping preserving `@180`, plain UTF-8, rich duplicate promotion, FTS5 rebuild) + `subjects_registry.json` routing fixes
- [ ] Run `--sanitize-db` on `build/medatlas_raw.sqlite` and verify 0 spam, 0 FTS spam, rich promotion counts
- [ ] Create & validate `config/curriculum_taxonomy.json` across all 22 subjects/vaults
- [ ] Refactor `scripts/cross_link_all_subjects.py` & `scripts/worker_orchestrator.py` & `prompts/tier2_gpt_oss_120b_submodule_writer.md`
- [ ] Rebuild SQLite crosslink tables (`concept_nodes`, `concept_mcq_links`, `concept_discrimination_pairs`)
- [ ] Run `--extract-packets` to generate `build/sm_packets/*.json` for all 22 subjects/vaults
- [ ] Verify `--compile-all` via dry-run / unit test (without overwriting `app/packs/`), run full hygiene & classification audits
- [ ] Update `scripts/README.md`, `prompts/README.md`, `BRIEFING.md`, write `handoff.md`, send completion message
