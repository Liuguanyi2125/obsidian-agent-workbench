---
name: gorden-ppt-incremental
description: >-
  Resume, automate, and validate existing Gorden editable-PPT workflows with hash-based incremental state, compact next actions, versioned PPTX candidates, and mandatory WPS plus PowerPoint Mac evidence. Use when continuing a GordenImage2PPTX or GordenSuperPPTSkill RUN_ROOT, repairing only changed pages, detecting a later Office save, reducing repeated token/context use, applying typed native PPT patches, or preparing a dual-host-verified candidate that must stop for explicit user acceptance before any later merge.
---

# Gorden PPT Incremental

Wrap the existing Gorden skills. Do not duplicate or weaken their image-generation, visual-comparison, native-Office, or user-acceptance gates.

> Current support is Phase 0/development-only. PowerPoint normalized crop and
> full group-graph producers have passed live disposable-fixture probes, but the
> PPAM create/group/ungroup suite and the complete hash-bound functional suites
> are not closed. WPS functional snapshot, preview, mutation, implicit-save, and
> GUI-equivalence mappings also remain unverified. Therefore `doctor` normally exits `3`
> (`blocked`) and no production deck can yet reach dual-host readiness. Do not
> reinterpret that expected exit as a passing WPS capability or run a live probe
> while either Office app contains user documents.

## Resolve the runtime

Set the source skill directory once:

```bash
SKILL_DIR="/Users/fangyuan/Documents/New project/skills/gorden-ppt-incremental"
GORDENCTL="$SKILL_DIR/scripts/gordenctl.py"
```

Use the Gorden virtual environment when available:

```bash
PYTHON="/Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python"
test -x "$PYTHON" || PYTHON=python3
```

Read the applicable upstream skill before executing a model-dependent stage:

- Image to editable PPTX: `../GordenImage2PPTX/SKILL.md`
- End-to-end image deck plus editable PPTX: `../GordenSuperPPTSkill/SKILL.md`
- PowerPoint VBA fallback constraints: `../VBA 还原ppt尝试/SKILL.md`

## Start or resume

1. Run `doctor` before the first native-host operation or after either Office app updates. Exit `3` is expected while WPS functional capability remains unverified.
2. Initialize state against the exact existing `RUN_ROOT` and current `.pptx`. Never create a replacement `RUN_ROOT` when resuming accepted work.
3. Pass a legacy page-status file only when its exact path is known. Do not scan by newest mtime or rewrite it implicitly. Historical ledgers outside the PPTX page range are recorded as errors and never enter `state.pages`; explicit acceptance targets with an out-of-range page, a repeated path, or a duplicate normalized page are rejected before any write.
4. Read only `next_action.json` during normal agent turns. Open full state, JSONL details, images, or ledgers only when the compact action names them.

```bash
"$PYTHON" "$GORDENCTL" doctor
"$PYTHON" "$GORDENCTL" init --run-root "$RUN_ROOT" --pptx "$CURRENT_PPTX" \
  --authoring-host wps --validation-hosts wps,powerpoint
"$PYTHON" "$GORDENCTL" doctor --run-root "$RUN_ROOT" --approve-current
"$PYTHON" "$GORDENCTL" inspect --run-root "$RUN_ROOT"
"$PYTHON" "$GORDENCTL" next --run-root "$RUN_ROOT" --compact
```

`--approve-current` records the current static fingerprints and runtime state for
this `RUN_ROOT`. `init` never creates that approval, even when both hosts already
report ready. Approval does not make a blocked runtime ready and may itself exit
`3`. Native operations additionally require both hosts to report
`runtime_ready=true` and `functional_capabilities_verified=true`, with the same
hash-bound functional-evidence schema/suite that was explicitly approved. WPS
also requires its framing and 30-run fixture gates. A host update, runtime
regression, or functional-evidence digest change fails closed and invalidates an
existing native/B9/acceptance closure.

See `references/workflow.md` for the state and invalidation rules.

## Follow the incremental loop

Execute the exact deterministic command in `next_action.json`. When it returns a model action:

- For B2/B3/B4, call ImageGen exactly as required by `GordenImage2PPTX`; preserve its manifest and current edit target.
- For B7/B9, give the model only the changed page, named anomaly crops, and required comparison images.
- Record resulting artifact paths and SHA-256 values, then call `inspect` again.
- After every external visual/model call, record its measured token usage with
  `record-model-usage`; never estimate missing counts.

Do not infer a gate from file existence. Missing, conflicting, unsupported, or hash-mismatched evidence remains `pending` or `invalidated`.

Advance one deterministic boundary per invocation:

```bash
"$PYTHON" "$GORDENCTL" run --run-root "$RUN_ROOT" --until user-acceptance
```

Despite the `--until` spelling, one call advances only the current deterministic
boundary. It always inspects first. When `next_action=capture_native_evidence`
and no manifest is supplied, it performs the first dual-host native capture.
When `next_action=validate_dual_host` and the bound manifest is supplied, it
performs the second validation pass. At external-model, missing-evidence, or user
boundaries it returns the action without crossing that boundary; a truly settled
unchanged boundary is a no-op. Follow the returned `next_action`; do not assume
an internal long-running loop. The controller may create at most three
successive repair candidates and stops on a repeated blocker or cross-host
oscillation.

Record real external model usage for baseline-versus-incremental comparison:

```bash
"$PYTHON" "$GORDENCTL" record-model-usage --run-root "$RUN_ROOT" \
  --label incremental --stage B7 --page 8 \
  --input-tokens "$INPUT_TOKENS" --output-tokens "$OUTPUT_TOKENS"
```

## Apply native edits safely

Accept only a validated `ppt_patch.v1.json`. Never execute model-authored JavaScript, AppleScript, VBA, shell, or OOXML fragments.

```bash
"$PYTHON" "$GORDENCTL" apply-patch --run-root "$RUN_ROOT" \
  --patch "$RUN_ROOT/ppt_patch.v1.json" --host wps
```

Every edit operates on a private staging copy and publishes a new non-overwriting candidate. `apply-patch` may target only `state.current_candidate.path`; an immutable historical `version_chain[].path` can never replace a later current candidate or Office-saved baseline. Each version record separates its read-only `.gorden-incremental/versions/<sha256>.pptx` recovery snapshot from the user-visible `candidate_path`. The source PPTX hash and identity must remain unchanged. One patch is limited to 200 typed operations and 512 KiB (524,288 bytes) of encoded JSON. A `delete` operation must declare `target_kind` as `text_box`, `basic_shape`, or `picture`; after resolving the selector, the host must reject any type mismatch or non-allowlisted real object type. PPTX preflight rejects active SVG/VML content, external SVG/VML references, invalid XML, and forbidden declarations before any host write. Read `references/patch-contract.md` before authoring or reviewing a patch.

## Require both native hosts

Validation is intentionally two-stage and always uses the same candidate SHA-256.
The authoritative expected page set is the contiguous `slide_count/pages` read
from the candidate PPTX OOXML package. Missing legacy ledger pages remain
`unknown`; they never reduce native snapshot coverage.
First capture native summaries, object-detail JSONL, and previews:

```bash
"$PYTHON" "$GORDENCTL" validate --run-root "$RUN_ROOT" --hosts wps,powerpoint
```

This capture call is expected to remain blocked until independent B9 evidence
exists. Run source-to-preview visual QA separately for each host preview, write
the two passed `gorden.host_b9_report.v1` reports and one
`gorden.dual_host_b9.v1` manifest, then close the gate:

```bash
"$PYTHON" "$GORDENCTL" validate --run-root "$RUN_ROOT" \
  --hosts wps,powerpoint --b9-evidence "$DUAL_HOST_B9_MANIFEST"
```

Each adapter must emit a compact summary, detailed JSONL, and preview evidence. Treat a critical `unsupported` field or a missing/mistyped `fill`, `line`, `media`, or `group` property as a blocker. Text runs must reconstruct `text.content` exactly. Real picture shape types `11` and `13` must expose normalized `crop_fraction`; `crop_points` cannot prove the fixed `0.005` (0.5 percentage-point) gate and fails closed. Read `references/native-snapshot.md` for the common schema and tolerances.

Do not mark `ready_for_user_acceptance=true` unless all of these bind to the same candidate hash:

- Existing Gorden gates B0, B0a, B1, B2, B3, B4, B5, B5a, B5b, B6,
  B7, B7a, B7b, and B8 already pass. Dual-host validation never substitutes
  for B8.
- Gorden B9 visual comparison passes for the WPS preview.
- Gorden B9 visual comparison passes for the PowerPoint preview.
- Both host B9 reports bind non-empty reference-artifact lists with the same set
  of SHA-256 values; every candidate page has a pre-existing cached reference
  whose controller role is `source`, while `background` and `frame` references
  are optional additions only. All four report checks and matching manifest
  checks pass. The controller persists and rehashes every reference through
  readiness and acceptance.
- WPS native snapshot passes.
- PowerPoint native snapshot passes.
- Cross-host native comparison has zero mismatches.

Keep B9a, B9b, and `allowed_for_final_merge=false` until the user explicitly
accepts that exact hash with a direct, non-question statement containing
`可以进入最终合并`, `允许进入最终合并`, or `同意进入最终合并`. Recording a verified acceptance sets B9a/B9b and
`allowed_for_final_merge=true`, but it does not itself merge, deliver, save, or
close any presentation:

```bash
"$PYTHON" "$GORDENCTL" record-user-acceptance --run-root "$RUN_ROOT" \
  --candidate-sha256 "$SHA256" --evidence "$EVIDENCE_FILE" \
  --page-status "$EXPLICIT_PAGE_STATUS"
```

Repeat `--page-status` only for exact legacy ledgers that should be atomically
updated. Omit it to leave every legacy file read-only. Read
`references/evidence-contracts.md` before producing B9 or acceptance JSON.

After validation, the controller freezes B9 manifests/reports and user-
acceptance JSON as read-only, content-addressed files under
`.gorden-incremental/evidence/`; state binds those managed copies, not mutable
caller files. In an explicitly updated legacy page-status file, the top-level
`allowed_for_final_merge` remains `false`. Exact-hash permission exists only in
the nested `gorden_incremental` block together with authoritative state. On
invalidation the controller clears state permission immediately and attempts a
compare-and-swap revocation of only the exact ledger bytes it wrote; a later
manual edit is never overwritten.

Any later WPS or PowerPoint save invalidates both native snapshots, both B9 results, B9a, and merge permission. Preserve the new Office-saved PPTX as the baseline; never rebuild it from stale layout metadata.

## Host boundaries

- Prefer the installed, fingerprint-allowlisted WPS headless WPP CLI over an HTTP add-in only after all disposable-fixture gates pass. In the current Phase 0 build, WPS functional work must fail closed. Never install or run the supplied builder ZIPs, JSA, PowerShell, EXE, LaunchAgent, or CORS bridge.
- The offline file-mailbox Add-in is a distinct explicit backend (`--wps-backend addin`), not a WPSCLI fallback. Its `.global` container identity, manifest path/hash, and backend ID are state/approval-bound. A complete 30+ session compatibility manifest still does not mean the temporary Add-in is installed: every operation requires a new action ID, explicit registration/safe-window flags, exact fixture-only lifecycle, and verified cleanup. Until the ephemeral executor is closed, Add-in apply/validate remains blocked and never falls back to WPSCLI.
- Use PowerPoint AppleScript for bounded existing-object operations. Its normalized `crop_fraction` and stable group-parent producers have live Phase 0 evidence, but that evidence alone does not unlock production. The reviewed PPAM is still source-only: compile/install/trust plus its five-operation disposable suite remain required before the complete functional manifest can pass. Never claim a `.ppam` is installed until those checks are verified.
- Fail closed if an Office build changes, a protocol is unverified, the source is macro-enabled, external relationships or active/external SVG/VML content are present, paths leave the session root, a read/copy identity changes between checks, or an existing user document could be saved or closed.

Complete `references/disposable-dual-host-e2e.md` with disposable fixtures before
changing either host's functional flag. Pure-Python fixtures verify controller
semantics but never substitute for that native suite.

## Outputs

Store new control data only under `$RUN_ROOT/.gorden-incremental/`. Preserve existing Gorden artifacts and legacy ledgers. Candidate files follow:

```text
<source-stem>__gorden-YYYYMMDD-HHMMSS-<sha8>.pptx
```

If that exact second/hash name already exists, the controller appends a safe
`-NN` collision suffix. A later externally saved candidate is captured with
`-external` and, if needed, `-external-NN`. These suffixes preserve exclusive
creation and never imply weaker evidence.

Visible candidates live under `candidates/`; every `version_chain[].path` is a
mode-0400 content-addressed snapshot under `versions/`, and its
`candidate_path` identifies the visible candidate represented by those bytes.
Never hand a historical snapshot to `apply-patch` as a way to roll state back.

At handoff, report the candidate path, exact SHA-256, both host results,
remaining blockers, and whether exact-hash user acceptance is still required.
