# BRIEFING — 2026-11-28T14:10:00Z

## Mission
Orchestrate the complete MedAtlas OS study content pipeline, medical taxonomy mapping, and frontend text rendering overhaul (R1–R5 + all Acceptance Criteria) across all 22 packs (19 subjects + 3 vaults) and live PWA on `127.0.0.1:8080`.

## 🔒 My Identity
- Archetype: Pure Project Orchestrator (`orchestrator_2`)
- Roles: orchestrator, user_liaison, human_reporter, successor
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_2`
- Original parent: Sentinel (`1f62d48c-db61-461b-8b1a-f4f52793938b`)
- Original parent conversation ID: `1f62d48c-db61-461b-8b1a-f4f52793938b`

## 🔒 My Workflow
- **Pattern**: Project (Dual-Track / Milestone-Delegated / Survey -> Decompose -> Sub-Orchestrators or Iteration Loop -> E2E + Hygiene + Agent-as-Judge Verification)
- **Scope document**: `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md` (to be updated for the Overhaul milestones)
1. **Survey**: Spawn 3 parallel Explorers to inspect: (a) SQLite corpus, ETL, spam/watermarks, and `cross_link_all_subjects.py` / `worker_orchestrator.py`; (b) schemas, `config/subjects_registry.json`, existing packs, and reference `/storage/emulated/0/5_6073660905659310645/modules/` editorial quality; (c) frontend `app/js/*`, `scripts/serve_pwa.py`, HTML escaping/rendering, and `WORKER_API_ENDPOINT` / local model availability.
2. **Decompose & Delegate**: Partition into clear module-boundary milestones in `PROJECT.md` with strict write ownership, plus an E2E/Verification/Audit track.
3. **Dispatch & Execute**: Delegate milestones to sub-orchestrators or run Explorer(3) -> Worker -> Reviewer(2) -> Challenger(2) -> Auditor(1) gates; route bulk synthesis to `WORKER_API_ENDPOINT` (`GPT-OSS 120B`) and/or `flash`/`flash_lite` worker subagents per `tiered-model-orchestration.md`.
4. **On failure**: Retry -> Replace -> Skip (never Auditor) -> Redistribute -> Redesign.
5. **Succession**: Self-succeed at 16 spawns (once non-sub-orchestrator subagents complete).
- **Work items**:
  1. Survey codebase, corpus hygiene, schemas, frontend, and worker endpoints [done]
  2. Update `PROJECT.md` with Overhaul Feature Inventory, Milestones, and Write Ownership [done]
  3. Execute Overhaul Milestones (M_OVERHAUL_1 + M_OVERHAUL_2 in parallel, then M_OVERHAUL_3) [in-progress]
  4. Programmatic Hygiene Audit, Medical Accuracy + Agent-as-Judge Audit (>=4.5/5), Schema + Live PWA Verification [pending]
- **Current phase**: 2 (Dispatch & Execute: M_OVERHAUL_1 & M_OVERHAUL_2)
- **Current focus**: Monitoring `teamwork_preview_worker_m1_overhaul` (`0bf7f56f`) and `teamwork_preview_worker_m2_overhaul` (`e7783358`)

## 🔒 Key Constraints
- DISPATCH-ONLY orchestrator: never write/modify source code or run build/test commands directly; delegate all investigation and coding.
- Strictly follow `/data/user/0/com.agy/files/.gemini/config/rules/tiered-model-orchestration.md`: never inline-process multi-MB corpora; use streaming Python probes and delegate bulk synthesis to `GPT-OSS 120B` / `flash` / `flash_lite`.
- Never reuse a subagent after it has delivered its handoff — always spawn fresh.
- Mandatory Integrity Warning in all Worker prompts; Forensic Auditor verdict is a non-skippable binary veto.
- Never bind dev servers to ports `45157` or `45158` (`127.0.0.1:8080` only).
- Keep `.agents/teamwork/` strictly metadata-only.

## Current Parent
- Conversation ID: `1f62d48c-db61-461b-8b1a-f4f52793938b`
- Updated: 2026-11-28T14:21:20Z

## Key Decisions Made
- Completed Survey Phase with 3 parallel Explorers; diagnosed 100% SQLite spam, 38,936 recoverable stub explanations, `is_negative_stem DESC` inversion, HTML double-escaping in plaintext JSON vs `escapeHtml()`, raw `topic_hint` grouping, and SW v1 / OPFS staleness.
- Updated `PROJECT.md` with M_OVERHAUL_1..M_OVERHAUL_4 and Plain UTF-8 JSON contract.
- Dispatched M_OVERHAUL_1 (`inherit`) and M_OVERHAUL_2 (`flash`) in parallel with disjoint write ownership.

## Team Roster
| Agent | Type | Work Item | Status | Conv ID |
|-------|------|-----------|--------|---------|
| `teamwork_preview_explorer_overhaul_1` | `teamwork_preview_explorer` | Corpus, ETL, & Pack Builder Deep Probe | completed | `1040375b-08c3-4ffc-931b-bde8f9531b7f` |
| `teamwork_preview_explorer_overhaul_2` | `teamwork_preview_explorer` | Curriculum Taxonomy, Schemas & Editorial Reference | completed | `c39ab58c-1af3-427e-a230-d0f70c8fbb71` |
| `teamwork_preview_explorer_overhaul_3` | `teamwork_preview_explorer` | Frontend Rendering, PWA Server & Live Site Probe | completed | `18a9d186-748c-4445-b31e-1dd0ed654dd8` |
| `teamwork_preview_worker_m1_overhaul` | `teamwork_preview_worker` (`inherit`) | M_OVERHAUL_1: Corpus Sanitization, Taxonomy & Classifier/Compiler | in-progress | `0bf7f56f-18e9-440c-92f9-86f09707edb0` |
| `teamwork_preview_worker_m2_overhaul` | `teamwork_preview_worker` (`flash`) | M_OVERHAUL_2: Frontend PWA, SW v2, Server & Docs Overhaul | completed | `e7783358-38d9-4a35-a682-91789bd6f63e` |

## Succession Status
- Succession required: no
- Spawn count: 5 / 16
- Pending subagents: `0bf7f56f-18e9-440c-92f9-86f09707edb0`
- Predecessor: none (fresh orchestrator_2 for follow-up overhaul)
- Successor: not yet spawned

## Active Timers
- Heartbeat cron: `ddbe74de-ad9c-4141-b70c-d518f8e7bb1a/task-22`
- Safety timer: setting 600s any-message timer

## Artifact Index
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md` — Authoritative user request + follow-up overhaul spec
- `/data/user/0/com.agy/files/medatlas_engine/PROJECT.md` — Project architecture & milestone index
- `/data/user/0/com.agy/files/.gemini/config/rules/tiered-model-orchestration.md` — Tiered model orchestration guardrails
- `/data/user/0/com.agy/files/.gemini/config/skills/turrit-medatlas-pipeline/SKILL.md` — Domain skill for Turrit/MedAtlas
