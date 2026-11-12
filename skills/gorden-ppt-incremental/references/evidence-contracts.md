# Evidence contracts

Use these contracts only after the first native-capture validation has written
host summaries, details JSONL, and previews. Every path must resolve beneath the
configured run/project roots, must not be a symlink, and must match its recorded
SHA-256.

Caller-supplied JSON is only intake. After schema, hash, preview, source-page,
and cross-host checks pass, the controller canonically serializes the two B9
reports and manifest into read-only content-addressed files under
`.gorden-incremental/evidence/b9/<sha256>.json`. Accepted user evidence is
similarly frozen under `evidence/acceptance/<sha256>.json`. State and passed host
results bind these managed copies; changing or deleting the original intake
file cannot silently change accepted evidence.

## Host B9 report

Create one `gorden.host_b9_report.v1` JSON file per host. It binds the exact
candidate and the exact native preview that was visually compared to the source.

```json
{
  "schema_version": "gorden.host_b9_report.v1",
  "host": "wps",
  "status": "passed",
  "candidate_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "preview_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "checks": {
    "source_to_preview": "passed",
    "text": "passed",
    "crop": "passed",
    "layout": "passed"
  },
  "reference_artifacts": [
    {
      "path": "/absolute/path/to/source_pages/page-01.png",
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    }
  ]
}
```

Report `status` and all four checks must be `passed`; the checks must exactly
match the host record in the dual-host manifest. `reference_artifacts` must
contain exact `{path, sha256}` bindings only. The controller does not trust a
report-declared role: it looks up each path in the pre-existing input cache. For
every authoritative candidate page, each host report must include a cached
artifact whose role is `source` and whose page is that page. Cached
`background` and `frame` artifacts may be included only as additional context;
they never satisfy source-page coverage. WPS and PowerPoint reports may use
different paths for byte-identical references, but their complete sets of
reference SHA-256 values must be identical. The controller persists and
rehashes every binding during later inspect/readiness, user acceptance, and
final-merge permission checks.

## Dual-host B9 manifest

Create one `gorden.dual_host_b9.v1` manifest containing both independent host
records. Each record must bind the exact path and SHA-256 already recorded by
the controller's first native-capture pass; a caller-supplied replacement render
is rejected even if it depicts the same candidate. Each record also binds its
comparison report, reviewer identity, and four required checks. The WPS record
cannot reuse the PowerPoint report or preview, and vice versa.

```json
{
  "schema_version": "gorden.dual_host_b9.v1",
  "candidate_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "hosts": {
    "wps": {
      "host": "wps",
      "status": "passed",
      "candidate_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "preview_path": "/absolute/path/to/wps-preview.pdf",
      "preview_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "comparison_report_path": "/absolute/path/to/wps-b9.json",
      "comparison_report_sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "reviewer": {"kind": "gpt_visual", "id": "review-run-id"},
      "checks": {
        "source_to_preview": "passed",
        "text": "passed",
        "crop": "passed",
        "layout": "passed"
      }
    },
    "powerpoint": {
      "host": "powerpoint",
      "status": "passed",
      "candidate_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "preview_path": "/absolute/path/to/powerpoint-preview.pdf",
      "preview_sha256": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
      "comparison_report_path": "/absolute/path/to/powerpoint-b9.json",
      "comparison_report_sha256": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
      "reviewer": {"kind": "human_visual", "id": "review-reference"},
      "checks": {
        "source_to_preview": "passed",
        "text": "passed",
        "crop": "passed",
        "layout": "passed"
      }
    }
  }
}
```

Reviewer kind is one of `gpt_visual`, `human_visual`, or `gorden_visual_qa`.
Reviewer IDs must be non-empty stable references, not self-declared host output.
After this manifest and both reports pass, the original paths are replaced in
runtime/state evidence by their managed content-addressed B9 copies.

## User acceptance

Only record a direct user message that unambiguously accepts the exact candidate
and authorizes entry into final merge. The statement must be declarative, not a
question, and must contain `可以进入最终合并`, `允许进入最终合并`, or
`同意进入最终合并`. Generic approval such as `没问题`, or `可以合并吗？`, is
not sufficient.

```json
{
  "schema_version": "gorden.user_acceptance.v1",
  "candidate_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "accepted": true,
  "actor": "user",
  "recorded_from": "direct_user_message",
  "source_reference": "task-message-reference",
  "user_statement": "我确认验收通过，可以进入最终合并"
}
```

The controller re-inspects inputs, rehashes all native/B9 evidence, rechecks both
host capability fingerprints and versions, requires explicit runtime/functional
readiness, and pins each host's functional-evidence SHA-256/schema/suite before accepting this
record. Success sets B9a/B9b and `allowed_for_final_merge=true`; it does not
perform a merge or delivery. Before state commit, this JSON is reread and
compared with the validated value, then frozen under the managed acceptance
evidence directory; `state.user_acceptance.evidence.path` points to that frozen
copy.

## Controller-owned results

`gorden.host_result.v1` represents a normalized blocked result; passed adapter
results retain their host adapter schema version but must satisfy the same
host/hash/capability/functional-evidence/snapshot/preview/B9 bindings. Every
passed adapter result and its nested snapshot must natively attest the exact
approved backend id, Office version, capability fingerprint, runtime booleans,
and functional-evidence SHA-256/schema/suite captured by that operation. The
controller verifies these values before and after execution and never injects a
missing producer binding. The cross-host summary uses
`gorden.cross_host_compare.v1`, requires the same candidate hash, and passes only
when `mismatch_count` is zero.

When explicitly requested with repeated `--page-status`, the controller writes a
`gorden.legacy_acceptance.v1` block into each named legacy ledger, preserves
unknown fields, and sets B9a/B9b. The legacy file's top-level
`allowed_for_final_merge` is always written as `false`; exact-hash compatibility
permission is `gorden_incremental.allowed_for_final_merge=true` and is never
authority without the simultaneously accepted state. State also records
`user_acceptance.page_status_artifacts[]` with the exact path, normalized page,
and post-write SHA-256 (or an empty array when none were requested); later
`inspect`/`next` calls keep rehashing those bindings. No implicit ledger
selection or newest-mtime rewrite is allowed.

If candidate, gate, native, B9, control, capability, or acceptance closure is
later invalidated, state permission becomes false first. The controller then
revokes the nested legacy grant only when the file identity and SHA-256 still
equal the exact bytes written at acceptance. A compare-and-swap mismatch records
a blocked revocation and preserves the user's newer ledger bytes; it never
fails open because the top-level legacy boolean was already false.

Every explicit page-status target must normalize to one authoritative PPTX page.
The controller rejects a repeated path, two different files that claim the same
page, or a page outside the OOXML-derived range before committing any ledger.
Historical out-of-range ledgers are read-only errors and never become state pages.

Machine-readable definitions live under `references/schemas/`.
