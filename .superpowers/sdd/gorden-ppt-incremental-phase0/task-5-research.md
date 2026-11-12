# Task 5 research — WPS Mac 12.x JS Add-in offline entry contract

Date: 2026-08-27 (Asia/Shanghai)  
Scope: read-only review of official WPS Open Platform documentation and the installed, signed WPS Mac application. WPS was not launched; its container was not read or modified.

## Decisive result

For the exact installed build **WPS Office Mac 12.1.26050 (26050)**, a directly staged offline payload should:

1. **Omit developer-supplied `index.html`.**
2. Put the sole bootstrap at **`js/main.js`**, not at payload-root `main.js`.
3. Put `ribbon.xml` at payload root and reference plain, globally resolvable callbacks, using the officially demonstrated exact spelling **`OnAddInLoad`**.
4. Define `globalThis.OnAddInLoad` (or an equivalent top-level `function OnAddInLoad`) synchronously in `js/main.js`; have it call an idempotent `startOnce` routine. Do not rely on the currently used dotted/case-different name `ribbon.OnAddinLoad`: no official source found proves dotted callback resolution, and JavaScript names are case-sensitive.
5. **Omit `manifest.xml` for this ribbon-only WPP bridge.** WPS documents `manifest.xml` for spreadsheet custom-function metadata; this bridge has no custom functions. Keeping a partial custom-function manifest adds an unneeded parser path.
6. Treat `jsaddinblockhost.ini` as opaque host-owned state. Its pathname exists in the signed binaries, but no official documentation found defines its schema, meaning, or lifecycle.

Recommended staged shape:

```text
<payload>/
  ribbon.xml
  js/
    main.js
  ...fixed data / task-pane resources if still required...
```

`js/main.js` should be a single fixed bundle, or must synchronously make every callback available before it returns. The installed loader-generated page contains only one script include, so asynchronous dependency injection would create a ribbon-callback race.

## Evidence

### 1. Exact installed Mac loader (strongest Mac-specific evidence)

Installed application:

- Path: `/Applications/WPS Office.app`
- Bundle ID: `com.kingsoft.wpsoffice.mac.global`
- Version/build: `12.1.26050` / `26050`
- Team ID: `2G98R5QYU5`
- `codesign --verify --deep --strict`: pass
- Loader binary: `/Applications/WPS Office.app/Contents/Frameworks/office6/kshell.framework/Versions/A/kshell`
- Loader SHA-256: `ad766a44076db9ec383cd9d413adfbcaac479403d1ebf0258519d99e6fac4bb4`

Adjacent constants under `KJSPluginLocal::LoadPlugin` in that signed binary include:

```text
/index.html
file:
/ribbon.xml
/manifest.xml
index.html
<!DOCTYPE html>
<html>
<meta charset='utf-8'>
<script type='text/javascript' src='js/main.js'></script>
</html>
```

This is the exact Mac-build distinction that the platform prose does not spell out: the local/offline loader's generated page references **`js/main.js`**. Because the Gorden diagnostic directly stages payload files rather than running `wpsjs build`, it must supply that packaged path itself.

The same signed binary contains `/jsaddons/jsaddinblockhost.ini` and `/jsaddons/authaddin.json`; `/Applications/WPS Office.app/Contents/Frameworks/office6/krt.framework/Versions/A/krt` also contains the blockhost pathname. These strings prove the files participate in host code paths, but do not define semantics.

### 2. Official entry-flow documentation

[WPS 加载项开发说明](https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/wps-integration-mode/wps-addin-development/wps-addin-development-instructions) says WPS creates and opens `index.html`, which loads `main.js`, and explicitly warns developers to avoid creating `index.html`. Short source excerpt: “自动创建index.html网页并打开”.

The same page says `ribbon.xml` is the custom-ribbon configuration and that ribbon parsing invokes interface functions after the page opens. This supports loading/defining callbacks in the generated-page bootstrap, not relying on a user-authored page.

Important scope boundary: that page's deployment support table lists Windows and Linux, not macOS. [加载项概述](https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/wps-integration-mode/wps-addin-development/addin-overview) likewise says the feature is adapted for “Windows/Linux”. Therefore the web documentation alone cannot certify Mac behavior; the exact signed Mac loader above supplies the build-specific path evidence. Recheck it after every WPS build change.

### 3. Official ribbon callback contract

[自定义功能区概述](https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/jsapi/addin-api/customize-ribbon/overview) demonstrates:

```xml
<customUI xmlns="http://schemas.microsoft.com/office/2006/01/customui" onLoad="OnAddInLoad">
```

It states that `onLoad` fires once when WPS loads the add-in and that `OnAddInLoad` is a developer-defined JavaScript initialization function.

[RibbonUI 对象](https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/jsapi/addin-api/customize-ribbon/ribbonui-object) demonstrates the matching global function and parameter:

```javascript
function OnAddInLoad(ribbonUI) {
    gRibbonUI = ribbonUI
}
```

No official WPS page found in the bounded search demonstrates an object-qualified callback such as `ribbon.OnAddinLoad`. The evidence-backed compatibility choice is therefore a plain global callback with exact spelling/casing. Apply the same rule to `getVisible` and `onAction` callbacks if retained.

### 4. `manifest.xml` is not part of the minimum ribbon-only contract

The general development page describes the add-in's minimum structure as `ribbon.xml` plus the JavaScript entry flow; it does not require a manifest for a normal ribbon add-in.

[WPS 加载项自定义函数](https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/wps-integration-mode/wps-addin-development/wps-addin-custome-function) documents `manifest.xml` specifically for custom-function URI/namespace metadata and says it can be unnecessary. Short source excerpt: “不需要functions.json和manifest.xml”. Its documented schema is:

```xml
<JsPlugin>
  <ApiVersion>1.0.0</ApiVersion>
  <Name>HelloEt</Name>
  <Dwscription>addon Description</Dwscription>
  <Functions>
    <Uri>/functions.json</Uri>
    <Namespace>HelloEt</Namespace>
  </Functions>
</JsPlugin>
```

The current Gorden file is only a partial variant and uses `<Description>`, while the official example spells `<Dwscription>`. Since Gorden does not register spreadsheet custom functions, omitting the file is safer than guessing at an irrelevant schema. Static strings in the Mac loader show it can parse `JsPlugin`, `ApiVersion`, and `Namespace`, but do not establish that a manifest is mandatory.

### 5. `jsaddinblockhost.ini` is undocumented

Bounded official-domain searches for exact `jsaddinblockhost.ini` and `authaddin.json` produced no WPS Open Platform documentation defining blockhost format or state transitions. The installed signed binaries expose only the pathname, not a supported contract.

Engineering consequence: snapshot its exact pre-session identity/bytes under the same lock as registration; after WPS is fully closed, restore only by compare-and-swap. If it was absent before and the exact session-created file is unchanged, removal can restore the baseline; otherwise preserve it and fail cleanup closed. Do not parse, synthesize, or edit fields based on inference.

## Required tests before another live diagnostic

1. A pure fake-host test must load the exact generated HTML contract (`js/main.js` only), then prove `globalThis.OnAddInLoad` exists and invoking it starts exactly once.
2. Assert the staged payload contains no `index.html`, contains `js/main.js`, and does not contain a partial `manifest.xml`.
3. Assert `ribbon.xml` uses exact plain callback names and that each is defined globally by the bootstrap.
4. Add absent/present/concurrent-change cases for byte-exact `jsaddinblockhost.ini` snapshot and CAS restoration.
5. Keep this as diagnostic evidence only. The official pages do not certify macOS support, and a static loader inspection is not a native functional pass.

## Read-only commands used

```bash
/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' '/Applications/WPS Office.app/Contents/Info.plist'
/usr/bin/codesign --verify --deep --strict '/Applications/WPS Office.app'
strings -a '/Applications/WPS Office.app/Contents/Frameworks/office6/kshell.framework/Versions/A/kshell'
/usr/bin/shasum -a 256 '/Applications/WPS Office.app/Contents/Frameworks/office6/kshell.framework/Versions/A/kshell'
```
