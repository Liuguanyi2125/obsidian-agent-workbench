/*__GORDEN_SESSION_CONFIG__*/
(function () {
  "use strict";

  var BACKEND_ID = "gorden.wps.taskpane-filemailbox.v1";
  var CONFIG_SCHEMA = "gorden.wps.addin.session-config.v1";
  var REQUEST_SCHEMA = "gorden.wps.addin.request.v1";
  var RESULT_SCHEMA = "gorden.wps.addin.result.v1";
  var MAX_REQUEST_BYTES = 1048576;
  var MAX_RESULT_BYTES = 1048576;
  var POLL_INTERVAL_MS = 100;
  var started = false;
  var responseWritten = false;

  function own(value, key) {
    return Object.prototype.hasOwnProperty.call(value, key);
  }

  function exactKeys(value, expected, context) {
    if (!value || typeof value !== "object" || Array.isArray(value)) {
      throw new Error(context + " must be an object");
    }
    var keys = Object.keys(value).sort();
    var wanted = expected.slice().sort();
    if (keys.length !== wanted.length) {
      throw new Error(context + " key count mismatch");
    }
    for (var index = 0; index < keys.length; index += 1) {
      if (keys[index] !== wanted[index]) {
        throw new Error(context + " keys mismatch");
      }
    }
  }

  function isLowerHex64(value) {
    return typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
  }

  function isUuid(value) {
    return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(value);
  }

  function sameText(left, right) {
    if (typeof left !== "string" || typeof right !== "string" || left.length !== right.length) {
      return false;
    }
    var difference = 0;
    for (var index = 0; index < left.length; index += 1) {
      difference |= left.charCodeAt(index) ^ right.charCodeAt(index);
    }
    return difference === 0;
  }

  function rootApplication() {
    var app = window.Application || window.wps;
    if (!app || !app.FileSystem) {
      throw new Error("WPS Add-in FileSystem is unavailable");
    }
    return app;
  }

  function hostApplication() {
    var app = window.wps && window.wps.Application ? window.wps.Application : window.Application;
    if (!app) {
      throw new Error("WPP Application is unavailable");
    }
    return app;
  }

  function pathWithin(path, root, suffix) {
    return typeof path === "string" && typeof root === "string" &&
      path.indexOf(root + "/") === 0 && path.substring(path.length - suffix.length) === suffix &&
      path.indexOf("..") < 0 && path.indexOf("\\") < 0;
  }

  function validateConfig(config) {
    exactKeys(config, [
      "schema_version", "backend_id", "session_id", "session_token", "expires_at",
      "payload_root", "request_path", "response_path", "fixture_path", "output_path", "preview_path"
    ], "session config");
    if (config.schema_version !== CONFIG_SCHEMA || config.backend_id !== BACKEND_ID) {
      throw new Error("session config identity mismatch");
    }
    if (!isUuid(config.session_id) || !isLowerHex64(config.session_token)) {
      throw new Error("session config correlation is invalid");
    }
    if (typeof config.expires_at !== "string" || !/Z$/.test(config.expires_at) || !isFinite(Date.parse(config.expires_at))) {
      throw new Error("session config expiration is invalid");
    }
    if (Date.now() >= Date.parse(config.expires_at)) {
      throw new Error("session config expired");
    }
    if (typeof config.payload_root !== "string" || config.payload_root.length < 20 || config.payload_root.indexOf("..") >= 0) {
      throw new Error("session payload root is invalid");
    }
    var paths = [
      [config.request_path, "mailbox/request.v1.json"],
      [config.response_path, "mailbox/response.v1.json"],
      [config.fixture_path, "mailbox/fixture.pptx"],
      [config.output_path, "mailbox/output.pptx"],
      [config.preview_path, "mailbox/preview.pdf"]
    ];
    for (var index = 0; index < paths.length; index += 1) {
      if (!pathWithin(paths[index][0], config.payload_root, paths[index][1])) {
        throw new Error("session config contains a path outside its fixed payload");
      }
    }
    return config;
  }

  function readUtf8(path) {
    var buffer = rootApplication().FileSystem.ReadFileAsArrayBuffer(path);
    if (buffer === undefined || buffer === null) {
      throw new Error("fixed request file is unavailable");
    }
    if (buffer.byteLength <= 0 || buffer.byteLength > MAX_REQUEST_BYTES) {
      throw new Error("fixed request file size is invalid");
    }
    return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
  }

  function writeUtf8(path, text) {
    if (responseWritten) {
      throw new Error("response_already_written");
    }
    try {
      var existing = rootApplication().FileSystem.ReadFileAsArrayBuffer(path);
      if (existing !== undefined && existing !== null) {
        throw new Error("response_path_already_exists");
      }
    } catch (error) {
      if (String(error && error.message ? error.message : error) === "response_path_already_exists") {
        throw error;
      }
      if (!error || (error.code !== "ENOENT" && error.number !== 2)) {
        throw new Error("response_path_absence_not_proven");
      }
    }
    var bytes = new TextEncoder().encode(text);
    if (bytes.byteLength <= 0 || bytes.byteLength > MAX_RESULT_BYTES) {
      throw new Error("fixed result file size is invalid");
    }
    var written = rootApplication().FileSystem.WriteFile(path, text);
    if (written === false) {
      throw new Error("WPS rejected the fixed result write");
    }
    responseWritten = true;
  }

  function validatePages(pages) {
    if (pages === null) {
      return null;
    }
    if (!Array.isArray(pages) || pages.length < 1 || pages.length > 500) {
      throw new Error("pages must be a bounded array or null");
    }
    var seen = {};
    var normalized = [];
    for (var index = 0; index < pages.length; index += 1) {
      var page = pages[index];
      if (typeof page !== "number" || page % 1 !== 0 || page < 1 || own(seen, String(page))) {
        throw new Error("pages must contain unique positive integers");
      }
      seen[String(page)] = true;
      normalized.push(page);
    }
    return normalized;
  }

  function validateRequest(request, config) {
    exactKeys(request, [
      "schema_version", "backend_id", "session_id", "session_token", "request_id",
      "expires_at", "operation", "candidate_sha256", "payload"
    ], "request");
    if (request.schema_version !== REQUEST_SCHEMA || request.backend_id !== BACKEND_ID ||
        request.session_id !== config.session_id || !sameText(request.session_token, config.session_token) ||
        request.expires_at !== config.expires_at || !isUuid(request.request_id) || !isLowerHex64(request.candidate_sha256)) {
      throw new Error("request identity or binding mismatch");
    }
    if (Date.now() >= Date.parse(request.expires_at)) {
      throw new Error("request expired");
    }
    if (["probe", "snapshot", "preview", "apply_patch"].indexOf(request.operation) < 0) {
      throw new Error("request operation is not allowlisted");
    }
    if (request.operation === "probe") {
      exactKeys(request.payload, ["probe_nonce"], "probe payload");
      if (!isLowerHex64(request.payload.probe_nonce)) {
        throw new Error("probe nonce is invalid");
      }
    } else if (request.operation === "snapshot" || request.operation === "preview") {
      exactKeys(request.payload, ["pages"], request.operation + " payload");
      validatePages(request.payload.pages);
    } else {
      exactKeys(request.payload, ["patch"], "apply_patch payload");
      if (!request.payload.patch || request.payload.patch.schema_version !== "ppt_patch.v1" || !Array.isArray(request.payload.patch.operations)) {
        throw new Error("typed patch is invalid");
      }
    }
    return request;
  }

  function activeFixture(config) {
    var application = hostApplication();
    var presentations = application.Presentations;
    var count = Number(safeValue(function () { return presentations.Count; }, -1));
    if (count > 1) {
      var multiple = new Error("more than one presentation is open");
      multiple.code = "unexpected_user_document_present";
      throw multiple;
    }
    if (count === 0) {
      var missing = new Error("the exact disposable fixture is not the sole open presentation");
      missing.code = "exact_fixture_not_ready";
      throw missing;
    }
    if (count !== 1) {
      var unknownCount = new Error("presentation collection state is unknown");
      unknownCount.code = "unexpected_user_document_present";
      throw unknownCount;
    }
    var presentation = application.ActivePresentation;
    if (!presentation) {
      var inactive = new Error("no active disposable fixture presentation");
      inactive.code = "unexpected_user_document_present";
      throw inactive;
    }
    var fullName = "";
    try {
      fullName = String(presentation.FullName || "");
    } catch (error) {
      fullName = "";
    }
    if (!fullName || fullName !== config.fixture_path) {
      var wrong = new Error("active presentation is not the exact controller-owned fixture copy");
      wrong.code = "unexpected_user_document_present";
      throw wrong;
    }
    return presentation;
  }

  function safeValue(read, fallback) {
    try {
      var value = read();
      return value === undefined || value === null ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function readShape(shape, index) {
    var text = safeValue(function () {
      return String(shape.TextFrame.TextRange.Text || "");
    }, "unsupported");
    var fontName = safeValue(function () {
      return String(shape.TextFrame.TextRange.Font.Name || "");
    }, "unsupported");
    var fontSize = safeValue(function () {
      return Number(shape.TextFrame.TextRange.Font.Size);
    }, "unsupported");
    var cropPoints = {
      left: safeValue(function () { return Number(shape.PictureFormat.CropLeft); }, "unsupported"),
      top: safeValue(function () { return Number(shape.PictureFormat.CropTop); }, "unsupported"),
      right: safeValue(function () { return Number(shape.PictureFormat.CropRight); }, "unsupported"),
      bottom: safeValue(function () { return Number(shape.PictureFormat.CropBottom); }, "unsupported")
    };
    return {
      name: String(safeValue(function () { return shape.Name; }, "")),
      shape_type: Number(safeValue(function () { return shape.Type; }, -1)),
      geometry: {
        x_emu: Math.round(Number(shape.Left) * 12700),
        y_emu: Math.round(Number(shape.Top) * 12700),
        width_emu: Math.round(Number(shape.Width) * 12700),
        height_emu: Math.round(Number(shape.Height) * 12700),
        rotation_deg: Number(safeValue(function () { return shape.Rotation; }, 0))
      },
      visible: safeValue(function () { return Number(shape.Visible) !== 0; }, "unsupported"),
      z_order: Number(safeValue(function () { return shape.ZOrderPosition; }, index)),
      text: { content: text, uniform_font: { name: fontName, size_pt: fontSize }, runs: "unsupported" },
      fill: {
        visible: safeValue(function () { return Number(shape.Fill.Visible) !== 0; }, "unsupported"),
        type: safeValue(function () { return Number(shape.Fill.Type); }, "unsupported"),
        rgb: safeValue(function () { return Number(shape.Fill.ForeColor.RGB); }, "unsupported"),
        transparency_percent: safeValue(function () { return Number(shape.Fill.Transparency); }, "unsupported")
      },
      line: {
        rgb: safeValue(function () { return Number(shape.Line.ForeColor.RGB); }, "unsupported"),
        transparency_percent: safeValue(function () { return Number(shape.Line.Transparency); }, "unsupported"),
        weight_pt: safeValue(function () { return Number(shape.Line.Weight); }, "unsupported")
      },
      picture: { crop_points_diagnostic_only: cropPoints, crop_fraction: "unsupported" },
      group: {
        parent_name: safeValue(function () { return String(shape.ParentGroup.Name); }, "unsupported"),
        children_count: safeValue(function () { return Number(shape.GroupItems.Count); }, "unsupported")
      },
      fingerprint: "unsupported",
      host_extensions: { shape_index: index }
    };
  }

  function snapshot(config, request) {
    var presentation = activeFixture(config);
    var selected = validatePages(request.payload.pages);
    var slides = [];
    for (var slideIndex = 1; slideIndex <= presentation.Slides.Count; slideIndex += 1) {
      if (selected && selected.indexOf(slideIndex) < 0) {
        continue;
      }
      var slide = presentation.Slides.Item(slideIndex);
      var shapes = [];
      for (var shapeIndex = 1; shapeIndex <= slide.Shapes.Count; shapeIndex += 1) {
        shapes.push(readShape(slide.Shapes.Item(shapeIndex), shapeIndex));
      }
      slides.push({
        page: slideIndex,
        width_emu: Math.round(Number(presentation.PageSetup.SlideWidth) * 12700),
        height_emu: Math.round(Number(presentation.PageSetup.SlideHeight) * 12700),
        shapes: shapes
      });
    }
    return {
      schema_version: "native_snapshot.v1",
      host: "wps",
      status: "blocked",
      pptx_sha256: request.candidate_sha256,
      slides: slides,
      critical_unsupported: ["text_runs", "picture_crop_fraction", "group_relationships", "stable_fingerprint"],
      diagnostic_methods: capabilityDiagnostics(presentation)
    };
  }

  function capabilityDiagnostics(presentation) {
    var firstSlide = safeValue(function () { return presentation.Slides.Item(1); }, null);
    var shapes = firstSlide ? firstSlide.Shapes : null;
    return {
      active_path: String(safeValue(function () { return presentation.FullName; }, "unsupported")),
      slide_count: safeValue(function () { return Number(presentation.Slides.Count); }, "unsupported"),
      page_width_pt: safeValue(function () { return Number(presentation.PageSetup.SlideWidth); }, "unsupported"),
      page_height_pt: safeValue(function () { return Number(presentation.PageSetup.SlideHeight); }, "unsupported"),
      preview_export_as_fixed_format: typeof presentation.ExportAsFixedFormat === "function",
      preview_save_as: typeof presentation.SaveAs === "function",
      save_copy_as: typeof presentation.SaveCopyAs === "function",
      add_textbox: !!shapes && typeof shapes.AddTextbox === "function",
      add_shape: !!shapes && typeof shapes.AddShape === "function",
      add_picture: !!shapes && typeof shapes.AddPicture === "function",
      group_range: !!shapes && typeof shapes.Range === "function",
      ungroup_shape: "requires_exact_selected_group_probe",
      set_text: "requires_exact_named_shape_probe",
      set_font: "requires_exact_named_shape_probe",
      set_fill_line: "requires_exact_named_shape_probe",
      set_geometry_rotation_visibility_z: "requires_exact_named_shape_probe",
      set_picture_crop: "requires_exact_picture_probe"
    };
  }

  function execute(config, request) {
    if (request.operation === "probe") {
      activeFixture(config);
      return {
        status: "passed",
        payload: {
          probe_nonce: request.payload.probe_nonce,
          host: "wpp",
          application_name: String(safeValue(function () { return hostApplication().Name; }, "")),
          location_protocol: String(window.location.protocol || "")
        },
        error: null
      };
    }
    if (request.operation === "snapshot") {
      return {
        status: "blocked",
        payload: snapshot(config, request),
        error: { code: "critical_properties_unverified", message: "Snapshot is diagnostic-only until the live fixture suite passes" }
      };
    }
    if (request.operation === "preview") {
      var previewPresentation = activeFixture(config);
      return {
        status: "blocked",
        payload: {
          diagnostic_only: true,
          intended_preview_path: config.preview_path,
          methods: capabilityDiagnostics(previewPresentation)
        },
        error: { code: "preview_export_method_unverified", message: "WPS preview export remains fail closed" }
      };
    }
    var mutationPresentation = activeFixture(config);
    return {
      status: "blocked",
      payload: {
        diagnostic_only: true,
        requested_operation_count: request.payload.patch.operations.length,
        requested_operation_names: request.payload.patch.operations.map(function (item) { return String(item.op || ""); }),
        intended_output_path: config.output_path,
        methods: capabilityDiagnostics(mutationPresentation)
      },
      error: { code: "mutation_primitives_unverified", message: "WPS mutation and SaveCopyAs semantics remain fail closed" }
    };
  }

  function responseFor(config, request, execution) {
    return {
      schema_version: RESULT_SCHEMA,
      backend_id: BACKEND_ID,
      session_id: config.session_id,
      session_token: config.session_token,
      request_id: request.request_id,
      operation: request.operation,
      candidate_sha256: request.candidate_sha256,
      status: execution.status,
      payload: execution.payload,
      error: execution.error
    };
  }

  function blockedExecution(code, message) {
    return {
      status: "error",
      payload: null,
      error: { code: code, message: message }
    };
  }

  function start() {
    if (started) {
      return true;
    }
    started = true;
    var config = validateConfig(window.__GORDEN_WPS_ADDIN_SESSION__);
    var request = validateRequest(JSON.parse(readUtf8(config.request_path)), config);
    function attemptExactFixture() {
      if (Date.now() >= Date.parse(request.expires_at)) {
        writeUtf8(config.response_path, JSON.stringify(responseFor(
          config,
          request,
          blockedExecution("exact_fixture_open_timeout", "exact disposable fixture was not active before expiry")
        )));
        return;
      }
      try {
        activeFixture(config);
      } catch (error) {
        if (error && error.code === "unexpected_user_document_present") {
          writeUtf8(config.response_path, JSON.stringify(responseFor(
            config,
            request,
            blockedExecution("unexpected_user_document_present", "a second or unknown presentation blocks the disposable operation")
          )));
          return;
        }
        window.setTimeout(attemptExactFixture, POLL_INTERVAL_MS);
        return;
      }
      var execution;
      try {
        execution = execute(config, request);
      } catch (error) {
        execution = blockedExecution(
          "fixed_operation_failed",
          String(error && error.message ? error.message : error)
        );
      }
      try {
        activeFixture(config);
      } catch (closureError) {
        execution = blockedExecution(
          "fixture_closure_guard_failed",
          "the exact disposable fixture stopped being the sole open presentation"
        );
      }
      writeUtf8(config.response_path, JSON.stringify(responseFor(config, request, execution)));
    }
    attemptExactFixture();
    return true;
  }

  window.GordenTemporaryBridge = Object.freeze({ start: start });
}());

function OnAddInLoad(ribbonUI) {
  "use strict";
  void ribbonUI;
  if (!window.GordenTemporaryBridge || typeof window.GordenTemporaryBridge.start !== "function") {
    throw new Error("fixed Gorden bridge is unavailable");
  }
  return window.GordenTemporaryBridge.start();
}

function GetVisible(control) {
  "use strict";
  void control;
  return false;
}

function OnAction(control) {
  "use strict";
  void control;
  return false;
}
