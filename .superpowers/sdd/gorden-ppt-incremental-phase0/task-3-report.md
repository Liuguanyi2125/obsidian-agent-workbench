# Task 3 report — WPS 0755 parent / private payload boundary

## Status

Implemented and verified in the pure fake WPS Add-in suite.  No real WPS
application, WPS container, `jsaddons` directory, registration, or process was
launched, controlled, created, changed, or terminated.

## TDD evidence

Added `test_wps_owned_0755_root_keeps_private_payload_lifecycle` before the
production change.  The first run failed as expected because registration
changed the 0755 root to 0700:

```
AssertionError: 448 != 493
```

(`448` is `0700`; `493` is `0755`.)  After the implementation, the same test
passes across prepare, registration, response read, and unregister, while the
WPS-owned root stays `0755` and the payload/mailbox directories remain `0700`.

## Changes

- Split descriptor-chain policy into an independently checked root policy and
  descendant policy.  Chain revalidation now reapplies each node's distinct
  policy before comparing its identity.
- `jsaddons_root` is kept lexical rather than eagerly resolved, so a supplied
  root symlink is visible to the descriptor boundary and rejected.
- Registration no longer chmods an existing test root.  Both production and
  fake roots use the WPS-root policy: current UID, real directory,
  non-symlink, and not group/world writable.  Controller-created descendants
  remain exact `0700`.
- Applied the split policy to registration fixture reads, payload copy and
  rollback verification, publish recovery, response and working-fixture
  reads, and cleanup payload validation/removal.
- Added rejection coverage for root `0775`, root `0777`, root symlink, and a
  controller payload descendant changed to `0755`.  Existing leaf/parent swap,
  lock identity, CAS, and foreign-winner tests remain green.

## Verification

Passed:

```
python3 -m unittest tests.test_wps_adapter -v
# Ran 71 tests — OK

python3 -m py_compile scripts/gorden_incremental/adapters/wps_addin.py

node --check assets/wps/addin/bootstrap.js
node --check assets/wps/addin/taskpane.js
node --check assets/wps/phase0_probe.v1.js
node --check assets/wps/snapshot.v1.js
node --check assets/wps/preview.v1.js
node --check assets/wps/apply_patch.v1.js

# Parsed all 11 JSON files under references/schemas/ successfully.
```

Full pure discovery was also run.  It completed with one pre-existing,
environment-only dependency error outside this task's WPS code:

```
python3 -m unittest discover -s tests -v
# Ran 203 tests; 202 passed, 1 error
# test_fixture_bundle_passes_existing_phase0_admission
# ModuleNotFoundError: No module named 'PIL'
```

The failure is in the PowerPoint PPAM fixture builder importing Pillow, not in
the WPS Add-in changes.  No package was installed because that would expand the
authorized code-only scope.

## Files changed

- `skills/gorden-ppt-incremental/scripts/gorden_incremental/adapters/wps_addin.py`
- `skills/gorden-ppt-incremental/tests/test_wps_adapter.py`

No commit was created.

## Review fix round 1/5

### Added boundary

- The registration lock's `parent_descriptor` is now the authoritative WPS
  `jsaddons` root for the registration and cleanup transactions.  A root
  identity check compares that held descriptor with the still-visible lexical
  root before each sensitive step; replacement, rename, or symlink swaps block
  the transaction.
- Registration payload copies now create every payload directory and leaf via
  `dir_fd`, `O_NOFOLLOW`, and `O_EXCL` under the held root descriptor.  The
  payload scan is also descriptor-relative.
- Cleanup now validates, unlinks, and removes each payload leaf/directory via
  descriptors only.  It no longer uses `os.walk`, `Path.unlink`, `Path.rmdir`,
  or absolute target existence checks for the registered tree.  Unknown,
  replaced, symlinked, or non-private content is retained and blocks cleanup.
- Publish reads/writes and registration rollback recovery receive the same
  held-root binding, so a root swap cannot redirect `publish.xml` operations to
  the replacement tree.

### Test-first evidence and verification

New tests first reproduced the missing root-swap protection:

```
test_registration_root_swap_never_writes_replacement_tree  # initially failed: no exception
test_cleanup_swap_after_validation_never_writes_replacement_tree  # initially failed/mutated path-level flow
```

They now pass, along with the wrong-owner root test and the prior mode/symlink
tests.  Focused WPS suite and static checks pass:

```
python3 -m unittest tests.test_wps_adapter -q
# Ran 74 tests — OK

python3 -m py_compile scripts/gorden_incremental/adapters/wps_addin.py
node --check assets/wps/addin/bootstrap.js
node --check assets/wps/addin/taskpane.js
# schema JSON parse — OK
```

Full discovery was rerun after the fix.  It ran 206 tests and has the same
single unrelated environment dependency failure in the PPAM fixture builder:
`ModuleNotFoundError: No module named 'PIL'`.  No dependency was installed and
no real WPS action was performed.

## Review fix round 2/5

- `_copy_payload_at` now records each created leaf/directory plus the private
  payload-root identity before the corresponding verification can fail.  Its
  failure path removes only those exact identities in reverse depth through
  `dir_fd`; a mismatch leaves the payload for audit and reports incomplete
  cleanup.
- `_remove_known_payload_at` now re-stats every leaf immediately before
  `unlinkat` and compares its descriptor-relative identity with the validated
  record.  A post-read foreign leaf replacement is retained and blocks cleanup.
- Added RED/green regressions for mid-copy failure, manifest hash mismatch,
  and leaf replacement after the final validated read.  The focused WPS suite
  is now `76/76` passing, with Python compile and WPS JavaScript syntax checks
  also passing.  No real WPS action or dependency installation occurred.

## Review fix round 3/5

- Tightened partial-copy rollback ordering: each created leaf is now bounded-read
  first, then freshly `fstat`-equivalent checked through its parent descriptor
  immediately before unlink.  The former expression evaluated `stat` before
  the bounded read, leaving a read-to-delete race.
- Created intermediate directories are freshly checked both by nofollow parent
  stat and a just-opened private-directory descriptor before `rmdir`.
- `python3 -m unittest tests.test_wps_adapter -q` remains 76/76 passing; no
  real WPS action was performed.  Full discovery remains blocked only by the
  pre-existing missing Pillow dependency recorded above.

## Review fix round 4/5 — intermediate replacement regression

- Added a real `_copy_payload_at` rollback regression for a controller-created
  ordinary `0700` `mailbox` directory.  After rollback has validated and opened
  that intermediate directory, the test moves it away and installs a distinct
  empty ordinary `0700` directory at the same name immediately before `rmdir`.
  The required outcome is fail-closed incomplete cleanup with the foreign
  replacement's device/inode retained; no symlink is involved.
- RED failed as intended: the existing name-based `rmdir` removed the foreign
  replacement and re-raised the original `OSError('fixture nested-copy
  failure')`, rather than reporting exact cleanup as incomplete.
- The minimal production fix keeps the nofollow-opened directory descriptor
  live and performs one final descriptor-relative nofollow identity check after
  the open and immediately before `rmdir`.  A changed name now raises
  `partial payload directory identity changed; retained for audit`, which is
  wrapped as `payload copy failed and exact cleanup was incomplete`.
- GREEN verification used `/Users/fangyuan/Documents/New
  project/.venv-gorden-super-ppt/bin/python` (with Pillow available):
  - requested regression: 1/1 passed;
  - `python -m unittest tests.test_wps_adapter -q`: 77/77 passed;
  - `python -m unittest discover -s tests -q`: 209/209 passed;
  - Python static compile: 24 files passed;
  - WPS JavaScript syntax: 6 files passed;
  - schema JSON parse: 11 files passed.
- No real WPS application, WPS container, registration, Office call, process
  control, dependency installation, or commit was performed.
