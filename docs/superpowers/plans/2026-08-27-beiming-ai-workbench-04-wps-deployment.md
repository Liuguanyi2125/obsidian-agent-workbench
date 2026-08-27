# Beiming AI Workbench Mac WPS and Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a securely paired Mac companion that creates editable DOCX files, drives native WPS export and validation, returns hash-bound evidence to the Site, and privately deploys the fully verified workbench.

**Task count:** 9

**Architecture:** The private Site owns users, projects, D1/R2 records, release gates, and device/job APIs. A user-started Node CLI on the Mac stores its device token in Keychain, claims only explicitly assigned jobs under a short lease, runs fixed Python/WPS validators without a shell, and uploads HMAC- and SHA-bound results. Deployment occurs only after live OpenAI, D1/R2, and one native WPS end-to-end workflow pass.

**Tech Stack:** Vinext/React Sites app, TypeScript, Vitest, Cloudflare D1 and R2, Node.js companion CLI, macOS Keychain `/usr/bin/security`, Python 3 with `python-docx`, WPS Office, Poppler `pdftoppm`, OpenAI Responses API, Sites private hosting.

**Spec:** `docs/superpowers/specs/2026-08-27-beiming-ai-workbench-design.md`

## Global Constraints

- Site root: `/Users/fangyuan/Documents/New project/outputs/beiming-ai-workbench-20260827`.
- Workspace Skill source of truth: `/Users/fangyuan/Documents/New project/skills/beiming-*`; do not edit runtime bridges.
- The Site remains owner-only and uses platform authenticated-user headers; do not add a second app-owned login system.
- Device tokens and `OPENAI_API_KEY` are server-only secrets; never return them from read APIs or log them.
- The companion is user-started, not a permanent listener, and may only process Site jobs explicitly assigned to its paired device.
- Every job binds `owner_user_id`, `project_id`, input artifact ID/SHA, `assigned_device_id`, lease, attempt, idempotency key, result HMAC, and output SHAs.
- Only `content_gated` may enqueue formal DOCX generation. Missing or stale content, finance, history-closure, rule-bundle, or revision gates must fail closed. `sync_rules` is the sole exception: it requires the signed-in owner, an owned paired device, and that device's `rule_sync` capability, but never a project `content_gated` state.
- Native WPS PDF, 1–N page images, receipt, validator reports, current SHA, and current `feedback_revision` are distinct required artifacts; file existence alone is not acceptance.
- `release_eligible=true` is computed only after every applicable gate is PASS. `final_delivery` additionally requires the signed-in user's explicit release action.
- Never use `CONDITIONAL`, `NOT_ASSESSED`, `STALE`, or an unreasoned `NOT_APPLICABLE` result to sign a final delivery.
- Preserve originals and failed outputs. Move any deliberate cleanup target to the project `.trash/` path; do not permanently delete it.
- Final deployment uses the Sites plugin's create/save/private-deploy sequence and a Git repository rooted at the Site checkout, not the dirty parent repository.
- Master-relevant sequence: complete Tasks 1–6, then complete Rule Bundle synchronization in Task 7 before Native WPS E2E acceptance in Task 8; Task 9 deploys only after both accepted slices pass. Task 7 changes the default bundle for future projects only; Plan 02 remains the owner of existing project pin, explicit upgrade, feedback-revision, and invalidation behavior.

---

### Task 1: Pairing codes, device credentials, and owner isolation

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/db/schema/local-companion.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/db/schema.ts`
- Create: `outputs/beiming-ai-workbench-20260827/db/migrations/0004_local_companion.sql`
- Create: `outputs/beiming-ai-workbench-20260827/lib/local-companion/types.ts`
- Create: `outputs/beiming-ai-workbench-20260827/lib/local-companion/pairing.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-devices/pairing-code/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-devices/pair/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-devices/[deviceId]/revoke/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/tests/local-companion/pairing.test.ts`

**Interfaces:**
- Consumes: `getRuntimeBindings(): RuntimeBindings`, `requireWorkspaceUser(headers: Headers): AuthenticatedUser`, and `assertProjectOwner(db: D1Database, projectId: string, userId: string): Promise<ProjectRow>` from Plan 01.
- Produces:

```ts
export type PairingCodeResult = { code: string; expiresAt: string };
export type DeviceCredential = { deviceId: string; token: string; pairedAt: string };
export type LocalDevice = {
  id: string;
  ownerUserId: string;
  displayName: string;
  tokenHash: string;
  capabilities: string[];
  revokedAt: string | null;
};

export async function issuePairingCode(
  db: D1Database,
  ownerUserId: string,
  now: Date,
): Promise<PairingCodeResult>;

export async function exchangePairingCode(
  db: D1Database,
  input: { code: string; displayName: string; capabilities: string[]; now: Date },
): Promise<DeviceCredential>;

export async function authenticateDevice(
  db: D1Database,
  bearerToken: string,
  now: Date,
): Promise<LocalDevice>;
```

- [ ] **Step 1: Write pairing expiry and one-time-use tests**

```ts
it("exchanges an unexpired code once and stores only token hashes", async () => {
  const code = await issuePairingCode(db, "user-1", new Date("2026-08-27T00:00:00Z"));
  const credential = await exchangePairingCode(db, {
    code: code.code,
    displayName: "Fangyuan Mac",
    capabilities: ["wps", "pdftoppm"],
    now: new Date("2026-08-27T00:05:00Z"),
  });
  expect(credential.token).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(await readStoredToken(db, credential.deviceId)).not.toBe(credential.token);
  await expect(exchangePairingCode(db, {
    code: code.code,
    displayName: "Replay",
    capabilities: [],
    now: new Date("2026-08-27T00:06:00Z"),
  })).rejects.toThrow("PAIRING_CODE_ALREADY_USED");
});

it("rejects codes after ten minutes", async () => {
  const code = await issuePairingCode(db, "user-1", new Date("2026-08-27T00:00:00Z"));
  await expect(exchangePairingCode(db, {
    code: code.code,
    displayName: "Late Mac",
    capabilities: [],
    now: new Date("2026-08-27T00:10:01Z"),
  })).rejects.toThrow("PAIRING_CODE_EXPIRED");
});
```

- [ ] **Step 2: Run the tests and confirm the missing implementation failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/pairing.test.ts`

Expected: FAIL because `issuePairingCode` and the local companion schema do not exist.

- [ ] **Step 3: Add D1 tables and cryptographic helpers**

Create `local_devices` with `owner_user_id`, token hash, capabilities, last-seen, paired and revoked timestamps. Create `local_pairing_codes` with code hash, owner, expiry, used timestamp, failed-attempt count, and an index on `(owner_user_id, expires_at)`. Generate and inspect `db/migrations/0004_local_companion.sql` after the Foundation, workflow, Rule Bundle, and finance/gate migrations; do not create another migration directory or runner. Generate a 96-bit base64url pairing code and a 32-byte base64url device token with `crypto.getRandomValues`; hash both with SHA-256 before storage. Rate-limit pair attempts by source and code hash, and invalidate a code after five failures.

```ts
function bytesToBase64Url(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
}

const bytes = crypto.getRandomValues(new Uint8Array(32));
const token = bytesToBase64Url(bytes);
const tokenHash = await sha256Hex(token);
```

- [ ] **Step 4: Implement authenticated API routes**

`POST /api/local-devices/pairing-code` requires a workspace user and returns only the short-lived code. `POST /api/local-devices/pair` accepts the code without workspace headers, consumes it transactionally, and returns the raw token exactly once. `POST /api/local-devices/[deviceId]/revoke` requires the owning workspace user and timestamps the device as revoked.

- [ ] **Step 5: Run pairing and full unit tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/pairing.test.ts`

Expected: PASS for expiry, replay, token hashing, owner-only revocation, and revoked-token rejection.

- [ ] **Step 6: Commit the pairing slice**

```bash
cd outputs/beiming-ai-workbench-20260827
git add db/schema.ts db/schema/local-companion.ts db/migrations/0004_local_companion.sql lib/local-companion/types.ts lib/local-companion/pairing.ts app/api/local-devices tests/local-companion/pairing.test.ts
git commit -m "feat: add secure Mac companion pairing"
```

### Task 2: Assigned jobs, atomic leases, replay protection, and result HMAC

**Files:**
- Modify: `outputs/beiming-ai-workbench-20260827/db/schema/local-companion.ts`
- Create: `outputs/beiming-ai-workbench-20260827/lib/local-companion/jobs.ts`
- Create: `outputs/beiming-ai-workbench-20260827/lib/local-companion/hmac.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/claim/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/heartbeat/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/input/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/outputs/[outputId]/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/complete/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/tests/local-companion/jobs.test.ts`

**Interfaces:**
- Consumes: `authenticateDevice`, `assertProjectOwner`, `getArtifactForOwner`, and Plan 03 `assertContentGated(input: ContentGateAssertionInput): Promise<ContentGateState>`.
- Produces:

```ts
export type LocalJobStatus = "queued" | "leased" | "succeeded" | "failed" | "blocked";
export type LocalOutputFile = {
  outputId: string;
  path: string;
  sha256: string;
  size: number;
  mediaType: string;
};
export type UploadedFileEvidence = {
  outputId: string;
  artifactId: string;
  sha256: string;
  size: number;
  mediaType: string;
};
export type ClaimedJob = {
  jobId: string;
  leaseId: string;
  leaseExpiresAt: string;
  attemptNo: number;
  inputArtifactId: string;
  inputSha256: string;
  taskType: "generate_docx" | "wps_export_pdf" | "recalculate_xlsx" | "validate_delivery" | "sync_rules";
  ruleSync?: { runId: string; activeBundleId: string | null; activeManifestSha256: string | null };
};
export type JobResult = {
  status: "succeeded" | "failed" | "blocked";
  inputSha256: string;
  outputs: UploadedFileEvidence[];
  manifest: Record<string, unknown>;
  errorCode?: string;
};

export async function createLocalJob(input: {
  db: D1Database;
  ownerUserId: string;
  projectId: string;
  assignedDeviceId: string;
  taskType: ClaimedJob["taskType"];
  inputArtifactId: string;
  inputSha256: string;
  feedbackRevision: number;
  contentGateState?: ContentGateState;
  ruleSyncRunId?: string;
  idempotencyKey: string;
}): Promise<{ jobId: string }>;

export async function claimAssignedJob(input: {
  db: D1Database;
  device: LocalDevice;
  now: Date;
}): Promise<ClaimedJob | null>;

export async function renewLocalJobLease(input: {
  db: D1Database;
  device: LocalDevice;
  jobId: string;
  leaseId: string;
  attemptNo: number;
  now: Date;
}): Promise<{ leaseExpiresAt: string }>;

export async function completeLocalJob(input: {
  db: D1Database;
  device: LocalDevice;
  bearerToken: string;
  jobId: string;
  leaseId: string;
  attemptNo: number;
  result: JobResult;
  signature: string;
  now: Date;
}): Promise<void>;
```

- [ ] **Step 1: Write failing concurrency, ownership, and replay tests**

```ts
it("allows one lease winner for an assigned queued job", async () => {
  const [a, b] = await Promise.all([
    claimAssignedJob({ db, device, now }),
    claimAssignedJob({ db, device, now }),
  ]);
  expect([a, b].filter(Boolean)).toHaveLength(1);
});

it("rejects a completion from an expired lease attempt", async () => {
  const first = await claimAssignedJob({ db, device, now });
  await expireLease(db, first!.jobId);
  const second = await claimAssignedJob({ db, device, now: later });
  await expect(completeLocalJob({
    db,
    device,
    bearerToken: "device-token",
    jobId: first!.jobId,
    leaseId: first!.leaseId,
    attemptNo: first!.attemptNo,
    result: signedResult,
    signature,
    now: later,
  })).rejects.toThrow("STALE_LEASE");
  expect(second!.attemptNo).toBe(first!.attemptNo + 1);
});

it("allows native XLSX recalculation before content_gated but denies DOCX generation", async () => {
  await expect(createLocalJob(recalculateWorkbookInput({ projectStage: "content_draft" }))).resolves.toMatchObject({ jobId: expect.any(String) });
  await expect(createLocalJob(generateDocxInput({ contentGateState: undefined }))).rejects.toThrow("CONTENT_GATED_REQUIRED");
});

it("allows an owner-scoped rule sync without content_gated only on a paired rule_sync device", async () => {
  await expect(createLocalJob(ruleSyncInput({ projectId: "rule-catalog-1", contentGateState: undefined, capabilities: ["rule_sync"] }))).resolves.toMatchObject({ jobId: expect.any(String) });
  await expect(createLocalJob(ruleSyncInput({ projectId: "rule-catalog-1", contentGateState: undefined, capabilities: ["wps"] }))).rejects.toThrow("RULE_SYNC_CAPABILITY_REQUIRED");
});
```

- [ ] **Step 2: Run the tests and verify lease APIs are absent**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/jobs.test.ts`

Expected: FAIL with missing `createLocalJob` and `claimAssignedJob` exports.

- [ ] **Step 3: Add immutable job attempts and current lease fields**

Create `local_jobs` and `local_job_attempts`. For `generate_docx`, `wps_export_pdf`, and `validate_delivery`, call `assertContentGated` before insert and require its project, clean-copy artifact ID/SHA, feedback revision, and rule-package SHA to match the requested job; store the returned `requiredGateRunIds` and history-closure artifact ID. For `recalculate_xlsx`, do **not** require `content_gated`: require owner/project access, a current workbook artifact/SHA, document stage in `sources_frozen | outline_frozen | content_draft | finance_reviewed`, and task capability `recalculate_xlsx`; mark the result as finance evidence only, with no formal-document or release authority. For `sync_rules`, require `project_id` to equal Plan 02's owner-scoped internal rule-catalog project, a current `rule_sync_runs` row owned by the requester, an owned unrevoked assigned device declaring `rule_sync`, and its immutable rule-sync request artifact; never call `assertContentGated`. No local job may have a null project ID. The job stores owner, project, assigned device, task type, input artifact/SHA, feedback revision, idempotency key, and current status. Each attempt stores attempt number, lease ID/hash, lease expiry, claimed/completed timestamps, result manifest, signature, and error. Add unique indexes for `(owner_user_id, idempotency_key)` and `(job_id, attempt_no)`.

- [ ] **Step 4: Implement compare-and-swap claim and heartbeat**

Read one candidate assigned to the authenticated device, then update it only when the expected status/attempt/lease still match. Require exactly one changed row; otherwise retry selection once and return null.

```sql
UPDATE local_jobs
SET status = 'leased', current_attempt_no = ?, lease_id = ?, lease_expires_at = ?
WHERE id = ?
  AND owner_user_id = ?
  AND assigned_device_id = ?
  AND (status = 'queued' OR (status = 'leased' AND lease_expires_at < ?))
  AND current_attempt_no = ?
```

- [ ] **Step 5: Implement device-scoped input download, staged byte upload, and result HMAC**

`GET /api/local-jobs/[jobId]/input` authenticates the device token and active lease, verifies assigned device/owner/input SHA, calls Foundation `readArtifactBytesForOwner`, and returns those bytes with the stored content type. `PUT /api/local-jobs/[jobId]/outputs/[outputId]` authenticates the same lease, reads the request body bytes, checks declared size and `x-output-sha256`, then calls Foundation `putArtifact` with `status: "staged"`, `visibility: "qa_evidence"`, current revision, and a parent link to the input artifact. It records the staged artifact ID/SHA in `local_job_attempt_outputs`. The API never accepts a Mac local path as evidence.

The final completion payload contains only uploaded artifact IDs and hashes. Canonicalize `{jobId, leaseId, attemptNo, inputSha256, outputs}` with stable key order. Compute HMAC-SHA256 using the presented device token, compare using constant-time bytes, then verify every staged artifact and R2 SHA before marking the attempt complete. Never store the raw token or HMAC key.

- [ ] **Step 6: Run the job tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/jobs.test.ts`

Expected: PASS for one-winner leases, device/owner isolation, lease renewal, expiry, revoked devices, HMAC mismatch, output SHA mismatch, idempotent enqueue, and stale result replay.

- [ ] **Step 7: Commit the job slice**

```bash
cd outputs/beiming-ai-workbench-20260827
git add db/schema/local-companion.ts lib/local-companion/jobs.ts lib/local-companion/hmac.ts app/api/local-jobs tests/local-companion/jobs.test.ts
git commit -m "feat: add leased local WPS jobs"
```

### Task 3: Mac CLI, Keychain storage, and authenticated Site client

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/package.json`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/tsconfig.json`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/cli.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/config.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/keychain.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/site-client.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/keychain.test.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/site-client.test.ts`

**Interfaces:**
- Consumes: pairing and local-job HTTP contracts from Tasks 1–2.
- Produces:

```ts
export interface CompanionConfig {
  siteOrigin: URL;
  workbenchRoot: string;
  deviceId: string;
}

export interface SiteClient {
  pair(code: string, displayName: string, capabilities: string[]): Promise<DeviceCredential>;
  claim(): Promise<ClaimedJob | null>;
  heartbeat(job: ClaimedJob): Promise<{ leaseExpiresAt: string }>;
  downloadInput(job: ClaimedJob, destinationPath: string): Promise<void>;
  uploadOutput(job: ClaimedJob, file: LocalOutputFile): Promise<UploadedFileEvidence>;
  complete(job: ClaimedJob, result: JobResult): Promise<void>;
  getActiveRuleBundle(): Promise<{ bundleId: string | null; manifestSha256: string | null; manifest: Record<string, unknown> | null }>;
  createRuleSyncJob(input: { deviceId: string }): Promise<{ jobId: string; runId: string }>;
  createRuleRollbackCandidate(input: { bundleId: string }): Promise<{ candidateId: string; fromBundleId: string; toBundleId: string }>;
}
```

- [ ] **Step 1: Write failing Keychain and authorization-header tests**

```ts
it("uses /usr/bin/security without invoking a shell", async () => {
  await keychain.save("device-1", "secret-token");
  expect(spawnFile).toHaveBeenCalledWith("/usr/bin/security", expect.arrayContaining([
    "add-generic-password", "-s", "BeimingAIWorkbench", "-a", "device-1",
  ]), expect.objectContaining({ shell: false }));
});

it("adds the device bearer token only to the configured Site origin", async () => {
  await client.claim();
  expect(fetchMock).toHaveBeenCalledWith(
    "https://example.site/api/local-jobs/claim",
    expect.objectContaining({ headers: expect.objectContaining({ Authorization: "Bearer token" }) }),
  );
});
```

- [ ] **Step 2: Run companion tests and verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run`

Expected: FAIL because Keychain and Site client modules do not exist.

- [ ] **Step 3: Implement `pair`, `status`, `run-once`, and `revoke-local` commands**

Set the companion package scripts to `"test:run": "vitest run"`, `"typecheck": "tsc --noEmit"`, and `"cli": "tsx src/cli.ts"`; install its dev dependencies and commit its lockfile. Use `parseArgs` from `node:util`. `pair` accepts `--site`, `--code`, and `--name`, exchanges the code, then saves the token in Keychain. `run-once` claims at most one job and exits. Do not implement a launch daemon or background login item.

- [ ] **Step 4: Resolve the workbench root without broad scans**

Use `BEIMING_WORKBENCH_ROOT` when set; otherwise resolve the known checkout relation from `companion/macos-wps` to `../../../../` and require the sentinel `skills/beiming-writing/SKILL.md`. Reject `/`, the home directory, missing sentinels, and symlink escapes.

- [ ] **Step 5: Run companion tests and typecheck**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run && npm run typecheck`

Expected: PASS with no shell execution and no token in stdout.

- [ ] **Step 6: Commit the CLI slice**

```bash
cd outputs/beiming-ai-workbench-20260827
git add companion/macos-wps
git commit -m "feat: add Mac WPS companion CLI"
```

### Task 4: Safe task workspace and fixed toolchain adapters

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/safe-paths.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/process-runner.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/toolchain.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/job-workspace.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/safe-paths.test.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/toolchain.test.ts`

**Interfaces:**
- Produces:

```ts
export interface Toolchain {
  python: string;
  pdftoppm: string;
  osascript: "/usr/bin/osascript";
  wpsApp: "/Applications/WPS Office.app";
}

export async function createJobWorkspace(jobId: string): Promise<{
  root: string;
  inputDir: string;
  outputDir: string;
  evidenceDir: string;
  cleanup(): Promise<void>;
}>;

export async function runProcess(
  executable: string,
  args: string[],
  options: { cwd: string; env?: Record<string, string>; timeoutMs: number },
): Promise<{ code: number; stdout: string; stderr: string }>;
```

- [ ] **Step 1: Write traversal, broad-target, and shell-injection tests**

```ts
expect(() => assertInside(jobRoot, path.join(jobRoot, "../escape"))).toThrow("PATH_ESCAPE");
expect(() => assertSafeWorkbenchRoot(os.homedir())).toThrow("BROAD_WORKBENCH_ROOT");
await runProcess(fakeExecutable, ["$(touch /tmp/should-not-exist)"], { cwd, timeoutMs: 1000 });
expect(fs.existsSync("/tmp/should-not-exist")).toBe(false);
```

- [ ] **Step 2: Run the tests and verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run -- safe-paths.test.ts toolchain.test.ts`

Expected: FAIL because safe path and process modules are missing.

- [ ] **Step 3: Implement fixed executable resolution**

Resolve Python from `BEIMING_PYTHON` or the bundled runtime path, then `/usr/bin/python3`. Resolve `pdftoppm` from `BEIMING_PDFTOPPM`, then `/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/pdftoppm`, then `PATH`. Verify each resolved file is executable and record its SHA-256. Verify `/Applications/WPS Office.app` and `/usr/bin/osascript` exist. Do not use `which` through a shell.

- [ ] **Step 4: Implement job-scoped temporary directories and recoverable logs**

Create with `fs.mkdtemp(path.join(os.tmpdir(), "beiming-wps-"))`. Download all input artifacts under `input/`; force all generated paths under `output/` or `evidence/`; record `job-log.jsonl`. On success, remove only the explicit temporary root after outputs are uploaded. On failure, move it with `path.join(siteRoot, ".trash", date + "_" + jobId)` and return the path without permanent deletion.

- [ ] **Step 5: Run tests and commit**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run && npm run typecheck`

Expected: PASS.

```bash
cd outputs/beiming-ai-workbench-20260827
git add companion/macos-wps/src companion/macos-wps/test
git commit -m "feat: sandbox local document jobs"
```

### Task 5: Editable DOCX builder and native WPS evidence pipeline

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/python/build_docx.py`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/docx-builder.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/wps-pipeline.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/evidence-manifest.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/fixtures/content-packet.json`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/docx-builder.test.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/wps-pipeline.test.ts`

**Interfaces:**
- Consumes: current `content_gated` clean-copy artifact, chapter map, table-role manifest, `format_profile_id`, `feedback_revision`, and optional mandatory-template artifact.
- Produces:

```ts
export type ContentBlock =
  | { type: "paragraph"; text: string; style: "body" | "quote" | "caption" }
  | { type: "table"; role: string; headers: string[]; rows: string[][] }
  | { type: "figure"; artifactId: string; sha256: string; caption: string };

export interface ContentPacket {
  documentType: "business_plan" | "financing_plan" | "feasibility_study";
  title: string;
  subtitle?: string;
  formatProfileId: string;
  feedbackRevision: number;
  ruleBundleSha256: string;
  cleanCopyArtifactId: string;
  cleanCopySha256: string;
  mandatoryTemplate?: { artifactId: string; sha256: string; mappingProfileId: string };
  chapters: Array<{ id: string; title: string; level: 1 | 2 | 3; blocks: ContentBlock[] }>;
}

export interface LocalWpsEvidenceManifest {
  documentType: "business_plan" | "financing_plan" | "feasibility_study";
  feedbackRevision: number;
  docx: LocalOutputFile;
  pdf: LocalOutputFile;
  receipt: LocalOutputFile;
  pages: Array<LocalOutputFile & { pageNumber: number; width: number; height: number }>;
  renderer: { path: string; sha256: string; dpi: number };
  validatorReports: LocalOutputFile[];
}

export interface WpsEvidenceManifest {
  documentType: LocalWpsEvidenceManifest["documentType"];
  feedbackRevision: number;
  docx: UploadedFileEvidence;
  pdf: UploadedFileEvidence;
  receipt: UploadedFileEvidence;
  pages: Array<UploadedFileEvidence & { pageNumber: number; width: number; height: number }>;
  renderer: LocalWpsEvidenceManifest["renderer"];
  validatorReports: UploadedFileEvidence[];
}

export async function runWpsPipeline(
  job: ClaimedJob,
  packet: ContentPacket,
  toolchain: Toolchain,
): Promise<LocalWpsEvidenceManifest>;
```

- [ ] **Step 1: Write a failing DOCX structure test**

```ts
it("builds FS_USER_FORMAT_20260826_V1 with structural chapter breaks", async () => {
  const docx = await buildDocx(packetForFeasibility);
  const xml = await readZipEntry(docx, "word/document.xml");
  expect(xml).toContain("w:pageBreakBefore");
  expect(xml).toContain("TOC \\o \"1-2\"");
  expect(xml).not.toContain("待补");
});
```

- [ ] **Step 2: Run the DOCX test and verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run -- docx-builder.test.ts`

Expected: FAIL because the builder is absent.

- [ ] **Step 3: Implement the content packet and Python builder**

The JSON packet uses the exact `ContentPacket` camelCase fields above: `documentType`, `title`, `subtitle`, `formatProfileId`, `feedbackRevision`, rule/clean-copy hashes, optional `mandatoryTemplate`, and ordered chapters/blocks. Validate that schema before Python and make the Python builder consume the same names; do not maintain a second snake_case packet. For feasibility, require `FS_USER_FORMAT_20260826_V1`; for business/financing, require the selected client/template profile or the versioned general Word profile. A supplied mandatory template must match its frozen SHA and supported mapping; otherwise return `UNSUPPORTED_MANDATORY_TEMPLATE` instead of substituting a generic file.

Use `python-docx` to build native paragraphs/tables, structured Heading 1 `pageBreakBefore`, TOC field limited to levels 1–2, headers/footers, margins, repeated table headers, non-splitting rows, and profile font sizes. Never rasterize editable body text or tables.

- [ ] **Step 4: Add WPS export and page rendering adapters**

Run the existing exporter without a shell:

```text
"$BEIMING_PYTHON" "$BEIMING_WORKBENCH_ROOT/skills/beiming-delivery-qa/scripts/export_feasibility_wps_pdf.py" \
  --docx "$JOB_OUTPUT_DIR/report.docx" \
  --pdf "$JOB_OUTPUT_DIR/report.pdf" \
  --receipt "$JOB_EVIDENCE_DIR/wps-export-receipt.json"
```

Render all pages using the resolved `pdftoppm` at the DPI from the format profile. Record page numbers 1–N, dimensions, hashes, renderer path/SHA, PDF SHA, DOCX SHA, and receipt SHA. Reject gaps, duplicate pages, zero-byte files, stale receipt SHAs, or a PDF produced from another DOCX.

- [ ] **Step 5: Run existing validators with exact artifacts**

For feasibility, execute in order:

```text
validate_feasibility_positive_argumentation.py
guard_feasibility_word_generation.py
measure_docx_delivery.py
validate_feasibility_hard_rules.py --payload
export_feasibility_wps_pdf.py
validate_feasibility_word_layout.py --docx ... --table-role-manifest ... --wps-evidence ...
validate_feasibility_corpus_leakage.py
validate_feasibility_financial_template.py --manifest ... --workbook ... --project-mode
validate_master_regression_artifacts.py --document-type feasibility_study ...
validate_feasibility_hard_rules.py --release
```

The implementation must pass the concrete required arguments exposed by each script's `--help`, preserve stdout/stderr as artifacts, and treat every nonzero exit or non-PASS JSON status as blocked.

For `business_plan`, run `validate_client_clean_copy.py --document-type business_plan` before DOCX generation, then run `validate_master_regression_artifacts.py --document-type business_plan` with the current `--business-plan-heading-map-json`, ownership, reference, release-state, exceptions, DOCX, clean candidate, and WPS PDF artifacts. For `financing_plan`, run the same clean-copy and master-regression sequence with `--document-type financing_plan` and without a business heading map. Both document types use the frozen client template or versioned `word-layout-standard.md`, receive a WPS PDF/page manifest and human 1–N review, and remain blocked if their applicable A/B/C or four-review gates are not current PASS.

- [ ] **Step 6: Test with fake WPS and renderer executables**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run -- docx-builder.test.ts wps-pipeline.test.ts`

Expected: PASS for correct hashes and page sequence; FAIL fixtures for missing page 2, stale receipt, altered DOCX SHA, unsupported mandatory template, validator non-PASS, renderer mismatch, a business plan without its current heading map, and a financing plan with mismatched clean-copy/WPS SHAs.

- [ ] **Step 7: Commit the document pipeline**

```bash
cd outputs/beiming-ai-workbench-20260827
git add companion/macos-wps/python companion/macos-wps/src/docx-builder.ts companion/macos-wps/src/wps-pipeline.ts companion/macos-wps/src/evidence-manifest.ts companion/macos-wps/test
git commit -m "feat: build and validate native WPS documents"
```

### Task 6: Upload evidence, create review sessions, and close local jobs

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/job-runner.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/cli.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/complete/route.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/outputs/[outputId]/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/lib/local-companion/result-import.ts`
- Create: `outputs/beiming-ai-workbench-20260827/tests/local-companion/result-import.test.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/job-runner.test.ts`

**Interfaces:**
- Consumes: Foundation `readArtifactBytesForOwner`, `putArtifact(status: "staged")`, and `finalizeArtifactBatch`; immutable `gate_runs`; Plan 03 review-session API; and `WpsEvidenceManifest` containing only already-uploaded artifact IDs/SHAs.
- Produces:

```ts
export async function importLocalJobResult(input: {
  bindings: RuntimeBindings;
  device: LocalDevice;
  jobId: string;
  leaseId: string;
  attemptNo: number;
  manifest: WpsEvidenceManifest;
  signature: string;
  now: Date;
}): Promise<{ artifactIds: string[]; wpsReviewSessionId: string }>;
```

- [ ] **Step 1: Write failing atomic-import tests**

```ts
it("does not expose partial evidence when page upload fails", async () => {
  await expect(importLocalJobResult(inputWithMissingStagedPage("page-003.png"))).rejects.toThrow("LOCAL_JOB_OUTPUT_SET_INCOMPLETE");
  expect(await listCurrentArtifacts(db, jobId)).toHaveLength(0);
  expect(await readJobStatus(db, jobId)).toBe("leased");
});
```

- [ ] **Step 2: Run tests and verify missing importer**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/result-import.test.ts`

Expected: FAIL because `importLocalJobResult` is absent.

- [ ] **Step 3: Finalize only previously uploaded Foundation artifacts**

The companion uploads each local file through `SiteClient.uploadOutput`, which streams bytes to the device-authenticated output route. That route calls Foundation `putArtifact` with `status: "staged"`; neither the companion nor `result-import.ts` writes R2 directly. Completion verifies the HMAC and that every manifest artifact ID/SHA belongs to the same owner/project/job/lease/attempt. Then one D1 batch calls `finalizeArtifactBatch` for the complete set, records the attempt result, and creates current evidence links. If any file is absent or the batch fails, mark all attempt artifacts `quarantined`; expose none as current.

- [ ] **Step 4: Create a distinct WPS visual review session**

Importing technical evidence creates `wps_visual_review` with the current DOCX/PDF/page SHAs but status `NOT_ASSESSED`. Require a human page-by-page result in the Site before PASS. The companion cannot self-approve the visual review.

- [ ] **Step 5: Implement `run-once` orchestration**

The CLI claims one job, downloads verified input bytes from the leased input route, starts a heartbeat while the process runs, executes the matching fixed task, calls `uploadOutput` once per `LocalOutputFile`, replaces local paths with returned `UploadedFileEvidence`, signs that uploaded manifest, calls `complete`, and exits. It must stop immediately on revoked token, lost lease, input SHA mismatch, upload SHA mismatch, or validator block.

- [ ] **Step 6: Run all Site and companion tests**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run`

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run && npm run typecheck`

Expected: PASS.

- [ ] **Step 7: Commit the import slice**

```bash
cd outputs/beiming-ai-workbench-20260827
git add app/api/local-jobs lib/local-companion/result-import.ts tests/local-companion companion/macos-wps/src companion/macos-wps/test
git commit -m "feat: import hash-bound WPS evidence"
```

### Task 7: Mac companion Rule Bundle synchronization adapter

**Files:**
- Modify: `outputs/beiming-ai-workbench-20260827/lib/local-companion/jobs.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/[jobId]/complete/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-jobs/sync-rules/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/settings/skill-sync/request-local-job/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-rules/active/route.ts`
- Create: `outputs/beiming-ai-workbench-20260827/app/api/local-rules/rollback-candidates/route.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/cli.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/site-client.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/src/rule-sync.ts`
- Create: `outputs/beiming-ai-workbench-20260827/tests/local-companion/rule-sync.test.ts`
- Create: `outputs/beiming-ai-workbench-20260827/companion/macos-wps/test/rule-sync.test.ts`

**Interfaces:**
- Consumes: Plan 02 shared `RuleBundleManifest`, `RuleBundleDiff`, and rollback-candidate types plus `compileRules`, `loadRulePackage`, `resolveWorkbenchRoot`, `buildRuleBundleManifest`, `getOrCreateRuleCatalogProjectForOwner`, `getActiveRuleBundleForOwner`, `createRuleSyncRun`, `attachRuleSyncLocalJob`, `uploadRuleSyncArtifact`, `recordVerifiedRuleSyncUpload`, and `createRuleRollbackCandidate`; Tasks 1–6 `authenticateDevice`, `createLocalJob`, leased input/output routes, `completeLocalJob`, and device-token HMAC verification. Plan 02 exclusively owns `rule_bundles`, `rule_sync_runs`, rollback candidates, stage/validation/activation, project bindings, Settings UI, and all bundle lifecycle routes.
- Produces only the Mac/local-job adapters:

```ts
export async function createRuleSyncLocalJob(input: {
  bindings: RuntimeBindings;
  ownerUserId: string;
  deviceId: string;
  now: Date;
}): Promise<{ jobId: string; runId: string }>;
export async function runRuleSyncJob(input: {
  job: ClaimedJob;
  client: SiteClient;
  workbenchRoot: string;
  deviceToken: string;
}): Promise<JobResult>;
```

- [ ] **Step 1: Write failing local-job and companion-adapter tests**

```ts
it("creates a sync_rules job for an owned paired rule_sync device without content_gated", async () => {
  const result = await createRuleSyncJob({ ownerUserId: "user-1", deviceId: "mac-1" });
  expect(result).toMatchObject({ jobId: expect.any(String), runId: expect.any(String) });
  await expect(createRuleSyncJob({ ownerUserId: "user-1", deviceId: "wps-only-mac" })).rejects.toThrow("RULE_SYNC_CAPABILITY_REQUIRED");
});

it("records local compiler artifacts and verified device identity without auto-staging or activation", async () => {
  await completeLocalJob(ruleSyncCompletion);
  expect(recordVerifiedRuleSyncUpload).toHaveBeenCalledWith(expect.objectContaining({
    localJobId: ruleSyncCompletion.jobId, deviceId: "mac-1",
    artifacts: expect.objectContaining({ payload: { id: "artifact-zip", sha256: expect.any(String) }, manifest: { id: "artifact-manifest", sha256: expect.any(String) }, signature: { id: "artifact-signature", sha256: expect.any(String) } }),
  }));
  expect(stageVerifiedRuleBundle).not.toHaveBeenCalled();
  expect(validateRuleBundle).not.toHaveBeenCalled();
});

it("uses the safe Plan 02 compiler root and HMAC-signs only the three staged-output hashes", async () => {
  const result = await runRuleSyncJob(ruleSyncJob);
  expect(resolveWorkbenchRoot).toHaveBeenCalledWith(process.env.BEIMING_WORKBENCH_ROOT);
  expect(result.outputs.map((output) => output.outputId)).toEqual(["bundle.zip", "manifest.json", "signature.json"]);
  expect(readUploadedSignature()).toMatchObject({ hmac: expect.any(String) });
  expect(readUploadedSignature()).not.toHaveProperty("deviceToken");
});

it("delegates rollback-rules to Plan 02 and never calls an activation endpoint", async () => {
  await cli(["rollback-rules", "--site", site, "--bundle", "bundle-old"]);
  expect(createRuleRollbackCandidate).toHaveBeenCalledWith(expect.objectContaining({ targetBundleId: "bundle-old" }));
  expect(fetchMock).not.toHaveBeenCalledWith(expect.stringContaining("/activate"), expect.anything());
});
```

- [ ] **Step 2: Run the focused tests and confirm they fail before implementation**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/rule-sync.test.ts`

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run -- rule-sync.test.ts`

Expected: FAIL because the owner sync-job route and companion rule-sync adapter do not exist.

- [ ] **Step 3: Create only the owner-scoped `sync_rules` local job adapter**

`createRuleSyncLocalJob` is the one service used by two thin routes: `/api/settings/skill-sync/request-local-job` authenticates the signed-in workspace owner, while `/api/local-jobs/sync-rules` authenticates a paired device bearer token and derives the same owner ID. Both require the selected/unrevoked device to belong to that owner and declare `rule_sync`. The service calls Plan 02 `getOrCreateRuleCatalogProjectForOwner`, `getActiveRuleBundleForOwner`, and `createRuleSyncRun`; writes the run ID, active bundle ID/SHA, and requested device ID into a Foundation artifact under the internal catalog project; creates Task 2 `sync_rules` local job with that catalog project ID and request artifact/SHA; then calls `attachRuleSyncLocalJob`. It never calls `assertContentGated`. Plan 02 owns the run row and active snapshot; Task 7 adds no schema, migration, bundle table, lifecycle table, Settings page, or bundle activation route.

```ts
const device = await requireOwnedRuleSyncDevice(bindings.DB, user.id, body.deviceId);
const catalog = await getOrCreateRuleCatalogProjectForOwner({ bindings, ownerUserId: user.id, now });
const active = await getActiveRuleBundleForOwner({ bindings, ownerUserId: user.id });
const run = await createRuleSyncRun({ bindings, ownerUserId: user.id, deviceId: device.id, activeBundleSnapshot: { bundleId: active?.bundleId ?? null, manifestSha256: active?.manifestSha256 ?? null }, now });
const request = await putArtifact({ bindings, projectId: catalog.id, userId: user.id, artifactId: crypto.randomUUID(),
  kind: "rule_sync_request", visibility: "internal", status: "active", contentType: "application/json",
  bytes: utf8Json({ runId: run.syncRunId, activeBundleId: active?.bundleId ?? null, activeManifestSha256: active?.manifestSha256 ?? null, requestedDeviceId: device.id }), feedbackRevision: 0, parentArtifactId: null, createdAt: now.toISOString() });
const job = await createLocalJob({ db: bindings.DB, ownerUserId: user.id, projectId: catalog.id, assignedDeviceId: device.id,
  taskType: "sync_rules", inputArtifactId: request.id, inputSha256: request.sha256, feedbackRevision: 0,
  ruleSyncRunId: run.syncRunId, idempotencyKey: `rule-sync:${run.syncRunId}` });
await attachRuleSyncLocalJob({ bindings, ownerUserId: user.id, syncRunId: run.syncRunId, localJobId: job.jobId, now });
return { jobId: job.jobId, runId: run.syncRunId };
```

- [ ] **Step 4: Implement local `check-rules`, `sync-rules`, and `rollback-rules` commands with Plan 02 compiler safety**

`check-rules --site "$BEIMING_SITE_ORIGIN"` calls Plan 02 `resolveWorkbenchRoot`, runs `compileRules` against the explicit dependency manifest, obtains the owner-visible active bundle through the device-authenticated `/api/local-rules/active` adapter, and renders the shared `RuleBundleDiff` as version/SHA/path diff counts and entries. It must not archive arbitrary directories or read material outside the compiler allowlist. `sync-rules --site "$BEIMING_SITE_ORIGIN"` calls the device-authenticated local-job route (the website button uses the separate workspace-owner route), then `run-once` claims the resulting `sync_rules` job; the runner recompiles through Plan 02, diffs the local manifest against the active snapshot carried by the job, and uploads exactly `bundle.zip`, `manifest.json`, and `signature.json` as named `LocalOutputFile` values through the existing device staged-output route. The ZIP contains only compiler-emitted entries accepted by Plan 02's allowlist; it must exclude course raw transcripts, approved-project facts, credentials, Cookies, Keychain data, template samples, customer data, undeclared files, traversal paths, and duplicate paths. `signature.json` contains canonical `{ jobId, leaseId, attemptNo, inputSha256, bundleSha256, manifestSha256 }` plus its device-token HMAC, never a token.

`rollback-rules --site "$BEIMING_SITE_ORIGIN" --bundle "$TARGET_BUNDLE_ID"` calls the device-authenticated rollback-candidate adapter, which derives the owner from the paired device and delegates only to Plan 02 `createRuleRollbackCandidate`; it displays the returned shared candidate and never calls an activation endpoint. Plan 02's signed-in owner website route and Settings UI alone may activate an eligible candidate/bundle after explicit owner confirmation. Neither command modifies `project_rule_bindings`: Plan 02 exclusively controls current-project pins, triaged/sources upgrade records, feedback revisions, and invalidation.

```ts
const root = await resolveWorkbenchRoot(process.env.BEIMING_WORKBENCH_ROOT);
const compiled = await compileRules({ manifestPath, outputDir, workbenchRoot: root });
const rulePackage = await loadRulePackage(compiled.version);
const manifest = buildRuleBundleManifest({ rulePackage, bundleId: crypto.randomUUID(), version: compiled.version, compiledAt: new Date().toISOString(), compilerVersion: COMPILER_VERSION, ruleApiVersion: "1", minSiteSchemaVersion: "1", minCompanionVersion: "1", payloadSha256: bundleSha256 });
const diff = await diffRuleManifests(manifest, active.manifest);
if (command === "check-rules") return renderRuleDiff(diff);
if (command === "rollback-rules") return client.createRuleRollbackCandidate({ bundleId });
const signature = await signCanonicalRuleBundle({ jobId: job.jobId, leaseId: job.leaseId, attemptNo: job.attemptNo, inputSha256: job.inputSha256, bundleSha256, manifestSha256 }, deviceToken);
```

- [ ] **Step 5: Send verified local-job evidence into the Plan 02 lifecycle**

The existing device output route is the only upload path: each ZIP, manifest, and signature byte stream reaches Plan 02 `uploadRuleSyncArtifact`, which delegates to Foundation `putArtifact` with `status: "staged"`; neither the companion nor a Task 7 route writes R2 directly. The completion route reuses Task 2's HMAC/lease/input-SHA checks, resolves the three named staged outputs, and calls Plan 02 `recordVerifiedRuleSyncUpload` with owner, `ruleSyncRunId`, local job ID, device ID, and exact artifact IDs/SHAs. It does **not** stage, validate, activate, or roll back a bundle. Plan 02 persists the server-trusted `signature_verified=1` intake record. The signed-in owner then uses Plan 02's Settings UI/route to call `stageVerifiedRuleBundle`, followed by `validateRuleBundle`; bad manifests/allowlists/compatibility become rejected, a valid bundle remains staged, and only a later explicit activation changes the active pointer.

- [ ] **Step 6: Run complete Rule Bundle verification**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/rule-sync.test.ts && npm run check && npm run typecheck`

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm run test:run -- rule-sync.test.ts && npm run typecheck`

Expected: PASS for safe `WORKBENCH_ROOT`, local-versus-active manifest diffs, HMAC-only `signature.json`, compiler allowlist exclusion before upload, owner/device/capability isolation, no `content_gated` requirement for `sync_rules`, a server-trusted Plan 02 intake record without automatic stage/validate/activate, rollback-candidate-only CLI behavior, and unchanged pinned existing projects.

- [ ] **Step 7: Commit the Rule Bundle synchronization slice**

```bash
cd outputs/beiming-ai-workbench-20260827
git add lib/local-companion/jobs.ts app/api/local-jobs/[jobId]/complete/route.ts app/api/local-jobs/[jobId]/outputs/[outputId]/route.ts app/api/local-jobs/sync-rules/route.ts app/api/settings/skill-sync/request-local-job/route.ts app/api/local-rules/active/route.ts app/api/local-rules/rollback-candidates/route.ts companion/macos-wps/src/cli.ts companion/macos-wps/src/site-client.ts companion/macos-wps/src/rule-sync.ts tests/local-companion/rule-sync.test.ts companion/macos-wps/test/rule-sync.test.ts
git commit -m "feat: add Mac Rule Bundle sync adapter"
```

### Task 8: Native Mac end-to-end acceptance

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/scripts/create-wps-e2e-fixture.mjs`
- Create: `outputs/beiming-ai-workbench-20260827/tests/e2e/wps-native-checklist.md`
- Create: `outputs/beiming-ai-workbench-20260827/tests/e2e/expected-wps-artifacts.json`
- Modify: `outputs/beiming-ai-workbench-20260827/README.md`

**Interfaces:**
- Consumes: a running local Site, a paired device, current rule bundle, document builder, WPS Office, and Poppler.
- Produces: one real DOCX → WPS PDF → 1–N PNG → receipt → validator-report chain bound to one project revision.

- [ ] **Step 1: Generate a non-client fixture project and content-gated packet**

Run: `cd outputs/beiming-ai-workbench-20260827 && node scripts/create-wps-e2e-fixture.mjs`

Expected: prints only fixture project/artifact IDs and creates no customer data.

- [ ] **Step 2: Run WPS preflight**

Run:

```bash
export BEIMING_WORKBENCH_ROOT="/Users/fangyuan/Documents/New project"
export BEIMING_PYTHON="/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
"$BEIMING_PYTHON" "$BEIMING_WORKBENCH_ROOT/skills/beiming-delivery-qa/scripts/export_feasibility_wps_pdf.py" --preflight
```

Expected: exit 0 and a preflight result confirming WPS automation is available. If macOS blocks Automation permission, stop and ask the user to approve WPS control; do not bypass TCC or re-sign WPS.

- [ ] **Step 3: Pair the companion and execute exactly one native job**

Run from the Site UI to generate a pairing code, then:

```bash
cd outputs/beiming-ai-workbench-20260827/companion/macos-wps
export BEIMING_SITE_ORIGIN="http://localhost:3000"
read -r PAIR_CODE
npm run cli -- pair --site "$BEIMING_SITE_ORIGIN" --code "$PAIR_CODE" --name "Fangyuan Mac"
npm run cli -- run-once
```

Expected: the Site shows one succeeded local job and one `wps_visual_review=NOT_ASSESSED` session with current hashes.

- [ ] **Step 4: Complete the human WPS page review in the Site**

Open the actual DOCX/PDF in WPS and review pages 1–N from page 1. Record page result, reviewer identity label, time, current SHA, feedback revision, font/crop/table/landscape/diagram observations, and any failure. A failed page keeps release eligibility false.

- [ ] **Step 5: Verify the full evidence chain**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/e2e`

Expected: current project revision has matching DOCX/PDF/receipt/page hashes, no page gaps, distinct review sessions, and no final release unless all gates pass and the user signs.

- [ ] **Step 6: Commit the E2E harness and documentation**

```bash
cd outputs/beiming-ai-workbench-20260827
git add scripts/create-wps-e2e-fixture.mjs tests/e2e README.md
git commit -m "test: verify native WPS delivery chain"
```

### Task 9: Live OpenAI connection, final build, and private Sites deployment

**Files:**
- Modify: `outputs/beiming-ai-workbench-20260827/.env.example`
- Modify: `outputs/beiming-ai-workbench-20260827/app/layout.tsx`
- Modify: `outputs/beiming-ai-workbench-20260827/.openai/hosting.json`
- Create: `outputs/beiming-ai-workbench-20260827/tests/e2e/release-readiness.test.ts`
- Create: `outputs/beiming-ai-workbench-20260827/tests/e2e/private-access.test.ts`

**Interfaces:**
- Consumes: every deliverable from Plans 01–04, the retained dev server and stable Site browser tab from the first preview, the generated `public/og.png`, and a secure OpenAI API key.
- Produces: a successful private Sites deployment URL and one opened deployed tab.

- [ ] **Step 1: Write release-readiness tests before secret configuration**

```ts
it("fails closed when the OpenAI key or native WPS acceptance is missing", async () => {
  expect(await evaluateDeploymentReadiness({
    env: {},
    wpsE2eStatus: "NOT_ASSESSED",
    buildStatus: "PASS",
  })).toEqual({ ready: false, blockers: ["OPENAI_NOT_CONNECTED", "WPS_E2E_NOT_PASSED"] });
});
```

- [ ] **Step 2: Run the readiness test and verify failure**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/e2e/release-readiness.test.ts`

Expected: FAIL because the readiness evaluator is absent.

- [ ] **Step 3: Implement fail-closed deployment readiness**

Require successful build, D1 migration, R2 smoke test, owner-header check, live standard/deep model probe, rule-bundle integrity, and WPS E2E PASS. Do not read or print secret values.

- [ ] **Step 4: Run the complete local test suite and first release build**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run && npm run build`

Expected: all non-live tests PASS and the build emits `dist/server/index.js`, static assets, hosting metadata, and D1 migrations. The readiness evaluator still reports only the expected live-connection blockers.

- [ ] **Step 5: Create the private Site once, persist its ID, and configure secrets**

As the Site-owning agent, call `create_site` once after the successful build and write only its `project_id` into `.openai/hosting.json`. Then set `OPENAI_API_KEY` as a secret plus `OPENAI_MODEL_STANDARD=gpt-5.6-terra`, `OPENAI_MODEL_DEEP=gpt-5.6-sol`, and trusted `SITE_ORIGIN` through the Sites environment path. If no secure key-creation/reuse capability is available, pause only this deployment step and ask the user to enable the OpenAI Developers plugin; never request the key in chat or a normal Site form.

- [ ] **Step 6: Run one live non-client model probe and rebuild the exact deployable source**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run && npm run build`

Expected: all tests PASS; build emits `dist/server/index.js`, static assets, hosting metadata, and D1 migrations. The live probe returns a schema-valid fixture result from both configured model tiers without storing customer content.

- [ ] **Step 7: Inspect and commit the exact validated source**

```bash
cd outputs/beiming-ai-workbench-20260827
git status --short
git add .
git commit -m "release: prepare private Beiming AI workbench"
git rev-parse HEAD
git status --short
```

Expected: the pre-commit status contains only intended source and `.openai/hosting.json` changes; the final status is empty. Record the resulting branch-head SHA for Sites.

- [ ] **Step 8: Publish with Sites hosting lifecycle**

As the Site-owning agent only:

1. Reuse the `project_id` created in Step 5 and obtain/reuse its temporary source write credential.
2. Push the validated nested repository using the credential as a per-command HTTP authorization header, never in the remote URL or Git config.
3. Package with the Sites plugin `scripts/package-site.sh` helper.
4. Save one Site version using the exact branch-head SHA and package archive.
5. Because the new Site is owner-only, call `deploy_private_site_version`.
6. Poll `get_deployment_status` until `succeeded` or terminal failure.

Expected: deployment status `succeeded`; no access-policy expansion.

- [ ] **Step 9: Reuse the stable Site tab for deployed handoff and stop the dev server**

Use `open_in_codex` with the existing browser tab ID and exact deployed URL. Do not create a second Site tab. Stop the retained dev server only after deployment succeeds. Verify `.openai/hosting.json` contains only `project_id` plus logical D1/R2 bindings and no credential or runtime secret value.
