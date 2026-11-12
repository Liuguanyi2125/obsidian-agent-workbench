/* gorden fixed template: snapshot.v1
 * This template accepts only GORDEN_INPUT. It must not evaluate caller text.
 * WPP object-model extraction is enabled only after Phase 0 proves how this
 * host injects typed input and serializes the returned object.
 */
(function () {
  "use strict";
  var input = GORDEN_INPUT;
  if (!input || input.schema_version !== "wps_snapshot_input.v1") {
    throw new Error("missing typed snapshot input");
  }
  if (typeof Application === "undefined") {
    throw new Error("WPP Application object unavailable");
  }
  var presentation = Application.Presentations.Open(input.presentation_path, true, true, false);
  var slides = [];
  try {
    for (var slideIndex = 1; slideIndex <= presentation.Slides.Count; slideIndex += 1) {
      if (input.pages && input.pages.indexOf(slideIndex) < 0) { continue; }
      var slide = presentation.Slides.Item(slideIndex);
      var shapes = [];
      for (var shapeIndex = 1; shapeIndex <= slide.Shapes.Count; shapeIndex += 1) {
        var shape = slide.Shapes.Item(shapeIndex);
        shapes.push({
          name: shape.Name,
          shape_type: shape.Type,
          geometry: {
            x_emu: Math.round(shape.Left * 12700),
            y_emu: Math.round(shape.Top * 12700),
            width_emu: Math.round(shape.Width * 12700),
            height_emu: Math.round(shape.Height * 12700),
            rotation_deg: shape.Rotation
          },
          visible: "unsupported",
          z_order: shape.ZOrderPosition,
          text: { content: "unsupported", runs: "unsupported", uniform_font: "unsupported" },
          fill: { status: "unsupported" },
          line: { status: "unsupported" },
          picture: { status: "unsupported" },
          media: { status: "unsupported" },
          group: { status: "unsupported" },
          fingerprint: "unsupported",
          host_extensions: { shape_index: shapeIndex }
        });
      }
      slides.push({
        page: slideIndex,
        width_emu: Math.round(presentation.PageSetup.SlideWidth * 12700),
        height_emu: Math.round(presentation.PageSetup.SlideHeight * 12700),
        shapes: shapes
      });
    }
  } finally {
    presentation.Close();
  }
  return {
    schema_version: "native_snapshot.v1",
    host: "wps",
    status: "blocked",
    pptx_sha256: input.candidate_sha256,
    host_version: input.host_version,
    capability_fingerprint: input.capability_fingerprint,
    slides: slides,
    unsupported_fields: ["text_style", "picture_crop", "group_relationships"],
    critical_unsupported: ["text_style", "picture_crop", "group_relationships"],
    blockers: ["Phase 0 fixture mapping must prove all critical WPP properties before pass"]
  };
}());
