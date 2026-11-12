/* gorden fixed template: preview.v1
 * The result remains blocked until a fixture proves WPS's export method and
 * GUI equivalence.  The adapter will reject paths outside its 0700 session.
 */
(function () {
  "use strict";
  var input = GORDEN_INPUT;
  if (!input || input.schema_version !== "wps_preview_input.v1") {
    throw new Error("missing typed preview input");
  }
  if (typeof Application === "undefined") {
    throw new Error("WPP Application object unavailable");
  }
  return {
    schema_version: "wps_preview_result.v1",
    status: "blocked",
    candidate_sha256: input.candidate_sha256,
    preview_path: null,
    blockers: ["WPS preview export is not fixture-verified"]
  };
}());
