# WPS macOS host boundary

## Current support level

The WPS adapter is deliberately **fail closed**.

- `doctor()` is usable now. It performs read-only inspection of both the signed
  WPS parent launcher and embedded WPSCLI, and starts neither executable.
- The outer kexecutor JSONL lifecycle and inner `wppheadlessjscli` dispatch are
  implemented from static binary inspection and bounded live diagnostics. Live
  work confirmed the typed `response.log` envelope but did not complete one
  correlated lifecycle: the raw host opened outbound sockets, while a
  process-local deny-network wrapper conflicted with WPS App Sandbox. The
  adapter now refuses before launch until compatible network isolation exists.
- The shipped snapshot template intentionally reports critical fields as
  unsupported. Preview export and mutation templates intentionally return
  `blocked`. They must stay blocked until disposable-fixture tests establish the
  real WPP API mappings and GUI equivalence.
- Framing evidence is persisted and bound to the exact capability fingerprint.
  Even 30 successful framing probes do not unlock functional work: snapshot,
  rendering, mutation, implicit-save behavior, and GUI equivalence still require
  independent disposable-PPTX fixture evidence.

Do not describe this adapter as production-ready native WPS automation until
those fixture gates pass.

## Independent JS Add-in fallback

The raw WPSCLI backend remains blocked on compatible per-process network
isolation. A separate fallback now exists at
`scripts/gorden_incremental/adapters/wps_addin.py`. It is not a relaxation of
the WPSCLI gate and cannot reuse WPSCLI framing or functional evidence.

Its immutable identity is:

- backend: `gorden.wps.taskpane-filemailbox.v1`;
- protocol: `gorden.wps.addin.filemailbox.v1`;
- functional-evidence schema: `wps_addin_functional_evidence.v1`;
- fixture suite: `gorden-wps-addin-functional-suite.v1`.

The fallback uses the locally documented Mac offline WPSJS form: one temporary
`jsplugin type="wpp"` node in the current user's signed-identity-bound WPS container
`jsaddons/publish.xml`, pointing at one controller-named local payload. It does
not use `wpsjs debug`, Vite, Node, the creator's installer, or the old
`jsplugins.xml` form.

### Zero-HTTP transport

No HTTP server is needed. On the exact installed Mac build, WPS generates its
own `index.html` and synchronously loads the payload's sole bootstrap at
`js/main.js`. The controller therefore stages no source `index.html`,
`manifest.xml`, task-pane page, or secondary script. It injects one
fixed-schema session configuration into the audited `js/main.js` template, and
that bundle uses `Application.FileSystem.ReadFileAsArrayBuffer` and `WriteFile`
only for the exact bound mailbox paths.

- The controller transport creates no listener or port, so random-port and CORS
  concerns do not apply to that mailbox channel. WPS host/process sockets are
  sampled separately; current live observations fail the zero-network gate.
- Fixed assets are statically rejected if they contain fetch/XHR/WebSocket,
  EventSource, beacon, dynamic code execution, Browser `ExecFunc`, clipboard,
  LaunchAgent, HTTP(S), or CORS-header capabilities.
- The bundle has no generic route, path, script, file, clipboard, proxy, shell,
  save, close, or quit action. Only `probe`, `snapshot`, `preview`, and
  `apply_patch` request types exist. Functional operations still self-report
  `blocked`; only the no-mutation probe may pass before the full suite.
- Every session receives `os.urandom(32)` as a 256-bit token. Request and result
  require exact schemas, backend/session/request IDs, token, operation,
  candidate SHA-256, and an expiry of at most 900 seconds. Token values are
  never returned by controller results or evidence.

Preparation is fixture-only and accepts a regular `.pptx` directly under a
private root named exactly `.gorden-wps-addin-phase0-fixture/fixtures`. It writes
only beneath that root. It neither changes WPS state nor launches WPS.

Registration is a separate action-time gate. It refuses unless WPS is confirmed
closed, the signed WPS/`kwpsjsrunner` identity and fixed asset hashes match the
prepared capability fingerprint, the session is unexpired, no Gorden temporary
registration exists, and the caller supplies the exact one-time registration
action ID plus both `allow_registration=true` and `safe_window=true`.
Registration and cleanup take a private lock, preserve unrelated registry
nodes, compare `publish.xml` device/inode/size/mtime/ctime/hash immediately
before replacement, and fail closed on concurrent changes. Registration
also snapshots `authaddin.json` and the undocumented, opaque
`jsaddinblockhost.ini` under the same lock. Any blockhost file present at doctor
time, or appearing in the doctor-to-lock interval, blocks a clean start before
payload or publish authority is created. Cleanup validates the entire known
payload, revokes its one load-authority node first, restores only the narrowly
proven own authaddin delta, and removes a session-created blockhost file only
through no-follow compare-and-swap when its pre-run baseline was absent. It
never parses, synthesizes, or overwrites opaque blockhost contents. Only then
does it delete the payload; a rollback or deletion failure leaves no load
authority and records the retained-payload blocker.

The controller can now select this backend explicitly with `--wps-backend
addin`; the selection and exact optional manifest `{path, sha256}` are persisted
in `state.host_backends.wps`. It never falls back to WPSCLI. Switching backend
or manifest binding invalidates prior host approval, QA, and acceptance
evidence. Selection is not readiness: without a complete manifest it reports
the functional fields false/null; with a valid compatibility manifest it may
report the fixture/functional compatibility fields true, but
`runtime_ready=false` and `ephemeral_runtime_installed=false` remain mandatory
outside one exact action-time operation.

The compatibility manifest cannot self-certify from one summary. It binds
30-128 separate managed session records, each with unique session/request/
action IDs and token digest, monotonic non-overlapping timestamps, exact
capability fingerprint and fixture hash, complete register/load/result/close/
unregister/cleanup lifecycle, source-closure and intended-delta results, and
per-session process/network samples. Any outbound/listening socket, persistent
process/service, missing cleanup, repeated ID, failed stage, record tamper, or
incomplete snapshot/preview/mutation coverage blocks the manifest. Static
forbidden-pattern checks are defense in depth only and are never counted as
zero-network host evidence.

### Action-time permission boundary

Earlier disposable diagnostics exercised reversible real WPS registration and
trust-prompt cleanup, but the then-staged developer `index.html` never produced
a response. The corrected `js/main.js` entry described above has not itself
passed a live WPS run. Before every further live fixture run, require explicit
permission for this exact reversible sequence:

1. While WPS is confirmed closed, copy one hash-locked temporary payload into
   `~/Library/Containers/com.kingsoft.wpsoffice.mac.global/Data/.kingsoft/wps/jsaddons/`
   and atomically append its one controller-named `jsplugin` node to
   `publish.xml`.
2. Launch WPS once with only the payload's controller-owned disposable fixture
   copy. Do not open a customer file. Observe the typed response, source and
   working-copy hashes/mtimes, GUI behavior, processes, sockets, listeners, and
   persistence. No WPSCLI call is involved.
3. Close only that disposable fixture/WPS test session. With WPS again
   confirmed closed, remove the exact temporary registry node, then remove the
   exact temporary payload. Preserve all unrelated `publish.xml` nodes and
   files. Verify the temporary node, payload, port/listener, and process are all
   absent.

If registration, WPS loading, result parsing, closing, or cleanup cannot be
proved exact, stop with the Add-in still functionally blocked. Never kill or
close an unknown process or document. The full disposable fixture suite must
then cover 30 consecutive sessions, source immutability, implicit-save
behavior, snapshot/font/geometry/crop/z-order/group mappings, preview/GUI
equivalence, every mutation, cleanup, and zero external/listening sockets before
backend-specific functional evidence may be issued.

Before those producers are closed, the fixed payload exposes only
evidence-only diagnostics: exact active path and sole-document guard, slide/page
size, shape/text/font/fill/line/raw-picture-crop/group/z-order reads, preview
export method presence, SaveCopyAs/create/group primitive presence, and the
requested typed mutation names. Snapshot/preview/apply responses retain
constant blocked error codes and cannot self-promote to passed. The exact plain
global `OnAddInLoad` callback (with this spelling and case) starts the bridge at
most once and
polls only while zero presentations are open; an unknown, untitled, different,
or second presentation blocks immediately. The exact fixture is rechecked
before and after the diagnostic operation.

The container is not guessed by directory search. The signed application
`CFBundleIdentifier`, application identifier entitlement, container
`MCMMetadataIdentifier`, and container owner record must all bind
`com.kingsoft.wpsoffice.mac.global` / Team ID `2G98R5QYU5`. Existing WPS-owned
parents may be mode `0755`; they must be current-user-owned, non-symlinked, and
not group/world-writable. The controller never chmods or creates those parents.
Only its new payload/session directories and mailbox files use mode `0700` /
`0600`.

## Upstream reference provenance

The operator stated that `孙敬康` is their own online name and that the two
received Builder packages are authorized for private derivative work. They are
recorded only as read-only object-model references; this Skill neither installs
nor redistributes either archive. Exact names, sizes, hashes, and restrictions
are recorded once in [vendor-provenance.md](vendor-provenance.md). Neither
archive contains a macOS WPSCLI, `wppheadlessjscli`, `--stdio`, or kexecutor
protocol example. They are not protocol authority and are never loaded by the
runtime.

## Static identity and capability fingerprint

`WPSAdapter.doctor()` gathers:

- WPSCLI bundle version and both parent/CLI bundle identifiers from their
  `Info.plist` files;
- a bounded `codesign --verify --deep --strict` on the parent WPS bundle, plus
  signing team, identifier, CDHash, and certificate authorities for both the
  parent `wpsoffice` launcher and embedded WPSCLI;
- architectures for both executables from `lipo -archs`, requiring `arm64`;
- SHA-256 of the exact parent launcher and embedded WPSCLI executables;
- the fixed launcher argv, including the case-sensitive `CLI` dispatch token;
- SHA-256 and exact `wppheadlessjscli` mapping from signed resource
  `cliplugin.plg`;
- SHA-256, `arm64` architecture, Team ID, identifier, CDHash, and authorities of
  the mapped `cliwpp` binary;
- the kexecutor protocol ID and controller-owned fixed-wrapper version;
- SHA-256 of every fixed JavaScript template.

These values, plus protocol identifier, form the capability fingerprint. Any
WPS update, executable change, signature change, architecture change, or template
change invalidates persisted framing evidence and forces Phase 0 again.
`static_status` may be `passed`, but overall `status` remains `blocked` unless
framing, the 30-run gate, and every functional capability gate all pass.

WPSCLI's nested app contains vendor-created links back into the parent WPS
bundle, so verifying that nested bundle in isolation may report exactly
`invalid destination for symbolic link in bundle`. That one recognized nested
diagnostic is non-blocking only when the parent bundle passes `--deep --strict`,
the parent launcher is a regular non-symlink executable with the allowlisted
parent identity, and the nested CLI's metadata command passes with the
allowlisted Team ID and identifier plus a non-empty CDHash. Every other nested
verification failure is blocking. Both executables' signing identities,
CDHashes, authorities, architectures, and SHA-256 values are bound into the
capability fingerprint.

The `runtime_observation.wps_gui_running` value comes from a read-only process
check and is excluded from the fingerprint. It is a safety interlock, not static
identity evidence.

Static evidence proves only which signed bytes are installed. It does **not**
prove stdio framing, implicit-save behavior, object-model coverage, crop/geometry
fidelity, rendering parity, or lack of GUI side effects.

## Trusted launch chain and inherited sandbox

WPS 12.1.26050 signs the parent `wpsoffice` executable with the App Sandbox
entitlement. Its embedded WPSCLI is also sandboxed and additionally carries
`com.apple.security.inherit=true`. That CLI is therefore not a standalone
command for an arbitrary Python parent: it must inherit the vendor parent's
sandbox.

A historical first attempt launched the embedded WPSCLI directly. It is retained
only as failure evidence at:

```text
/Users/fangyuan/Library/Logs/DiagnosticReports/WPSCLI-2026-08-12-120213.ips
```

That report records `parentProc: Python`, `coalitionName: com.openai.codex`,
`responsibleProc: ChatGPT`, `EXC_BREAKPOINT / SIGTRAP`, and
`asiSignatures: Process is not in an inherited sandbox.` The adapter must never
repeat that direct invocation.

Static inspection establishes the vendor trampoline instead:

- `/Applications/WPS Office.app/Contents/MacOS/wpsoffice` recognizes the exact
  first argument `CLI`, constructs the bundled WPSCLI path, and calls `execv`;
  its signed strings include `SharedSupport/wpscli.app/Contents/MacOS/WPSCLI`
  and `wpsoffice CLI: execv failed for %s`;
- `/Applications/WPS Office.app/Contents/Resources/office6/addons/kcliconfig/cliplugin.plg`
  registers `wppheadlessjscli` to `cliwpp.framework/cliwpp` with
  `kwpsapiex`;
- no dedicated WPS CLI broker/XPC service, LaunchAgent, or LaunchDaemon was
  found. WPS URL schemes belong to the GUI application and are not evidence of
  a headless stdio broker.

The vendor trampoline remains the only inherited-sandbox launch chain. The
parent establishes its sandbox and replaces its own process image with the
embedded CLI; this does not bypass macOS permissions. However, live Phase 0 on
2026-08-12 observed outbound sockets from that raw WPSCLI process. Wrapping the
parent in Apple's system `sandbox-exec` profile
`(version 1)(allow default)(deny network*)` did deny networking in an isolated
control, but the WPS parent then crashed during its own App Sandbox setup with
`SYSCALL_SET_USERLAND_PROFILE`. Therefore neither launch mode is currently safe
for continued probing. The adapter reports `network_isolation_verified=false`
and refuses before launch. It does not change PF, VPN, application settings, or
any persistent policy.

The outer process is kexecutor and speaks compact JSONL. In one process the
controller performs this ordered lifecycle, waiting for and validating each
correlated response before sending the next request:

1. `request.init` sequence 1 → `response.init` sequence 1;
2. `request.run` sequence 2 → `response.run.done` sequence 2 with the same
   non-empty `request_id`;
3. `request.shutdown` sequence 3 → the exact three-field response
   `{type: response.shutdown, seq: 3, error_code: 0}`, then stdin closes.

The run request fixes `command: wppheadlessjscli`, `streaming: false`, the
private session as `cwd`, and `args.filePath: ""`. It supplies only
`args.script`; it never exposes `--plugin` in the outer argv. Kexecutor resolves
the command through the hash-bound `cliplugin.plg` mapping and internally starts
the mapped `cliwpp` child. The child's private uint32 framing is not the outer
controller protocol.

Unknown response types or fields, mismatched sequences/request IDs, an empty or
oversized line, malformed UTF-8/JSON, early EOF, trailing output, non-zero exit,
stderr on success, or timeout all fail closed. `_COWORK_IPC_KEY` and every other
non-allowlisted parent environment variable are not forwarded, so the adapter
cannot accidentally enter or guess private cowork encryption framing.

The vendor may interleave typed `response.log` records while the controller is
waiting for a lifecycle response. Only the exact keys `type`, `seq`, `level`,
and `message` are accepted: `seq` must be integer zero, `level` must be integer
`0..3` (debug/info/warn/error), and `message` must be a bounded UTF-8 string.
Per-wait and per-session count/byte limits apply. The transcript retains only
level, byte length, and SHA-256, never the message text. No other unsolicited
record is skipped; in particular `response.run.stream`, `response.pong`, and
`response.error` are never silently consumed.

## Phase 0 protocol probe

The adapter never probes by default. Both `allow_execute=True` and
`safe_window=True` are required. It also requires:

1. WPS static identity passes all allowlist checks.
2. WPS GUI is confirmed not running. An unknown process state is a refusal.
3. The run root is an empty directory named exactly
   `.gorden-wps-phase0-fixture`; only controller-managed
   `.gorden-incremental/` evidence may exist there. A PPTX, ledger, or any other
   business file causes refusal before host execution. The root must be owned by
   the current user with mode `0700`. A probe takes an exclusive mode-`0600`
   `.gorden-phase0.lock`; concurrent probes and residual locks fail closed. If a
   process was interrupted, first verify no probe process is running and inspect
   the fixture before manually removing that single lock file.

The earlier direct-CLI attempt failed before protocol work and is not a valid
probe. Four controller-owned, no-document live attempts were made on 2026-08-12
through the parent trampoline while WPS was closed:

1. The strict parser rejected an unrecognized interleaved record.
2. Redacted field diagnostics established that the interleaved record was the
   vendor's typed `response.log` envelope.
3. High-frequency process and socket sampling observed no listener or resident
   process after exit, but did observe three WPSCLI outbound sockets (two
   proxied `198.18.*:443` connections and one `127.0.0.1:1082` proxy socket).
4. A process-local `sandbox-exec` deny-network wrapper reached EOF before any
   lifecycle response and produced
   `/Users/fangyuan/Library/Logs/DiagnosticReports/wpsoffice-2026-08-12-145451.ips`.
   The report binds the failure to `EXC_BREAKPOINT / SIGTRAP` and
   `SYSCALL_SET_USERLAND_PROFILE` during WPS App Sandbox initialization.

No attempt counted as a framing success. The persisted count remains zero, the
30-run gate was not started, and all functional gates remain blocked.

### Live evidence ledger (2026-08-12)

All entries used controller-owned root
`/private/tmp/gorden-wps-phase0-live.VYEpFJ/.gorden-wps-phase0-fixture` (owner
UID 501, mode `0700`). These were no-document probes: `args.filePath` was empty,
no `.pptx` was present or passed to WPS, so a fixture PPTX hash/mtime comparison
was not applicable. Before each active call, `pgrep -x wpsoffice` was empty; the
adapter rechecked that state around execution. Every attempt ended with no WPS,
WPSCLI, or cliwpp process remaining and no TCP listener attributed to them.

| Stage | Fixed command | Capability fingerprint at that stage | Result | Process/network evidence |
|---|---|---|---|---|
| raw-1 | `wpsoffice CLI --stdio` | `a9f07a8d4e5bd932b91862fe79742bb9f9dce83df0958fab39e75363cd52b6ec` | strict unknown-field rejection | pre/post WPS process empty; no listener delta |
| raw-2 | `wpsoffice CLI --stdio` | `05a6be0d3ab70fc3430b6229d7d0a98e97c34a6052970351a1fbe3f72713478e` | diagnostics identified a `response.log`-class record | pre/post WPS process empty; no listener delta |
| raw-3 | `wpsoffice CLI --stdio` | `f334c7dd71a96d8aca22bf9813c340b355f41547bb7b93d786566cc635883d57` | strict log-envelope mismatch; zero successes | 298 samples captured the signed parent replacing itself with WPSCLI; three outbound sockets; no listener; no resident process |
| deny-network | `sandbox-exec -p '(version 1)(allow default)(deny network*)' wpsoffice CLI --stdio` | `0171cb6c52376416a02965a487e414c136f0cc2b154537d6f87082099f200447` | EOF before lifecycle response; zero successes | control command denied a local socket, but WPS crashed with `SYSCALL_SET_USERLAND_PROFILE`; no resident process |

Parser and policy changes intentionally changed the capability fingerprint
between stages. Consequently no failed or partial observation can be reused by
the current fingerprint. The current read-only doctor fingerprint after the
final fail-closed policy is
`0e35d450a583afc20e481ffeb3ac4f80e8f00c49834def1f10ba3eece6cc5133`;
it reports `network_isolation_verified=false`, `framing_verified=false`,
`fixture_run_count=0`, `functional_capabilities_verified=false`, and
`runtime_ready=false`.

The probe command remains documented for a future WPS build or a separately
verified process-local network-isolation mechanism, but the current adapter
refuses it before launch because `network_isolation_verified=false`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -c 'import json,sys; from pathlib import Path; sys.path.insert(0,"scripts"); from gorden_incremental.adapters.wps import WPSAdapter; root=Path("/absolute/path/.gorden-wps-phase0-fixture"); print(json.dumps(WPSAdapter(root).probe_protocol(allow_execute=True,safe_window=True),ensure_ascii=False,indent=2))'
```

The vendor trampoline argv under evaluation is:

```text
/Applications/WPS Office.app/Contents/MacOS/wpsoffice CLI --stdio
```

`--plugin` is deliberately forbidden in the outer argv.

The probe sends only a controller-owned wrapper around the hash-locked
`assets/wps/phase0_probe.v1.js` and a random typed nonce. Canonical typed JSON is
encoded again as a JavaScript string and parsed locally; U+2028/U+2029 are
escaped by that second encoding. The wrapper defines the lexical variable
`GORDEN_INPUT`, executes only the selected fixed template, and returns compact
`JSON.stringify(result)`. It never mutates a host global,
and model-authored source never reaches `args.script`.

The wrapper sends no PPTX path and opens no document. `args.filePath` remains an
empty string to prevent the child from implicitly opening, saving, or closing a
file. Kexecutor's `response.run.done.stdout` is parsed a second time as exactly
one compact JSON object; console output, pretty/multiline output, malformed or
trailing output, timeout, or an uncorrelated lifecycle all fail the gate.

Successful evidence is atomically written mode `0600` to
`$RUN_ROOT/.gorden-incremental/native/wps/framing-evidence.v1.json`. It records
the capability fingerprint and consecutive success count, so a later
`gordenctl` process can inspect it. The record explicitly lists what it does and
does not prove. A changed executable, signature, version, architecture, protocol,
or fixed-template hash makes the record inapplicable. `doctor()` reports
`framing_verified`, `fixture_run_count`, `functional_capabilities_verified`, and
`runtime_ready` separately.

## Invocation and filesystem isolation

- Every operation creates a random session beneath
  `$RUN_ROOT/.gorden-incremental/native/wps/sessions/` with mode `0700`.
- The input PPTX must be a non-symlink `.pptx` inside `RUN_ROOT`. It is copied to
  the session as mode `0600`; only that copy is passed to WPSCLI.
- Source SHA-256, size, mtime, inode, and device are recorded before copying and
  verified after copying and again after the host call. A mismatch is fatal.
- Patch image assets must also be regular non-symlink files inside `RUN_ROOT`.
  They are copied into the session before invocation.
- Output and preview paths are accepted only when they resolve inside the same
  session and use an allowed extension.
- Subprocesses use the fixed parent-trampoline argv with `shell=False`, an
  allowlisted environment, per-line and cumulative output bounds, and a total
  timeout. The launcher/WPSCLI chain starts in a fresh process group; timeout,
  protocol error, or output overflow first attempts bounded shutdown and then
  terminates only that child group.
- The adapter never overwrites or saves the source PPTX. `apply_patch` can return
  only a new `output.pptx` inside its session; the controller owns publication.

Copies are not authorized by a path-level check alone. The current implementation
opens source and destination leaf files with `O_NOFOLLOW`, requires regular files,
uses exclusive destination creation, hashes copied bytes, and rechecks source
device/inode/size/mtime plus SHA-256 around the copy and host call. Parent
directories are separately checked as owner-controlled non-symlink directories.
Descriptor-relative `openat` traversal and parent-directory ctime pinning remain
required TODOs before production functional unlock; current runtime gates stay
blocked rather than claiming those stronger protections.

## Typed patch boundary

`apply_patch()` accepts a Python mapping using `schema_version: ppt_patch.v1`.
It never accepts a path to a script or a caller-provided JavaScript/VBA/
AppleScript/OOXML fragment.

Required top-level fields:

```json
{
  "schema_version": "ppt_patch.v1",
  "input_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "write_host": "wps",
  "operations": [
    {
      "op": "set_text",
      "page": 1,
      "target": {"name": "gdn_title"},
      "expected_before_hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "text": "Replacement text"
    }
  ]
}
```

`write_host` is optional for direct adapter calls, but when present it must be
exactly `wps`; `powerpoint` is rejected before any host process starts.

Each operation uses `op`, a positive `page`, and only fields allowed for that
operation. Existing objects require a target containing at least one of
`ooxml_id`, `name`, or `fingerprint`, plus `expected_before_hash`. New objects
require a stable `name` and `expected_before_hash: "absent"`.

Allowed operations are:

```text
set_text, set_font, set_fill_color, set_position, set_size,
set_rotation, set_visibility, set_picture_crop, set_transparency,
set_z_order, group, ungroup, add_textbox, add_shape, add_picture, delete
```

Unknown operations, unknown fields, ambiguous targets, wrong input hashes, raw
code fields, commands, macros, URLs, external links, path escapes, symlinks, and
requests above 200 operations or 512 KiB (524,288 encoded JSON bytes) are
rejected before WPSCLI can start.

## Native result and quality gate

The stable Python entry points are:

```python
adapter = WPSAdapter(run_root)
adapter.doctor()
adapter.probe_protocol(allow_execute=False, safe_window=False)
adapter.snapshot(source_pptx, pages=[1])
adapter.preview(source_pptx, pages=[1])
adapter.apply_patch(source_pptx, patch)
adapter.validate(source_pptx, pages=[1], b9_evidence={
    "host": "wps",
    "status": "passed",
    "candidate_sha256": candidate_sha256,
})
```

The snapshot payload itself follows the shared `native_snapshot.v1` shape:
`host: wps`, `pptx_sha256`, and `slides[]` entries containing `page`,
`width_emu`, `height_emu`, and nested canonical `shapes`. A passed shape must use
`shape_type`, `geometry`, `text`, `fill`, `line`, `picture`, `media`, `group`,
`visible`, `z_order`, and `fingerprint` exactly as documented in
`native-snapshot.md`. Required critical members are type-checked; ordered text
runs must reconstruct `text.content` exactly. Real picture shape types `11` and
`13` must expose normalized `crop_fraction`, and the fixed comparison tolerance
is `0.005`. A point-only crop cannot pass. Group child names must resolve to
same-slide group shapes without cycles, and each group's `children_count` must
equal its direct references. The current sparse Phase 0 template is intentionally
blocked and is not eligible for cross-host comparison. Critical unsupported
fields keep the snapshot blocked. Adapter results bind trusted `host_version`
and `capability_fingerprint` to the snapshot and final validation result.
Production validation must request every page in the candidate's OOXML-derived
`slide_count/pages`; a sparse legacy ledger never authorizes partial coverage.

Controller PPTX preflight rejects active SVG/VML, external SVG/VML references,
forbidden declarations, invalid XML, and oversized SVG/VML members before a WPS
functional template can run. VML `src`/`href` must remain a local fragment. SVG
is not accepted as a patch `add_picture` asset.

For `delete`, `target_kind` is mandatory and limited to `text_box`,
`basic_shape`, or `picture`. Once the selector resolves, WPS must inspect the
real object type and fail closed on an unsupported type or declaration mismatch;
model-declared type alone is never deletion authority.

`validate()` returns `status: passed` only when all of the following refer to the
same candidate SHA-256:

- native snapshot status is passed;
- no critical property is `unsupported`;
- preview export status is passed, the artifact exists in-session, and the
  adapter returns its computed `preview_sha256`;
- external B9 evidence explicitly has `host: wps`, `status: passed`, the same
  candidate SHA-256, and the exact controller-recorded first-pass preview path
  and SHA-256.

Any exception, unsupported critical field, missing preview, hash disagreement,
wrong-host B9, template self-reported B9, or non-passing B9 is normalized to
`blocked`. Preview templates are never trusted to declare their own B9 result.
This adapter does not set B9a,
`ready_for_user_acceptance`, or `allowed_for_final_merge`.

## Explicit exclusions

This adapter does not install or execute either creator ZIP, JSA, Windows COM,
PowerShell, bundled EXE files, the original unauthenticated HTTP bridge, browser
script injection, arbitrary file APIs, or LaunchAgent persistence. Controller
code creates no listener and provides no generic save/close/quit action. Because
the raw vendor WPSCLI was observed opening outbound sockets, current live calls
are blocked before launch rather than being described as offline.

## Tests

All adapter tests use a fake signed bundle and a mocked subprocess runner. They
assert the exact parent-trampoline argv and must not launch WPS or WPSCLI:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests/test_wps_adapter.py
```

Fixture work still required before production enablement:

1. Obtain a compatible process-local network-isolation mechanism (or an
   independently verified offline vendor mode) that preserves WPS App Sandbox;
   bind its bytes/configuration/evidence into the capability fingerprint.
2. Prove exact WPSCLI request/response framing on macOS arm64.
3. Run the no-document Phase 0 probe 30 consecutive times with no GUI, network
   listener, or persistent process. This completes only the framing-count gate.
4. On a disposable PPTX, prove no implicit save and compare source hash/mtime.
5. Map text/font/geometry/crop/z-order/group fields and compare with OOXML.
6. Prove preview export matches WPS GUI rendering and supplies real B9 evidence.
7. Map every typed mutation separately; keep unmapped operations blocked.
