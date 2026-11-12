"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

if (process.argv.length !== 5) {
  throw new Error("usage: node wps_addin_fake_host.js MAIN REQUEST SCENARIO");
}

const mainPath = path.resolve(process.argv[2]);
const requestPath = path.resolve(process.argv[3]);
const scenario = process.argv[4];
const payloadRoot = path.dirname(path.dirname(mainPath));
let responsePath = null;
let fixturePath = null;
const request = JSON.parse(fs.readFileSync(requestPath, "utf8"));
const originalResponse = "foreign response bytes";

if (scenario === "bad_correlation") {
  request.session_token = "f".repeat(64);
}

let writes = 0;
let writeCalls = 0;
let existsCalls = 0;
let readCalls = 0;
let legacyFileCalls = 0;
let legacyTwoArgumentWriteCalls = 0;
let responseText = scenario === "preexisting_response" ? originalResponse : null;
let ticks = 0;
let taskPaneCalls = 0;
let forbiddenCalls = 0;
const presentation = { FullName: "", Slides: { Count: 0 }, PageSetup: {} };
let presentationCount = scenario === "unexpected_document" ? 2 : 1;
if (scenario === "poll_then_ready") {
  presentation.FullName = "/wrong.pptx";
  presentationCount = 0;
}

const fileSystem = {
  Exists(filePath) {
    existsCalls += 1;
    if (arguments.length !== 1) {
      throw new Error("Exists must receive exactly one full path");
    }
    if (scenario === "exists_unexpected") {
      return "true";
    }
    if (filePath === context.__GORDEN_WPS_ADDIN_SESSION__.request_path) {
      return true;
    }
    if (filePath === responsePath) {
      return responseText !== null;
    }
    throw new Error("existence check escaped the bound mailbox paths");
  },
  readFileString(filePath) {
    readCalls += 1;
    if (arguments.length !== 1) {
      throw new Error("readFileString must receive exactly one full path");
    }
    if (filePath === context.__GORDEN_WPS_ADDIN_SESSION__.request_path) {
      return scenario === "read_false" ? false : JSON.stringify(request);
    }
    if (filePath === responsePath && responseText !== null) {
      return scenario === "readback_mismatch" && writes > 0
        ? responseText + "tampered"
        : responseText;
    }
    throw new Error("string read escaped the bound existing mailbox paths");
  },
  writeFileString(filePath, text) {
    writeCalls += 1;
    if (arguments.length !== 2 || typeof text !== "string") {
      throw new Error("writeFileString must receive exactly one full path and string data");
    }
    if (filePath !== responsePath) {
      throw new Error("write escaped the bound response path");
    }
    if (scenario === "write_false") {
      return false;
    }
    if (scenario === "write_unexpected") {
      return undefined;
    }
    writes += 1;
    responseText = text;
    return true;
  },
  ReadFileAsArrayBuffer() {
    legacyFileCalls += 1;
    throw new Error("ReadFileAsArrayBuffer is forbidden by the documented mailbox contract");
  },
  WriteFile(filePath) {
    legacyFileCalls += 1;
    if (arguments.length !== 1) {
      legacyTwoArgumentWriteCalls += 1;
    }
    void filePath;
    throw new Error("WriteFile create-file API is forbidden by the string mailbox contract");
  }
};

const presentations = {};
Object.defineProperty(presentations, "Count", {
  get() { return presentationCount; }
});
const application = {
  Name: "WPS Presentation",
  ActivePresentation: presentation,
  Presentations: presentations,
  FileSystem: fileSystem,
  CreateTaskPane() {
    taskPaneCalls += 1;
    throw new Error("the ribbon-only bridge must not create a task pane");
  }
};
if (scenario === "missing_apis") {
  delete application.FileSystem;
} else if (scenario === "missing_exists") {
  delete application.FileSystem.Exists;
} else if (scenario === "missing_read") {
  delete application.FileSystem.readFileString;
} else if (scenario === "missing_write") {
  delete application.FileSystem.writeFileString;
}

const nativeDate = Date;
const fakeDate = {
  parse: nativeDate.parse,
  now() {
    if (scenario === "expired") {
      return nativeDate.parse(request.expires_at) + 1;
    }
    return nativeDate.now();
  }
};
const context = {
  console,
  Date: fakeDate,
  JSON,
  Object,
  Array,
  String,
  Number,
  Math,
  RegExp,
  Error,
  isFinite,
  TextEncoder,
  TextDecoder,
  Application: application,
  wps: { Application: application },
  location: { href: "file://" + path.join(payloadRoot, "index.html"), protocol: "file:" },
  setTimeout(callback) {
    ticks += 1;
    if (scenario === "poll_then_ready" && ticks === 2) {
      presentation.FullName = fixturePath;
      presentationCount = 1;
    }
    callback();
  },
  fetch() { forbiddenCalls += 1; throw new Error("network forbidden"); },
  XMLHttpRequest: function () { forbiddenCalls += 1; throw new Error("network forbidden"); },
  WebSocket: function () { forbiddenCalls += 1; throw new Error("network forbidden"); },
  EventSource: function () { forbiddenCalls += 1; throw new Error("network forbidden"); }
};
context.window = context;
context.globalThis = context;
vm.createContext(context, { name: "gorden-wps-fake-host" });

let thrown = null;
try {
  vm.runInContext(fs.readFileSync(mainPath, "utf8"), context, {
    filename: "js/main.js",
    timeout: 2000
  });
  responsePath = context.__GORDEN_WPS_ADDIN_SESSION__.response_path;
  fixturePath = context.__GORDEN_WPS_ADDIN_SESSION__.fixture_path;
  presentation.FullName = fixturePath;
  if (scenario === "poll_then_ready") {
    presentation.FullName = "/wrong.pptx";
  }
  if (typeof context.OnAddInLoad !== "function") {
    throw new Error("global OnAddInLoad is missing");
  }
  if (typeof context.GetVisible !== "function" || typeof context.OnAction !== "function") {
    throw new Error("plain global ribbon callback is missing");
  }
  context.OnAddInLoad({ Invalidate() {} });
  if (["happy", "poll_then_ready"].includes(scenario)) {
    context.OnAddInLoad({ Invalidate() {} });
  }
} catch (error) {
  thrown = String(error && error.message ? error.message : error);
}

let response = null;
if (responseText !== null && responseText !== originalResponse) {
  response = JSON.parse(responseText);
}
process.stdout.write(JSON.stringify({
  scenario,
  thrown,
  writes,
  response,
  response_text: responseText,
  ticks,
  task_pane_calls: taskPaneCalls,
  forbidden_calls: forbiddenCalls,
  legacy_file_calls: legacyFileCalls,
  legacy_two_argument_write_calls: legacyTwoArgumentWriteCalls,
  exists_calls: existsCalls,
  read_calls: readCalls,
  write_calls: writeCalls,
  callback_types: {
    OnAddInLoad: typeof context.OnAddInLoad,
    GetVisible: typeof context.GetVisible,
    OnAction: typeof context.OnAction
  }
}) + "\n");
