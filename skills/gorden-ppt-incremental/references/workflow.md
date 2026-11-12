# Incremental workflow

## Sources of truth

Use the existing `RUN_ROOT`, the latest explicitly selected Office-saved PPTX, and the controller sidecar state. Treat historical merge audits, previews, or file presence as evidence only.

The controller may read a legacy `task_ledger/page_status/page-NN.json`, but it does not make the legacy file authoritative over a later PPTX. Normalize aliases without guessing:

- Page: `page_number` or `page`.
- Merge: `allowed_for_final_merge` or `allow_final_merge`.
- Gates: `b_stages`, `b0_b9`, or `B0_B9`.
- Paths: direct strings, `{path, sha256}` objects, or explicit `latest_outputs` entries.

Conflicting aliases, ambiguous candidate paths, and absent evidence become `unknown` or `pending`.
The authoritative page range is always the contiguous `slide_count/pages`
extracted from the selected candidate's PPTX OOXML. A missing page-status file
creates an `unknown` page entry; legacy-ledger presence must never shrink the
expected page set used by either native host. A historical ledger outside that
range is retained only as `legacy_ledgers.errors[]` and never added to
`state.pages`. Duplicate historical page identities are errors rather than a
new source of authority.

## State layout

Write only beneath `<RUN_ROOT>/.gorden-incremental/`:

```text
state.v1.json
next_action.json
events.jsonl
state.lock
native/wps/
native/powerpoint/
native/cross_host/
candidates/
versions/<sha256>.pptx
evidence/b9/<sha256>.json
evidence/acceptance/<sha256>.json
work/wps/
work/powerpoint/
```

Each native host directory stores `summary.json`, timestamped result JSON,
timestamped `*-details.jsonl`, and preview evidence. The cross-host directory
stores its hash-bound comparison summary. WPS sessions stay beneath
`native/wps/sessions/`. Use atomic replace for JSON. Every state commit first
records a monotonic `audit_seq` and content-bound `last_committed_event`;
`events.jsonl` is its recoverable append-only projection. If log append fails
after state commit, the business operation remains committed and the next load
must reconcile that exact event before any further state advance. Every load
verifies the complete contiguous log from `audit_seq=1`, not only its tail. Keep
`next_action.json` at or below 2048 bytes.

`current_candidate.path` and each `version_chain[].candidate_path` identify the
visible editable candidate. In contrast, `version_chain[].path` is the
mode-0400, content-addressed recovery snapshot at
`.gorden-incremental/versions/<that-record-sha256>.pptx`. A historical snapshot
is never an alternate patch source and cannot replace the current candidate.
Initialization, controller publication, and captured Office saves all create the
snapshot before appending the version record.

Validated B9 manifest/report JSON is canonically serialized and frozen under
`evidence/b9/`; accepted user JSON is frozen under `evidence/acceptance/`.
Their SHA-256 filenames and state bindings refer to the managed read-only bytes,
not the original mutable caller paths.

`control_paths` and required `control_path_hashes` form one content-bound map:
their key sets must be identical. A missing, changed, symlinked, or non-regular
control artifact stops being excluded from the next input scan; it cannot hide a
design-input change merely because its path was previously registered.

## Gate invalidation

- Source image change: invalidate B1 through B9b.
- B2/B3/B4 asset or prompt change: invalidate that stage and all downstream stages.
- Layout or placement change: invalidate B6 through B9b.
- Candidate PPTX hash change: invalidate both host snapshots, both B9 results, B9a, B9b, readiness, and merge permission.
- User Office save: promote that PPTX to the editable baseline; never call the old composer over it. Extract changed object geometry, update only affected metadata, rerender, and revalidate both hosts.
- Any invalidation clears authoritative state permission immediately. If exact
  page-status files were updated at acceptance, queue a compare-and-swap
  revocation against their recorded path, page, identity, and SHA-256. Never
  overwrite a later manual edit merely to clear an old nested grant.

Preserve already accepted assets and unaffected pages. Do not re-run ImageGen or visual analysis on unchanged fingerprints.

## Readiness

`ready_for_user_acceptance` requires, on one candidate SHA-256:

- Existing Gorden gates B0, B0a, B1, B2, B3, B4, B5, B5a, B5b, B6,
  B7, B7a, B7b, and B8 already pass. A dual-host result cannot create or
  replace B8 evidence.
- WPS native object snapshot and WPS-rendered visual comparison.
- PowerPoint native object snapshot and PowerPoint-rendered visual comparison.
- B9 is closed only from both host-specific reports plus a zero-mismatch
  cross-host comparison, all bound to the same candidate.
- Each passed host report contains four passed checks. For every authoritative
  candidate page it must include a pre-existing cached visual artifact whose
  controller role is `source` and whose cached page equals that page.
  `background` and `frame` artifacts may be additional references but cannot
  satisfy any page's source coverage. The two reports must have the same full
  reference SHA-256 set, and every reference is persisted and rehashed on later
  readiness/acceptance checks.
- No critical `unsupported`, ambiguous selector, stale evidence, or source mutation.

The controller stops here. Before explicit user acceptance, keep B9a, B9b, and
`allowed_for_final_merge` false.

After acceptance, reverify every recorded summary, details JSONL, preview, B9
manifest/report/reference, current host capability fingerprint and host version,
current runtime/functional readiness, the approved functional-evidence
SHA-256/schema/suite binding, control-artifact hash, and candidate hash. A valid
direct, non-question user statement explicitly
authorizing entry into final merge sets B9a, B9b, and
`allowed_for_final_merge=true`. This is permission for a later explicit merge
step; `record-user-acceptance` does not perform the merge or delivery.

State is the sole merge authority. When explicitly named legacy page-status
files are updated, their top-level `allowed_for_final_merge` remains `false`;
the exact-hash compatibility grant exists only in the nested
`gorden_incremental` block and is usable only together with accepted state.

## One-step controller semantics

`run --until user-acceptance` advances a single deterministic boundary. It first
runs one inspect. If `next_action=capture_native_evidence` and no manifest is
supplied, the same invocation performs the first dual-host native capture. If
`next_action=validate_dual_host` and the bound manifest is supplied, it performs
the second validation pass. Other external/model/user boundaries are returned
without being crossed; only a settled unchanged boundary is a no-op. Follow
`next_action.json` between invocations. Model and ImageGen work remain external;
record measured calls and tokens with `record-model-usage`.

## Current capability boundary

The present WPS adapter is Phase 0 only. Static identity and framing evidence do
not unlock functional snapshot, preview, mutation, implicit-save, or GUI
equivalence. `doctor` exit code `3` is therefore expected until every disposable
fixture gate passes. Do not claim production dual-host readiness from static
doctor output, a preview file, or mock tests.

Every security-sensitive read and copy must close the check/use gap: reject
symlinks, pin a regular file or parent directory by file descriptor, compare
device/inode/size/mtime/ctime before and after, hash the bytes actually read,
use exclusive creation for destinations, and recheck the source/copy before a
host or state commit. A path-level precheck alone is not sufficient.

Static fingerprints are necessary but are not a functional unlock. Approval,
each passed host result, its frozen summary, later readiness rechecks, and user
acceptance must all carry the same `functional_evidence_sha256`,
`functional_evidence_schema_version`, and `functional_evidence_suite_id`.
`runtime_ready` and `functional_capabilities_verified` must remain explicitly
true in the current doctor result. For WPS, `framing_verified` and
`fixture_run_gate_passed` must also remain true. Any false/missing field or
binding change invalidates both hosts, B9, and prior user acceptance.
Initialization never writes `approved_host_capabilities`; only an explicit
`doctor --run-root <RUN_ROOT> --approve-current` ceremony may create or replace
that binding. When pre-B9 work is otherwise complete, `next_action` reports
`approve_host_capabilities` for a missing approval and `host_phase0_required`
for an explicitly captured but non-functional host record; it never recommends
native capture that the controller would immediately reject.

WPS backend selection is explicit and state-bound. New runs default to
`gorden.wps.wpscli-kexecutor.v1`; `init --wps-backend addin` or an explicit
`doctor --approve-current --wps-backend addin` selects
`gorden.wps.taskpane-filemailbox.v1`. An optional
`--wps-functional-evidence <absolute-json>` is hashed and stored with that
selection. A selected Add-in call is routed only to the Add-in module; missing,
unknown, or changed selection/evidence blocks and never falls back to WPSCLI.

An Add-in compatibility manifest is historical capability evidence, not proof
of a currently installed runtime. `doctor` must remain
`runtime_ready=false` whenever the temporary registration is absent. Every
operation additionally needs a new UUID action ID plus explicit registration
and safe-window flags, followed by exact register, fixture-only execution,
result closure, unregister, and cleanup. Until that complete ephemeral executor
is enabled, selected Add-in apply/validate calls fail closed even when the
compatibility manifest is valid.
