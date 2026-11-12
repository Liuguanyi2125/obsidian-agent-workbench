# PPAM next-step audit — PowerPoint Mac 16.112.1

## Verdict

The current machine is ready for one **evidence-only** manual compile and the
five disposable PPAM operations. It is **not** ready for a production unlock.
No customer file is needed, and the controller has a reversible exact-path
install/rollback flow that does not write macro-security preferences.

Current verified bindings:

- PowerPoint `16.112.1`, build `16.112.26081720`, strict Microsoft signature
  accepted, capability fingerprint
  `2fb04307c3993daa0d307d86f2ff099b0e5ae301de7e584ded80b42fa7e164e9`;
- PPAM extension fingerprint
  `351be6d79b476ddc532c0f4ec9edf6e6e6ac2bf39b7fd3bef6750b901c285cfb`;
- reviewed VBA SHA-256
  `3aecc037c27e9845a1fa94f8f310703d9e59937f6618adcbefcb9c84025ad9f0`;
- fixture suite ID
  `4ad3e52054e11ff47f9fd3cc927e32f5289f4e6e232a83bad6d39076020920ad`;
- pinned VBA audit runtime verified at
  `~/Library/Caches/GordenPPTIncremental/gorden-ppam-vba-audit-runtime-v1/`;
- the one allowlisted install target is currently absent:
  `~/Library/Group Containers/UBF8T346G9.Office/User Content.localized/Add-Ins.localized/GordenIncrementalSafeAdapter.ppam`;
- the main PowerPoint process was not running during this audit. The unrelated
  signed PowerPoint widget extension was running and is not an open presentation.

## Official local capability evidence

The installed application's own files establish the mechanics needed by the
controller:

- `Contents/Info.plist` declares `.pptm` and `.ppam` (`Microsoft PowerPoint
  Add-In`) document types.
- `Contents/Resources/PowerPoint.sdef` exposes `save as addIn`, `register add
  in`, `run VB macro`, the `add in` properties `loaded`, `auto load`, and
  `registered`, and application `automation security`.
- The bundled VBA framework's Chinese resources expose `导入文件...`,
  `导出文件...`, `编译 <Project>`, `数字签名...`, and `关闭并返回到
  PowerPoint`.
- `AddinDialogDataSource.plist` exposes exact Add, Remove, Load, and Unload
  actions. The SDEF has no separate `unregister add in` command, so if setting
  `registered=false` leaves a disabled registration row, the supported fallback
  is exact manual UI removal followed by controller verification.

## Exact safe execution sequence

Set the fixed inputs:

```bash
SKILL_DIR="/Users/fangyuan/Documents/New project/skills/gorden-ppt-incremental"
PYTHON="/Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python"
PPAM_CLI="$SKILL_DIR/scripts/powerpoint_ppam_release.py"
FIXTURES="$SKILL_DIR/assets/powerpoint/fixtures-16.112.1"
EXPECTED_FP="2fb04307c3993daa0d307d86f2ff099b0e5ae301de7e584ded80b42fa7e164e9"
```

1. Reconfirm that PowerPoint has no presentation open. Do not let automation
   close a user document. Re-run the no-AppleEvent gate and require
   `status=ready_for_compile_preparation`, the exact fingerprint above,
   `signing_blocked=true`, and the exact install target still absent:

   ```bash
   PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$PPAM_CLI" static-plan \
     --expect-fingerprint "$EXPECTED_FP"
   ```

2. Create the controller-owned compile request:

   ```bash
   PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$PPAM_CLI" prepare-compile
   ```

   Retain the returned `request_path`, `compiler_presentation_path`,
   `source_path`, `exported_bas_path`, and `compiled_ppam_path`. They must all
   remain direct children of the generated private
   `GordenPPTIncremental/session-<32hex>/` directory.

3. Compile with the PowerPoint/VBE UI only:

   - Open PowerPoint with no other presentation and create one blank disposable
     presentation. Immediately Save As **PowerPoint Macro-Enabled Presentation
     (`.pptm`)** to the exact `compiler_presentation_path`.
   - Open `Tools > Macro > Visual Basic Editor`.
   - In VBE choose `File > Import File...` and import only the exact
     `source_path`. Do not paste or edit code.
   - Choose `Debug > Compile VBAProject`; any compiler error stops the run.
   - Choose `File > Export File...` and export that exact module to
     `exported_bas_path`. Do not replace this export with a filesystem copy;
     admission requires the VBE export bytes to equal the reviewed source hash.
   - Return to PowerPoint and Save As **PowerPoint Add-In (`.ppam`)** to the
     exact `compiled_ppam_path`.
   - Close only the disposable compiler presentation without any additional
     save. If macOS asks for file access, grant only the generated private
     session directory. Do not open a customer document and do not change any
     macro-security option.

4. Admit and audit the compiled artifact. This sends no AppleEvent. Require
   `status=admitted_evidence_only`, one VBA component, exactly the five public
   entry points, clean P-code/source agreement, no VBA stomping, and capture the
   returned `receipt_path` as `ARTIFACT_RECEIPT`:

   ```bash
   PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$PPAM_CLI" admit-artifact \
     --compile-request "<request_path>"
   ```

   A VBE line-ending/export rewrite will fail as
   `exported_source_hash_mismatch`; stop rather than weakening the check.

5. Set `EVIDENCE_ROOT` to the compile session's fixed child:

   ```bash
   EVIDENCE_ROOT="<session_dir>/.gorden-powerpoint-ppam-phase0-fixture"
   ```

6. Run the five operations in this order, reviewing each result before starting
   the next: `add_textbox`, `add_shape`, `add_picture`, `group`, `ungroup`.
   Generate a fresh lowercase 32-hex `action_id` for every command. The command
   shape is:

   ```bash
   PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$PPAM_CLI" operation \
     --artifact-receipt "$ARTIFACT_RECEIPT" \
     --fixtures "$FIXTURES" \
     --evidence-root "$EVIDENCE_ROOT" \
     --op <one-operation> \
     --action-id <fresh-32-lower-hex> \
     --authorized --safe-window
   ```

   Do **not** call the standalone `install` command first. `operation` already
   performs one complete install/register/load (with `auto_load=false`), fixed
   operation, snapshot/preview/output verification, disable/unregister, and
   quarantine cycle. Running all five therefore uses five separately bound
   ephemeral lifecycles.

   If an unsigned-macro prompt appears, only a one-time decision for this exact
   controller artifact is within scope. Do not select a global “enable all
   macros” option and do not modify Trust Center. If the current policy refuses
   the artifact, preserve the blocked evidence and stop.

7. For every operation require all of the following before continuing:

   - top-level `status=operation_evidence_passed`;
   - `rollback.status=quarantined_unregistered`;
   - exact fixture source identity unchanged;
   - the intended native delta, preview, and output receipt present;
   - `automation_security_unchanged=true` and
     `macro_security_preferences_unchanged=true` in the lifecycle receipts;
   - the allowlisted Add-Ins target absent and no unrelated add-in changed.

   On `ppam_manual_unregister_required`, keep PowerPoint document-free, open
   `Tools > PowerPoint Add-Ins`, select only the exact
   `GordenIncrementalSafeAdapter.ppam` row, unload/remove it, then rerun the
   fixed rollback command with the exact install receipt and matching action
   ID:

   ```bash
   PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$PPAM_CLI" rollback \
     --install-receipt "<exact-install-receipt>" \
     --action-id <matching-32-lower-hex> --safe-window
   ```

   After final verified rollback, quit PowerPoint normally only when it has no
   open presentation. The compiled PPAM and quarantine copies remain
   controller-owned evidence; they are not installed or auto-loaded.

## Signing and Trusted Publisher boundary

What is currently provable:

- `/usr/bin/security find-identity -v` and the code-signing policy both report
  `0 valid identities found`.
- A certificate named `localhost` exists, but it is not a valid private-key
  identity and cannot establish a VBA signing authority.
- PowerPoint exposes a VBA digital-signature UI, but no usable identity is
  available. The current artifact must therefore be treated as unsigned.
- The controller can prove that the PowerPoint `automation security` property
  and the allowlisted `com.microsoft.office` preference keys did not change
  during install/rollback. The current static snapshot found those allowlisted
  keys absent in user and managed/system locations.

What is not provable with the current implementation/Mac state:

- no Trusted Publisher chain or Trust Center publisher enrollment can be
  verified; all controller receipts deliberately retain
  `trust_center_verified=false`;
- package signature members are only reported as `present_unverified`, and
  `signature_verified` remains false even if such members exist;
- the five-operation result records process-network observation as unverified;
- nested-group and negative graph coverage is still incomplete;
- the fixed CLI does not freeze these five console results into an approved
  production functional manifest.

Consequently, even five native passes remain evidence-only. The current code
must keep `runtime_ready=false`, `functional_capabilities_verified=false`, and
`production_unlock_permitted=false`; no macro-security relaxation, ad-hoc
certificate, or manual trust enrollment should be used to change that result.

## Audit non-actions

This audit did not launch PowerPoint, create a compile session, edit code,
touch Office preferences or add-in registration, or access any customer file.
