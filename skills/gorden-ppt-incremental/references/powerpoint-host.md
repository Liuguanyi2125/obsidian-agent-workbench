# PowerPoint Mac host boundary

This adapter is fail-closed. It is not a general PowerPoint remote-control
surface and it never accepts AppleScript, VBA, JavaScript, shell commands, or
OOXML from a model.

## Runtime boundary

- `doctor()` is static. It reads the application bundle's `Info.plist`, Mach-O
  architectures, executable hash, code-signing metadata, fixed-template hashes,
  and `PowerPoint.sdef`. It checks the process table but sends **no AppleEvent**
  and never launches PowerPoint.
- Before every active operation the adapter reruns
  `codesign --verify --strict`, requires bundle id
  `com.microsoft.Powerpoint`, signing team `UBF8T346G9`, a non-empty
  version/build, arm64, the required SDEF terms, and a complete capability
  fingerprint. It reruns the gate after the operation and fails closed if the
  fingerprint changed. A caller may additionally pin an approved fingerprint.
- Active operations use fixed AppleScript templates only: document inventory,
  native snapshot, disposable-copy group flattening for snapshot evidence, one
  allowlisted existing-shape edit, PDF rendering, exact-path cleanup and
  close verification for an adapter-owned staging presentation, plus the
  evidence-only single-stage Phase 0 probe described below.
  All variable data is passed as `osascript` arguments; no variable is
  interpolated into script source.
- The adapter never issues `quit`, never modifies macro-security preferences,
  and never installs or registers an add-in.
- There is no HTTP server, listener, CORS surface, network request, shell call,
  clipboard access, browser injection, or persistent launch agent.
- The `osascript` child runs in its own process group. Combined stdout/stderr is
  capped at 1 MiB; timeout or overflow terminates that process group and returns
  a structured blocker. Output is never allowed to accumulate without a bound.

## Protecting user documents

Before an active operation, the adapter checks whether PowerPoint is running.
If it is, a fixed inventory template reads the exact full path and `saved`
state of every open presentation.

- Any unsaved or untitled presentation blocks automation, even when
  `allow_running=True`.
- Any presentation outside the adapter's exact private staging paths blocks by
  default with `unknown_presentations_open`.
- If the inventory cannot be verified, the operation blocks with
  `running_state_unverifiable`.
- The adapter never closes, saves, or selects an existing user presentation.
- Staged cleanup is the only exception to the general unknown-document guard.
  It does not inventory, select, or close any other presentation. Both Python
  and the fixed template require one exact full path directly beneath
  `GordenPPTIncremental/session-<32 lowercase hex>/`, require a `.pptx` name,
  and close only the unique exact-path match with `saving no`. Zero matches are
  reported as `not_open`; multiple matches or any unsafe path fail closed.

PowerPoint only opens an exclusive copy beneath:

```text
~/Library/Containers/com.microsoft.Powerpoint/Data/Documents/
  GordenPPTIncremental/session-<random>/<source-name>.pptx
```

The adapter compares the source SHA-256, device, inode, size, `mtime_ns`, and
`ctime_ns` before and after every operation. A changed source prevents release. A successful edit is copied
with exclusive-create semantics to an unpublished controller work path:

```text
$RUN_ROOT/.gorden-incremental/work/powerpoint/
  <stem>__powerpoint-work-<timestamp>-<sha8>-<random>.pptx
```

The adapter never writes `candidates/`. The controller alone validates and
publishes the returned `output_path`. Existing files are never overwritten.
Private container session directories are removed after use. Validation opens a
separate private copy and asks PowerPoint to export the PDF only inside that
same container session. Python then publishes it with owner/symlink checks,
directory-file-descriptor `O_NOFOLLOW`, and exclusive-create semantics under
`$RUN_ROOT/.gorden-incremental/native/powerpoint/`; PowerPoint never receives a
RUN_ROOT output path. Office error `-9074` blocks publication and the private
session is removed.

Every staged lifecycle attempts exact-path cleanup before removing its session
directory, including timeout and other fixed-template failures. Cleanup sends
at most one exact-path `close ... saving no` request through the bounded runner.
Python then waits for release of the exact staged file and its matching lock
file by polling OS file-handle evidence for at most 120 seconds. Only after OS
release does a fresh, read-only AppleScript query confirm that the exact full
path is absent. Cleanup never repeats `close` while PowerPoint is completing an
asynchronous close. If any part cannot be verified, the operation records
`staged_cleanup_failed` and retains the private session directory for later
exact cleanup; it never falls back to a title, active presentation, or
application quit.

Source/copy checks are file-descriptor-bound: the adapter/controller compare
device, inode, size, mtime and ctime around the read, hash the opened bytes, and
revalidate the staged copy before starting PowerPoint. Publication uses a pinned
parent directory plus no-follow exclusive creation. A path swapped after an
earlier `stat` or hash check is rejected rather than followed.

## Stable Python interface

Module: `gorden_incremental.adapters.powerpoint`

```python
doctor(*, runner=None, app_path=None) -> dict
cleanup_staged_presentation(staged_path, *, runner=None, app_path=None) -> dict
phase0_probe(
    fixture_pptx,
    *,
    group_fixture_pptx=None,
    stages=None,
    runner=None,
    app_path=None,
) -> dict
native_snapshot(pptx_path, run_root, *, runner=None, allow_running=False) -> dict
apply_patch(source_pptx, patch, run_root, *, runner=None, allow_running=False) -> dict
validate(
    pptx_path,
    run_root,
    *,
    runner=None,
    allow_running=False,
    b9_evidence=None,
) -> dict
```

`PowerPointAdapter` exposes equivalent instance methods and also permits test
injection of `home` and `process_probe`.

## Disposable Phase 0 probe

`phase0_probe()` is diagnostic evidence only. It never sets an approved host
capability, never writes `native_snapshot.v1`, and always reports
`unlocks_capability: false` and `production_ready: false`. A successful probe
therefore does not make snapshot, edit, crop, group, or release support
production-ready.

The 2026-08-12 live checks on PowerPoint Mac 16.111.3 verified the disposable
primary fixture stages `open`, `path`, `slide`, `page_setup`, `shape`, `text`,
`run`, `fill`, `line`, `group`, and `close`, each in an independent private
session. A full group producer run also verified native parent, direct-child
count, child geometry/text, and z-order reconstruction through the shared
text/shape/group integrity validators. A real picture fixture returned exact
normalized crop fractions `0.10/0.20/0.15/0.05`, with zero error against the
`0.005` threshold. The source SHA-256 and full file identity remained unchanged;
no content or mtime save was observed. PowerPoint's asynchronous close took as
long as about 109 seconds, which is why cleanup separates one close request from
OS release and fresh exact-path confirmation. PPAM compilation/installation and
its five-operation fixture suite remain blocked. These Phase 0 observations do
not unlock any production capability.

The primary input must be a regular, non-symlink, one-slide `.pptx` named
exactly `phase0-powerpoint-fixture.pptx`, no larger than 5 MiB, with one fixed
object named `Gorden_Phase0_TextCard`. It passes the normal macro, ActiveX/OLE,
external-link, XML, and package preflight. The optional group input must be
named exactly `phase0-powerpoint-group-fixture.pptx` and contain a fixed group
`Gorden_Phase0_Group` with exactly the fixed children
`Gorden_Phase0_GroupChild_A` and `Gorden_Phase0_GroupChild_B`. These inputs are
disposable fixtures, never customer files.

The strict stage allowlist and default order are:

```text
open, path, slide, page_setup, shape, text, run, fill, line, group, close
```

`stages=None` requests that order. An explicit `stages` value must be a
non-empty, duplicate-free subsequence in the same order; unknown names,
case variants, and reordered stages block before host inspection or staging.
The first blocked stage stops the sequence. `group` is recorded as
`not_run / group_fixture_absent` when its second fixed fixture is omitted. If
`group` is the only requested stage and no group fixture is supplied, no
AppleEvent is sent and no staging directory is created.

Every stage is a separate transaction: Python rechecks the fixed fixture,
creates a fresh random private container session, copies the fixture with
exclusive/no-follow semantics, invokes the same immutable one-stage template
with only `[exact_staged_path, stage]`, validates the stage-specific response,
then runs exact-path cleanup. Only after close/not-open/not-running evidence
does Python fingerprint the staged copy for implicit-save detection and remove
that one session directory. A cleanup timeout retains the session and blocks;
there is no fallback to title, active presentation, `quit`, or a broader path.
The source hash and full file identity are compared before and after the whole
probe.

The result schema is `powerpoint-phase0-probe.v1`. It retains constant stage
boundary markers, duration, response-schema validity, staged before/after
fingerprints, separate content-or-mtime save and metadata-only mutation
observations, and cleanup evidence. It does not
retain raw AppleScript logs or accept script/model code. A timeout retains only
constant `start_seen`/`pass_seen` marker booleans and duration, then performs
the same exact cleanup.

For a live compatibility check, start with one stage, not the default full
sequence. All user presentations and test presentations must already be
closed. This command opens only a private copy and does not quit PowerPoint:

```bash
SKILL_DIR="/Users/fangyuan/Documents/New project/skills/gorden-ppt-incremental"
PYTHON="/Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python"
FIXTURE="/absolute/path/phase0-powerpoint-fixture.pptx"
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -c 'import json,sys; sys.path.insert(0,sys.argv[1]); from gorden_incremental.adapters.powerpoint import phase0_probe; print(json.dumps(phase0_probe(sys.argv[2], stages=[sys.argv[3]]),ensure_ascii=False,indent=2))' "$SKILL_DIR/scripts" "$FIXTURE" open
```

Review the returned cleanup and source-identity closure before requesting the
next single stage (`path`, then `slide`, and so on). Do not use the convenience
default sequence for the first live run. `group` requires the separate group
fixture; otherwise leave it unrun.

All responses are JSON-safe and include `host: "powerpoint"` and `status`.
Blocked responses include stable blocker codes. `validate()` returns `passed`
only when all of these are true:

## Freezing Phase 0 evidence

The packaged `fixtures-16.112.1/fixture-manifest.json` is portable: it binds
only the six allowlisted filenames, their SHA-256 and size, the fixed fixture
graph, and its content-addressed suite ID. Device, inode, mtime, and ctime are
runtime mutation checks, not packaged-fixture identity.

First create a controller-owned private run from the static host identity. Pass
the returned `run_dir` to every stage and snapshot command; each output is then
written as a direct-child, mode-0400 receipt-bound file. After all thirteen
results have been recorded, freeze the sealed run without rerunning PowerPoint:

```bash
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$SKILL_DIR/scripts/powerpoint_ppam_release.py" \
  prepare-phase0-run --fixtures "$FIXTURE_DIR" --result-root "$RESULT_ROOT" \
  --expect-fingerprint "$FINGERPRINT"

PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$SKILL_DIR/scripts/powerpoint_ppam_release.py" \
  record-phase0-evidence --fixtures "$FIXTURE_DIR" --result-run "$PHASE0_RESULT_RUN"
```

The recorder validates the current fixture suite and complete source/staging
identity, cleanup, fixed stages, group graph, crop tolerance, and one consistent
host version/build/fingerprint. It emits a canonical mode-0400 file under
`assets/powerpoint/`. A successful record remains `evidence_only_passed`; it
does not make any runtime or functional capability ready.

1. the native snapshot has no unsupported critical property;
2. PowerPoint produced a non-empty PDF preview; on the subsequent B9-bound
   pass, the adapter reuses that exact evidence-bound preview instead of
   rendering a new, potentially byte-different PDF;
3. independent B9 evidence has `host: powerpoint`, `status: passed`, the exact
   same candidate SHA-256, and the controller-recorded first-pass preview path
   and SHA-256;
4. source hash, size, and mtime did not change.

Without B9 evidence, native success still returns
`status: blocked / b9_evidence_required`. The adapter never equates a render or
snapshot with final acceptance.

Successful `apply_patch()` returns `input_sha256`, `source_sha256_before`,
`source_sha256_after`, `output_path`, `output_sha256`, `candidate_sha256`
(an alias for the unpublished output hash), `operation_count`,
`applied_operations`, `operations_applied`, the final `snapshot`, `host_version`, and
`capability_fingerprint`. It does not return a published candidate path.

Successful `validate()` returns the candidate `pptx_sha256`, native `snapshot`,
`preview_path`, `preview_sha256`, `host_version`,
`capability_fingerprint`, and the exact B9 evidence object.

### Exact cleanup entry

Use the cleanup entry only with the exact `full name` returned by the fixed
inventory for an adapter fixture. The backing file may already be absent after
an older failed run; lexical containment and the generated session identifier
remain mandatory.

```bash
SKILL_DIR="/Users/fangyuan/Documents/New project/skills/gorden-ppt-incremental"
PYTHON="/Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python"
STAGED_PATH="/Users/fangyuan/Library/Containers/com.microsoft.Powerpoint/Data/Documents/GordenPPTIncremental/session-<32hex>/<exact-name>.pptx"
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -c 'import json,sys; sys.path.insert(0,sys.argv[1]); from gorden_incremental.adapters.powerpoint import cleanup_staged_presentation; print(json.dumps(cleanup_staged_presentation(sys.argv[2]),ensure_ascii=False,indent=2))' "$SKILL_DIR/scripts" "$STAGED_PATH"
```

Expected safe results are `closed`, `not_open`, or `not_running`. Preserve a
`blocked` result as evidence; do not retry with a title, active window, raw
AppleScript, or broader path.

## Native snapshot contract

PowerPoint emits the shared `native_snapshot.v1` shape:

- every `slides[]` entry contains `page`, `width_emu`, `height_emu`, and
  `shapes`; pages must exactly cover `1..presentation.slide_count` once each;
- each shape contains `shape_type` and a `geometry` object expressed as
  `x_emu`, `y_emu`, `width_emu`, and `height_emu`, with rotation kept in
  degrees;
- text content and character-level runs, uniform font evidence, fill, line,
  transparency, picture crop, media, group, visibility, and z-order are all
  explicit and typed fields; ordered `runs[].text` must reconstruct
  `text.content` exactly;
- real picture types `11` and `13` require normalized `crop_fraction` edges.
  Point crop distances are diagnostic only and cannot satisfy the fixed
  `0.005` cross-host crop tolerance;
- `unsupported_fields` lists every value the host did not expose. Missing
  critical geometry, fill/line/transparency, text runs, picture/media, or group
  evidence changes snapshot status to `unsupported`; it is never silently
  treated as a pass;
- `host_version` and `capability_fingerprint` bind the evidence to the exact
  checked host capability.

## Patch contract

Controller input must use `schema_version: "ppt_patch.v1"`, bind the source
through canonical `input_sha256`, and bind every existing object through a page,
selector, and full `expected_before_hash`. Direct adapter compatibility aliases
are not part of the controller/model contract.

The adapter accepts the shared contract names:

- AppleScript existing-object operations: `set_text`, `set_font`, `set_fill_color`,
  `set_position`, `set_size`, `set_rotation`, `set_visibility`,
  `set_picture_crop`, `set_transparency`, `set_z_order`, and `delete`.
- PPAM-dependent operations: `add_textbox`, `add_shape`, `add_picture`,
  `group`, and `ungroup`.

Existing objects are resolved by exact slide and then by name/fingerprint.
AppleScript on PowerPoint Mac does not expose the OOXML shape ID used by this
adapter, so an OOXML-ID-only selector blocks. Duplicate or missing names block;
the adapter never falls back to a broad name or active selection.

`delete` must declare `target_kind` as `text_box`, `basic_shape`, or `picture`.
After resolving the selector and checking `expected_before_hash`, PowerPoint
must map the real native shape type and reject a non-allowlisted type or any
declaration mismatch before deletion.

The following are rejected before PowerPoint is touched:

- unknown operation or data fields;
- a patch above 200 operations or 512 KiB (524,288 encoded JSON bytes);
- missing/mismatched source or object hashes;
- symlink or non-PPTX sources;
- non-finite/out-of-range geometry, crop, transparency, or font values;
- script, command, URL, macro, ActiveX/OLE, save/close/quit, or arbitrary output
  directives.

The controller's PPTX preflight also rejects active SVG/VML, external SVG/VML
references, forbidden declarations, and invalid XML before PowerPoint is
touched. In particular, VML `src`/`href` may only be a package-local fragment;
an external image URL is rejected. SVG is not accepted as a patch `add_picture`
asset.

## VBA/PPAM status

`assets/powerpoint/GordenIncrementalSafeAdapter.bas` is reviewable source, not
an installed or compiled add-in. The adapter must return `requires_vba` for
add/group/ungroup until a separate process has:

1. compiled the exact reviewed source into a PPAM;
2. signed and hashed it;
3. recorded its hash in an approved capability manifest;
4. installed it with explicit user authorization;
5. verified its fixed entry points on the current PowerPoint version.

The source has no `Auto_Open`, `Auto_Close`, network, shell, or document
open/save/close/quit behavior. Its fixed entry points cover add textbox, add
shape, add picture, group, and ungroup. Grouping rejects duplicate member names
and resolves every member exactly; ungrouping requires one exact group and
verifies the fixed child names after the operation. Entry points act only on an
already-open presentation whose exact full path is inside the private session.
Picture assets must be in the same private session directory.

No code in the current adapter invokes `run VB macro`; therefore it does not
claim that PPAM-dependent features work today.

### PPAM compile/install Phase 0 (not yet authorized or performed)

The reviewed source currently has SHA-256
`3aecc037c27e9845a1fa94f8f310703d9e59937f6618adcbefcb9c84025ad9f0`.
Any source change invalidates this plan and requires a fresh review and hash.
Compilation and installation are a separate, user-visible mutation and must not
begin from this static plan alone.

The action-time sequence is deliberately manual and reversible:

1. Reconfirm PowerPoint has no user presentation open and capture a read-only
   inventory of registered/loaded add-ins and macro-security settings. Do not
   change those settings.
2. Create one controller-owned disposable macro-enabled presentation inside a
   private `GordenPPTIncremental/session-<32hex>/` directory. Import only the
   exact hashed module, compile in PowerPoint's VBA editor, and save a single
   `GordenIncrementalSafeAdapter.ppam` artifact. No customer document is used.
3. Close the compiler presentation without saving further changes. Hash the
   PPAM bytes, record size/stat and source hash, and inspect its VBA project for
   exactly the fixed public functions `GordenAddTextBox`, `GordenAddShape`,
   `GordenAddPicture`, `GordenGroupShapes`, and `GordenUngroup`. Reject any
   `Auto_Open`, `Auto_Close`, network, Shell, document open/save/close/quit, or
   extra public entry point. If a trusted code-signing identity is unavailable,
   record the artifact as unsigned and keep production locked; never weaken
   macro security to compensate.
4. Copy with exclusive-create semantics to the current user's Office Add-Ins
   directory only after confirming the exact destination does not exist:
   `~/Library/Group Containers/UBF8T346G9.Office/User Content.localized/Add-Ins.localized/GordenIncrementalSafeAdapter.ppam`.
   Register only that exact path through PowerPoint's native `register add in`
   command, then verify the add-in's exact full path, registered/loaded state,
   artifact hash, and unchanged macro-security settings. Do not enable auto-load
   until the complete disposable suite passes.
5. On fresh private copies, invoke only the fixed positional entry points and
   verify `add_textbox`, `add_shape`, `add_picture`, `group`, and `ungroup` by a
   post-operation native snapshot. The suite must also verify source identity
   unchanged, output exclusive/no-overwrite publication, stable names/group
   graph, no network/Shell/process launch, and exact no-save cleanup.
6. Only a passing manifest that binds the PPAM hash/signing identity, PowerPoint
   version/build/signature, adapter source/template hashes, all five operations,
   and cleanup evidence may populate the functional evidence hash/schema/suite
   and unlock production. Partial success keeps all functional fields false.

Rollback is: set this one add-in's `loaded` and `auto load` properties false,
remove its registration if PowerPoint exposes that exact operation, close the
test-only session, and move only the exact installed PPAM to a controller-owned
quarantine path. If exact unregistration is not exposed, leave the artifact in
place but disabled and report manual removal; never delete or modify another
add-in. Re-hash the Add-Ins directory listing and recheck macro-security settings
after rollback.

Before starting step 2, request this action-time confirmation: “现在准备在
PowerPoint 的一次性私有测试文稿中编译经过审核的 VBA 模块，并在你的个人
Office Add-Ins 目录安装一个 PPAM。不会打开客户文件、不会更改宏安全设置，
失败时会保持功能锁定并按精确路径回退。是否现在执行？”

## Current verification status

The mock suite covers the strict active-operation identity gate, unknown/unsaved
document blocking, exact container staging, source immutability, controller-work
outputs, hash/object binding, fixed-template restrictions, bounded runner
timeout/output, EMU snapshot fields, critical unsupported fields, host-bound
PDF/B9 evidence, `requires_vba` behavior, and exact staged cleanup before
session removal for snapshot, mutation, and render timeouts. It also verifies
that cleanup ignores unrelated user documents and contains no quit, save
command, network, or shell surface.

The current native producer computes normalized `crop_fraction` for PowerPoint
picture types `11` and `13` by duplicating the picture in the disposable
staging copy, scaling the duplicate to original size, dividing native crop
points by that original width/height, and deleting the duplicate without a
save. It rejects non-finite or out-of-range fractions. For groups, a second
disposable snapshot path records the exact group and child names, rejects
nested/empty/ambiguous groups, ungroups only the staging copy without saving,
and merges the native child geometry back with stable same-slide `parent`,
`children_count`, and child z-order evidence. Pure fixture tests cover both
mappings, but the live `-9074` block above means neither is yet production
evidence.

Static `doctor()` therefore reports `runtime_ready: false`,
`functional_capabilities_verified: false`, and null functional evidence hash,
schema, and suite fields. Production snapshot, apply, and validate entry points
require those values to be explicitly approved and recheck them after the
operation; Phase 0 and exact cleanup are the only evidence-only exceptions.

Do not run an active compatibility probe while PowerPoint contains real user
documents. In that situation, use static `doctor()` only and record the active
probe as blocked. A future disposable-fixture probe must run after all user
presentations are closed and saved; it must verify AppleScript terminology,
implicit-save behavior, snapshot equivalence, and PDF rendering without
touching a client file.
