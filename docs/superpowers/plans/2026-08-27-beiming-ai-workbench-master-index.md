# 北冥商业文案 AI 工作台 Master Execution Index

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Execute the approved BeiMing AI Workbench design through four independently reviewable plans and publish one private, fully verified Sites deployment.

**Architecture:** A nested Sites repository supplies the Apple-style workbench, D1/R2 foundations, evidence-safe AI workflows, deterministic finance and immutable gates, and a paired Mac WPS companion. The four plans execute in dependency order; no later plan may recreate an earlier plan's auth, storage, artifact, workflow-run, finance/gate, or local-job ownership.

**Tech Stack:** `@openai/create-sites@0.2.0`, Vinext/React, TypeScript, Vitest, D1, R2, OpenAI Responses API, Node/Python Mac companion, WPS Office, Poppler, Sites private hosting.

**Spec:** `docs/superpowers/specs/2026-08-27-beiming-ai-workbench-design.md`

## Plan Order

| Order | Plan | Tasks | Produces | Must not start before |
| --- | --- | ---: | --- | --- |
| 1 | `2026-08-27-beiming-ai-workbench-01-foundation-preview.md` | 6 | Nested Site repo, Apple shell, first meaningful preview, owner-scoped D1/R2, artifact APIs, social card | Approved spec |
| 2 | `2026-08-27-beiming-ai-workbench-02-workflows-ai.md` | 12 | Rule package, shared `workflow_runs`, state/revision/evidence services, Responses/background/web search, ten-Skill routing, five workflow pages, dual drafts | Plan 01 complete |
| 3 | `2026-08-27-beiming-ai-workbench-03-finance-gates.md` | 15 | Deterministic finance, XLSX inspection, versioned gate registry, immutable gate history, review lanes, content/release predicates, finance/delivery UI | Plan 02 complete |
| 4 | `2026-08-27-beiming-ai-workbench-04-wps-deployment.md` | 8 | Device pairing/leases, Mac CLI, editable DOCX/WPS evidence chain, native acceptance, live model connection, private deployment | Plan 03 complete |

Total: 41 reviewable TDD tasks.

## Cross-Plan Ownership

- Plan 01 exclusively owns runtime binding access, authenticated user parsing, project ownership, project/source/artifact foundation tables, D1/R2 artifact storage, and the stable preview tab.
- Plan 02 exclusively owns the single shared `workflow_runs` table, rule compilation, revisions/frozen fields/conflicts/evidence/chapters/liaison/audit tables, semantic AI work, routing, and drafting workflows.
- Plan 03 exclusively owns finance tables/calculations, gate applications/runs/current projection, review sessions, release records, `assertContentGated`, and `evaluateReleaseEligibility`.
- Plan 04 exclusively owns local device/pairing/job tables, lease/HMAC protocol, Mac execution, WPS evidence import, live connection readiness, and Sites deployment.
- All byte-bearing artifacts use Plan 01 `putArtifact`; no later plan writes directly to R2.
- All AI and deterministic workflow attempts use Plan 02 `workflow_runs`; no later plan creates another run table.
- Plan 04 must call Plan 03 `assertContentGated` before creating a formal document job; imported WPS evidence starts an unassessed human review and cannot self-approve.

## Execution Gates

1. In Plan 01, stop planned source edits after the bounded real-content slice compiles. Run one `curl` against the exact dev URL, then use `open_in_codex` once and retain that tab ID. Continue only after the preview handoff.
2. Start exactly one image-generation subagent only after the first preview. It must not call Sites tools or edit the Site checkout.
3. At the end of each task, run its focused tests and commit only its files in the nested Site repository.
4. At the end of each plan, run its complete test/build command before starting the next plan.
5. Do not configure or expose `OPENAI_API_KEY` in source. Plan 04 pauses the live/deployment gate if secure key creation or reuse is unavailable.
6. Do not bypass macOS Automation/TCC if WPS control is denied. Ask the user to approve the normal WPS permission and rerun preflight.
7. `release_eligible=true` never changes the project stage by itself. Only the authenticated owner's explicit release request may create `final_delivery`.
8. The final Site remains owner-only. Any change to shared/public access requires a separate approval that names the resolved access level.

## Recommended Execution Method

Use `superpowers:subagent-driven-development` with one fresh implementer per task and two review gates:

1. specification/plan compliance review;
2. code quality and test review.

Only one task implementer may edit the shared Site checkout at a time. Research or image agents may run concurrently only when they do not edit the checkout or call Sites tools.
