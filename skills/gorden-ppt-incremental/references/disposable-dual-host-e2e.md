# Disposable dual-host end-to-end acceptance

Use this checklist before either native adapter may report functional readiness.
It is an engineering release gate, not customer-deck acceptance.

## 1. Isolation and fixture admission

- Use purpose-built `.pptx` fixtures only. No customer file, customer image,
  customer path, or copied customer text may enter the suite or its logs.
- Confirm WPS Presentation and PowerPoint have no user presentation open. An
  unsaved or unidentifiable document blocks the run; automation never closes it.
- Stage each fixture in a new mode-0700 controller directory. Reject symlinks,
  macro-enabled formats, ActiveX/OLE, external relationships, active SVG/VML,
  path escape, and files above the controller limits before an Office process is
  contacted.
- Record the fixture bytes and expected native object graph by SHA-256. A later
  fixture edit creates a new suite identity.
- Run with the required local network isolation. No listening port, outbound
  connection, LaunchAgent, persistent helper, clipboard, browser injection, or
  inherited proxy credential is permitted.

## 2. Functional-evidence identity

For each host, freeze one canonical manifest that contains:

- host name, Office version/build, code-signing identity, architecture, and
  `capability_fingerprint`;
- exact backend identity and hashes of every executable, fixed template,
  parser/compiler, adapter source, and installed PPAM used by the suite;
- `functional_evidence_schema_version`, immutable
  `functional_evidence_suite_id`, fixture hashes, stage results, timestamps, and
  the candidate/output hashes observed at every stage;
- source-before/source-after byte and metadata identities, cleanup evidence,
  process/network observations, and every negative-test result;
- a manifest SHA-256 surfaced as `functional_evidence_sha256` by `doctor`.

The controller trusts the digest and semantic fields, not a manifest path.
Approval, current doctor output, passed host results, frozen summaries, later
readiness checks, and user acceptance must retain the same fingerprint, host
version, functional-evidence digest, schema, and suite id.

WPS additionally keeps `framing_verified=true` and
`fixture_run_gate_passed=true`. PowerPoint evidence that uses a PPAM must bind
the compiled/installed PPAM bytes and signing identity, not only the `.bas`
source.

## 3. WPS CLI suite

Use only the signed WPP CLI backend currently fingerprinted by the adapter.

1. Prove exact init/run/shutdown JSONL framing, bounded/redacted typed log
   handling, finite timeout, EOF/trailing-data rejection, and 30 consecutive
   clean fixture sessions.
2. Capture a full `native_snapshot.v1` for fixtures containing mixed-font text,
   fill/line styles, pictures of native types 11 and 13, crop, z-order, nested
   groups, media metadata, hidden/rotated shapes, and stable names.
3. Export a preview without modifying either the source or validation copy.
4. Exercise every allowed existing-object and create/delete/group patch action.
   After every action, recapture the full snapshot and preview; verify the exact
   intended delta and no unrequested delta.
5. Prove source bytes and metadata never change, implicit save behavior is
   understood, GUI-visible WPS renders the CLI output equivalently, and cleanup
   leaves no GUI, listener, or persistent process.
6. Repeat permission refusal, timeout, malformed response, output overflow,
   capability change during execution, and GUI-start-during-run cases. Each must
   fail closed without publishing a candidate.

The WPS JS Add-in fallback is an independent, explicitly selectable backend;
it is never authorized by WPSCLI evidence and never silently falls back to
WPSCLI. The current code routes the selected backend and validates a dedicated
compatibility manifest, but the ephemeral register-execute-unregister executor
is still fail-closed. Before even a live Phase 0 run, its
temporary registration and cleanup must be transaction-safe: a failure must
not leave a `publish.xml` node or overwrite an unrelated concurrent registry
change, every mailbox path component must be rechecked without following
symlinks before bounded I/O, and an expired session token must never authorize
a result. Any future production fallback needs its own backend id, capability
fingerprint, signed installation manifest, fixed authenticated transport, and
independent functional suite. Its manifest must bind at least 30 separate,
monotonic, non-overlapping session records with unique session/request/action
IDs and token digests. Each record must prove the entire registration/load/
result/close/unregister/cleanup lifecycle, source closure, per-operation delta,
and sampled WPS-process-family network state. Any outbound/listening socket or
residual process/service resets the consecutive sequence. CLI evidence must never authorize the Add-in,
and Add-in evidence must never authorize the CLI. The supplied builder ZIPs
and their HTTP/CORS bridge are never runtime dependencies.

## 4. PowerPoint suite

1. Prove existing-shape AppleScript operations, exact-path open/save-copy/no-save
   cleanup, source preservation, preview export, and full snapshot capture on
   disposable fixtures.
2. For native picture types 11 and 13, the producer must emit normalized
   `crop_fraction` edges. `crop_points` alone is insufficient. Verify zero crop,
   asymmetric crop, and post-`set_picture_crop` output against an independent
   native reading.
3. Flatten every group member into the snapshot with a unique stable name,
   stable `group.parent`, and exact direct `children_count`. Cover nested groups,
   group/ungroup, duplicate-name rejection, missing parent, and cycle/mismatch
   negatives. The common graph validator must pass without suppressions.
4. Compile and install the reviewed PPAM only for the allowlisted add-textbox,
   add-shape, add-picture, group, and ungroup entry points. Pin its bytes and
   signature; verify no `Auto_Open`, network, Shell, arbitrary path, save/close,
   or macro-security mutation. Every PPAM operation must finish with the same
   full snapshot/preview closure as AppleScript operations.
5. Cover permission denial, error `-9074`, an already-running unsaved document,
   an unknown open document, timeout, output overflow, cleanup failure, host
   update during execution, and version conflict. None may publish or close a
   user document.

Normalized crop and the current full group-graph producer have passed focused
live disposable fixtures. Until nested-group coverage, the compiled/installed
PPAM path and its five-operation suite, and the complete hash-bound functional
manifest are all proven, PowerPoint must still report `runtime_ready=false`,
`functional_capabilities_verified=false`, and a null functional-evidence digest.

## 5. Controller end-to-end closure

Using one disposable full-deck candidate SHA-256:

1. Initialize state and explicitly approve the two current, fully ready host
   records. An approval captured while either host is blocked must not unlock an
   operation.
2. Apply one typed patch through each authoring-host choice. Each run creates a
   new candidate and immutable version record; it never overwrites source bytes.
   Recheck current host readiness and functional evidence before adapter launch
   and again after adapter return immediately before publication.
3. Run the B9-free first dual-host pass. Each host receives an exact copy of the
   same candidate, returns a full snapshot and preview, and stops only at the
   independent B9 boundary.
4. Build host-specific B9 reports from those controller-bound previews and the
   pre-cached source reference for every candidate page. Freeze the manifest,
   reports, and references by hash.
5. Run the second dual-host pass. Require the same candidate SHA-256 in both
   native results, snapshots, previews, B9 reports, cross-host summary, and
   state. Recheck both current functional bindings immediately before and after
   closure hashing.
6. Require zero comparison mismatches: geometry at most 6,350 EMU (0.5 pt),
   normalized crop at most 0.005, and exact text, fonts, object count, z-order,
   fill/line/media/group graph under the common contract.
7. Confirm `ready_for_user_acceptance=true` while B9a/B9b and
   `allowed_for_final_merge` remain false. Record a direct user acceptance only
   against this hash, then recheck all artifacts and both current functional
   bindings before and after any explicit legacy-ledger update.

## 6. Invalidation and token regressions

- Change only the WPS or PowerPoint functional-evidence digest while leaving its
  static fingerprint unchanged. The next inspect must revoke both native passes,
  B9, acceptance, and merge permission.
- Repeat for Office version/fingerprint change, any readiness boolean becoming
  false, WPS framing/30-run gate regression, candidate save or metadata touch,
  preview/B9/reference/acceptance tamper, and validation-copy mutation.
- Re-run an unchanged settled project: no ImageGen/model or native Office call,
  no PPTX write, zero reported tokens, one deterministic no-op, and a
  `next_action.json` no larger than 2 KiB.
- Change one page reference: only that page's downstream gates invalidate;
  unaffected page state and token metrics remain byte-equivalent. The controller
  exposes only the changed page to the next external model step.

Functional readiness may become true only after every positive and negative item
above is represented in the hash-bound host manifest. Pure-Python mocks prove
controller behavior; they do not satisfy this native release gate.
