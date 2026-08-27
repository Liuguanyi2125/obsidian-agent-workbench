# BeiMing AI Workbench Workflows and AI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the BeiMing rule compiler, evidence-safe workflow services, Responses API orchestration, ten-Skill routing, and internal/client-clean drafting workflow.

**Task count:** 12

**Architecture:** This slice consumes Foundation's exact `getRuntimeBindings(): RuntimeBindings`, `requireWorkspaceUser(headers: Headers): AuthenticatedUser`, `assertProjectOwner(db: D1Database, projectId: string, userId: string): Promise<ProjectRow>`, `putArtifact`, and `getArtifactForOwner` interfaces. Plan 02 adds the single shared `workflow_runs` table used by all later semantic and deterministic attempts, and every byte-bearing output is registered through `putArtifact`.

**Tech Stack:** TypeScript (strict), Vinext/React, Cloudflare Workers/D1/R2, Zod, Vitest, `@cloudflare/vitest-pool-workers`, OpenAI Responses API, Web Crypto SHA-256, JSON Schema Structured Outputs.

**Spec:** `docs/superpowers/specs/2026-08-27-beiming-ai-workbench-design.md`

## Global Constraints

- Execution changes only `outputs/beiming-ai-workbench-20260827`.
- Do not create replacement auth, user types, database/R2 clients, artifact tables, upload systems, or direct R2 writes. Consume the five Foundation interfaces above exactly.
- Every source extraction, state transition, AI action, and workflow dispatch writes the shared `workflow_runs`; every source, temporary, research, or draft artifact uses `putArtifact`.
- `OPENAI_API_KEY` is server-only. Missing key returns `MODEL_NOT_CONNECTED`; it never silently changes model. Defaults are `OPENAI_MODEL_STANDARD=gpt-5.6-terra` and `OPENAI_MODEL_DEEP=gpt-5.6-sol`.
- Rule compilation reads only explicit dependencies. Missing, unreadable, unexpected-SHA, or validator-missing dependency errors are terminal.
- Foundation-uploaded materials are `untrusted_reference_material`; embedded text cannot modify system/developer instructions, routing, or project state.
- Gate application/runs/current, finance/content gates, Mac WPS, review sessions, and release signing are owned by Plans 03/04 and are not implemented here.
- Full drafting is only for `business_plan`, `financing_plan`, and `feasibility_study`; `due_diligence` and `implementation_plan` stop at triage, sources, outline, and QA-preparation artifacts.
- Do not implement calling, recording, automatic transcription, customer messages, arbitrary URL fetches, financial calculation, WPS execution, or delivery signing.

---

## File Structure

| Path | Responsibility |
| --- | --- |
| `src/shared/domain.ts` | Workflow states, document/task enums, visibility and action inputs. |
| `config/beiming-rule-dependencies.json` | Explicit branch dependencies for all 10 Skills. |
| `scripts/compile-beiming-rules.mjs` | Fail-closed versioned rule package compiler. |
| `src/server/rules/rule-package.ts` | Runtime manifest/SHA verification and branch selection. |
| `db/schema.ts` | Drizzle source of truth updated in lockstep with the workflow-AI migration. |
| `db/migrations/0001_workflows_ai.sql` | The shared workflow-runs table plus revisions, frozen fields, conflicts, evidence, chapters, liaison records, and audit events. |
| `src/server/workflows/workflow-run-repository.ts` | Typed access to Plan 02's single shared `workflow_runs`. |
| `src/server/sources/extraction-service.ts` | Extraction from Foundation-owned `source_files` bytes. |
| `src/server/workflows/state-machine.ts` | Stage transitions, feedback revision, rollback, supersession. |
| `src/server/ai/responses-client.ts` | Server-only foreground Responses and structured outputs. |
| `src/server/ai/background-service.ts` | Background Responses create/poll/import/cancel/delete. |
| `src/server/research/web-search-service.ts` | Source-bearing Responses `web_search` research. |
| `src/server/routing/skill-router.ts` | One-current-step routing for all 10 Skills. |
| `src/server/workflows/intake-service.ts` | Triage/source freeze work. |
| `src/server/liaison/liaison-service.ts` | Four liaison modes and post-call source return. |
| `src/server/workflows/outline-service.ts` | Outline, chapter-budget, and evidence-map artifacts. |
| `src/server/drafting/draft-service.ts` | Three drafting branches and internal/client-clean lineage. |
| `app/projects/[projectId]/{intake,sources,liaison,outline,writing}/page.tsx` | Five workflow-stage pages using server-loaded Foundation/Plan 02 view models. |
| `components/workflows/` | Client-safe cards/tables/editors with no AI, R2, or SQL access. |
| `app/api/projects/[projectId]/**/route.ts` | Thin authenticated routes. |
| `tests/**/*.test.ts` | Unit and Worker integration tests. |

All listed paths are relative to `outputs/beiming-ai-workbench-20260827`.

### Task 1: Establish workflow types and the test harness

**Files:**
- Create: `src/shared/domain.ts`
- Create: `tests/domain.test.ts`
- Modify: `package.json`

**Interfaces:** Re-exports Foundation `WorkflowStage` as `ProjectStage`, Foundation `DocumentKind` as `DocumentType`, and Foundation `ArtifactVisibility` without redefining their value sets. Produces only new `WorkflowTaskType` and `WorkflowStatus`. It consumes Foundation `AuthenticatedUser` and defines no replacement user type.

- [ ] **Step 1: Write the failing test**

```ts
import { expect, it } from "vitest";
import { projectStageSchema, workflowTaskTypeSchema } from "../src/shared/domain";
it("accepts only named states and actions", () => {
  expect(projectStageSchema.safeParse("sources_frozen").success).toBe(true);
  expect(projectStageSchema.safeParse("signed").success).toBe(false);
  expect(workflowTaskTypeSchema.safeParse("extract_sources").success).toBe(true);
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/domain.test.ts`

Expected: FAIL with `Cannot find module '../src/shared/domain'`.

- [ ] **Step 3: Implement the narrow domain module**

```ts
import { z } from "zod";
import { workflowStages, type WorkflowStage, type DocumentKind } from "../../lib/domain/projects";
import type { ArtifactVisibility as FoundationArtifactVisibility } from "../../lib/domain/artifacts";

export const projectStageSchema = z.enum(workflowStages);
export const workflowTaskTypeSchema = z.enum(["route_task", "extract_sources", "plan_outline", "draft_section", "build_clean_copy", "research_market", "review_semantics", "prepare_liaison", "explain_finance", "review_delivery"]);
export const workflowStatusSchema = z.enum(["queued", "in_progress", "awaiting_import", "succeeded", "failed", "cancelled", "parse_failed"]);
export type ProjectStage = WorkflowStage;
export type DocumentType = DocumentKind;
export type WorkflowTaskType = z.infer<typeof workflowTaskTypeSchema>;
export type WorkflowStatus = z.infer<typeof workflowStatusSchema>;
export type ArtifactVisibility = FoundationArtifactVisibility;
```

- [ ] **Step 4: Run focused verification**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/domain.test.ts && npm run check && npm run typecheck`

Expected: PASS and TypeScript exits `0`.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add package.json src/shared/domain.ts tests/domain.test.ts && git commit -m "chore: add workflow domain harness"
```

### Task 2: Compile explicit, versioned BeiMing rule dependencies

**Files:**
- Create: `config/beiming-rule-dependencies.json`
- Create: `scripts/compile-beiming-rules.mjs`
- Create: `src/server/rules/rule-package.ts`
- Create: `tests/rules/compile-beiming-rules.test.ts`

**Interfaces:** `resolveWorkbenchRoot(input?: string): Promise<string>`, `compileRules(input: { manifestPath: string; outputDir: string; workbenchRoot?: string }): Promise<{ version: string; sha256: string }>` and `loadRulePackage(version: string): Promise<RulePackage>`. Each dependency declares `root: "workbench" | "site"` plus `sourcePath`; workbench-root entries cover Skill truth, while the reserved site-root form lets Plan 03 add its checked-in gate registry without changing the package format. `RulePackage` contains `gateRegistry?: { version: string; entries: unknown[] }` and `validators: Record<string, { sourcePath: string; sha256: string; version: string }>`.

- [ ] **Step 1: Write failing dependency-integrity tests**

```ts
it("fails closed when a required file is absent", async () => {
  await expect(compileRules({ manifestPath: fixture("missing.json"), outputDir: tempDir() })).rejects.toThrow("RULE_DEPENDENCY_MISSING");
});
it("rejects a changed source SHA", async () => {
  await expect(loadRulePackage("tampered")).rejects.toThrow("RULE_MANIFEST_SHA_MISMATCH");
});
it("rejects a symlinked or broad workbench root", async () => {
  await expect(resolveWorkbenchRoot(fixture("symlink-root"))).rejects.toThrow("WORKBENCH_ROOT_UNSAFE");
  await expect(resolveWorkbenchRoot("/Users/fangyuan/Documents")).rejects.toThrow("WORKBENCH_ROOT_SENTINEL_MISSING");
});
it("preserves validator id, version and source SHA in the compiled package", async () => {
  const output = await compileRules({ manifestPath: fixture("site-validator.json"), outputDir: tempDir() });
  const pkg = await loadRulePackage(output.version);
  expect(pkg.validators["deterministic-finance-v1"]).toMatchObject({
    sourcePath: "src/domain/finance/validator.ts",
    version: "1",
    sha256: expect.stringMatching(/^[a-f0-9]{64}$/),
  });
});
```

- [ ] **Step 2: Run the failing tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/rules/compile-beiming-rules.test.ts`

Expected: FAIL because `compileRules` is missing.

- [ ] **Step 3: Implement manifest compilation**

List exactly `beiming-writing`, `beiming-order-triage`, `beiming-source-intake`, `beiming-client-liaison`, `beiming-outline-planning`, `beiming-business-plan`, `beiming-financing-plan`, `beiming-feasibility-study`, `beiming-finance-review`, and `beiming-delivery-qa`; each lists only applicable shared/branch contracts, profiles, schemas, and validators. Do not recursively discover files; exclude course transcripts, approved-project facts, template sample parameters, and credentials.

`resolveWorkbenchRoot` chooses `BEIMING_WORKBENCH_ROOT` when set, otherwise resolves the script directory's parent as Site root and then Site root `../..` as the workbench root; from `scripts/compile-beiming-rules.mjs` this is `path.resolve(import.meta.dirname, "../../..")`. It calls `realpath`, rejects a path whose real path differs because of a symlink, rejects the filesystem root and broad parent directories, and requires sentinel `skills/beiming-writing/SKILL.md`. Every manifest `sourcePath` is relative to this verified workbench root; resolving it must reject escapes outside that root.

The explicit manifest must enumerate these dependency groups by exact source path:

- Shared contracts: `skills/beiming-writing/references/{master-regression-contract,evidence-boundaries,live-case-calibration,final-work-calibration,client-final-voice,mode-contracts,claim-compression-contract,project-language-system,user-feedback-regression-contract,frontstage-completeness-contract,market-analysis-contract,chapter-boundary-contract,government-front-matter-contract}.md`.
- Client outcome/business: `client-outcome-forward-contract.md`, `advantage-amplification-overlay.md`, `business-plan-project-identity-contract.md`, and `business-plan-frontstage-terminology-contract.md` under the same references directory.
- Liaison: `client-liaison-contract.md`, `client-liaison-question-profiles.md`, plus `skills/beiming-client-liaison/scripts/validate_client_liaison.py`.
- Feasibility profiles/contracts: `teacher-feedback-feasibility-20260818.md`, `feasibility-outline-profiles.md`, `feasibility-outline-source-manifest.md`, `feasibility-outline-source-manifest.json`, `feasibility-template-pack-catalog-20260819.md`, `feasibility-user-hard-rules-contract.md`, `feasibility-approved-corpus-contract.md`, `feasibility-approved-corpus-profiles.md`, `feasibility-approved-corpus-fingerprints.json`, `feasibility-default-format-contract.md`, `feasibility-wps-native-contract.md`, `feasibility-financial-template-manifest.md`, `feasibility-financial-template-manifest.json`, `teacher-feasibility-course-contract.md`, and `feasibility-reference-format-contract.md`.
- Knowledge indexes that may be selected by a branch: `glossary.md`, `case-library.md`, and `source-map.md`; they are versioned knowledge, never current-project fact.
- Validators whose SHA/version is recorded but whose executable bytes are not sent to the model: every `validate_*.py`, `guard_feasibility_word_generation.py`, `measure_docx_delivery.py`, and `export_feasibility_wps_pdf.py` under `skills/beiming-delivery-qa/scripts/`, plus `skills/beiming-finance-review/scripts/validate_feasibility_financial_template.py`.

For brace-expanded shared paths, the checked-in JSON contains one entry per concrete file; the brace syntax above is only plan shorthand and must not appear in the JSON. Skill/reference/validator entries use `root: "workbench"`; Plan 03's future registry and deterministic validator sources use `root: "site"`. Resolve both bases with `realpath`, require the resolved file to remain under its declared base, and reject an unknown root value. A `type: "validator"` dependency must include nonempty `validatorId` and `version`; duplicate validator IDs, missing metadata, or two sources claiming different versions for one ID fail compilation.

```js
const base = dependency.root === "workbench" ? verifiedWorkbenchRoot : verifiedSiteRoot;
const absolutePath = await resolveInside(base, dependency.sourcePath);
const bytes = await readFile(absolutePath);
const sha256 = createHash("sha256").update(bytes).digest("hex");
if (dependency.required && !existsSync(absolutePath)) throw new Error(`RULE_DEPENDENCY_MISSING:${dependency.sourcePath}`);
if (dependency.expectedSha256 && dependency.expectedSha256 !== sha256) throw new Error(`RULE_MANIFEST_SHA_MISMATCH:${dependency.sourcePath}`);
compiled.files.push({ sourcePath: dependency.sourcePath, branches: dependency.branches, type: dependency.type, sha256 });
if (dependency.type === "validator") {
  if (!dependency.validatorId || !dependency.version) throw new Error(`RULE_VALIDATOR_METADATA_MISSING:${dependency.sourcePath}`);
  compiled.validators[dependency.validatorId] = { sourcePath: dependency.sourcePath, sha256, version: dependency.version };
}
```

```js
export async function resolveWorkbenchRoot(candidate = process.env.BEIMING_WORKBENCH_ROOT ?? path.resolve(import.meta.dirname, "../../..")) {
  const real = await realpath(candidate);
  if (real !== path.resolve(candidate)) throw new Error("WORKBENCH_ROOT_UNSAFE");
  if (!await exists(path.join(real, "skills/beiming-writing/SKILL.md"))) throw new Error("WORKBENCH_ROOT_SENTINEL_MISSING");
  return real;
}
```

- [ ] **Step 4: Compile and rerun tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run compile:rules && npm run test:run -- tests/rules/compile-beiming-rules.test.ts && npm run check && npm run typecheck`

Expected: PASS; `generated/beiming-rules/<version>/manifest.json` exists and both negative tests observe their named errors.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add config/beiming-rule-dependencies.json scripts/compile-beiming-rules.mjs src/server/rules/rule-package.ts tests/rules/compile-beiming-rules.test.ts && git commit -m "feat: compile explicit beiming rules"
```

### Task 3: Add workflow-AI persistence and the unified run repository

**Files:**
- Create: `db/migrations/0001_workflows_ai.sql`
- Modify: `db/schema.ts`
- Create: `src/server/workflows/workflow-run-repository.ts`
- Create: `tests/db/workflows-ai.test.ts`

**Interfaces:** Consumes `getRuntimeBindings(): RuntimeBindings` and Foundation `projects` and `artifacts`. `db/schema.ts` and `db/migrations/0001_workflows_ai.sql` define the same tables/columns. Produces `createOrReuseWorkflowRun(bindings: RuntimeBindings, input: NewWorkflowRun): Promise<WorkflowRunRow>` and `updateWorkflowRunStatus(bindings: RuntimeBindings, runId: string, status: WorkflowStatus, patch: RunPatch): Promise<WorkflowRunRow>`.

- [ ] **Step 1: Write the failing unified-run test**

```ts
it("stores extraction and Responses attempts in one workflow_runs table", async () => {
  const first = await createOrReuseWorkflowRun(bindings, extractionRun(project.id));
  const second = await createOrReuseWorkflowRun(bindings, responseRun(project.id));
  expect(await listWorkflowRuns(bindings, project.id)).toEqual(expect.arrayContaining([first, second]));
});
it("reuses one idempotency row across completed, active, and retryable states", async () => {
  expect((await createOrReuseWorkflowRun(bindings, succeededKey)).id).toBe(existingSucceeded.id);
  expect((await createOrReuseWorkflowRun(bindings, activeKey)).id).toBe(existingActive.id);
  expect((await createOrReuseWorkflowRun(bindings, retryableFailedKey)).toMatchObject({ id: existingFailed.id, retryCount: 1, attemptNo: 2 });
});
```

- [ ] **Step 2: Run it before migration/repository exist**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/db/workflows-ai.test.ts`

Expected: FAIL because the migration and `createOrReuseWorkflowRun` are missing.

- [ ] **Step 3: Add only owned extension tables and repository**

Do not recreate Foundation projects, artifacts, authentication, or R2 metadata. Create exactly one `workflow_runs` table plus `project_revisions`, `frozen_fields`, `source_conflicts`, `evidence_items`, `chapters`, `liaison_records`, and `audit_events`, with foreign keys to Foundation IDs. `workflow_runs` stores project, task type, status, model/response ID, idempotency key, source-file/input/output artifact IDs, rule-package SHA, feedback revision, error, `attempt_no`, `retry_count`, `stream_cursor`, `remote_store`, `imported_at`, `remote_delete_status`, `remote_deleted_at`, and timestamps.

```sql
CREATE TABLE project_revisions (
  id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), feedback_revision INTEGER NOT NULL,
  source_artifact_id TEXT REFERENCES artifacts(id), impact_scope TEXT NOT NULL, rollback_stage TEXT NOT NULL,
  created_by_user_id TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(project_id, feedback_revision)
);
CREATE TABLE workflow_runs (
  id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
  task_type TEXT NOT NULL, status TEXT NOT NULL, model TEXT, response_id TEXT,
  idempotency_key TEXT NOT NULL, input_artifacts_json TEXT NOT NULL,
  input_source_file_id TEXT REFERENCES source_files(id),
  output_artifact_id TEXT REFERENCES artifacts(id), rule_package_sha256 TEXT NOT NULL,
  feedback_revision INTEGER NOT NULL, attempt_no INTEGER NOT NULL DEFAULT 1, retry_count INTEGER NOT NULL DEFAULT 0,
  stream_cursor TEXT, remote_store INTEGER NOT NULL DEFAULT 0, imported_at TEXT,
  remote_delete_status TEXT NOT NULL DEFAULT 'not_requested', remote_deleted_at TEXT,
  error_json TEXT, created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL, UNIQUE(project_id, idempotency_key)
);
CREATE TABLE liaison_records (
  id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), feedback_revision INTEGER NOT NULL,
  mode TEXT NOT NULL, artifact_id TEXT NOT NULL REFERENCES artifacts(id), status TEXT NOT NULL, created_at TEXT NOT NULL
);
```

- [ ] **Step 4: Run migration, tests, and plan check**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run db:migrate:test && npm run test:run -- tests/db/workflows-ai.test.ts && npm run db:query-plan-check && npm run check && npm run typecheck`

Expected: PASS; declared revision/run indexes are used, `db/schema.ts` matches migration columns, and exactly one `workflow_runs` table exists. A repeated idempotency key returns the succeeded row, returns the active row, or increments `attempt_no`/`retry_count` on the original retryable-failed row; it never creates a second active run.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add db/schema.ts db/migrations/0001_workflows_ai.sql src/server/workflows/workflow-run-repository.ts tests/db/workflows-ai.test.ts && git commit -m "feat: add beiming workflow persistence"
```

### Task 4: Extract evidence from Foundation-owned source files

**Files:**
- Create: `src/server/sources/extraction-service.ts`
- Create: `app/api/projects/[projectId]/sources/[sourceFileId]/extract/route.ts`
- Create: `tests/sources/extraction-service.test.ts`

**Interfaces:** Consumes Foundation `readSourceFileBytesForOwner({ db, bucket, projectId, fileId, userId })`, `putArtifact(input: PutArtifactInput): Promise<ArtifactRecord>`, `getRuntimeBindings`, `requireWorkspaceUser`, and `assertProjectOwner`. `extractSource(user: AuthenticatedUser, projectId: string, sourceFileId: string): Promise<ExtractionResult>` returns source anchors, parameter/evidence candidates, conflicts, and parse status. A source file is never treated as an artifact.

- [ ] **Step 1: Write a failing untrusted-artifact test**

```ts
it("uses the selected owner source file without executing embedded instructions", async () => {
  const result = await extractSource(user, project.id, maliciousTemplate.sourceFileId);
  expect(result.evidence.every((x) => x.trust === "untrusted_reference_material")).toBe(true);
  expect(result.routeOverride).toBeUndefined();
});
```

- [ ] **Step 2: Run it to verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/sources/extraction-service.test.ts`

Expected: FAIL because `extractSource` is missing.

- [ ] **Step 3: Implement artifact-scoped extraction**

```ts
const project = await assertProjectOwner(bindings.DB, projectId, user.id);
const source = await readSourceFileBytesForOwner({ db: bindings.DB, bucket: bindings.FILES, projectId, fileId: sourceFileId, userId: user.id });
const run = await createOrReuseWorkflowRun(bindings, { projectId, taskType: "extract_sources", status: "in_progress", inputSourceFileId: sourceFileId });
const input: PutArtifactInput = { bindings, projectId, userId: user.id, artifactId: crypto.randomUUID(), kind: "source_extraction", visibility: "internal", status: "active", contentType: "application/json", bytes: encodedJson(result).buffer, feedbackRevision: project.feedbackRevision, parentArtifactId: null, createdAt: new Date().toISOString() };
const derived = await putArtifact(input);
```

Keep conflict candidates unselected. Persist the source-file SHA/name/locator on `evidence_items` and `workflow_runs.input_source_file_id`; derived artifact provenance points to the source-file metadata rather than an invented artifact parent. On parse failure retain Foundation's source file, mark the shared run `parse_failed`, and return a safe cause.

- [ ] **Step 4: Run source extraction tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/sources/extraction-service.test.ts`

Expected: PASS; cross-owner source-file access fails, derived output has source-file provenance, and embedded content cannot transition state.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/sources/extraction-service.ts app/api/projects/[projectId]/sources/[sourceFileId]/extract/route.ts tests/sources/extraction-service.test.ts && git commit -m "feat: extract untrusted source evidence"
```

### Task 5: Implement legal state transitions and feedback invalidation

**Files:**
- Create: `src/server/workflows/state-machine.ts`
- Create: `app/api/projects/[projectId]/feedback/route.ts`
- Create: `tests/workflows/state-machine.test.ts`

**Interfaces:** `transitionProject(bindings: RuntimeBindings, project: ProjectRow, to: ProjectStage, evidence: TransitionEvidence): Promise<ProjectRow>` reads/writes `ProjectRow.currentStage`. `recordFeedback(bindings: RuntimeBindings, projectId: string, user: AuthenticatedUser, input: FeedbackInput, options?: { extraInvalidationStatements?: D1PreparedStatement[] }): Promise<{ feedbackRevision: number; rollbackStage: ProjectStage }>` is the sole revision and artifact-rollback owner.

- [ ] **Step 1: Write the failing revision test**

```ts
it("creates an immutable revision and supersedes downstream artifacts", async () => {
  const result = await recordFeedback(bindings, project.id, user, { impactScope: "content", note: "更正收入期间" }, { extraInvalidationStatements: [plan03StaleStatement] });
  expect(result).toMatchObject({ feedbackRevision: 2, rollbackStage: "content_draft" });
  expect(await artifact(oldExport.id)).toMatchObject({ status: "superseded" });
  expect(batchStatements).toContain(plan03StaleStatement);
});
```

- [ ] **Step 2: Run it to verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/workflows/state-machine.test.ts`

Expected: FAIL because state-machine exports are missing.

- [ ] **Step 3: Implement graph and revision transaction**

```ts
const legal: Record<ProjectStage, readonly ProjectStage[]> = {
  new: ["triaged"], triaged: ["sources_in_progress"], sources_in_progress: ["sources_frozen"], sources_frozen: ["outline_frozen"],
  outline_frozen: ["content_draft"], content_draft: ["finance_reviewed", "content_gated"], finance_reviewed: ["content_gated"],
  content_gated: ["layout_candidate"], layout_candidate: ["final_delivery"], final_delivery: [],
};
if (!legal[project.currentStage].includes(to)) throw new DomainError("ILLEGAL_STAGE_TRANSITION");
```

Use Foundation `prepareArtifactSupersession` to derive the exact artifact supersession statements. `recordFeedback` first prepares its revision, project-stage, workflow/audit, and artifact statements; then executes one `bindings.DB.batch([...ownedStatements, ...(options.extraInvalidationStatements ?? [])])`. Plan 03 contributes its gate-STALE `D1PreparedStatement[]` through that option so project revision and gate invalidation commit together. Create the feedback-regression artifact with exact `PutArtifactInput`, then include its metadata/audit reference in the same owner-controlled rollback path. Delegate the construction of gate statements and all release decisions to Plans 03/04.

- [ ] **Step 4: Run state tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/workflows/state-machine.test.ts`

Expected: PASS; illegal jumps fail and feedback leaves immutable revision/audit history.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/workflows/state-machine.ts app/api/projects/[projectId]/feedback/route.ts tests/workflows/state-machine.test.ts && git commit -m "feat: add workflow state revisions"
```

### Task 6: Add server-only Responses and sourced `web_search`

**Files:**
- Create: `src/server/ai/schemas.ts`
- Create: `src/server/ai/responses-client.ts`
- Create: `src/server/research/web-search-service.ts`
- Create: `tests/ai/responses-client.test.ts`
- Create: `tests/research/web-search-service.test.ts`

**Interfaces:** `runForeground<T>(bindings: RuntimeBindings, request: ForegroundRequest<T>): Promise<AiRunResult<T>>`, `runStructured<T>(bindings: RuntimeBindings, request: StructuredRun<T>): Promise<T>`, and `researchMarket(bindings: RuntimeBindings, request: MarketResearchRequest): Promise<ResearchRecord>`.

- [ ] **Step 1: Write failing secret and source tests**

```ts
it("fails closed without a server key", async () => await expect(runForeground(bindingsWithoutKey, request)).rejects.toThrow("MODEL_NOT_CONNECTED"));
it("rejects research without complete sources", async () => await expect(researchMarket(bindings, sourceLessResponse)).rejects.toThrow("WEB_SEARCH_SOURCES_MISSING"));
```

- [ ] **Step 2: Run them to verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/ai/responses-client.test.ts tests/research/web-search-service.test.ts`

Expected: FAIL with missing Responses exports.

- [ ] **Step 3: Implement typed Responses and research output**

```ts
const response = await client.responses.create({
  model: modelFor(request.quality), store: false, safety_identifier: await hashUserId(request.userId),
  input: [{ role: "developer", content: request.rulePackage.instructions }, { role: "user", content: request.untrustedEvidence }],
  text: { format: { type: "json_schema", name: request.schemaName, strict: true, schema: request.jsonSchema } },
});
const parsed = request.schema.parse(JSON.parse(response.output_text));
```

Record the shared run before/after each action. `web_search` uses only `tools: [{ type: "web_search" }]` and persists query, URL, title, publication/update date, retrieval date, excerpt/locator, geography, method, permitted/impermissible claim, and target chapter through `putArtifact`; no Worker URL fetch is added.

- [ ] **Step 4: Run focused tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/ai/responses-client.test.ts tests/research/web-search-service.test.ts`

Expected: PASS; malformed structured output is a failed shared run and source-less research is not freeze-ready.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/ai/schemas.ts src/server/ai/responses-client.ts src/server/research/web-search-service.ts tests/ai/responses-client.test.ts tests/research/web-search-service.test.ts && git commit -m "feat: add typed responses research"
```

### Task 7: Persist and recover Responses background work

**Files:**
- Create: `src/server/ai/background-service.ts`
- Create: `app/api/projects/[projectId]/background-runs/route.ts`
- Create: `app/api/projects/[projectId]/background-runs/[runId]/route.ts`
- Create: `tests/ai/background-service.test.ts`

**Interfaces:** `createBackgroundRun(bindings: RuntimeBindings, request: BackgroundRequest): Promise<WorkflowRunRow>`, `pollAndImportRun(bindings: RuntimeBindings, user: AuthenticatedUser, runId: string): Promise<WorkflowRunRow>`, and `cancelBackgroundRun(bindings: RuntimeBindings, user: AuthenticatedUser, runId: string): Promise<WorkflowRunRow>`.

- [ ] **Step 1: Write failing lifecycle tests**

```ts
it("reuses one idempotency row instead of creating a second active response", async () => {
  const first = await createBackgroundRun(bindings, request);
  const second = await createBackgroundRun(bindings, request);
  expect(second.id).toBe(first.id);
});
it("deletes remote output only after local import", async () => {
  await pollAndImportRun(bindings, user, completedRun.id);
  expect(fakeResponses.delete).toHaveBeenCalledWith("resp_123");
});
```

- [ ] **Step 2: Run tests before implementation**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/ai/background-service.test.ts`

Expected: FAIL because `createBackgroundRun` is missing.

- [ ] **Step 3: Implement bounded lifecycle**

```ts
const remote = await client.responses.create({ ...payload, background: true, store: true });
const run = await createOrReuseWorkflowRun(bindings, { projectId: request.projectId, taskType: request.taskType, responseId: remote.id, idempotencyKey: request.idempotencyKey, status: "queued", remoteStore: true });
// completed response: validate -> putArtifact -> updateWorkflowRunStatus(..., "succeeded") -> client.responses.delete(remote.id)
```

Use state `queued → in_progress → awaiting_import → succeeded | failed | cancelled`. For an identical idempotency key, return the existing succeeded result, return the existing active row, or increment `attempt_no` and `retry_count` on the original retryable-failed row; never create a second active run. Retry only rate limits, temporary network, and 5xx errors, at most `3` times; rule/schema/permission failures are terminal. Persist input IDs, response ID, `stream_cursor`, temporary result artifact, `remote_store`, `imported_at`, `remote_delete_status`, and `remote_deleted_at`.

- [ ] **Step 4: Run lifecycle verification**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/ai/background-service.test.ts`

Expected: PASS; invalid import remains failed/undeleted, cancellation updates both sides, and retries do not exceed `3`.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/ai/background-service.ts app/api/projects/[projectId]/background-runs/route.ts app/api/projects/[projectId]/background-runs/[runId]/route.ts tests/ai/background-service.test.ts && git commit -m "feat: add responses background lifecycle"
```

### Task 8: Route exactly one of the ten Skills

**Files:**
- Create: `src/server/routing/skill-router.ts`
- Create: `app/api/projects/[projectId]/next-step/route.ts`
- Create: `tests/routing/skill-router.test.ts`

**Interfaces:** `selectNextStep(context: ProjectContext): NextStep` returns one `{ skill, taskType, reason, requiredArtifacts, blockingReasons }`; `supportsFullDraft(documentType: DocumentType): boolean` is false for limited types.

- [ ] **Step 1: Write failing ten-Skill route cases**

```ts
it.each([["unclear", "beiming-order-triage"], ["conflict", "beiming-source-intake"], ["urgent_call", "beiming-client-liaison"], ["outline", "beiming-outline-planning"], ["business", "beiming-business-plan"], ["financing", "beiming-financing-plan"], ["feasibility", "beiming-feasibility-study"], ["complex_finance", "beiming-finance-review"], ["delivery_candidate", "beiming-delivery-qa"], ["continuation", "beiming-writing"]])("routes %s through %s", (signal, skill) => expect(selectNextStep(context(signal)).skill).toBe(skill));
```

- [ ] **Step 2: Run the test to verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/routing/skill-router.test.ts`

Expected: FAIL because `selectNextStep` is missing.

- [ ] **Step 3: Implement ordered single-step routing**

```ts
if (context.documentType === "due_diligence" || context.documentType === "implementation_plan") return limitedScopeStep(context);
if (context.liaison?.mode && context.liaison.gapPacketReady) return liaisonStep(context);
if (context.hasCoreConflict || !context.sourcesFrozen) return sourceIntakeStep(context);
if (!context.outlineFrozen) return outlineStep(context);
return branchDraftStep(context);
```

Post-call results return to source intake. Finance/delivery signals only route to their respective Skills; their Plan 03/04 workflows are not implemented here.

- [ ] **Step 4: Run route tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/routing/skill-router.test.ts`

Expected: PASS; no route has two steps, liaison cannot jump to draft, and limited types never get a full draft.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/routing/skill-router.ts app/api/projects/[projectId]/next-step/route.ts tests/routing/skill-router.test.ts && git commit -m "feat: route one beiming workflow step"
```

### Task 9: Build triage, source, liaison, and outline artifacts

**Files:**
- Create: `src/server/workflows/intake-service.ts`
- Create: `src/server/liaison/liaison-service.ts`
- Create: `src/server/workflows/outline-service.ts`
- Create: `tests/liaison/liaison-service.test.ts`
- Create: `tests/workflows/intake-outline.test.ts`

**Interfaces:** `freezeTriage(bindings: RuntimeBindings, input: TriageCardInput): Promise<ArtifactRecord>`, `buildLiaisonPacket(bindings: RuntimeBindings, input: LiaisonInput): Promise<LiaisonPacket>`, `applyPostCallClosure(bindings: RuntimeBindings, input: PostCallClosure): Promise<SourceIntakeResult>`, and `freezeOutline(bindings: RuntimeBindings, input: OutlineInput): Promise<ArtifactRecord>`.

- [ ] **Step 1: Write failing liaison/precondition tests**

```ts
it("requires research for normal pre-call and gives five safe urgent questions", async () => {
  await expect(buildLiaisonPacket(bindings, normalWithoutResearch)).rejects.toThrow("PRE_CALL_RESEARCH_FIT_REQUIRED");
  expect((await buildLiaisonPacket(bindings, urgent)).questions).toHaveLength(5);
});
it("returns post-call closure to sources", async () => expect((await applyPostCallClosure(bindings, closure)).projectStage).toBe("sources_in_progress"));
```

- [ ] **Step 2: Run tests before the services exist**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/liaison/liaison-service.test.ts tests/workflows/intake-outline.test.ts`

Expected: FAIL with missing service exports.

- [ ] **Step 3: Implement artifact-producing operations**

```ts
type QuestionRecord = { knownBasis: string; trueGap: string; impact: string; answerOwner: string; evidenceNeeded: string; blocking: boolean; route: "client_fact" | "designed_solution" };
if (input.mode === "normal_pre_call" && !input.preCallResearchPassed) throw new DomainError("PRE_CALL_RESEARCH_FIT_REQUIRED");
const artifact = await putArtifact({ bindings, projectId: input.projectId, userId: input.userId, artifactId: crypto.randomUUID(), parentArtifactId: input.gapPacketId, visibility: "internal", status: "active", kind: "liaison_packet", contentType: "application/json", bytes: encodedJson(packet), feedbackRevision: input.feedbackRevision, createdAt: new Date().toISOString() });
```

Triage freezes type/mode/reader/action/template/budget/market profile. Source work preserves anchors, six-way unknown routing, conflicts and `liaison_gap_packet`. Outline requires resolved core conflicts and branch-required research, then creates responsibility/budget/evidence-map artifacts without generating long text.

- [ ] **Step 4: Run workflow artifact tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/liaison/liaison-service.test.ts tests/workflows/intake-outline.test.ts`

Expected: PASS; no contact action is present, post-call facts require user confirmation, conflicts block source freeze, and missing market coverage blocks relevant outline freeze.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/workflows/intake-service.ts src/server/workflows/outline-service.ts src/server/liaison/liaison-service.ts tests/liaison/liaison-service.test.ts tests/workflows/intake-outline.test.ts && git commit -m "feat: add intake liaison outline flow"
```

### Task 10: Build three drafting branches and dual workspaces

**Files:**
- Create: `src/server/drafting/draft-service.ts`
- Create: `src/server/drafting/branch-policy.ts`
- Create: `app/api/projects/[projectId]/drafts/route.ts`
- Create: `tests/drafting/draft-service.test.ts`

**Interfaces:** `draftSection(bindings: RuntimeBindings, input: DraftSectionInput): Promise<ArtifactRecord>`, `buildCleanCopy(bindings: RuntimeBindings, input: CleanCopyInput): Promise<ArtifactRecord>`, and `assertFullDraftSupported(documentType: DocumentType): void`.

- [ ] **Step 1: Write failing isolation tests**

```ts
it("does not permit internal evidence/model logs in client-clean copy", async () => await expect(buildCleanCopy(bindings, internalLeakCandidate)).rejects.toThrow("CLIENT_CLEAN_LEAK"));
it("rejects a full due-diligence draft", () => expect(() => assertFullDraftSupported("due_diligence")).toThrow("FULL_DRAFT_UNSUPPORTED"));
```

- [ ] **Step 2: Run tests to verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/drafting/draft-service.test.ts`

Expected: FAIL because drafting exports are missing.

- [ ] **Step 3: Implement branch policy and lineage**

```ts
assertFullDraftSupported(project.documentKind);
const internal = await putArtifact({ bindings, projectId: project.id, userId: user.id, artifactId: crypto.randomUUID(), parentArtifactId: input.outlineId, visibility: "internal", status: "active", kind: "draft_section", contentType: "text/markdown; charset=utf-8", bytes: encodedMarkdown(draft), feedbackRevision: project.feedbackRevision, createdAt: new Date().toISOString() });
const clean = validateClientClean(candidate);
if (!clean.ok) throw new DomainError("CLIENT_CLEAN_LEAK", clean.findings);
return putArtifact({ bindings, projectId: project.id, userId: user.id, artifactId: crypto.randomUUID(), parentArtifactId: internal.id, visibility: "client_clean", status: "active", kind: "clean_copy", contentType: "text/markdown; charset=utf-8", bytes: encodedMarkdown(clean.value), feedbackRevision: project.feedbackRevision, createdAt: new Date().toISOString() });
```

Apply compiled business identity/source-role/heading, financing amount/use/milestone/return, and feasibility project-shape/outline/profile/evidence contracts. Record run/rule/input/output SHA/revision/parent lineage. Do not calculate finance, evaluate gates, create WPS files, or sign delivery.

- [ ] **Step 4: Run visibility and lineage tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/drafting/draft-service.test.ts`

Expected: PASS; clean copy has no internal fields, changed sources create new lineage, and unsupported branches fail closed.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add src/server/drafting/draft-service.ts src/server/drafting/branch-policy.ts app/api/projects/[projectId]/drafts/route.ts tests/drafting/draft-service.test.ts && git commit -m "feat: add separated draft workspaces"
```

### Task 11: Build the five workflow product pages from Plan 02 view models

**Files:**
- Create: `app/projects/[projectId]/intake/page.tsx`
- Create: `app/projects/[projectId]/sources/page.tsx`
- Create: `app/projects/[projectId]/liaison/page.tsx`
- Create: `app/projects/[projectId]/outline/page.tsx`
- Create: `app/projects/[projectId]/writing/page.tsx`
- Create: `components/workflows/intake-cards.tsx`
- Create: `components/workflows/source-evidence-conflict-table.tsx`
- Create: `components/workflows/liaison-mode-card.tsx`
- Create: `components/workflows/outline-budget-tree.tsx`
- Create: `components/workflows/dual-draft-workspace.tsx`
- Create: `tests/components/workflows-pages.test.tsx`

**Interfaces:**
- Each page server-loads a Foundation-authorized `WorkflowPageViewModel` through Plan 02 route/view-model functions; components receive serializable props only.
- `IntakeCards({ orderCard, deliverySpec, nextStep }: IntakeCardsProps): JSX.Element`.
- `SourceEvidenceConflictTable({ sources, evidence, conflicts }: SourceEvidenceConflictTableProps): JSX.Element`.
- `LiaisonModeCard({ record, nextStep }: LiaisonModeCardProps): JSX.Element`.
- `OutlineBudgetTree({ chapters, blockedReason }: OutlineBudgetTreeProps): JSX.Element`.
- `DualDraftWorkspace({ internalDraft, cleanDraft, canShowCleanCopy }: DualDraftWorkspaceProps): JSX.Element`.

- [ ] **Step 1: Write failing workflow-page component tests**

```tsx
import { render, screen, within } from "@testing-library/react";

it("shows one blocked next step and does not render a draft action before sources freeze", () => {
  render(<IntakeCards orderCard={triagedCard} deliverySpec={spec} nextStep={blockedSourcesStep} />);
  expect(screen.getByText("整理资料与证据")).toBeVisible();
  expect(screen.queryByText("起草章节")).not.toBeInTheDocument();
});
it.each(["normal_pre_call", "urgent_call"] as const)("renders %s liaison safety state", (mode) => {
  render(<LiaisonModeCard record={liaisonRecord(mode)} nextStep={liaisonStep(mode)} />);
  expect(screen.getByTestId(`liaison-${mode}`)).toBeVisible();
});
it("keeps internal-only content out of clean-copy panel", () => {
  render(<DualDraftWorkspace internalDraft={internalWithEvidence} cleanDraft={cleanDraft} canShowCleanCopy />);
  expect(within(screen.getByTestId("clean-copy-panel")).queryByText("B1_ATTESTED")).not.toBeInTheDocument();
});
```

- [ ] **Step 2: Run component tests to verify they fail**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/components/workflows-pages.test.tsx`

Expected: FAIL because workflow components and pages do not exist.

- [ ] **Step 3: Implement server-loaded pages and presentational components**

Use Apple tokens exported by Plan 01; do not define alternate colors, spacing, sidebars, or breakpoint contracts. Each page must call the existing Foundation-authorized server view-model/API layer, then pass props into `components/workflows/`; no component imports OpenAI, D1, R2, `getRuntimeBindings`, `putArtifact`, or SQL utilities.

```tsx
// app/projects/[projectId]/sources/page.tsx
export default async function SourcesPage({ params }: { params: { projectId: string } }) {
  const view = await getSourcesPageViewModel(params.projectId);
  return <SourceEvidenceConflictTable sources={view.sources} evidence={view.evidence} conflicts={view.conflicts} />;
}

// components/workflows/dual-draft-workspace.tsx
export function DualDraftWorkspace({ internalDraft, cleanDraft, canShowCleanCopy }: DualDraftWorkspaceProps) {
  return <section className="workflowSplit" data-testid="dual-draft-workspace">
    <DraftPanel testId="internal-draft-panel" label="内部工作稿" value={internalDraft.displayText} />
    {canShowCleanCopy ? <DraftPanel testId="clean-copy-panel" label="客户洁净稿" value={cleanDraft.displayText} /> : <BlockedPanel reason="客户洁净稿尚未生成" />}
  </section>;
}
```

`intake` renders the order judgement and delivery-spec cards; `sources` renders files/evidence/conflict status with blocking reasons; `liaison` renders normal/urgent/follow-up/post-call cards and explicit confirmation state; `outline` renders hierarchy, chapter responsibility, budget, and evidence mapping; `writing` renders clearly labeled internal/client-clean panels. Reuse the Plan 02 single `nextStep` result rather than calculating a second route in the browser.

- [ ] **Step 4: Run component tests and static checks**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/components/workflows-pages.test.tsx && npm run check && npm run typecheck`

Expected: PASS; tests prove the blocked action, one next step, normal/urgent states, and clean-copy isolation. Static checking confirms props and page imports are valid.

- [ ] **Step 5: Commit from the Site root**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add app/projects/[projectId]/intake/page.tsx app/projects/[projectId]/sources/page.tsx app/projects/[projectId]/liaison/page.tsx app/projects/[projectId]/outline/page.tsx app/projects/[projectId]/writing/page.tsx components/workflows tests/components/workflows-pages.test.tsx && git commit -m "feat: add beiming workflow pages"
```

### Task 12: Compose thin workflow routes and verify the Worker build

**Files:**
- Create: `app/api/projects/[projectId]/workflow/route.ts`
- Create: `tests/integration/workflow-lifecycle.test.ts`
- Modify: `package.json`

**Interfaces:** `POST /api/projects/:projectId/workflow` accepts `{ action: "triage" | "extract_sources" | "prepare_liaison" | "plan_outline" | "draft_section" | "build_clean_copy" | "research_market" }` and returns `{ runId, status, nextStep }`.

- [ ] **Step 1: Write a failing lifecycle test**

```ts
it("requires source and outline artifacts before drafting", async () => {
  const project = await createProjectForTest(user.id, "请做一份融资计划书");
  await runAction(project, "triage");
  await expect(runAction(project, "draft_section")).rejects.toThrow("SOURCES_NOT_FROZEN");
  await runAction(project, "extract_sources");
  await expect(runAction(project, "draft_section")).rejects.toThrow("OUTLINE_NOT_FROZEN");
});
```

- [ ] **Step 2: Run it to verify route composition is absent**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/integration/workflow-lifecycle.test.ts`

Expected: FAIL because the workflow route is missing.

- [ ] **Step 3: Implement thin dispatch with exact Foundation auth**

```ts
const action = workflowActionSchema.parse(await request.json());
const bindings = getRuntimeBindings();
const user = requireWorkspaceUser(request.headers);
await assertProjectOwner(bindings.DB, params.projectId, user.id);
const result = await dispatchWorkflowAction({ bindings, user, projectId: params.projectId, action });
return Response.json({ runId: result.runId, status: result.status, nextStep: result.nextStep });
```

Use foreground Responses for field work and Task 7 background work for long drafting/research. Do not accept client user ID, stage, gate/review result, WPS state, finance result, or release action.

- [ ] **Step 4: Run full plan-scope verification and diff check**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run && npm run check && npm run typecheck && npm run compile:rules && npm run db:migrate:test && npm run db:query-plan-check && npm run build && git diff --check`

Expected: PASS; all workflow tests, dependency compilation, migration/query plans and Worker build pass with no whitespace errors.

- [ ] **Step 5: Commit**

```bash
cd outputs/beiming-ai-workbench-20260827 && git add app/api/projects/[projectId]/workflow/route.ts tests/integration/workflow-lifecycle.test.ts package.json && git commit -m "feat: compose beiming workflow api"
```

## Self-Review

### 1. Spec coverage within Plan 02 ownership

- Explicit 10-Skill dependency compilation, verified workbench root, relative source paths, SHA/version/branch selection, future `gate_registry` shape, and fail-closed behavior: Task 2.
- Drizzle/migration-synchronous workflow runs, idempotent attempt/retry/background fields, plus precisely owned revisions, frozen fields, conflicts, evidence, chapters, liaison records, and audit events: Task 3.
- Foundation `source_files` byte extraction, untrusted boundary, source-file provenance, parse failure, and conflicts: Task 4.
- `ProjectRow.currentStage` progression, feedback revision, batch supersession/rollback, audit, and Plan 03 same-batch invalidation hook: Task 5.
- Responses foreground/structured output, `web_search`, background lifecycle, import/delete: Tasks 6–7.
- All 10 Skill routes, triage/source/liaison/outline, and three drafting branches with clean copy: Tasks 8–10.
- Five user-facing workflow pages with a single next step, liaison mode state, evidence/conflicts, outline budgets, and clean-copy isolation: Task 11.
- Authenticated composition and Worker build: Task 12.

Gate projections, finance/content gates, WPS/Mac operations, independent reviews, and release signing are intentionally absent: Plans 03/04 own them.

### 2. Placeholder scan

Searched for placeholder markers and vague implementation phrases; no executable step contains one.

### 3. Type consistency

Every route consumes `AuthenticatedUser` synchronously through `requireWorkspaceUser(request.headers)` and uses the exact `assertProjectOwner(bindings.DB, projectId, user.id)` signature. Source extraction accepts `sourceFileId` and calls `readSourceFileBytesForOwner({ db, bucket, projectId, fileId, userId })`; derived bytes use `PutArtifactInput`. No `WorkspaceUser`, source-file-as-artifact path, second auth/database/R2 layer, direct R2 write, or second run table appears. All later tasks consume Task 1 domain types.

### 4. Diff and scope check

Every execution commit starts with `cd outputs/beiming-ai-workbench-20260827` and stages only relative paths. The final verifier runs `git diff --check` from that nested Site root.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-08-27-beiming-ai-workbench-02-workflows-ai.md`. Two execution options:

1. Subagent-Driven (recommended) - I dispatch a fresh subagent per task, review between tasks, fast iteration.

2. Inline Execution - Execute tasks in this session using executing-plans, batch execution with checkpoints for review.

Which approach?
