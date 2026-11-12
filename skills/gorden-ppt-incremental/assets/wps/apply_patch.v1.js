/* gorden fixed template: apply_patch.v1
 *
 * Only the typed allowlist validated by wps.py may reach this template.  This
 * deliberately fail-closed template never evaluates strings and remains
 * blocked until every action is mapped and verified on a disposable fixture.
 */
(function () {
  "use strict";
  var input = GORDEN_INPUT;
  if (!input || input.schema_version !== "wps_apply_patch_input.v1") {
    throw new Error("missing typed patch input");
  }
  if (!input.patch || input.patch.schema_version !== "ppt_patch.v1") {
    throw new Error("unsupported patch schema");
  }
  return {
    schema_version: "wps_apply_patch_result.v1",
    status: "blocked",
    candidate_sha256: input.candidate_sha256,
    output_path: null,
    applied_operations: 0,
    blockers: ["WPS mutation mappings are not fixture-verified"]
  };
}());
