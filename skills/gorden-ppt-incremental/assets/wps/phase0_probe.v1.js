/* gorden fixed template: phase0_probe.v1
 *
 * wppheadlessjscli must inject the typed request as `GORDEN_INPUT`.  No file is
 * opened by this probe. Its only purpose is to prove request/response framing
 * and correlation echo. It cannot prove any functional WPP capability.
 */
(function () {
  "use strict";
  var input = GORDEN_INPUT;
  if (!input || input.schema_version !== "wps_phase0_input.v1") {
    throw new Error("missing typed Phase 0 input");
  }
  return {
    schema_version: "wps_phase0_result.v1",
    probe_nonce: input.probe_nonce,
    host: "wpp"
  };
}());
