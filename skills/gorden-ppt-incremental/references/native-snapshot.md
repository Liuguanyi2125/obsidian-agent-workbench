# `native_snapshot.v1` contract

Both host adapters must emit the same nested public fields before a snapshot may
use `status: passed`. Host-only data belongs under `host_extensions`; values
there are diagnostic and are not compared across hosts.

## Summary

```json
{
  "schema_version": "native_snapshot.v1",
  "host": "wps",
  "status": "passed",
  "pptx_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "host_version": "12.1.26050",
  "capability_fingerprint": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "unsupported_critical": [],
  "slides": [
    {
      "page": 1,
      "width_emu": 12192000,
      "height_emu": 6858000,
      "shapes": [
        {
          "name": "gdn_title",
          "shape_type": 17,
          "geometry": {
            "x_emu": 635000,
            "y_emu": 317500,
            "width_emu": 5080000,
            "height_emu": 762000,
            "rotation_deg": 0
          },
          "visible": true,
          "z_order": 1,
          "text": {
            "content": "Title",
            "runs": [{
              "text": "Title",
              "font_family": "Aptos",
              "font_size_pt": 24,
              "bold": false,
              "italic": false,
              "color_rgb": [0, 0, 0]
            }],
            "uniform_font": {
              "family": "Aptos",
              "size_pt": 24,
              "bold": false,
              "italic": false
            }
          },
          "fill": {
            "visible": true,
            "type": 1,
            "color_rgb": [255, 255, 255],
            "transparency_percent": 0
          },
          "line": {
            "color_rgb": [0, 0, 0],
            "transparency_percent": 0,
            "weight_pt": 1
          },
          "picture": {"crop_points": "not_applicable"},
          "media": {
            "type": "not_applicable",
            "file_name": "not_applicable",
            "linked": "not_applicable",
            "embedded": "not_applicable"
          },
          "group": {
            "is_child": false,
            "parent": "not_applicable",
            "children_count": "not_applicable"
          },
          "fingerprint": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
        }
      ]
    }
  ],
  "unsupported_fields": []
}
```

Every passed snapshot requires unique non-empty shape names per slide, a
SHA-256 structural fingerprint, nested geometry in EMU, rotation in degrees,
visibility, z-order, text content and character runs, uniform-font evidence,
fill, line, picture crop, media, and group objects. A non-text shape uses
`content`, `runs`, and `uniform_font` values of `not_applicable`; it does not omit
the `text` object. Expected pages come from the candidate PPTX OOXML
`slide_count/pages`, not from the subset of legacy ledgers. The host-native
details file is JSONL: one `record_type: "slide"` line followed by one
`record_type: "shape"` line per object; it is not a JSON array and every line
must parse independently.

For a passed shape, critical objects are required and typed rather than merely
present:

- `shape_type` is an integer. `fill.visible` is boolean; `fill.type` is a
  canonical numeric or non-empty enum token; `fill.color_rgb` is RGB or
  `not_applicable`; and `fill.transparency_percent` is numeric in `0..100`.
- `line.color_rgb` is RGB or `not_applicable`, transparency is numeric in
  `0..100`, and `weight_pt` is a non-negative number.
- `media.type` is a canonical numeric or non-empty enum token,
  `media.file_name` is a string, `linked` is `false` or `not_applicable`, and
  `embedded` is boolean or `not_applicable`. Externally linked media cannot
  pass. For shape type `16`, type and file name must be applicable; for every
  other shape type, all four media values must be `not_applicable`.
- `group.is_child` is boolean. `group.parent` is `not_applicable` for a
  top-level shape and a non-empty stable parent-group name for a child.
  `children_count` is a non-negative integer for group shape type `6` and
  `not_applicable` for every other shape.

Group fields also form a slide-level referential-integrity gate. Every child
parent name must resolve to a unique shape on the same slide whose
`shape_type` is `6`; self-parenting and parent cycles are invalid. For each
group, `children_count` must equal the number of shapes that directly name it
as parent. Syntactically typed but dangling or inconsistent group metadata
cannot pass.

For text shapes, concatenate `runs[].text` in array order. The result must equal
`text.content` byte for byte; a populated content string cannot use an empty or
unsupported run list. Every run color must be real RGB rather than
`not_applicable`. JSON Schema documents the reconstruction invariant, while the
runtime validator enforces the cross-field equality.

Picture shape types `11` and `13` must provide exactly one normalized
`picture.crop_fraction` object with `left`, `top`, `right`, and `bottom` numeric
edges. `crop_points` on a real picture is not equivalent evidence and fails
closed with `native_snapshot_crop_not_normalized`; it cannot prove the required
0.5-percentage-point comparison. A non-picture shape still carries exactly one
crop representation, whose value is `not_applicable`.

Top-level status uses `passed`, `blocked`, or `unsupported`. A passed snapshot
may contain `not_applicable`, but no critical value may be `unsupported`,
`unknown`, or `pending`. `unsupported_critical` and the compatibility alias
`critical_unsupported` list critical failures; never convert either to passed.
The current WPS template deliberately returns a sparse blocked snapshot. It is
not a conforming passed snapshot and cannot enter the cross-host gate. The
PowerPoint normalized-crop producer and full group-graph producer have each
passed a live disposable Phase 0 fixture, including exact normalized edges,
stable parent/child names, direct child count, z-order, text runs, geometry,
cleanup, and source-closure checks. Those focused observations do not replace
the remaining PPAM and complete functional-suite manifest, so production still
fails closed. Do not infer fractions or fabricate parent names merely to make a
gate pass.

## Dual-host gate

Validate byte-identical copies of one candidate independently. Opening or implicit host saving may alter only disposable validation copies. The candidate path and hash remain unchanged.

Required tolerances:

- Geometry difference: at most 0.5 pt.
- Rotation difference: at most 0.01 degree.
- Picture-crop difference: normalized edge delta at most the fixed `0.005`
  fraction (0.5 percentage points). No host-specific or geometry-scaled crop
  tolerance is permitted for a passed real picture.
- Slide coverage, unique shape names, object count, shape type, visibility,
  z-order, fill, line, media, and group: exact.
- Text content is exact. Adjacent runs with identical style may normalize before
  exact comparison.
- Font aliases may normalize only through an explicit mapping; missing fonts remain failures.

Run Gorden visual comparison separately on each host preview. Cross-host similarity alone does not replace either source-to-preview comparison or user acceptance.
