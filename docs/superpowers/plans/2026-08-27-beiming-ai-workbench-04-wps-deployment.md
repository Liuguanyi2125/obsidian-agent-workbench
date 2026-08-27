# Beiming AI Workbench Mac WPS and Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a securely paired Mac companion that creates editable DOCX files, drives native WPS export and validation, returns hash-bound evidence to the Site, and privately deploys the fully verified workbench.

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
- Only `content_gated` may enqueue formal DOCX generation. Missing or stale content, finance, history-closure, rule-bundle, or revision gates must fail closed.
- Native WPS PDF, 1–N page images, receipt, validator reports, current SHA, and current `feedback_revision` are distinct required artifacts; file existence alone is not acceptance.
- `release_eligible=true` is computed only after every applicable gate is PASS. `final_delivery` additionally requires the signed-in user's explicit release action.
- Never use `CONDITIONAL`, `NOT_ASSESSED`, `STALE`, or an unreasoned `NOT_APPLICABLE` result to sign a final delivery.
- Preserve originals and failed outputs. Move any deliberate cleanup target to the project `.trash/` path; do not permanently delete it.
- Final deployment uses the Sites plugin's create/save/private-deploy sequence and a Git repository rooted at the Site checkout, not the dirty parent repository.

---

### Task 1: Pairing codes, device credentials, and owner isolation

**Files:**
- Create: `outputs/beiming-ai-workbench-20260827/db/schema/local-companion.ts`
- Modify: `outputs/beiming-ai-workbench-20260827/db/schema.ts`
- Create: `outputs/beiming-ai-workbench-20260827/db/migrations/0003_local_companion.sql`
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

Create `local_devices` with `owner_user_id`, token hash, capabilities, last-seen, paired and revoked timestamps. Create `local_pairing_codes` with code hash, owner, expiry, used timestamp, failed-attempt count, and an index on `(owner_user_id, expires_at)`. Generate and inspect `db/migrations/0003_local_companion.sql`; do not create another migration directory or runner. Generate a 96-bit base64url pairing code and a 32-byte base64url device token with `crypto.getRandomValues`; hash both with SHA-256 before storage. Rate-limit pair attempts by source and code hash, and invalidate a code after five failures.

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
git add db/schema.ts db/schema/local-companion.ts db/migrations/0003_local_companion.sql lib/local-companion/types.ts lib/local-companion/pairing.ts app/api/local-devices tests/local-companion/pairing.test.ts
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
  taskType: "generate_docx" | "wps_export_pdf" | "recalculate_xlsx" | "validate_delivery";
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
```

- [ ] **Step 2: Run the tests and verify lease APIs are absent**

Run: `cd outputs/beiming-ai-workbench-20260827 && npm run test:run -- tests/local-companion/jobs.test.ts`

Expected: FAIL with missing `createLocalJob` and `claimAssignedJob` exports.

- [ ] **Step 3: Add immutable job attempts and current lease fields**

Create `local_jobs` and `local_job_attempts`. For `generate_docx`, `wps_export_pdf`, and `validate_delivery`, call `assertContentGated` before insert and require its project, clean-copy artifact ID/SHA, feedback revision, and rule-package SHA to match the requested job; store the returned `requiredGateRunIds` and history-closure artifact ID. For `recalculate_xlsx`, do **not** require `content_gated`: require owner/project access, a current workbook artifact/SHA, document stage in `sources_frozen | outline_frozen | content_draft | finance_reviewed`, and task capability `recalculate_xlsx`; mark the result as finance evidence only, with no formal-document or release authority. The job stores owner, project, assigned device, task type, input artifact/SHA, feedback revision, idempotency key, and current status. Each attempt stores attempt number, lease ID/hash, lease expiry, claimed/completed timestamps, result manifest, signature, and error. Add unique indexes for `(owner_user_id, idempotency_key)` and `(job_id, attempt_no)`.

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

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test`

Expected: FAIL because Keychain and Site client modules do not exist.

- [ ] **Step 3: Implement `pair`, `status`, `run-once`, and `revoke-local` commands**

Set the companion package scripts to `"test": "vitest run"`, `"typecheck": "tsc --noEmit"`, and `"cli": "tsx src/cli.ts"`; install its dev dependencies and commit its lockfile. Use `parseArgs` from `node:util`. `pair` accepts `--site`, `--code`, and `--name`, exchanges the code, then saves the token in Keychain. `run-once` claims at most one job and exits. Do not implement a launch daemon or background login item.

- [ ] **Step 4: Resolve the workbench root without broad scans**

Use `BEIMING_WORKBENCH_ROOT` when set; otherwise resolve the known checkout relation from `companion/macos-wps` to `../../../../` and require the sentinel `skills/beiming-writing/SKILL.md`. Reject `/`, the home directory, missing sentinels, and symlink escapes.

- [ ] **Step 5: Run companion tests and typecheck**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test && npm run typecheck`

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

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test -- safe-paths.test.ts toolchain.test.ts`

Expected: FAIL because safe path and process modules are missing.

- [ ] **Step 3: Implement fixed executable resolution**

Resolve Python from `BEIMING_PYTHON` or the bundled runtime path, then `/usr/bin/python3`. Resolve `pdftoppm` from `BEIMING_PDFTOPPM`, then `/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/pdftoppm`, then `PATH`. Verify each resolved file is executable and record its SHA-256. Verify `/Applications/WPS Office.app` and `/usr/bin/osascript` exist. Do not use `which` through a shell.

- [ ] **Step 4: Implement job-scoped temporary directories and recoverable logs**

Create with `fs.mkdtemp(path.join(os.tmpdir(), "beiming-wps-"))`. Download all input artifacts under `input/`; force all generated paths under `output/` or `evidence/`; record `job-log.jsonl`. On success, remove only the explicit temporary root after outputs are uploaded. On failure, move it with `path.join(siteRoot, ".trash", date + "_" + jobId)` and return the path without permanent deletion.

- [ ] **Step 5: Run tests and commit**

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test && npm run typecheck`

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

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test -- docx-builder.test.ts`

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

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test -- docx-builder.test.ts wps-pipeline.test.ts`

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

Run: `cd outputs/beiming-ai-workbench-20260827/companion/macos-wps && npm test && npm run typecheck`

Expected: PASS.

- [ ] **Step 7: Commit the import slice**

```bash
cd outputs/beiming-ai-workbench-20260827
git add app/api/local-jobs lib/local-companion/result-import.ts tests/local-companion companion/macos-wps/src companion/macos-wps/test
git commit -m "feat: import hash-bound WPS evidence"
```

### Task 7: Native Mac end-to-end acceptance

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

### Task 8: Live OpenAI connection, final build, and private Sites deployment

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
