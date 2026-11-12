# Task 1 — Durable PPAM VBA-audit authority report

## Outcome

Implemented a fail-closed, controller-managed PPAM VBA-audit runtime cache.
The authority manifest no longer contains the reboot-volatile `/private/tmp`
package root or a caller-selectable Python executable path.

The only audit runtime layout is now:

```text
~/Library/Caches/GordenPPTIncremental/gorden-ppam-vba-audit-runtime-v1/
  python/python3.12
  packages/
  wheels/
```

The cache is neither an Office directory nor a customer `RUN_ROOT`. It was
prepared once with the new static controller command and then verified again as
`already_prepared`. This does not set `runtime_ready` or
`functional_capabilities_verified`; both remain `false`.

## TDD evidence

Reproduced the pre-change failure before production edits:

```text
test_approved_clean_audit_authority_is_hash_pinned ... ERROR
PPAMFailure: directory_unreadable
path=/private/tmp/gorden-ppam-audit-clean.wsFLNq
```

Added the minimum behavioral coverage first. It initially failed because the
new cache constants/verifier did not yet exist, then passed after the
implementation:

- reboot-absent cache leaves static authority inspection available and blocks
  compile preparation with `vba_audit_runtime_missing`;
- no authority payload can redirect package/Python paths; unexpected path keys
  are rejected;
- a prepared private runtime verifies at the fixed controller paths;
- extra files, symlinks, and `.pyc` files fail closed.

## Files changed

- `skills/gorden-ppt-incremental/scripts/gorden_incremental/adapters/powerpoint_ppam.py`
  - derives fixed durable paths in code;
  - validates hash-pinned authority without requiring the cache for static
    planning;
  - verifies runtime Python, package-tree hash/count/bytes, wrapper/sandbox
    digests, versions, owner/mode, symlinks, bytecode, and unexpected package
    bytes before and after every audit;
  - makes compile preparation fail closed if the cache is absent/changed;
  - adds a direct wheel-lock builder that is the sole networked phase.
- `skills/gorden-ppt-incremental/scripts/powerpoint_ppam_release.py`
  - adds `prepare-audit-runtime`, with no caller executable/version/hash flags.
- `skills/gorden-ppt-incremental/assets/powerpoint/phase0-vba-audit-tool-authority.json`
  - replaces volatile absolute authority paths with a pinned layout descriptor.
  - SHA-256: `9e3f1ba69463dbd87bcc4aa0fa6bede7b22b90b499b498611f0abbb64a1afe2c`.
- `skills/gorden-ppt-incremental/assets/powerpoint/phase0-vba-audit-wheel-lock.json`
  - new hash-pinned official PyPI wheel set (10 wheels) used only by preparation.
  - SHA-256: `c9cdf1ded428c241becef15c82b559bacdc83c57a3d10e5383a2b3aa2c06506f`.
- `skills/gorden-ppt-incremental/tests/test_powerpoint_ppam.py`
  - adds the authority/cache behavioral tests and updates the pinned tree
    assertion.

## Verification

Passed:

```text
python3 scripts/powerpoint_ppam_release.py prepare-audit-runtime
status=prepared, wheel_count=10, runtime_ready=false,
functional_capabilities_verified=false

python3 scripts/powerpoint_ppam_release.py prepare-audit-runtime
status=already_prepared

.venv-gorden-super-ppt/bin/python -m unittest tests.test_powerpoint_ppam -v
17 tests OK

.venv-gorden-super-ppt/bin/python -m unittest discover -s tests -v
192 tests OK

python -m json.tool authority.json / wheel-lock.json
JSON syntax OK
```

No Office process was launched, no PPAM was compiled/installed/registered, and
no macro-security setting was changed.

Static workbench validation was also run. It completed 44 checks but reported
one pre-existing out-of-scope failure in
`skills/beiming-client-liaison/scripts/validate_client_liaison_release.py`:
`SKILL_BINDING_FIT_FAIL`. No file under that skill was modified.

## Concerns / remaining boundaries

- The pinned wheel set includes macOS arm64 / Python 3.12 native wheels, as
  required by the currently pinned controller Python. Another platform or
  interpreter requires a new reviewed lock, authority manifest hash, and
  release rather than a caller override.
- This task only restores auditable Phase 0 tool authority. PPAM compile,
  signature/trust, installation, the five-operation native suite, and all
  functional readiness remain deliberately blocked/evidence-only.
- An existing invalid durable cache is preserved for investigation and is not
  overwritten by the builder; it fails closed with
  `vba_audit_runtime_not_rebuildable`.

## Fix round 1 — review findings closed

### Receipt authority is no longer caller authority

`admit_compiled_artifact()` now calls
`_require_current_vba_audit_authority()` immediately after loading the
controller receipt and before any host access. The embedded descriptor must be
byte-for-value equal to the current descriptor loaded from the code-pinned
manifest, including `authority_sha256`; otherwise it blocks with
`vba_audit_authority_not_approved`. The same comparison is repeated when a
stored artifact receipt reloads its compile request, and re-audit uses the
freshly loaded approved descriptor rather than the receipt field.

Added a real on-disk, same-UID, mode-0600 compile receipt regression. It has a
valid canonical receipt digest but a recomputed forged authority digest and
asserts that admission blocks before `adapter.doctor()` can be called.

### Lexical path and trusted-home closure

`_safe_existing_directory()` no longer calls `realpath()` before `lstat()`.
It now lstat-checks the lexical filesystem root and every supplied component,
so neither a root symlink nor an ancestor symlink can be hidden by resolution.

The audit runtime root is now derived on every use from
`pwd.getpwuid(os.getuid()).pw_dir`, not `Path.home()` or `HOME`:

```text
<OS-account-home>/Library/Caches/GordenPPTIncremental/gorden-ppam-vba-audit-runtime-v1
```

The verifier requires that exact controller path, rejects any location overlap
with PowerPoint container/add-in/quarantine directories, and checks every
component from the OS home through the cache root for current-user ownership,
no group/world write bits, directory type, and no symlink. As a result no
caller path, container path, Office path, or customer `RUN_ROOT` can select a
runtime cache.

### Fix-round verification

Passed after the new tests were first observed failing:

```text
.venv-gorden-super-ppt/bin/python -m unittest [6 targeted review/cache tests] -v
6 tests OK

.venv-gorden-super-ppt/bin/python -m unittest tests.test_powerpoint_ppam -v
20 tests OK

.venv-gorden-super-ppt/bin/python -m unittest discover -s tests -v
195 tests OK

scripts/powerpoint_ppam_release.py prepare-audit-runtime
status=already_prepared; runtime_ready=false;
functional_capabilities_verified=false
```

No Office process was launched, and no PPAM was compiled, installed, or
registered during this fix round.
