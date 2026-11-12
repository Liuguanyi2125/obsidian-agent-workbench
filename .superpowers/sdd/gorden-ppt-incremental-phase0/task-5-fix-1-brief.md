# Task 5 review fix round 1 — documented mailbox APIs and authority-first cleanup

Independent review found two live-retry blockers. Fix both with TDD; do not launch WPS or touch its real container.

## 1. Use documented WPS FileSystem methods

The generated `js/main.js` currently uses unverified `ReadFileAsArrayBuffer(path)` and `WriteFile(path, text)`. Official WPS documentation instead exposes:

- `FileSystem.Exists(path)` for a full-path existence check;
- `FileSystem.readFileString(path)` for string reads;
- `FileSystem.writeFileString(path, data)` for string writes;
- `FileSystem.WriteFile(path)` is only documented as a one-argument create-file API and must not be used to write content.

Replace request/response I/O with the documented string APIs. Preserve exact bound paths, UTF-8 byte limits, strict response pre-existence refusal, one-write state, and post-write exact readback verification. Treat explicit false, missing method, readback mismatch, or unexpected host result as failure. Do not invent undocumented method signatures in the fake host.

Update the fake host to implement only the documented signatures and add traps proving `ReadFileAsArrayBuffer`, two-argument `WriteFile`, fetch/XHR/WebSocket/EventSource, and task-pane creation are never called. Keep all existing positive/negative correlation tests.

Official evidence:

- https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/jsapi/addin-api/FileSystem/obj
- https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/jsapi/addin-api/FileSystem/member/Exists
- https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/jsapi/addin-api/FileSystem/member/writeFileString
- https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/jsapi/addin-api/FileSystem/member/WriteFile

## 2. Revoke publish authority before payload validation

`unregister_temporary_session` currently validates the payload while the own `publish.xml` node is still live. An unknown/modified payload aborts cleanup and leaves load authority registered. This violates the task contract.

Once the exact receipt-bound own publish node is identified and registry concurrency checks pass, remove that node first without trusting payload contents. Persist/verify the authority-absent state. Only then validate the exact payload for deletion. Unknown, modified, missing, symlinked, or unsafe payload content must remain inert and undeleted with an explicit cleanup receipt/blocker, but the own publish node must stay absent. Never re-add authority on retry or error.

Add regressions for unknown file, modified known file, unsafe/symlink payload, validation exception, and retry: every case proves the exact own node absent, unrelated registry nodes unchanged, payload retained, and cleanup receipt says `registration_removed=true`, `payload_removed=false`. A later retry may delete only after the payload is restored to the exact receipt-bound manifest.

## 3. Enforce one-time registration action consumption

`register_temporary_session` currently allows prepare -> register -> unregister -> register again with the same session and action ID. This violates the one-time action contract.

Before any real registration/container mutation, create one controller-owned, mode-0600, no-follow, exclusive/CAS-bound consumed-attempt record inside the private session. Once an authorized registration attempt reaches this point, the session/action is spent even if later registration rolls back; a retry must prepare a fresh session/action. Never remove or overwrite the consumed record. Concurrent or subsequent calls with the same session/action must refuse before payload/publish/auth/blockhost mutation. Cleanup and cleanup retries continue using the original action ID and registration receipt.

Add regressions for reuse after successful cleanup, reuse after a fully rolled-back failed attempt, and concurrent/existing malformed/symlink consumed record. All must fail before real authority is written and preserve foreign state.

## 4. Restore strict full source identity closure

The session record and `read_result()` currently bind/compare only source SHA-256, size, mtime, inode, and device. A source mode change can pass as `source_fixture_unchanged=true`, contrary to the SDD ruling that only staging may tolerate ctime-only change while source identity stays fully unchanged.

Persist and compare the full identity already captured by `_stat_identity`, including at least `uid`, `mode`, and `ctime_ns` in addition to the existing fields. Any content, metadata, ownership, permission, inode, or device change must block the result and must never claim source unchanged. Recheck the same full identity again at the final cleanup boundary, after all authority/trust/blockhost/payload cleanup work: a source change after `read_result()` must not yield an unqualified cleanup-complete lifecycle. Cleanup must still revoke/remove safely, then record the strict source-closure failure in its receipt/result and fail the evidence gate without re-adding authority. Add regressions for chmod/mode+ctime mutation, controlled ctime-only source mutation, and mutation between result read and cleanup; keep the existing staging-specific ctime tolerance unchanged.

## 5. Validate exact local probe semantics

The adapter currently exact-keys the probe payload but accepts `passed` while ignoring `application_name` and `location_protocol`. The bridge and controller must reject a passed probe unless `location_protocol` is exactly `file:` and `application_name` is in an explicit installed-build allowlist. Use only evidence-backed expected names (at minimum the English/Chinese WPS Presentation names found in the installed build/resources); do not accept arbitrary nonempty names. On mismatch, the bridge should return a typed non-passed diagnostic with the observed values, and the controller must independently refuse any forged passed result. Add fake-host/adapter negatives for `http:`, empty name, and wrong application name.

## 6. Require the Add-in process family to be quiescent

Production close-state currently checks only `pgrep -x wpsoffice`, so cleanup may run while the signed `kwpsjsrunner` or another WPS session child still owns the payload/blockhost state.

Replace the single-name decision with a bounded, fail-closed process-family probe for the exact installed WPS app: at minimum main `wpsoffice`, exact signed `kwpsjsrunner`, and any WPS child/helper process belonging to the active document/Add-in session. A query/probe error or unknown matching state blocks. The two observed always-on, unrelated baseline executables (`recentfilesglobal.appex` and `crashhandler`) may be excluded only by exact path/identity; do not broadly exempt cloud/background WPS processes. Registration and cleanup both require this Add-in-capable family to be definitively empty. Preserve injectable pure-test probes and add cases for main absent/runner present, helper present, exact baseline-only, and unknown/error.

## Safety and verification

- Preserve opaque blockhost barriers, authaddin rollback, nofollow/CAS/root identity checks, fail-closed runtime/function flags, and docs truthfulness.
- Update `references/wps-host.md`, Task 5 report, and progress only as needed.
- Run WPS targeted, full pure suite, JS syntax/fake-host, schema parse, and Python compile checks.
- Do not use `trash`, `rm`, cache cleanup, unset variables, broad globs, or filesystem moves. Do not commit.

Append the round-1 implementation/results to `task-5-report.md`.
