# Task 4 report — WPS authaddin trust-store transactional rollback

Date: 2026-08-27

## Scope and safety boundary

- Implemented only in `skills/gorden-ppt-incremental/scripts/gorden_incremental/adapters/wps_addin.py` with fake `jsaddons` test fixtures in `tests/test_wps_adapter.py`.
- No real WPS process was started or controlled. Tests use `FakeAddinRunner`; no test reads or writes the real WPS-container `authaddin.json`.
- Snapshot, preview, and apply remain blocked; `runtime_ready` and `functional_capabilities_verified` were not widened.

## Implementation

- Registration now snapshots `authaddin.json` under the same lock-held, descriptor-relative `jsaddons` root before any registration write. It permits an absent file; existing bytes are stored only as `authaddin-before.v1.bin` in the private controller session with mode 0600.
- The registration receipt binds only existence, hash, file identity, and the private snapshot filename. It never contains trust-store bytes or tokens.
- Cleanup first removes the exact own `publish.xml` authority. It then descriptor-relatively validates `authaddin.json` and classifies only three safe outcomes: `unchanged`, `restored_own_delta`, and `removed_own_only_file`.
- A restore is allowed only for the constrained observed WPP schema and exactly one disabled, own name/path entry added to `namelist`; all pre-existing semantic values must remain unchanged. Existing files restore their exact pre-registration bytes with CAS and preserved permission mode. Originally absent files are only unlinked when the entire new file is exactly the one own trust entry.
- Foreign/concurrent/unknown-schema/identity/symlink/oversize/post-read-replacement/root-swap cases do not overwrite the trust file. The publish node remains revoked, the payload is retained for audit, and a cleanup receipt reports the explicit trust rollback blocker without raw trust data.
- Doctor read-only output now reports an own residual temporary trust entry as a blocker even when `publish.xml` and payload authority are absent.

## TDD evidence

Red run before production implementation:

```text
AttributeError: 'WPSAddinFallbackAdapter' object has no attribute 'authaddin_json'
```

Green targeted authaddin suite:

```text
Ran 9 tests in 0.176s
OK
```

## Verification

```text
python -m unittest tests.test_wps_adapter
Ran 87 tests in 2.360s
OK

python -m unittest discover -s tests
Ran 219 tests in 3.672s
OK

python -m py_compile scripts/gorden_incremental/adapters/wps_addin.py
node --check assets/wps/addin/bootstrap.js
node --check assets/wps/addin/taskpane.js
node JSON.parse check for every references/schemas/*.json
all passed
```

`git diff --check` passed for the two changed skill files. No commit was made.

## Remaining concern

The trust delta parser intentionally accepts only the narrow WPP schemas covered by the fixtures, including the subsequently observed keyed six-field Cancel record. Any real WPS schema evolution fails closed and leaves the inert record/payload for audit rather than risking a foreign trust-store overwrite.

---

## Review fix round 1/5 — actual WPS Cancel shape

### Correction

- Added the observed WPS trust-store representation: `wpp` contains one 32-character lowercase-hex key, `namelist` is exactly that key, and the keyed entry is exactly `{enable,isload,md5,mode,name,path}`.
- The observed Cancel delta is accepted only with `enable=false`, `isload=true`, `mode=1`, an 88-character lowercase-hex `md5`, the exact own Add-in name, and `path == str(target_root) + "_1.0.0"`.
- `enable=true` is accepted using the same exact structure solely as `modeled_accept`; it is covered by an explicitly named test and is not represented as independently live-verified WPS behavior.
- Missing/extra fields, invalid key or md5, non-boolean flags, wrong `isload`/mode, multiple entries, path suffix mismatch, wrong own name, and unrelated changes remain blocked. Existing modeled map/list fixtures stay strict and compatible.
- Doctor now recognizes a residual own entry in the observed keyed form too.

### TDD and verification

The first new observed-Cancel test failed before the parser change with `authaddin.json has an unsupported WPP schema` (wrapped by cleanup's fail-closed blocker). After the minimal parser/delta extension:

```text
targeted observed-shape tests: 4 passed
python -m unittest tests.test_wps_adapter: 90 passed
python -m unittest discover -s tests: 222 passed
py_compile, node --check, schema JSON parsing, git diff --check: passed
```

No real WPS process or real `authaddin.json` was accessed, and no commit was made.
