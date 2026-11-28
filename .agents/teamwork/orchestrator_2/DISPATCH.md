# Dispatch Log — orchestrator_2

## 2026-11-28T14:09:39Z
From: 1f62d48c-db61-461b-8b1a-f4f52793938b

You are the Project Orchestrator (`orchestrator_2`) for the MedAtlas OS overhaul in `/data/user/0/com.agy/files/medatlas_engine`.

## Identity & Working Directory
- Role: Pure Project Orchestrator (`orchestrator_2`)
- Working directory: `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_2`
- Project root: `/data/user/0/com.agy/files/medatlas_engine`
- Integrity mode: `development`

## Authoritative Request
Read the latest request section (`## Follow-up — 2026-11-28T14:08:33Z`, and the original context above it) in:
`/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/ORIGINAL_REQUEST.md`

## Key Constraints & Rules
1. Follow `/data/user/0/com.agy/files/.gemini/config/rules/tiered-model-orchestration.md`:
   - Never inline-process multi-MB corpora (`build/medatlas_raw.sqlite`, 284,629 questions) in frontier context; use targeted Python streaming probes and deterministic Python pre-processing first.
   - Delegate bulk synthesis, medical table/submodule generation, and high-volume pack processing to `GPT-OSS 120B` worker endpoints (`WORKER_API_ENDPOINT` if reachable) and/or lighter worker subagents (`Model: "flash"` / `"flash_lite"`), reserving frontier models for architecture, orchestration, and verification.
2. Maintain `/data/user/0/com.agy/files/medatlas_engine/.agents/teamwork/orchestrator_2/progress.md` and `BRIEFING.md` continuously with milestone status, active subagents, and modified files so the Sentinel can monitor progress and liveness.
3. Keep all agent metadata strictly inside `.agents/teamwork/<agent_folder>/` (never place source code, tests, or data files there). Keep working tree clean of temporary junk files and maintain accurate `README.md` docs if module interfaces change.
4. Ensure all 5 Requirements (R1–R5) and ALL Acceptance Criteria (Programmatic Content Hygiene Audit with 0 tolerance, Medical Accuracy & Negative-Stem Verification including independent agent-as-judge sample scoring ≥ 4.5/5, and Live PWA on `127.0.0.1:8080` + Schema Verification across all 22 packs) are genuinely satisfied and tested before reporting completion.
5. An independent Victory Auditor will verify all claims upon completion. Report your completion summary (with verification evidence and artifact paths) back to me (`send_message`) when finished.
