# BRIEFING — 2026-11-28T14:09:30Z

## Mission
Route, monitor, and independently verify the overhaul of MedAtlas OS (study content pipeline, medical taxonomy mapping, negative-stem handling, frontend rendering, 22-pack rebuild, and live PWA verification) in `/data/user/0/com.agy/files/medatlas_engine`.

## 🔒 My Identity
- Archetype: sentinel
- Working directory: /data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/sentinel_2
- Orchestrator: ddbe74de-ad9c-4141-b70c-d518f8e7bb1a
- Victory Auditor: [to be spawned on victory claim]

## 🔒 Key Constraints
- No technical decisions — relay only
- Victory Audit is MANDATORY before reporting completion
- Integrity mode: development
- Parent caller ID: c6568b33-ef3a-4004-8560-750de3af2b84 (report back via send_message)
- Tiered model orchestration: follow `/data/user/0/com.agy/files/.gemini/config/rules/tiered-model-orchestration.md` (deterministic Python pre-processing first; delegate bulk synthesis to GPT-OSS 120B / flash / flash_lite workers)

## Routing Decision
- **Path**: General (`teamwork_preview_orchestrator`)
- **Rationale**: Multi-part overhaul spanning SQLite corpus sanitization (`build/medatlas_raw.sqlite`), medical taxonomy classification, negative-stem-aware synthesis across 22 packs, frontend rendering (`app/js/*`), schema validation, and live PWA verification (`127.0.0.1:8080`). No pre-flight dependency audit required per Route Summary.

## User Context
- **Last user request**: Follow-up — 2026-11-28T14:08:33Z: Overhaul MedAtlas OS study content pipeline, medical taxonomy mapping, and frontend text rendering in `/data/user/0/com.agy/files/medatlas_engine`.
- **Pending clarifications**: none
- **Delivered results**: none

## Project Status
- **Phase**: in progress (orchestrator dispatched)
- **Progress Cron Task ID**: 1f62d48c-db61-461b-8b1a-f4f52793938b/task-26
- **Liveness Cron Task ID**: 1f62d48c-db61-461b-8b1a-f4f52793938b/task-27

## Victory Audit Status
- **Triggered**: no
- **Verdict**: pending
- **Retry count**: 0

## Artifact Index
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md` — Verbatim user request (see Follow-up — 2026-11-28T14:08:33Z)
- `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_2/` — Orchestrator working directory
