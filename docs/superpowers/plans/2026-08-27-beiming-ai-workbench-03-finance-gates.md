# BeiMing AI Workbench Finance and Release Gates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic, visible, three-scenario finance engine and an auditable gate/review system that can qualify—never automatically issue—a BeiMing document release.

**Architecture:** The finance domain is a pure TypeScript layer: typed inputs, formula ASTs, explicit rounding, and separately persisted baseline/recommended/stress models produce every exact result. XLSX import only extracts sheets, cells, cached values, and formulas; native recalculation remains a Mac WPS job. The gate domain compiles a versioned registry into project/revision applications, appends immutable runs, maintains a replaceable current projection, and computes release eligibility solely from real current evidence and independently attested review sessions. It consumes Foundation's `getRuntimeBindings()`, `requireWorkspaceUser(headers)`, `assertProjectOwner`, `putArtifact`, and `getArtifactForOwner`; all finance and review evidence is written through `putArtifact`.

**Tech Stack:** Vinext / React, TypeScript strict mode, Cloudflare Worker-compatible ESM, D1 SQL, R2 metadata references, Zod, `decimal.js`, `xlsx`, Vitest, React Testing Library.

**Spec:** `docs/superpowers/specs/2026-08-27-beiming-ai-workbench-design.md`

## Global Constraints

- Work only below `outputs/beiming-ai-workbench-20260827`; this plan assumes the earlier foundation plan has created the Vinext application, owner-auth middleware, D1 client, R2 artifact store, and project lookup helpers.
- Use D1 as the state source of truth and R2 only for file bytes; browser storage is never a project source of truth.
- Emit Worker-compatible ESM only. Do not access local files, spawn processes, or use raw TCP in server routes.
- Exact financial results come only from deterministic TypeScript formulas and explicitly recorded rounding. The LLM may explain a result but must never calculate, select, or overwrite it.
- Each released number must be reproducible from client-visible input values, formula text/AST, unit, period, and rounding rule. A hidden workbook or hidden base table is not reproducibility evidence.
- Baseline, recommended, and stress are separately identified models with separate parameter snapshots. Do not share mutable hidden parameters between scenarios.
- XLSX import displays formula text and cached values; it must not claim recalculation. A native recalculation requires a paired Mac WPS receipt bound to the workbook SHA.
- Every `NOT_APPLICABLE` gate result requires a registry rule or current project-fact rationale. `CONDITIONAL`, `NOT_ASSESSED`, `NOT_APPLICABLE` without rationale, `STALE`, and `FAIL` block release eligibility.
- `gate_runs` is append-only. New feedback and changed artifact SHA append `STALE`/new attempts and repoint `gate_current`; they never overwrite historic evidence.
- An AI review run has exactly one `review_session_id` and one review lane. It cannot satisfy two of language, fact-finance, client-decision, or WPS visual review.
- WPS visual review is a human, page-by-page attestation against current DOCX, WPS PDF, and complete 1–N page image manifest. Hashes, automated scripts, or AI review cannot substitute for it.
- `content_gated` is the only status allowed to queue a formal DOCX generation job. `release_eligible=true` still requires an explicit owner signing action to enter `final_delivery`.
- Do not use Sites tools, initialize/deploy the site, edit unrelated files, or create a git commit while preparing this plan. During execution, use the commits specified by each task.

---

## File Structure

| Path | Responsibility |
|---|---|
| `src/domain/finance/types.ts` | Branded IDs, inputs, formulas, scenarios, visible calculation traces, and finance error types. |
| `src/domain/finance/formula.ts` | Parse, evaluate, round, and serialize the restricted deterministic formula language. |
| `src/domain/finance/model.ts` | Scenario model construction, dependency ordering, trace production, and cross-scenario isolation. |
| `src/domain/finance/xlsx.ts` | Read-only XLSX extraction and formula/cached-value inventory. |
| `src/domain/gates/types.ts` | Gate registry/application/run/review/release DTOs and invariants. |
| `src/domain/gates/registry.ts` | Versioned registry validation and deterministic applicability expansion. |
| `src/domain/gates/release.ts` | Content-gated and release-eligibility predicates. |
| `db/migrations/0003_finance_gates.sql` | Plan 03-only finance, gate, review, projection, and release tables/indexes; it follows Plan 02's Rule Bundle migration and extends Foundation `db/schema.ts` rather than creating a second database layer. |
| `src/server/repositories/finance-repository.ts` | D1 persistence for model snapshots, calculated results, and workbook imports; artifacts use Foundation `putArtifact`. |
| `src/server/repositories/gate-repository.ts` | Transactional application expansion, append-only runs, current projection, and review sessions. |
| `src/server/services/finance-service.ts` | Authorization-safe finance command boundary and artifact-visible calculation records through `putArtifact`. |
| `src/server/services/gate-service.ts` | Validator invocation, evidence binding, invalidation, independent review validation, and explicit release action. |
| `src/server/services/formalization-readiness-service.ts` | Calls `assertContentGated` and exposes the immutable ready input tuple; it does not create a local job. |
| `app/api/projects/[projectId]/finance/**/*.ts` | Finance model, XLSX import, calculation, and native-recalculation route handlers. |
| `app/api/projects/[projectId]/gates/**/*.ts` | Gate application/run/review/eligibility/sign route handlers. |
| `components/finance/*` | Inputs, formula trace, scenario comparison, XLSX inspection, and recalculation status UI. |
| `components/delivery/*` | Gate matrix, immutable attempt history, four-review panel, release panel, and WPS page checklist UI. |
| `app/projects/[projectId]/finance/page.tsx` | Finance workbench route. |
| `app/projects/[projectId]/delivery/page.tsx` | Delivery and gate-center route. |
| `tests/unit/{finance,gates}/*.test.ts` | Pure deterministic tests. |
| `tests/integration/{finance,gates}/*.test.ts` | D1 transaction, API, authorization, and release-flow tests. |
| `tests/components/{finance,delivery}/*.test.tsx` | Visible-state and disabled-action UI tests. |

### Task 1: Establish finance and gate domain contracts

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/finance/types.ts`
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/gates/types.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/unit/domain-contracts.test.ts`

**Interfaces:**
- Consumes: Foundation `getRuntimeBindings(): RuntimeBindings`, `requireWorkspaceUser(headers): AuthenticatedUser`, `assertProjectOwner(db: D1Database, projectId: string, userId: string): Promise<ProjectRow>`, `putArtifact(input: PutArtifactInput): Promise<ArtifactRecord>`, `getArtifactForOwner(input: GetArtifactForOwnerInput): Promise<ArtifactRecord>`; plus project `DocumentType`, `DecisionMode`, and `ProjectStage`.
- Produces: `FinanceInput`, `FormulaNode`, `ScenarioModel`, `CalculationTrace`, `GateRegistryEntry`, `GateApplication`, `GateRun`, `ReviewSession`, `GateResult`, and `ReleaseEligibility`.

- [ ] **Step 1: Write the failing contract test**

```ts
import { scenarioKindSchema } from '@/domain/finance/types';
import { gateResultSchema } from '@/domain/gates/types';

it('accepts only the three named scenarios and terminal gate vocabulary', () => {
  expect(scenarioKindSchema.parse('baseline')).toBe('baseline');
  expect(() => scenarioKindSchema.parse('target')).toThrow();
  expect(gateResultSchema.parse('NOT_APPLICABLE')).toBe('NOT_APPLICABLE');
  expect(() => gateResultSchema.parse('PASS_WITH_NOTES')).toThrow();
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `npm run test:run -- tests/unit/domain-contracts.test.ts`

Expected: FAIL because `@/domain/gates/types` does not exist.

- [ ] **Step 3: Define the closed domain vocabulary and immutable DTOs**

```ts
export const scenarioKindSchema = z.enum(['baseline', 'recommended', 'stress']);
export const gateResultSchema = z.enum([
  'PASS', 'FAIL', 'CONDITIONAL', 'NOT_ASSESSED', 'NOT_APPLICABLE', 'STALE',
]);
export type GateResult = z.infer<typeof gateResultSchema>;

export interface ArtifactRef { id: string; sha256: string; feedbackRevision: number; }
export interface GateRunInput {
  applicationId: string; target: ArtifactRef; inputArtifacts: ArtifactRef[];
  result: GateResult; evidence: Record<string, unknown>; notApplicableReason?: string;
  validator: { id: string; sha256: string; rulePackageSha256: string };
}
```

Include literal-union types for `formula`, `cell`, `manual_attestation`, and `wps_visual_review`; make `reviewSessionId` optional only on non-review gate runs. Require `createdAt`, `actorKind`, `actorId`, target artifact SHA, and feedback revision on every stored run type.

- [ ] **Step 4: Run typecheck and unit test**

Run: `npm run check && npm run typecheck && npm run test:run -- tests/unit/domain-contracts.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit the domain contract**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/domain/finance/types.ts src/domain/gates/types.ts tests/unit/domain-contracts.test.ts
git commit -m "feat: define finance and gate domain contracts"
```

### Task 2: Add the immutable D1 persistence model

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/db/migrations/0003_finance_gates.sql`
- Modify: `outputs/beiming-ai-workbench-20260827/db/schema.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/db/finance-gates-migration.test.ts`

**Interfaces:**
- Consumes: Foundation `db/schema.ts`, its existing migration runner, `projects`, `artifacts`, and `project_revisions`. Plan 02 owns its tables; this migration creates only Plan 03 tables.
- Produces: `finance_models`, `finance_inputs`, `finance_results`, `xlsx_imports`, `gate_applications`, `gate_runs`, `gate_current`, `review_sessions`, and `release_records` tables.

- [ ] **Step 1: Write the failing migration assertions**

```ts
it('rejects an overwritten gate attempt and retains one current projection', async () => {
  await db.exec(migrationSql);
  await insertRun(db, { id: 'run-1', attemptNo: 1 });
  await expect(insertRun(db, { id: 'run-2', attemptNo: 1 })).rejects.toThrow(/UNIQUE/);
  await db.prepare(updateCurrentSql).bind('project-1', 2, 'FINANCE_FIT', 'run-1').run();
  expect(await currentRunId(db, 'project-1', 2, 'FINANCE_FIT')).toBe('run-1');
});
```

- [ ] **Step 2: Run the migration test to verify it fails**

Run: `npm run test:run -- tests/integration/db/finance-gates-migration.test.ts`

Expected: FAIL because migration `0003_finance_gates.sql` is missing.

- [ ] **Step 3: Create tables, constraints, and query-serving indexes**

```sql
CREATE TABLE gate_runs (
  id TEXT PRIMARY KEY, project_id TEXT NOT NULL, feedback_revision INTEGER NOT NULL,
  gate_code TEXT NOT NULL, target_artifact_id TEXT NOT NULL, target_sha256 TEXT NOT NULL,
  attempt_no INTEGER NOT NULL, result TEXT NOT NULL CHECK (result IN
    ('PASS','FAIL','CONDITIONAL','NOT_ASSESSED','NOT_APPLICABLE','STALE')),
  input_artifacts_json TEXT NOT NULL, validator_id TEXT NOT NULL,
  validator_sha256 TEXT NOT NULL, rule_package_sha256 TEXT NOT NULL,
  evidence_json TEXT NOT NULL, not_applicable_reason TEXT,
  actor_kind TEXT NOT NULL, actor_id TEXT NOT NULL, review_session_id TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(project_id, feedback_revision, gate_code, target_artifact_id, attempt_no),
  CHECK (result != 'NOT_APPLICABLE' OR length(trim(not_applicable_reason)) > 0)
);
CREATE TABLE gate_current (
  project_id TEXT NOT NULL, feedback_revision INTEGER NOT NULL, gate_code TEXT NOT NULL,
  gate_run_id TEXT NOT NULL REFERENCES gate_runs(id), updated_at TEXT NOT NULL,
  PRIMARY KEY(project_id, feedback_revision, gate_code)
);
```

In this one migration, create only `finance_models`, `finance_inputs`, `finance_results`, `xlsx_imports`, `gate_applications`, `gate_runs`, `gate_current`, `review_sessions`, and `release_records`; reference Foundation/Plan 02 tables by foreign key and do not redeclare them. Make `gate_applications(project_id, feedback_revision, gate_code)` unique; include `applies_reason`, `required_artifacts_json`, registry/validator IDs and SHA columns. Add `review_sessions` with a unique `ai_run_id` when non-null, plus a unique `(project_id, feedback_revision, reviewer_kind, target_sha256)` key so a lane cannot be claimed twice for the same target. Do not add an `UPDATE` path to `gate_runs`.

- [ ] **Step 4: Verify migration shape and query plan**

Run: `npm run test:run -- tests/integration/db/finance-gates-migration.test.ts && npm run db:check -- --migration 0003_finance_gates`

Expected: PASS, including `EXPLAIN QUERY PLAN` assertion that current gate lookup uses `gate_current` primary key.

- [ ] **Step 5: Commit migration support**

```bash
cd outputs/beiming-ai-workbench-20260827
git add db/migrations/0003_finance_gates.sql db/schema.ts tests/integration/db/finance-gates-migration.test.ts
git commit -m "feat: persist finance models and immutable gate history"
```

### Task 3: Build the deterministic formula evaluator and visible trace

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/finance/formula.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/unit/finance/formula.test.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/package.json`
- Modify: `outputs/beiming-ai-workbench-20260827/package-lock.json`

**Interfaces:**
- Consumes: `FormulaNode`, `FinanceInput`, and `CalculationTrace` from `src/domain/finance/types.ts`.
- Produces: `parseFormula(source: string): FormulaNode`, `evaluateFormula(node: FormulaNode, inputs: Record<string, DecimalValue>, rounding: RoundingRule): Evaluation`, and `roundDecimal(value: DecimalValue, rule: RoundingRule): DecimalValue`.

- [ ] **Step 1: Write failing evaluator tests**

```ts
it('records visible inputs, expression and banker rounding for every exact result', () => {
  const node = parseFormula('revenue - variable_cost - fixed_cost');
  const result = evaluateFormula(node, { revenue: '100.00', variable_cost: '33.335', fixed_cost: '10.00' }, { scale: 2, mode: 'half_even' });
  expect(result.value).toBe('56.66');
  expect(result.trace).toMatchObject({ expression: 'revenue - variable_cost - fixed_cost', rounding: { scale: 2, mode: 'half_even' } });
});

it('rejects a formula that refers to an undeclared input', () => {
  expect(() => evaluateFormula(parseFormula('revenue / units'), { revenue: '10' }, moneyRule)).toThrow('Unknown input: units');
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `npm run test:run -- tests/unit/finance/formula.test.ts`

Expected: FAIL because evaluator exports do not exist.

- [ ] **Step 3: Implement a closed arithmetic grammar, decimal math, and trace**

Run `npm install decimal.js` from the Site root and use `Decimal` for every parsed input and intermediate result.

```ts
export function evaluateFormula(
  node: FormulaNode,
  values: Record<string, DecimalValue>,
  rounding: RoundingRule,
): Evaluation {
  const unrounded = evaluateNode(node, values); // only + - * /, min, max, sum
  const value = roundDecimal(unrounded, rounding);
  return { value, trace: { expression: serializeFormula(node), inputs: usedInputs(node, values), rounding } };
}
```

Use `decimal.js` in Worker-compatible ESM mode; reject `NaN`, infinity, division by zero, unsupported functions, unbound names, and duplicate formula symbols. Return an explicit `FinanceFormulaError` carrying code and source location. Do not use JavaScript binary floating point and do not call any model API.

- [ ] **Step 4: Run evaluator tests and static checks**

Run: `npm run check && npm run typecheck && npm run test:run -- tests/unit/finance/formula.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit evaluator**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/domain/finance/formula.ts tests/unit/finance/formula.test.ts package.json package-lock.json
git commit -m "feat: add deterministic finance formula evaluator"
```

### Task 4: Create isolated three-scenario financial models

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/finance/model.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/unit/finance/model.test.ts`

**Interfaces:**
- Consumes: evaluator functions from `src/domain/finance/formula.ts` and contract types from `src/domain/finance/types.ts`.
- Produces: `calculateScenario(input: ScenarioCalculationInput): ScenarioCalculation`, `assertScenarioIsolation(models: ScenarioModel[]): void`, and `validateMetricDefinition(definition: MetricDefinition): void`.

- [ ] **Step 1: Write failing scenario tests**

```ts
it('does not let a recommended input mutate baseline or stress', () => {
  const models = makeThreeModels();
  const output = calculateScenario({ model: models.recommended, definitions: profitDefinitions });
  expect(output.results.net_profit.value).toBe('12.00');
  expect(models.baseline.inputs.unit_price.value).toBe('9.00');
  expect(models.stress.inputs.unit_price.value).toBe('7.00');
});

it('requires IRR metadata and displayed cash flows', () => {
  expect(() => validateMetricDefinition({ code: 'project_irr', formula: 'irr(cash_flows)' } as MetricDefinition)).toThrow('initialInvestment');
});
```

- [ ] **Step 2: Run the scenario tests to verify they fail**

Run: `npm run test:run -- tests/unit/finance/model.test.ts`

Expected: FAIL because `calculateScenario` is not defined.

- [ ] **Step 3: Implement independent snapshots and metric metadata**

```ts
export function calculateScenario({ model, definitions }: ScenarioCalculationInput): ScenarioCalculation {
  const resolved = new Map<string, CalculatedMetric>();
  for (const definition of topologicallySort(definitions)) {
    resolved.set(definition.code, calculateMetric(definition, model.inputs, resolved));
  }
  return { modelId: model.id, scenario: model.scenario, inputSnapshotSha256: sha256Canonical(model.inputs), results: Object.fromEntries(resolved) };
}
```

Each persisted scenario has its own model ID, complete input dictionary, formula graph, output map, and `input_snapshot_sha256`. Validate unit, period, tax basis, entity/asset perspective, and source for every input. IRR/NPV/payback definitions require discount rate, initial investment, dated cash flows, forecast period, terminal-value policy, tax basis, and project-or-shareholder perspective. Calculate IRR through a deterministic bounded root solver with convergence/error state and include all displayed cash flows in the trace.

- [ ] **Step 4: Run scenario and formula suites**

Run: `npm run test:run -- tests/unit/finance/formula.test.ts tests/unit/finance/model.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit scenario models**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/domain/finance/model.ts tests/unit/finance/model.test.ts
git commit -m "feat: calculate isolated finance scenarios"
```

### Task 5: Import XLSX formulas without pretending to recalculate them

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/finance/xlsx.ts`
- Create: `outputs/beiming-ai-workbench-20260827/src/server/services/xlsx-import-service.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/unit/finance/xlsx.test.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/finance/xlsx-import-service.test.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/package.json`
- Modify: `outputs/beiming-ai-workbench-20260827/package-lock.json`

**Interfaces:**
- Consumes: Foundation `readArtifactBytesForOwner(input: ReadArtifactBytesForOwnerInput): Promise<{ record: ArtifactRecord; bytes: ArrayBuffer }>`, `getArtifactForOwner`, SHA validator, and `ArtifactRef`; `importWorkbook` passes `new Uint8Array(result.bytes)` to `inspectWorkbook`.
- Produces: `inspectWorkbook(bytes: Uint8Array): WorkbookInspection`, `importWorkbook(ctx: OwnerContext, command: ImportWorkbookCommand): Promise<XlsxImport>`.

- [ ] **Step 1: Write failing workbook inspection tests**

```ts
it('keeps formula text and cached value distinct', () => {
  const inspection = inspectWorkbook(fixture('formula-and-cache.xlsx'));
  expect(inspection.sheets[0].cells.A3).toEqual({ formula: 'A1+A2', cachedValue: 30, valueKind: 'formula' });
  expect(inspection.recalculationState).toBe('not_recalculated');
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `npm run test:run -- tests/unit/finance/xlsx.test.ts tests/integration/finance/xlsx-import-service.test.ts`

Expected: FAIL because XLSX inspection code is missing.

- [ ] **Step 3: Implement a bounded read-only import**

Run `npm install xlsx` from the Site root before adding the parser.

```ts
export function inspectWorkbook(bytes: Uint8Array): WorkbookInspection {
  const book = XLSX.read(bytes, { cellFormula: true, cellNF: true, cellDates: true, dense: true });
  return { sheets: book.SheetNames.map(name => inspectSheet(name, book.Sheets[name]!)), recalculationState: 'not_recalculated' };
}
```

`importWorkbook` first resolves the owned source artifact, calls `readArtifactBytesForOwner` for its bytes, and recomputes SHA-256 before it calls `inspectWorkbook`; metadata alone is insufficient. Reject files exceeding configured workbook byte, sheet, cell, formula-length, and ZIP expansion limits before parsing. Store workbook artifact ID/SHA, sheet inventory, cells, value/formula pairs, and parser version through `putArtifact`. Do not evaluate Excel formulas in this import path; render a native recalculation request as `required` when formulas exist or calculation mode is manual.

- [ ] **Step 4: Run focused verification**

Run: `npm run test:run -- tests/unit/finance/xlsx.test.ts tests/integration/finance/xlsx-import-service.test.ts`

Expected: PASS; no test reports `recalculated` before a WPS receipt is attached.

- [ ] **Step 5: Commit XLSX inspection**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/domain/finance/xlsx.ts src/server/services/xlsx-import-service.ts tests/unit/finance/xlsx.test.ts tests/integration/finance/xlsx-import-service.test.ts package.json package-lock.json
git commit -m "feat: inspect workbook formulas without recalculation claims"
```

### Task 6: Persist finance models and expose only reproducible calculations

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/server/repositories/finance-repository.ts`
- Create: `outputs/beiming-ai-workbench-20260827/src/server/services/finance-service.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/finance/models/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/finance/models/[modelId]/calculate/route.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/finance/finance-api.test.ts`

**Interfaces:**
- Consumes: `getRuntimeBindings`, `requireWorkspaceUser`, `assertProjectOwner(db, projectId, userId)`, `putArtifact`, `getArtifactForOwner`, `calculateScenario`, and `FinanceRepository`.
- Produces: `createScenarioModels(command: CreateScenarioModelsCommand): Promise<ScenarioModel[]>`, `calculateAndPersist(command: CalculateFinanceCommand): Promise<ScenarioCalculation>`, and REST `POST` handlers returning only trace-backed results.

- [ ] **Step 1: Write failing API tests**

```ts
it('returns a calculation only with inputs, formula and rounding trace', async () => {
  const response = await request(app).post('/api/projects/p1/finance/models/recommended/calculate').send(validCommand);
  expect(response.status).toBe(200);
  expect(response.body.results.net_profit.trace).toMatchObject({ inputs: expect.any(Array), expression: expect.any(String), rounding: expect.any(Object) });
});

it('does not allow another owner to calculate p1', async () => {
  await expectAs('owner-2').post('/api/projects/p1/finance/models/recommended/calculate').expect(404);
});
```

- [ ] **Step 2: Run API tests to verify they fail**

Run: `npm run test:run -- tests/integration/finance/finance-api.test.ts`

Expected: FAIL because finance routes are absent.

- [ ] **Step 3: Implement transactional save and response projection**

```ts
export async function calculateAndPersist(command: CalculateFinanceCommand): Promise<ScenarioCalculation> {
  const model = await financeRepository.getOwnedModel(command.owner, command.projectId, command.modelId);
  const calculation = calculateScenario({ model, definitions: command.definitions });
  const traceArtifact = await putArtifact({ bindings: command.bindings, projectId: command.projectId,
    userId: command.owner.id, artifactId: crypto.randomUUID(), kind: 'finance_trace', visibility: 'internal', status: 'active',
    contentType: 'application/json', bytes: encodedJson(calculation), feedbackRevision: command.feedbackRevision,
    parentArtifactId: model.workbookArtifactId ?? null, createdAt: new Date().toISOString() });
  await financeRepository.replaceCalculationProjection({ model, calculation, traceArtifact, actorId: command.owner.id });
  return calculation;
}
```

`replaceCalculationProjection` may replace only a model's derived calculation projection inside one transaction; it must preserve the immutable input snapshot and calculation trace revision. Reject model IDs not matching the requested scenario, inputs missing unit/period/source/confirmation state, formula result without visible trace, and a project owner mismatch. For feasibility projects, require `template_id === 'lecture_financial_model_20260822_v1'`, a controlled workbook artifact, sample-data-clean status, and native recalculation state before `finance_reviewed` can be proposed.

- [ ] **Step 4: Run integration suite**

Run: `npm run test:run -- tests/integration/finance/finance-api.test.ts tests/integration/finance/xlsx-import-service.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit finance service boundary**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/server/repositories/finance-repository.ts src/server/services/finance-service.ts app/api/projects/[projectId]/finance tests/integration/finance/finance-api.test.ts
git commit -m "feat: persist reproducible finance calculations"
```

### Task 7: Compile and expand the versioned gate registry

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/config/gate-registry.v1.json`
- Create: `outputs/beiming-ai-workbench-20260827/config/validator-manifest.v1.json`
- Modify: `outputs/beiming-ai-workbench-20260827/config/beiming-rule-dependencies.json`
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/finance/validator.ts`
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/gates/registry.ts`
- Create: `outputs/beiming-ai-workbench-20260827/src/server/services/gate-application-service.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/unit/gates/registry.test.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/gates/application-expansion.test.ts`

**Interfaces:**
- Consumes: current project document type/mode/profile/stage/trigger facts and the Plan 02 compiled rule package manifest/version/SHA.
- Produces: `loadGateRegistry(raw: unknown): GateRegistry`, `expandGateApplications(input: ApplicabilityContext): GateApplicationDraft[]`, and `syncGateApplications(command: SyncGateApplicationsCommand): Promise<GateApplication[]>`.
- Produces deterministic validator source `validateFinanceReproducibility(input: FinanceValidationInput): FinanceValidationResult` with exported `validatorId = "deterministic-finance-v1"` and `validatorVersion = "1"`.

- [ ] **Step 1: Write failing applicability tests**

```ts
it('adds finance and template gates to a feasibility project and records an applicability reason', () => {
  const applications = expandGateApplications(feasibilityContext);
  expect(applications.find(x => x.gateCode === 'FS_FINANCIAL_TEMPLATE_FIT')).toMatchObject({ applies: true, appliesReason: expect.stringContaining('feasibility_study') });
});

it('does not invent N/A when a registry rule has no reason template', () => {
  expect(() => expandGateApplications(contextWithBrokenNARule)).toThrow('NOT_APPLICABLE requires reason');
});

it('fails closed when the selected package manifest omits a declared validator SHA', () => {
  expect(() => resolveValidatorFromRulePackage(packageWithoutValidator, 'deterministic-finance-v1')).toThrow('validator missing from rule package manifest');
});
it('fails finance reproducibility when a result has no visible formula trace', () => {
  expect(validateFinanceReproducibility(financeFixtureWithoutTrace).status).toBe('FAIL');
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `npm run test:run -- tests/unit/gates/registry.test.ts tests/integration/gates/application-expansion.test.ts`

Expected: FAIL because registry files and expander do not exist.

- [ ] **Step 3: Define registry entries and strict expansion**

```json
{
  "version": "gate_registry.v1",
  "gates": [{
    "code": "FINANCE_REPRODUCIBILITY_FIT",
    "applies_when": { "document_types": ["business_plan", "financing_plan", "feasibility_study"], "signals": ["complex_finance"] },
    "required_artifacts": ["finance_input_dictionary", "finance_trace"],
    "validator": { "validator_id": "deterministic-finance-v1", "manifest_ref": "validators/deterministic-finance-v1" },
    "stage": "finance_reviewed", "reviewer_kind": "fact_finance_review",
    "blocking_results": ["FAIL", "CONDITIONAL", "NOT_ASSESSED", "STALE"]
  }]
}
```

The registry test must assert concrete entries for these minimum codes:

- Shared/workflow: `BEIMING_MASTER_REGRESSION_FIT`, `CHAPTER_BOUNDARY_FIT`, `PRE_CALL_RESEARCH_FIT`, `DYNAMIC_CLIENT_QUESTION_FIT`, `CLIENT_LIAISON_FIT`, `CLIENT_CLEAN_LEXICAL_PASS`, `ROLE_FIT`, `DECISION_FIT`, `CLIENT_OUTCOME_FIT`, `CLAIM_COMPRESSION_FIT`, `ADVANTAGE_FIT`, `LANGUAGE_SYSTEM_FIT`, `SUMMARY_BUDGET_FIT`, `MARKET_ANALYSIS_FIT`, `USER_FEEDBACK_REGRESSION_FIT`, plus A/B/C customer, fact-professional, and delivery gates.
- Business plan: `BP_PROJECT_PROPOSITION_FIT`, `BP_CUSTOMER_BUYING_OBJECT_FIT`, `BP_SOURCE_ROLE_FIT`, `BP_BUYER_ECONOMICS_FIT`, `BP_SCORE_EVIDENCE_FIT`, `BP_OUTLINE_COMPRESSION_FIT`, `BP_FRONTSTAGE_TERMINOLOGY_FIT`, `HEADING_CONTENT_ALIGNMENT_FIT`, and `BP_ARTIFACT_BINDING_FIT`.
- Feasibility: `FS_PROJECT_SHAPE_ROUTING_FIT`, `FS_NUMERICAL_SANITY_FIT`, `FS_SCOPE_MODEL_SYMMETRY_FIT`, `FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT`, `FS_FUNDING_STATUS_CAPACITY_FIT`, `FS_STAKEHOLDER_RETURN_FIT`, `FS_ENGINEERING_PROVENANCE_FIT`, `FS_APPROVED_CORPUS_FIT`, `FS_ARGUMENTATION_VOICE_FIT`, `FS_POSITIVE_ARGUMENTATION_FIT`, `FS_MATURITY_FIT`, `FS_OUTLINE_PROFILE_FIT`, `FS_OUTLINE_STRUCTURE_FIT`, `FS_REFERENCE_FORMAT_FIT`, `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`, `FS_FRONT_MATTER_FIT`, `FS_TEACHER_COURSE_FIT`, `FS_WORD_LAYOUT_TYPOGRAPHY_FIT`, and `FS_FINANCIAL_TEMPLATE_FIT`.
- File/visual: `LANDSCAPE_CONTINUITY_FIT`, `OFF-R13`, `OFF-R14`, `OFF-R15`, `OFF-R16`, `BM-R19`, and `BM-R20`.

Implement `src/domain/finance/validator.ts` as a pure wrapper over the deterministic model/trace APIs. It checks that every exact result names visible input artifacts, formula AST/text, unit, period, rounding, scenario snapshot SHA, and current workbook/native-recalculation state when required; it returns `{ status: "PASS" | "FAIL", findings: FinanceFinding[] }` and never calls an LLM.

Create `config/validator-manifest.v1.json` with one explicit entry per registry `validator_id`. `deterministic-finance-v1` maps to the single Site-root source `src/domain/finance/validator.ts` and records version `1`; other entries map to already-manifested workbench Python validator paths or Site-root deterministic TypeScript sources. Add the registry, validator manifest, and validator source to `config/beiming-rule-dependencies.json` as `{ "root": "site", "type": "gate_registry", "sourcePath": "config/gate-registry.v1.json", "required": true }`, `{ "root": "site", "type": "validator_manifest", "sourcePath": "config/validator-manifest.v1.json", "required": true }`, and `{ "root": "site", "type": "validator", "sourcePath": "src/domain/finance/validator.ts", "required": true, "validatorId": "deterministic-finance-v1", "version": "1" }`. Plan 02's compiler hashes every mapped source, emits `validators/deterministic-finance-v1` with that SHA/version, and includes the registry and validator manifest in the selected rule package. Every registry item must contain a code, version, applicability predicate, required artifact kinds, validator ID/manifest reference and parameter schema, allowed transition, reviewer kind, visibility scope, independent-review flag, blocking results, and `NOT_APPLICABLE` policy. At runtime `resolveValidatorFromRulePackage(packageManifest, validatorId)` resolves the validator SHA from the same selected rule package version/SHA; a missing registry, missing required code, validator reference, source SHA, or validator SHA causes a hard error, not an empty gate matrix. `syncGateApplications` upserts applications only for the current feedback revision and records the evaluated reason plus resolved required artifacts.

- [ ] **Step 4: Run registry tests**

Run: `npm run compile:rules && npm run test:run -- tests/unit/gates/registry.test.ts tests/integration/gates/application-expansion.test.ts`

Expected: PASS with feasibility, financial and non-financial fixtures.

- [ ] **Step 5: Commit registry expansion**

```bash
cd outputs/beiming-ai-workbench-20260827
git add config/gate-registry.v1.json config/validator-manifest.v1.json config/beiming-rule-dependencies.json src/domain/finance/validator.ts src/domain/gates/registry.ts src/server/services/gate-application-service.ts tests/unit/gates/registry.test.ts tests/integration/gates/application-expansion.test.ts
git commit -m "feat: compile project gate applicability matrix"
```

### Task 8: Append immutable gate runs and maintain the current projection

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/server/repositories/gate-repository.ts`
- Create: `outputs/beiming-ai-workbench-20260827/src/server/services/gate-service.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/gates/gate-history.test.ts`

**Interfaces:**
- Consumes: `GateApplication`, `GateRunInput`, D1 transaction, artifact SHA resolver.
- Produces: `appendGateRun(command: AppendGateRunCommand): Promise<GateRun>`, `getCurrentGateMatrix(query: GateMatrixQuery): Promise<CurrentGate[]>`, and `markArtifactDependentRunsStale(command: StaleGateRunsCommand): Promise<GateRun[]>`.

- [ ] **Step 1: Write failing history and projection tests**

```ts
it('appends a new attempt when target SHA changes and leaves the old PASS immutable', async () => {
  const first = await service.appendGateRun(passFor('sha-a'));
  const second = await service.appendGateRun(passFor('sha-b'));
  expect(second.attemptNo).toBe(first.attemptNo + 1);
  expect(await repo.getRun(first.id)).toMatchObject({ result: 'PASS', targetSha256: 'sha-a' });
  expect(await repo.currentRun('p1', 3, 'FINANCE_REPRODUCIBILITY_FIT')).toBe(second.id);
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `npm run test:run -- tests/integration/gates/gate-history.test.ts`

Expected: FAIL because gate repository does not exist.

- [ ] **Step 3: Implement append-only writes and current-pointer transaction**

```ts
await db.batch([
  db.prepare(insertGateRunSql).bind(...runColumns),
  db.prepare(`INSERT INTO gate_current (project_id, feedback_revision, gate_code, gate_run_id, updated_at)
              VALUES (?, ?, ?, ?, ?)
              ON CONFLICT(project_id, feedback_revision, gate_code)
              DO UPDATE SET gate_run_id=excluded.gate_run_id, updated_at=excluded.updated_at`)
    .bind(projectId, revision, gateCode, runId, now),
]);
```

Resolve target and all input artifact SHA server-side, verify they belong to the owner/project/revision, assign `attempt_no = max + 1`, and reject missing applications, target mismatch, malformed evidence, and N/A with no allowed rationale. The service accepts a validator result object, never a caller-supplied boolean. Its `STALE` command creates a new run for every affected application and moves each projection pointer to that new run.

- [ ] **Step 4: Run history tests and transaction checks**

Run: `npm run test:run -- tests/integration/gates/gate-history.test.ts tests/integration/db/finance-gates-migration.test.ts`

Expected: PASS; an attempted `UPDATE gate_runs` is absent from repository source and test fixtures.

- [ ] **Step 5: Commit immutable gate persistence**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/server/repositories/gate-repository.ts src/server/services/gate-service.ts tests/integration/gates/gate-history.test.ts
git commit -m "feat: append immutable gate runs and current projection"
```

### Task 9: Enforce content-gated and release-eligibility predicates

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/domain/gates/release.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/gates/eligibility/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/delivery/sign/route.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/unit/gates/release.test.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/gates/release-api.test.ts`

**Interfaces:**
- Consumes: Foundation `getArtifactForOwner`, current applications/runs, project stage, feedback revision, clean copy/finance/history-close artifact refs, and four review sessions.
- Produces: `assertContentGated(input: ContentGateAssertionInput): Promise<ContentGateState>`, `evaluateReleaseEligibility(input: ReleaseEligibilityInput): ReleaseEligibility`, `POST /eligibility`, and `POST /delivery/sign`.

- [ ] **Step 1: Write failing predicate and API tests**

```ts
it.each(['FAIL', 'CONDITIONAL', 'NOT_ASSESSED', 'STALE'])('%s blocks release', result => {
  expect(evaluateReleaseEligibility(releaseFixture({ result })).eligible).toBe(false);
});

it('requires an explicit owner action after all gates pass', async () => {
  await request(app).post('/api/projects/p1/gates/eligibility').expect(200, { eligible: true });
  await request(app).get('/api/projects/p1').expect(res => expect(res.body.stage).not.toBe('final_delivery'));
  await request(app).post('/api/projects/p1/delivery/sign').send({ targetArtifactId: 'clean-1' }).expect(201);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm run test:run -- tests/unit/gates/release.test.ts tests/integration/gates/release-api.test.ts`

Expected: FAIL because release predicates and endpoints do not exist.

- [ ] **Step 3: Implement non-compensating release logic**

```ts
export function evaluateReleaseEligibility(input: ReleaseEligibilityInput): ReleaseEligibility {
  const blocking = input.currentApplications.filter(({ currentRun, application }) =>
    application.applies && (!currentRun || currentRun.result !== 'PASS'));
  const missingReviews = REQUIRED_REVIEW_LANES.filter(lane => !input.completedIndependentReviews.has(lane));
  return { eligible: blocking.length === 0 && missingReviews.length === 0 && input.currentArtifactsBound,
    blockingGateCodes: blocking.map(x => x.application.gateCode), missingReviews };
}
```

Use this exact cross-plan contract, including for the WPS companion plan:

```ts
export interface ContentGateAssertionInput {
  db: D1Database;
  user: AuthenticatedUser;
  projectId: string;
  targetCleanCopy: ArtifactRef;
}
export interface ContentGateState {
  projectId: string; feedbackRevision: number; rulePackageSha256: string;
  cleanCopy: ArtifactRef; requiredGateRunIds: string[]; historyClosure: ArtifactRef;
}
export async function assertContentGated(input: ContentGateAssertionInput): Promise<ContentGateState>;

export interface ReleaseEligibilityInput {
  project: ProjectRow; targetArtifact: ArtifactRef; currentApplications: CurrentGate[];
  completedIndependentReviews: Set<ReviewLane>; currentArtifactsBound: boolean;
}
export function evaluateReleaseEligibility(input: ReleaseEligibilityInput): ReleaseEligibility;
```

`assertContentGated` first calls `assertProjectOwner(input.db, input.projectId, input.user.id)`, then resolves every supplied artifact with `getArtifactForOwner`; it requires a current client-clean artifact, matching feedback revision/current rule package SHA, all applicable content and finance gates `PASS`, and a current historical-problem-closure artifact. The sign route calls `requireWorkspaceUser(request.headers)` synchronously, recomputes eligibility inside its transaction, verifies owner identity and target SHA, creates a `release_records` row/audit event, and only then updates stage to `final_delivery`. `NOT_APPLICABLE` only passes when both application rationale and run rationale are non-empty and allowed by the registry.

- [ ] **Step 4: Run release suites**

Run: `npm run test:run -- tests/unit/gates/release.test.ts tests/integration/gates/release-api.test.ts`

Expected: PASS; a direct client call with `eligible: true` cannot change project stage.

- [ ] **Step 5: Commit release predicate**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/domain/gates/release.ts app/api/projects/[projectId]/gates/eligibility/route.ts app/api/projects/[projectId]/delivery/sign/route.ts tests/unit/gates/release.test.ts tests/integration/gates/release-api.test.ts
git commit -m "feat: require current gate evidence for release eligibility"
```

### Task 10: Invalidate finance and delivery evidence on feedback or changed SHA

**Files:**
- Modify: `outputs/beiming-ai-workbench-20260827/src/server/services/gate-service.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/src/server/workflows/state-machine.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/src/server/rules/rule-bundle-service.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/app/api/settings/skill-sync/route.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/gates/feedback-invalidation.test.ts`

**Interfaces:**
- Consumes: Plan 02 `recordFeedback(bindings, projectId, user, input, { extraInvalidationStatements })`, `ProjectRow.currentStage`, and the Task 8 run-append SQL builder.
- Produces: `buildGateInvalidationStatements(input: GateInvalidationInput): D1PreparedStatement[]` for `recordFeedback` to execute in its single D1 batch, plus `upgradeContentDraftRuleBinding(input: RuleBundleUpgradeInput): Promise<RuleBundleUpgradeResult>` that injects those statements into Plan 02 `upgradeProjectRuleBinding`.

- [ ] **Step 1: Write failing feedback invalidation test**

```ts
it('creates STALE attempts, supersedes exports and reopens content draft in one transaction', async () => {
  const revision = await recordFeedback(bindings, 'p1', owner1, { impactScope: 'finance', note: '客户调整融资额' },
    { extraInvalidationStatements: buildGateInvalidationStatements({ db: bindings.DB, project: currentProject, impactScope: 'finance' }) });
  expect(revision.feedbackRevision).toBe(4);
  expect(await currentResult('p1', 4, 'FINANCE_REPRODUCIBILITY_FIT')).toBe('STALE');
  expect(await artifactStatus('pdf-current')).toBe('superseded');
  expect(await projectStage('p1')).toBe('content_draft');
});

it('upgrades a content-draft rule pin only with gate invalidation in the same batch', async () => {
  const result = await upgradeContentDraftRuleBinding({ bindings, user: owner1, projectId: 'p1', targetBundleId: 'bundle-v2', now });
  expect(result.feedbackRevision).toBe(4);
  expect(await currentRuleBundleId('p1')).toBe('bundle-v2');
  expect(await currentResult('p1', 4, 'CLIENT_CLEAN_LEXICAL_PASS')).toBe('STALE');
  expect(lastD1Batch()).toEqual(expect.arrayContaining([expect.stringContaining('project_rule_bindings'), expect.stringContaining('gate_runs')]));
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `npm run test:run -- tests/integration/gates/feedback-invalidation.test.ts`

Expected: FAIL because the gate invalidation statement builder does not exist.

- [ ] **Step 3: Supply Plan 03 statements to the Plan 02 feedback batch**

```ts
export function buildGateInvalidationStatements(input: GateInvalidationInput): D1PreparedStatement[] {
  const nextRevision = input.project.feedbackRevision + 1;
  const rollbackStage = input.impactScope === 'delivery' ? 'layout_candidate' : 'content_draft';
  return buildStaleGateRunStatements({ db: input.db, projectId: input.project.id, nextRevision,
    impactScope: input.impactScope, rollbackStage, priorStage: input.project.currentStage });
}
```

Pass Plan 03 statements through Plan 02's options object `{ extraInvalidationStatements }`; `recordFeedback` executes revision insertion, artifact supersession, state-machine rollback from `ProjectRow.currentStage`, audit event, and immutable `STALE` gate-run/current-projection statements in one `bindings.DB.batch([...])` call. Carry old run evidence forward only as history; never copy a PASS to the new revision. The invalidation map must mark formula/finance changes, clean-copy changes, DOCX/PDF/page-image changes, and WPS evidence as stale as appropriate. A changed target SHA in the same revision similarly appends a new attempt and leaves old target's run visible.

Implement `upgradeContentDraftRuleBinding` as the only content-draft upgrade route: load the owner/project/current bundle, build Plan 03 gate invalidation statements for `impactScope: "rule_bundle"`, and call Plan 02 `upgradeProjectRuleBinding(input, { extraInvalidationStatements })`. Modify the owner Skill Sync route to use this function when `currentStage === "content_draft"`; triaged/source-stage upgrades continue to use Plan 02 directly. Do not accept SQL, gate codes, or PASS/STALE values from browser JSON.

- [ ] **Step 4: Run invalidation and release suites**

Run: `npm run test:run -- tests/integration/gates/feedback-invalidation.test.ts tests/integration/gates/release-api.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit invalidation transaction**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/server/services/gate-service.ts src/server/workflows/state-machine.ts src/server/rules/rule-bundle-service.ts app/api/settings/skill-sync/route.ts tests/integration/gates/feedback-invalidation.test.ts
git commit -m "feat: invalidate release evidence on feedback"
```

### Task 11: Record four genuinely independent review sessions

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/server/services/review-service.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/gates/reviews/route.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/gates/review-independence.test.ts`

**Interfaces:**
- Consumes: current target SHA, review lane visibility policy from registry, `ReviewSession` contract, artifact access guard.
- Produces: `createReviewSession(command: CreateReviewSessionCommand): Promise<ReviewSession>` and `completeReviewSession(command: CompleteReviewCommand): Promise<ReviewSession>`.

- [ ] **Step 1: Write failing independent-review tests**

```ts
it('refuses to reuse one AI run for language and client-decision reviews', async () => {
  await reviews.createReviewSession(aiReview('language_review', 'resp-123'));
  await expect(reviews.createReviewSession(aiReview('client_decision_review', 'resp-123'))).rejects.toThrow('AI run already assigned');
});

it('refuses WPS visual completion without every numbered page attested by a human', async () => {
  await expect(reviews.completeReviewSession(wpsReview({ pages: [{ page: 1, result: 'PASS' }] }))).rejects.toThrow('Missing page attestations');
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm run test:run -- tests/integration/gates/review-independence.test.ts`

Expected: FAIL because review service is missing.

- [ ] **Step 3: Implement lane-scoped material access and attestation rules**

```ts
const REVIEW_POLICIES = {
  language_review: { visible: ['client_clean'], actorKinds: ['ai', 'human'] },
  fact_finance_review: { visible: ['sources', 'finance', 'professional_status'], actorKinds: ['ai', 'human'] },
  client_decision_review: { visible: ['client_clean'], actorKinds: ['ai', 'human'] },
  wps_visual_review: { visible: ['docx', 'wps_pdf', 'page_images', 'layout_report'], actorKinds: ['human'] },
} as const;
```

Persist review session ID, lane, reviewer kind/identity label, attesting owner, target SHA/revision, opened/closed timestamps, visible artifact set, result, and evidence. Create a unique database guard for non-null AI run IDs. For WPS visual review require a complete page manifest numbered exactly `1..N`, a human attestation for every page, matching current DOCX/PDF/manifest SHA, and no stale feedback revision. Create the linked gate run only after session completion.

- [ ] **Step 4: Run review suite**

Run: `npm run test:run -- tests/integration/gates/review-independence.test.ts tests/integration/gates/release-api.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit independent reviews**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/server/services/review-service.ts app/api/projects/[projectId]/gates/reviews/route.ts tests/integration/gates/review-independence.test.ts
git commit -m "feat: enforce independent release review lanes"
```

### Task 12: Expose formalization readiness without local-job ownership

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/src/server/services/formalization-readiness-service.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/projects/[projectId]/delivery/formalization-readiness/route.ts`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/delivery/formalization-readiness.test.ts`

**Interfaces:**
- Consumes: `assertContentGated(input: ContentGateAssertionInput): Promise<ContentGateState>`, Foundation `getArtifactForOwner`, and current clean-copy artifact.
- Produces: `getFormalizationReadiness(input: ContentGateAssertionInput): Promise<FormalizationReadiness>` and `GET /api/projects/:projectId/delivery/formalization-readiness` for Plan 04 to consume before it creates a local job.

- [ ] **Step 1: Write failing formalization-readiness tests**

```ts
it('assertContentGated rejects a current clean copy without historical closure', async () => {
  await expect(assertContentGated(missingHistoryClosureInput)).rejects.toMatchObject({ code: 'CONTENT_GATED_REQUIRED' });
});

it('reports formalization as blocked when historical closure is missing', async () => {
  await request(app).get('/api/projects/p1/delivery/formalization-readiness').expect(409, {
    ready: false, code: 'CONTENT_GATED_REQUIRED'
  });
});

it('returns the exact clean-copy SHA and feedback revision for Plan 04 queueing', async () => {
  const response = await request(app).get('/api/projects/p1/delivery/formalization-readiness').expect(200);
  expect(response.body).toMatchObject({ ready: true, inputSha256: 'clean-sha', feedbackRevision: 6 });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm run test:run -- tests/integration/delivery/formalization-readiness.test.ts`

Expected: FAIL because formalization-readiness guard is missing.

- [ ] **Step 3: Implement readiness predicate and read-only API**

```ts
export async function getFormalizationReadiness(input: ContentGateAssertionInput): Promise<FormalizationReadiness> {
  const state = await assertContentGated(input);
  return { ready: true, inputArtifactId: state.cleanCopy.id, inputSha256: state.cleanCopy.sha256,
    feedbackRevision: state.feedbackRevision, rulePackageSha256: state.rulePackageSha256 };
}
```

Return `{ ready: true, inputArtifactId, inputSha256, feedbackRevision, rulePackageSha256 }` only after this assertion succeeds. On a `CONTENT_GATED_REQUIRED` domain error, return `409` with the blocking gate codes. Do not create or modify `local_jobs`, `local-job-service`, pairing, lease, token, HMAC, or any WPS queue behavior: Plan 04 consumes this readiness API and owns local-job creation. A later WPS result can create evidence through `putArtifact` but cannot mutate a historical gate run.

- [ ] **Step 4: Run formalization-readiness tests**

Run: `npm run test:run -- tests/integration/delivery/formalization-readiness.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit formalization readiness guard**

```bash
cd outputs/beiming-ai-workbench-20260827
git add src/server/services/formalization-readiness-service.ts app/api/projects/[projectId]/delivery/formalization-readiness/route.ts tests/integration/delivery/formalization-readiness.test.ts
git commit -m "feat: expose formalization readiness"
```

### Task 13: Build the Finance workbench UI around visible calculation evidence

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/components/finance/FinanceInputTable.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/finance/ScenarioComparison.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/finance/CalculationTracePanel.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/finance/WorkbookInspector.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/app/projects/[projectId]/finance/page.tsx`
- Test: `outputs/beiming-ai-workbench-20260827/tests/components/finance/finance-workbench.test.tsx`

**Interfaces:**
- Consumes: `GET /api/projects/:projectId/finance/models`, calculation trace payload, XLSX inspection payload, and native recalculation status supplied by Plan 04.
- Produces: accessible finance page with visible inputs/formula/rounding/outputs and a distinct non-recalculated workbook status.

- [ ] **Step 1: Write failing UI tests**

```tsx
it('shows formula and rounding before it renders a precise result', () => {
  render(<CalculationTracePanel trace={traceFixture} />);
  expect(screen.getByText('公式：revenue - variable_cost - fixed_cost')).toBeVisible();
  expect(screen.getByText('舍入：2 位小数，银行家舍入')).toBeVisible();
  expect(screen.getByText('56.66')).toBeVisible();
});

it('labels an imported workbook as not recalculated until a WPS receipt exists', () => {
  render(<WorkbookInspector inspection={notRecalculatedFixture} />);
  expect(screen.getByText('已读取公式；尚未原生重算')).toBeVisible();
});
```

- [ ] **Step 2: Run UI tests to verify they fail**

Run: `npm run test:run -- tests/components/finance/finance-workbench.test.tsx`

Expected: FAIL because finance components are missing.

- [ ] **Step 3: Implement stateful, non-deceptive UI**

```tsx
<ScenarioComparison models={models} selectedModelId={selectedModelId} onSelect={setSelectedModelId} />
<CalculationTracePanel trace={selectedCalculation.trace} />
<WorkbookInspector inspection={workbookInspection} onRequestNativeRecalc={queueNativeRecalc} />
```

Use the application tokens/three-column layout from the foundation shell. Give baseline, recommended, and stress separate visible IDs. Show every input's unit, period, tax basis, entity, source, confirmation state, formula, formula dependencies, rounding, and output. Disable formal finance completion when required fields, template lineage, native recalculation, or professional-review flags are unresolved; explain the specific blocker in the inspector rather than hiding the action.

- [ ] **Step 4: Run UI and type checks**

Run: `npm run check && npm run typecheck && npm run test:run -- tests/components/finance/finance-workbench.test.tsx`

Expected: PASS.

- [ ] **Step 5: Commit finance UI**

```bash
cd outputs/beiming-ai-workbench-20260827
git add components/finance app/projects/[projectId]/finance/page.tsx tests/components/finance/finance-workbench.test.tsx
git commit -m "feat: show reproducible finance scenarios"
```

### Task 14: Build the delivery center gate matrix and explicit signing UI

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/components/delivery/GateMatrix.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/delivery/GateRunHistory.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/delivery/FourReviewPanel.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/delivery/WpsPageChecklist.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/components/delivery/ReleasePanel.tsx`
- Create: `outputs/beiming-ai-workbench-20260827/app/projects/[projectId]/delivery/page.tsx`
- Test: `outputs/beiming-ai-workbench-20260827/tests/components/delivery/delivery-center.test.tsx`

**Interfaces:**
- Consumes: current gate matrix, append-only history, four review sessions, eligibility endpoint, sign endpoint, and page manifest payload.
- Produces: a delivery UI that surfaces applicability reasons, N/A rationales, immutable history, independent review status, WPS page checklist, and an explicit signing action.

- [ ] **Step 1: Write failing delivery UI tests**

```tsx
it('shows an N/A reason and does not paint it as a release pass', () => {
  render(<GateMatrix gates={[gateFixture({ result: 'NOT_APPLICABLE', reason: '当前项目无复杂财务信号' })]} />);
  expect(screen.getByText('不适用：当前项目无复杂财务信号')).toBeVisible();
  expect(screen.queryByText('可签发')).not.toBeInTheDocument();
});

it('requires all WPS pages before enabling review completion', () => {
  render(<WpsPageChecklist manifest={threePageManifest} attestations={[pageOne]} />);
  expect(screen.getByRole('button', { name: '完成 WPS 逐页复核' })).toBeDisabled();
});
```

- [ ] **Step 2: Run UI tests to verify they fail**

Run: `npm run test:run -- tests/components/delivery/delivery-center.test.tsx`

Expected: FAIL because delivery components are absent.

- [ ] **Step 3: Implement gate and signing components**

```tsx
<GateMatrix gates={gateMatrix} onOpenHistory={setSelectedGateCode} />
<FourReviewPanel sessions={reviewSessions} targetSha256={targetSha256} />
<WpsPageChecklist manifest={pageManifest} attestations={attestations} onAttest={savePageAttestation} />
<ReleasePanel eligibility={eligibility} onSignCurrentVersion={signCurrentVersion} />
```

Render result colors but never treat color as evidence: show target SHA, feedback revision, validator/rule package versions, required artifacts, applicability rationale, evidence link, reviewer identity label, and timestamp. History is read-only and ordered by attempt. `ReleasePanel` first fetches fresh eligibility, then offers a confirmation naming the exact clean-copy SHA and revision; it has no optimistic transition. WPS page checklist lists pages 1–N and makes the completion control available only after all human attestation records belong to the current evidence set.

- [ ] **Step 4: Run component and integration tests**

Run: `npm run test:run -- tests/components/delivery/delivery-center.test.tsx tests/integration/gates/review-independence.test.ts tests/integration/gates/release-api.test.ts`

Expected: PASS.

- [ ] **Step 5: Commit delivery center UI**

```bash
cd outputs/beiming-ai-workbench-20260827
git add components/delivery app/projects/[projectId]/delivery/page.tsx tests/components/delivery/delivery-center.test.tsx
git commit -m "feat: expose auditable delivery gates and signing"
```

### Task 15: Run synthetic predicate regression tests and production build

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/tests/integration/release-finance-flow.test.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/package.json`
- Test: `outputs/beiming-ai-workbench-20260827/tests/integration/release-finance-flow.test.ts`

**Interfaces:**
- Consumes: all prior finance, gate, review, feedback, formalization-readiness, and UI API contracts. Plan 04 owns all `local_jobs` creation and WPS job protocol.
- Produces: `npm run test:finance-gates` and a synthetic predicate/integration regression fixture; real Mac WPS execution, export, and receipt verification remain Plan 04 acceptance work.

- [ ] **Step 1: Write the failing release-flow test**

```ts
it('permits a signed release only after reproducible finance, current gates, isolated reviews and WPS page attestations', async () => {
  const project = await seedComplexFeasibilityProject();
  await seedVisibleThreeScenarioFinance(project);
  await completeAllApplicableGateRuns(project);
  await completeFourIndependentReviews(project);
  await expect(signCurrent(project)).resolves.toMatchObject({ stage: 'final_delivery' });
  await recordFeedback(bindings, project.id, project.owner, { impactScope: 'delivery', note: '客户新反馈' },
    { extraInvalidationStatements: buildGateInvalidationStatements({ db: bindings.DB, project, impactScope: 'delivery' }) });
  await expect(signCurrent(project)).rejects.toThrow('release eligibility failed');
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `npm run test:run -- tests/integration/release-finance-flow.test.ts`

Expected: FAIL until every prerequisite from earlier tasks is wired together.

- [ ] **Step 3: Add a focused command and correct only integration seams revealed by the test**

```json
{
  "scripts": {
    "test:finance-gates": "vitest run tests/unit/finance tests/unit/gates tests/integration/finance tests/integration/gates tests/integration/delivery tests/integration/release-finance-flow.test.ts"
  }
}
```

The fixture must prove with synthetic artifact/receipt/page-manifest records: exact results carry visible trace; the three scenarios do not share mutable inputs; a hidden XLSX cache is not a recalculation pass; N/A has a rationale; application registry is real; history remains immutable; feedback creates stale evidence; one AI run cannot fill two lanes; WPS pages are human-attested; `content_gated` blocks formalization without prerequisites; eligibility alone does not sign; and current feedback/SHA evidence is required to sign. It must not launch WPS, generate a PDF, or present this regression as a native WPS end-to-end test.

- [ ] **Step 4: Run full verification**

Run: `npm run test:finance-gates && npm run check && npm run typecheck && npm run build`

Expected: PASS. The build emits Worker-compatible application assets with no server-side local filesystem import.

- [ ] **Step 5: Commit the integration regression harness**

```bash
cd outputs/beiming-ai-workbench-20260827
git add tests/integration/release-finance-flow.test.ts package.json package-lock.json
git commit -m "test: cover finance to release gate flow"
```

## Self-Review

- [x] Spec coverage: Tasks 3–6 implement deterministic finance, input dictionaries, formula visibility, rounding, three independent scenarios, IRR/NPV/payback metadata, XLSX formula inspection, and the WPS-native recalculation boundary. Tasks 7–10 implement `gate_registry`, applicability, immutable `gate_runs`, `gate_current`, artifact/SHA/revision binding, N/A rationale, stale feedback behavior, `content_gated`, and release eligibility. Tasks 11–12 enforce four independent review lanes and expose formalization readiness for Plan 04. Tasks 13–14 expose the required finance and delivery-center UI, including manual WPS 1–N review. Task 15 proves synthetic predicates and integration wiring only; Plan 04 proves the native WPS loop.
- [x] Plan ownership: Task 2 extends Foundation `db/schema.ts` with only Plan 03's `finance_models`, `finance_inputs`, `finance_results`, `xlsx_imports`, `gate_applications`, `gate_runs`, `gate_current`, `review_sessions`, and `release_records`; it does not recreate Plan 02 tables. Task 12 exposes readiness only; Plan 04 owns `local_jobs`, pairing, leasing, WPS execution, and result upload.
- [x] Exact-number boundary: no calculation API accepts LLM output or JavaScript floating-point result; every result requires a deterministic formula trace visible to the user.
- [x] History boundary: no repository method updates a `gate_runs` row; all current-state changes are projection-pointer writes plus a new run.
- [x] Review boundary: the data model and tests prohibit AI run reuse across lanes and prohibit automated WPS approval.
- [x] Placeholder scan: this document has no unresolved implementation marker and every task includes a concrete test, failing command, code direction, passing command, and commit command.
- [x] Type consistency: later tasks use `ArtifactRef`, `GateRunInput`, `assertContentGated`, `evaluateReleaseEligibility`, `appendGateRun`, `markArtifactDependentRunsStale`, and `ReviewSession` exactly as introduced by earlier tasks. Foundation artifact and owner access always flows through `getRuntimeBindings`, `requireWorkspaceUser`, `assertProjectOwner`, `putArtifact`, and `getArtifactForOwner`.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-08-27-beiming-ai-workbench-03-finance-gates.md`. Two execution options:

1. Subagent-Driven (recommended) - I dispatch a fresh subagent per task, review between tasks, fast iteration.

2. Inline Execution - Execute tasks in this session using executing-plans, batch execution with checkpoints for review.

Which approach?
