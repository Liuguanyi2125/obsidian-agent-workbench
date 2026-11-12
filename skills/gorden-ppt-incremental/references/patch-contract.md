# `ppt_patch.v1` contract

The model may propose data only. Host adapters own all executable code and lifecycle operations.

## Required envelope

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

`write_host` is optional. `init` defaults it to WPS, but later commands use the
exact `state.write_host`, which may be PowerPoint. Each operation requires a
1-based `page`, an allowlisted `op`, and `expected_before_hash`. Existing objects
use a selector and a 64-character before hash. New objects use
`expected_before_hash: "absent"` plus a stable `name`. One patch contains at
most 200 operations and at most 512 KiB (524,288 bytes) of encoded JSON. The
controller and both host boundaries enforce the same byte ceiling before a host
can execute.

## Selectors

Resolve in this order:

1. OOXML non-visual shape ID.
2. Exact stable shape name.
3. Structural fingerprint over page, object type, normalized geometry, text hash, and media hash.

Reject zero or multiple matches. Never choose by nearest object or newest mtime.
PowerPoint Mac does not expose the OOXML shape ID through AppleScript, so an
OOXML-ID-only selector blocks on that host unless the reviewed PPAM adapter is
later enabled.

## Allowed operations

- `set_text`
- `set_font`
- `set_fill_color`
- `set_position`
- `set_size`
- `set_rotation`
- `set_visibility`
- `set_picture_crop`
- `set_transparency`
- `set_z_order`
- `group`
- `ungroup`
- `add_textbox`
- `add_shape`
- `add_picture`
- `delete`

Geometry inputs use points: `x_pt`, `y_pt`, `w_pt`, and `h_pt`. Width and height
must be positive; position values are bounded to -100000..100000 points.
`rotation_deg` is bounded to -36000..36000. `transparency` uses percent in
0..100. Picture crop edges are host crop distances in points, bounded to
-100000..100000. Colors accept `#RRGGBB`, `[r,g,b]`, or `{r,g,b}`.

`set_z_order.z_order` is one of `front`, `back`, `forward`, `backward`,
`front_of_text`, or `behind_text`. Added basic shapes are limited to
`rectangle`, `rounded_rectangle`, and `ellipse`. Added objects require all four
geometry fields. `style` accepts only font family/size, bold, italic, text/fill/
line color, and transparency. See `schemas/ppt_patch.v1.schema.json` for the
discriminated operation `oneOf` definitions.

Image paths must resolve beneath an explicitly configured asset root and name a
regular non-symlink PNG/JPEG no larger than 100 MiB. `delete` additionally
requires `target_kind` equal to `text_box`, `basic_shape`, or `picture`. The
authoring-time declaration is not authority: after resolving the stable selector,
each host must inspect the real object type and fail closed if it is outside the
allowlist or differs from `target_kind`. Delete and group operate only on
unambiguous stable selectors. PowerPoint add/group/ungroup still require a
separately reviewed PPAM, and current WPS mutation remains fixture-blocked.

Saving, closing, quitting, executing code, reading arbitrary files, writing arbitrary paths, network calls, clipboard access, and installing add-ins are not patch operations.

SVG is not an `add_picture` asset type. Existing PPTX packages are inspected
before mutation: SVG with scripts or event handlers, forbidden declarations,
invalid XML, external `href`/`src`/CSS URLs, or an oversized member is rejected.
Only inert, package-contained SVG may survive preflight; the controller never
relaxes this check because an Office host happens to render the file.
VML is inspected as XML too: script/event content, `javascript:`, invalid VML,
and any non-fragment `src` or `href` are rejected, including external image
references.

## Candidate lifecycle

Copy the base PPTX into a mode-0700 session directory, apply the patch, close the host-owned copy, run OOXML checks, and publish with exclusive-create semantics. The base name is:

```text
<source-stem>__gorden-YYYYMMDD-HHMMSS-<sha8>.pptx
```

If the same second/hash name exists, append `-NN`. Capture an externally saved
candidate with `-external` and, on collision, `-external-NN`. All variants use
exclusive creation and remain in the version chain.

The visible published file is `version_chain[].candidate_path`. Separately, the
controller creates a mode-0400 recovery snapshot at
`.gorden-incremental/versions/<sha256>.pptx` and records that immutable path as
`version_chain[].path`. `apply-patch` accepts only the exact current
`state.current_candidate.path`; selecting an earlier snapshot or visible
historical candidate is a hard error, never a rollback mechanism.

Never replace an existing path. Recheck source SHA-256 before publishing. A
failed operation leaves the source and prior candidates untouched. The exact
machine-readable contract is `schemas/ppt_patch.v1.schema.json`; Python and host
validators additionally enforce file containment, symlink, encoded-size, and
current-hash checks that JSON Schema cannot inspect. In particular, JSON Schema
can cap the operation array but cannot measure the serialized UTF-8 patch size;
the runtime's 524,288-byte check is authoritative.

All patch, PPTX, asset, adapter-output, and publication copies close read/copy
TOCTOU windows. The controller rejects symlinks, pins opened files and parent
directories, compares identity metadata, hashes the bytes actually read, uses
`O_EXCL`/no-follow destination creation, fsyncs, and revalidates the source and
copied package before publication. A name or hash checked only before opening is
not sufficient evidence.
