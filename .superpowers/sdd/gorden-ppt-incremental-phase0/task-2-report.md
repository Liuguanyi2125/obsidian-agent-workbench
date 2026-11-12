# Task 2 — Portable fixture identity and Phase 0 evidence recorder

## Scope and safety boundary

Implemented only within `skills/gorden-ppt-incremental/`, plus this report. No
Office application was launched or controlled, no PPAM was built/installed or
registered, and no Phase 0 observation was invented. The pre-existing six
fixture bytes were not regenerated or changed.

## TDD evidence

Two new behavior tests were written before production changes and run with the
system Python:

```text
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tests.test_powerpoint_ppam.PowerPointPPAMStaticTests.test_packaged_fixture_manifest_uses_portable_content_identity_and_rejects_tree_drift \
  tests.test_powerpoint_ppam.PowerPointPPAMStaticTests.test_phase0_evidence_recorder_rejects_incomplete_or_drifted_controller_results
```

RED result:

- copied byte-identical fixture tree failed with `fixture_identity_mismatch`,
  demonstrating the previous device/inode/mtime/ctime coupling;
- evidence-recorder test failed with `AttributeError` because no recorder
  existed.

The same targeted tests were then re-run after the implementation and passed.

## Delivered changes

- Migrated `assets/powerpoint/fixtures-16.112.1/fixture-manifest.json` to a
  portable identity: exact filename, SHA-256, and size only. It has no device,
  inode, mtime, ctime, or creation-time field. The content-addressed suite ID
  is now `4ad3e52054e11ff47f9fd3cc927e32f5289f4e6e232a83bad6d39076020920ad`.
- Hardened `_load_fixture_manifest()` to require the exact six-file tree,
  exact allowlisted names, regular non-symlink files, immutable expected graph,
  portable content identity, and recomputed suite ID. Runtime identity checks
  in PowerPoint operations remain full fingerprints before/after host calls.
- Added `record_phase0_evidence()`. It accepts only controller Phase 0 stage
  or snapshot result schemas, requires all eleven base stages plus group and
  picture snapshots exactly once, and verifies:
  - one PowerPoint backend, host version, build, and fingerprint;
  - current fixture suite ID, source hash, and size;
  - full unchanged source and staging identities in every stage;
  - safe cleanup and session removal;
  - no implicit save or metadata mutation;
  - the complete required group graph and picture crop tolerance <= `0.005`.
- The recorder writes only canonical, content-addressed, mode-0400 JSON under
  `assets/powerpoint/` (or an explicit test-only output directory). It returns
  `evidence_only_passed`, with runtime/functionality/unlock flags all `false`.
- Added `record-phase0-evidence` to `powerpoint_ppam_release.py` and documented
  its use in `references/powerpoint-host.md`.
- Added cleanup and immutable runtime binding fields to controller-produced
  Phase 0 stage/snapshot results so the recorder can verify them rather than
  trust a caller status string.

## Verification

Used the project Gorden virtual environment; the system Python lacks Pillow,
which is required by one pre-existing fixture-builder test.

```text
PYTHONDONTWRITEBYTECODE=1 /Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python -m unittest tests.test_powerpoint_ppam
22 tests: OK

PYTHONDONTWRITEBYTECODE=1 /Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python -m unittest discover -s tests -p 'test_*.py'
197 tests: OK

PYTHONDONTWRITEBYTECODE=1 /Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python -m py_compile scripts/gordenctl.py scripts/powerpoint_ppam_release.py scripts/gorden_incremental/*.py scripts/gorden_incremental/adapters/*.py
exit 0

find assets references -name '*.json' -type f -print0 | xargs -0 -n1 jq empty
exit 0
```

## Remaining blocker

No current 16.112.1 controller-produced Phase 0 output set exists in this task.
Accordingly, no new evidence record was emitted under `assets/powerpoint/`.
After review, the main controller must perform the disposable one-stage run,
save all thirteen result JSON files, and invoke `record-phase0-evidence`.
Recording that evidence still does not unlock production capability.

## Review fix round 1/5 — receipt provenance and ctime-only staging metadata

### Corrected contract

The recorder now permits one documented staging-only metadata observation: SHA-256,
size, mtime, device, and inode must remain identical, while ctime may differ.
`metadata_only_mutation_observed` must exactly equal that ctime difference.
Source fixture identity remains byte-for-byte and full-identity equal. Any staged
content/size/mtime change, device/inode swap, or inconsistent metadata flag fails
closed.

`phase0_snapshot()` now returns staged before/after identities plus explicit
`content_or_mtime_save_observed` and `metadata_only_mutation_observed` fields;
it blocks locally on content/mtime or object-identity changes. The existing
one-stage adapter uses the same ctime-only rule.

### Controller provenance

Added a private `phase0-run-<32hex>/` lifecycle:

- `prepare-phase0-run` creates a mode-0700 controller run and hash-bound run
  receipt carrying random run ID, fixture schema/content/suite ID, exact static
  host version/build/fingerprint, expected labels, and result digest ledger.
- Each official stage/snapshot CLI command now requires `--result-run`; it
  writes one O_EXCL mode-0400 direct-child result and binds its SHA-256/label
  into the receipt.
- Once all 13 expected labels are present, the receipt is sealed mode-0400.
  The recorder accepts only this sealed receipt and its direct-child,
  receipt-hash-bound result files. Arbitrary JSON paths are rejected.
- Result and sealed-receipt reads are bounded (512 KiB), descriptor-bound,
  no-follow, owner/mode checked, and checked for path identity before/after
  parsing.

Every result receives and the recorder verifies the exact `fixture_suite_id`.
Cleanup validation now requires the exact cleanup schema/host/version/fingerprint,
`cleanup_attempted=true`, `close_request_count=1`, `os_release_observed=true`,
non-negative release counters, an exact private session `staged_path`, and
`session_removed=true`.

### Fix-round TDD and verification

A new test was written first and initially failed because
`prepare_phase0_result_run` did not exist. It builds Phase 0 controller-result
shapes, admits valid ctime-only staging changes for both stages and snapshots,
and rejects stage SHA-256/size/mtime/device/inode drift, inconsistent metadata
flags, cleanup-field drift, and arbitrary non-receipt JSON.

```text
PYTHONDONTWRITEBYTECODE=1 /Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python -m unittest \
  tests.test_powerpoint_ppam.PowerPointPPAMStaticTests.test_phase0_result_run_binds_real_shape_results_and_allows_only_ctime_staging_metadata
1 test: OK

PYTHONDONTWRITEBYTECODE=1 /Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python -m unittest discover -s tests -p 'test_*.py'
198 tests: OK

find assets references -name '*.json' -type f -print0 | xargs -0 -n1 jq empty
exit 0
```

No Office application was launched or controlled during this fix, and no
16.112.1 production evidence was fabricated or written.

## Review fix round 2/5 — official writer boundary and lifecycle cleanup forms

- Replaced the public result-run preparation path with
  `PowerPointPPAMController.prepare_phase0_result_run()`. It derives
  host version/build/fingerprint from the current `PowerPointAdapter.doctor()`;
  callers provide only the expected fingerprint.
- Renamed the result writer to private `_write_phase0_result()` and made it
  require the controller instance's opaque capability. Only the official
  `phase0_stage()` and `phase0_snapshot()` methods invoke it; it is neither
  exported nor CLI-callable.
- Run receipts now contain one random per-label challenge. Official results and
  their receipt entries must bind the matching challenge; the recorder rejects
  missing, reused, or mismatched challenge bindings.
- Cleanup validation now accepts legitimate producer forms exactly:
  `closed` with a zero-or-one close request; `not_open` with zero requests; and
  `not_running` only for the `close` stage, without synthetic host/counter
  fields. All still require the exact private staged path and removed session.

Targeted provenance tests and the full pure suite passed:

```text
2 targeted tests: OK
199 tests: OK
```

No Office application was launched or controlled.

## Review fix round 3/5 — exact close-stage not-running cleanup

Added a regression test before the implementation. The initial run failed for
each forbidden sparse-shape field. The `not_running` cleanup branch now accepts
only the exact key set `schema_version`, `host`, `status`, `staged_path`,
`cleanup_attempted`, and `session_removed`; it additionally requires
`cleanup_attempted=false`, `session_removed=true`, and the existing safe private
staged-path check. Any host identity, close count, release field, or unrelated
extra key is rejected.

```text
1 targeted test: OK
200 tests: OK
```

No Office application was launched or controlled.
