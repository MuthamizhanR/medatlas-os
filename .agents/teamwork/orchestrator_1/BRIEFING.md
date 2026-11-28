# BRIEFING — 2026-11-27T04:32:00Z

## Mission
Build MedAtlas OS: complete offline-first PWA & medical study database compiled from the 177-file Turrit QBank archive, with verbatim modules/ CSS parity, interactive graphs, FSRS mastery analytics, granular Module Pack Downloader, and 3 complete Pilot Subject Packs.

## 🔒 My Identity
- Archetype: Project Orchestrator (teamwork_preview_orchestrator)
- Roles: orchestrator, user_liaison, human_reporter, successor
- Working directory: /data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_1
- Original parent: Sentinel
- Original parent conversation ID: 1593b3c6-88db-4cab-8644-a1513b8d58ac

## 🔒 My Workflow
- **Pattern**: Project (Dual Track: Implementation Track + E2E Testing Track)
- **Scope document**: /data/user/0/com.agy/files/medatlas_engine/PROJECT.md
- **Iteration config**: Explorer=3, Reviewer=2, Challenger=2, Auditor=1 (integrity mode: development; auditor non-skippable)
1. **Decompose**: Survey (3 parallel Explorers) → create PROJECT.md (Architecture, Feature Inventory, Milestones, Interface Contracts, Code Layout) → cross-check all features assigned → spawn Sub-Orchestrators per milestone + E2E Testing Orchestrator in parallel.
2. **Dispatch & Execute**: Delegate milestones to sub-orchestrators (each runs Assess → 2A/2B Explorer→Worker→Reviewer→Challenger→Auditor→Gate). Final Milestone waits for TEST_READY.md, passes Tiers 1-4, then Phase 2 Tier 5 adversarial coverage hardening.
3. **On failure**: Retry → Replace → Skip (non-critical only; Auditor never skipped) → Redistribute → Redesign.
4. **Succession**: Self-succeed at 16 cumulative spawns (once non-sub-orchestrator subagents complete).
- **Work items**:
  1. Survey (3 parallel Explorers) [in-progress]
  2. PROJECT.md decomposition & Dual-Track launch [pending]
  3. Implementation Milestones + E2E Testing Track [pending]
  4. Final Milestone (E2E Tiers 1-4 + Tier 5 adversarial hardening) [pending]
- **Current phase**: 1 (Survey)
- **Current focus**: Survey (3 parallel Explorers)

## 🔒 Key Constraints
- DISPATCH-ONLY orchestrator: never write source code, never run builds/tests directly, never explore code directly.
- Pass `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md` path to every subagent.
- Never reuse a subagent after it has delivered its handoff — always spawn fresh.
- Android environment: shared storage `noexec` (use `python`/`bash` explicitly), never bind ports 45157/45158 (use 127.0.0.1:8080 or 5173).
- Zero "7-Pillar" framing — strictly 19 medical subjects + 3 exam vaults.
- Auditor verdict is a binary veto.
- USER PRIORITY (2026-11-27T04:36:40Z): Maximize delegation of all heavy lifting (bulk Sub-Module synthesis, table reconstruction, Subject Map/Graph data generation, and repetitive code/pack compilation) to GPT-OSS 120B (if reachable via WORKER_API_ENDPOINT / localhost) and/or lighter worker subagents (`flash` / `flash_lite`) rather than running bulk content synthesis on heavy frontier models.

## Current Parent
- Conversation ID: 1593b3c6-88db-4cab-8644-a1513b8d58ac
- Updated: 2026-11-27T04:37:00Z

## Key Decisions Made
- Starting Phase 0 Survey with 3 parallel Explorers covering (1) ETL/Scaffolding/Blueprints, (2) Reference UI/PWA/Verification Environment, (3) Turrit Archive/Schemas/Pilot Subjects.
- Initial 3 survey explorers were canceled by user at 04:34Z before completion; respawning as `gen2` using `flash` model per priority directive.

## Team Roster
| Agent | Type | Work Item | Status | Conv ID |
|-------|------|-----------|--------|---------|
| explorer_survey_1 | teamwork_preview_explorer | Survey ETL, scaffolding, blueprints | canceled | cb093f59-61e2-4af7-80c9-c971e209601b |
| explorer_survey_2 | teamwork_preview_explorer | Survey UI/CSS, PWA, test tooling | canceled | 9a452367-f368-4bd9-afc2-0a647f3e5561 |
| explorer_survey_3 | teamwork_preview_explorer | Survey Turrit archive, schemas, pilot scope | canceled | dace5eb7-e2ac-49da-a01b-a4ce3d91d632 |
| explorer_survey_1_gen2 | teamwork_preview_explorer (flash) | Survey ETL, scaffolding, blueprints | stalled/replaced | f1440947-a807-45c8-abaf-138974b87861 |
| explorer_survey_2_gen2 | teamwork_preview_explorer (flash) | Survey UI/CSS, PWA, test tooling | stalled/replaced | 18154918-011a-4fe9-8ca7-26f64b0ea6e6 |
| explorer_survey_3_gen2 | teamwork_preview_explorer (flash) | Survey Turrit archive, schemas, pilot scope | stalled/replaced | 5c1f33b7-880a-4a62-bbc6-482951149a18 |
| explorer_survey_1_gen3 | teamwork_preview_explorer (flash) | Survey ETL, scaffolding, blueprints | completed | f13f93a0-191b-4d98-89f1-035f6b663a01 |
| explorer_survey_2_gen3 | teamwork_preview_explorer (flash) | Survey UI/CSS, PWA, test tooling | completed | 460fbca6-26be-4019-930f-c0b7989d8fca |
| explorer_survey_3_gen3 | teamwork_preview_explorer (flash) | Survey Turrit archive, schemas, pilot scope | completed | 0d02bb4b-7377-4dd8-ae10-e4d1e80778a3 |
| worker_m1_1 | teamwork_preview_worker (inherit) | M1 ETL & Worker Pipeline | errored (429) | 4d237018-265d-4cfa-96b9-d01e82901962 |
| worker_m3_1 | teamwork_preview_worker (flash) | M3 PWA Offline Core | errored (429) | 5b486d49-1224-4abb-8ba5-488638b8c6ba |
| worker_m4_1 | teamwork_preview_worker (flash) | M4 Study UI, Graphs & FSRS | errored (429) | 70607cc7-5faf-4054-bc80-7aac358b8b18 |
| test_writer_e2e_1 | teamwork_preview_test_writer (flash) | T_E2E Test Suite | errored (429) | fa308b2d-8fe7-4054-b299-24532b3c8c9f |
| worker_m1_1_gen2 | teamwork_preview_worker (flash) | M1 ETL & Worker Pipeline | stalled/replaced | 054dad61-0671-4305-b96c-a64b9176458c |
| worker_m3_1_gen2 | teamwork_preview_worker (flash) | M3 PWA Offline Core | stalled/replaced | 06192f22-601d-465a-8bc6-4c69be4e720f |
| worker_m1_1_gen3 | teamwork_preview_worker (flash) | M1 ETL & Worker Pipeline | in-progress | e92b7204-7bea-4f72-860f-d9ad875ef095 |
| worker_m3_1_gen3 | teamwork_preview_worker (flash) | M3 PWA Offline Core | completed | 0a1ac5d7-3c06-440d-897b-e7408f4e57be |
| worker_m4_1_gen2 | teamwork_preview_worker (flash) | M4 Study UI, Graphs & FSRS | in-progress | 55bb2301-9ad6-4513-930f-eef87741d739 |

## Succession Status
- Succession required: no (`self` TypeName unavailable in environment; orchestrator remains active and dispatches staggered <=2 workers)
- Spawn count: 18 / 16 (including 4 immediate 429 failures & restart replacements)
- Pending subagents: e92b7204-7bea-4f72-860f-d9ad875ef095, 55bb2301-9ad6-4513-930f-eef87741d739
- Predecessor: none
- Successor: not yet spawned

## Active Timers
- Heartbeat cron: c21eded1-d300-4f29-b4b4-f944fa9f0531/task-163 (every 10m; serves as liveness safety monitor)
- Safety timer: covered by 10m heartbeat cron

## Artifact Index
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md` — immutable user request
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_1/DISPATCH.md` — dispatch log
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_1/progress.md` — liveness & checklist
