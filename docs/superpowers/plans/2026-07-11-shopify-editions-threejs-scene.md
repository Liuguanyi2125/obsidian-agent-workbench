# Shopify Editions Spring ’26 Three.js Persistent Scene Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the static Hero and 10 chapter covers with one persistent Three.js scene containing verified point clouds, GPU noise/morph shaders, real extruded ring text, and scroll-directed camera transitions while preserving all existing content and interactions.

**Architecture:** A build-time asset pipeline converts six captured Shopify `mdpc-2` files plus five deterministic procedural targets into local profile-specific `SPC1` assets. At runtime one fixed Canvas, one Renderer, one RAF, one `ParticleField`, one `RingText`, and one absolute-scroll `ScrollDirector` render all 11 states; the current static UI remains the complete fallback.

**Tech Stack:** React 19.2.0, Vite 6.4.2, Three.js 0.185.1, Node.js 24 `node:test`, Playwright 1.61.1, Python `fonttools[woff]==4.58.5`, PNGJS 7.0.0.

## Global Constraints

- Design source: `docs/superpowers/specs/2026-07-11-shopify-editions-threejs-scene-design.md`.
- Implementation root: `/Users/fangyuan/Documents/New project/outputs/shopify-editions-spring26-clone/site`.
- Keep exactly 11 ordered states: `hero`, `agentic`, `sidekick`, `online`, `retail`, `marketing`, `operations`, `shop-app`, `payments`, `finance`, `developer`.
- Keep all 219 articles, IDs, links, Search, Editions, menus, anchors, SectionNavigator, VideoModal, and the original `h1[aria-label="Everywhere"]` unchanged.
- Use one Canvas, one WebGL Renderer, and one active RAF. Do not add React Three Fiber or postprocessing.
- Desktop: 262,144 main points + 65,536 fog points, DPR at most 2, 42° FOV, full bevel/noise, no automatic quality reduction.
- Mobile: 65,536 main points, no fog layer, DPR 1–1.25, 48° FOV, at most 30 FPS, no bevel.
- Runtime must never request Shopify CDN WebGL assets. All point clouds and typeface data load from `/assets/three/`.
- `prefers-reduced-motion`, initialization failure, and context loss must show the current static Hero/Cover fallback without breaking content.
- Generated `.bin`, `.spc1`, preview PNG, manifest, and typeface files are reproducible local artifacts and are not committed to the parent knowledge repository.
- The parent repository intentionally ignores `outputs/`. Execution creates an isolated local Git repository inside the site root on branch `codex/threejs-rebuild`; do not force-add `outputs/` to the parent repository.

## Locked File Map

```text
site/
├─ .gitignore
├─ package.json
├─ package-lock.json
├─ playwright.config.mjs
├─ scripts/
│  ├─ prepare-three-assets.mjs
│  ├─ verify-three-assets.mjs
│  ├─ capture-three-qa.mjs
│  ├─ convert-national2-font.py
│  ├─ requirements-three-assets.txt
│  └─ lib/
│     ├─ decodeMdpc2.mjs
│     ├─ encodeSpc1.mjs
│     ├─ processPointCloud.mjs
│     ├─ generateProceduralTargets.mjs
│     └─ renderPointCloudPreview.mjs
├─ src/
│  ├─ App.jsx
│  ├─ editionStages.js
│  ├─ editionVisualTokens.js
│  ├─ hooks/useEditionsScrollTimeline.js
│  ├─ styles.css
│  └─ three/
│     ├─ browserShaderSources.js
│     ├─ EditionsThreeExperience.jsx
│     ├─ ParticleField.js
│     ├─ PointCloudAssetRegistry.js
│     ├─ RingText.js
│     ├─ ScrollDirector.js
│     ├─ createEditionsScene.js
│     ├─ createPerformanceProbe.js
│     ├─ parseSpc1.js
│     ├─ performanceProfiles.js
│     ├─ scenePresets.js
│     └─ shaders/
│        ├─ noise3d.glsl
│        ├─ particles.vert.glsl
│        └─ particles.frag.glsl
└─ tests/
   ├─ fixtures/buildMdpc2Fixture.mjs
   ├─ unit/*.test.mjs
   └─ e2e/three-experience.spec.mjs
```

---

### Task 1: Isolate the Site Repository and Lock Shared Runtime Contracts

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/.gitignore`
- Create: `outputs/shopify-editions-spring26-clone/site/src/editionStages.js`
- Create: `outputs/shopify-editions-spring26-clone/site/src/editionVisualTokens.js`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/performanceProfiles.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/editionStages.test.mjs`
- Modify: `outputs/shopify-editions-spring26-clone/site/package.json`
- Modify: `outputs/shopify-editions-spring26-clone/site/package-lock.json`

**Interfaces:**
- Produces: `EDITION_STAGES`, `CONTENT_STAGES`, `STAGE_PALETTES`, `resolvePerformanceProfile({viewportWidth, devicePixelRatio, webgl2})`.
- Consumed by: every subsequent asset, timeline, renderer, React, and test task.

- [ ] **Step 1: Create local ignore rules and capture the existing static clone as the nested repository baseline**

Create `.gitignore` with exactly:

```gitignore
node_modules/
dist/
.npm-cache/
.venv-three-assets/
playwright-report/
test-results/
qa-output/
.trash/
*.log
local-*.jpg
source-*.jpg
check-*.jpg
public/assets/three/
```

Run from the site root:

```bash
git init
git switch -c codex/threejs-rebuild
git add .gitignore AGENTS.md design-qa.md index.html package.json package-lock.json vite.config.mjs src scripts public
git commit -m "chore: capture static clone baseline"
```

Expected: a new local repository whose first commit contains the working static clone; the parent repository remains unchanged.

- [ ] **Step 2: Install exact runtime and QA dependencies**

Run:

```bash
npm install --save-exact three@0.185.1
npm install --save-dev --save-exact @playwright/test@1.61.1 pngjs@7.0.0
```

Set these scripts in `package.json`:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test:unit": "node --test tests/unit/*.test.mjs",
    "test:e2e": "playwright test",
    "test": "npm run test:unit"
  }
}
```

- [ ] **Step 3: Write the failing shared-contract test**

Create `tests/unit/editionStages.test.mjs`:

```js
import assert from "node:assert/strict";
import test from "node:test";
import { CONTENT_STAGES, EDITION_STAGES } from "../../src/editionStages.js";
import { STAGE_PALETTES } from "../../src/editionVisualTokens.js";
import { resolvePerformanceProfile } from "../../src/three/performanceProfiles.js";

test("locks the complete stage order", () => {
  assert.deepEqual(EDITION_STAGES.map(({ id }) => id), [
    "hero", "agentic", "sidekick", "online", "retail", "marketing",
    "operations", "shop-app", "payments", "finance", "developer",
  ]);
  assert.equal(CONTENT_STAGES.length, 10);
  assert.equal(CONTENT_STAGES[0].id, "agentic");
  assert.deepEqual(Object.keys(STAGE_PALETTES), EDITION_STAGES.map(({ id }) => id));
});

test("uses exact desktop and mobile budgets", () => {
  assert.deepEqual(resolvePerformanceProfile({
    viewportWidth: 940, devicePixelRatio: 3, webgl2: true,
  }), {
    id: "desktop", mainPointCount: 262144, fogPointCount: 65536,
    pixelRatio: 2, fpsCap: 60, noiseOctaves: 3, cameraFov: 42,
    curveSegments: 8, bevelEnabled: true,
  });
  assert.equal(resolvePerformanceProfile({
    viewportWidth: 939, devicePixelRatio: 3, webgl2: true,
  }).pixelRatio, 1.25);
  assert.equal(resolvePerformanceProfile({
    viewportWidth: 1200, devicePixelRatio: 2, webgl2: false,
  }), null);
});
```

- [ ] **Step 4: Run the test and confirm the RED state**

Run: `node --test tests/unit/editionStages.test.mjs`

Expected: FAIL with `ERR_MODULE_NOT_FOUND` for `src/editionStages.js`.

- [ ] **Step 5: Implement the shared stage and profile contracts**

Create `src/editionStages.js`:

```js
const labels = [
  ["hero", "Everywhere"], ["agentic", "Agentic"], ["sidekick", "Sidekick"],
  ["online", "Online"], ["retail", "Retail"], ["marketing", "Marketing"],
  ["operations", "Operations"], ["shop-app", "Shop app"],
  ["payments", "Payments"], ["finance", "Finance"], ["developer", "Developer"],
];

export const EDITION_STAGES = Object.freeze(
  labels.map(([id, label], index) => Object.freeze({ id, label, index })),
);
export const CONTENT_STAGES = Object.freeze(EDITION_STAGES.slice(1));
```

Create `src/three/performanceProfiles.js`:

```js
const DESKTOP = Object.freeze({
  id: "desktop", mainPointCount: 262144, fogPointCount: 65536,
  fpsCap: 60, noiseOctaves: 3, cameraFov: 42,
  curveSegments: 8, bevelEnabled: true,
});
const MOBILE = Object.freeze({
  id: "mobile", mainPointCount: 65536, fogPointCount: 0,
  fpsCap: 30, noiseOctaves: 1, cameraFov: 48,
  curveSegments: 3, bevelEnabled: false,
});

export function resolvePerformanceProfile({ viewportWidth, devicePixelRatio, webgl2 }) {
  if (!webgl2) return null;
  const base = viewportWidth >= 940 ? DESKTOP : MOBILE;
  const pixelRatio = base.id === "desktop"
    ? Math.min(devicePixelRatio || 1, 2)
    : Math.min(Math.max(devicePixelRatio || 1, 1), 1.25);
  return Object.freeze({ ...base, pixelRatio });
}
```

Create `src/editionVisualTokens.js` with the shared colors used by both the offline procedural generator and runtime presets:

```js
export const STAGE_PALETTES = Object.freeze({
  hero: ["#ffffff", "#4d4d4d"], agentic: ["#c4b8d8", "#2a2036"],
  sidekick: ["#9687ff", "#17142f"], online: ["#64c7a7", "#0b2d36"],
  retail: ["#ffc1ac", "#49303d"], marketing: ["#ca63ff", "#1e092f"],
  operations: ["#f2f0d8", "#3f394d"], "shop-app": ["#7c43ff", "#1a042e"],
  payments: ["#ff8fe3", "#47215e"], finance: ["#5ff0c1", "#0c3a38"],
  developer: ["#ffffff", "#050505"],
});
```

- [ ] **Step 6: Verify the GREEN state and current build**

Run:

```bash
npm run test:unit
npm run build
```

Expected: unit tests PASS and Vite exits 0.

- [ ] **Step 7: Commit the contract task**

```bash
git add package.json package-lock.json src/editionStages.js src/editionVisualTokens.js src/three/performanceProfiles.js tests/unit/editionStages.test.mjs
git commit -m "feat: define edition stages and quality profiles"
```

### Task 2: Decode and Strictly Validate Shopify `mdpc-2`

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/tests/fixtures/buildMdpc2Fixture.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/decodeMdpc2.test.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/lib/decodeMdpc2.mjs`

**Interfaces:**
- Produces: `decodeMdpc2(input, {maxPoints})` and `Mdpc2DecodeError`.
- Returns: `{pointCount, positions, colors, bboxMin, bboxSize, header, sourceByteLength}` with Float32 world coordinates/colors.
- Consumed by: Task 5 asset preparation only; it never enters the browser bundle.

- [ ] **Step 1: Write a deterministic fixture builder and valid decode test**

The fixture builder must zlib-deflate four independent streams, unsigned-LEB128 encode monotonic Morton deltas, and write the UInt32LE JSON-header length. The first test is:

```js
test("decodes repeated Morton codes and YCbCr colors", () => {
  const encoded = buildMdpc2Fixture({
    qpPos: 2,
    chromaSub: 1,
    bbox: [0, 0, 0, 10, 20, 30],
    quantizedPoints: [[0, 0, 0], [0, 0, 0], [3, 3, 3]],
    y: [16, 128, 235], cb: [128, 128, 128], cr: [128, 128, 128],
  });
  const cloud = decodeMdpc2(encoded);
  assert.equal(cloud.pointCount, 3);
  assert.deepEqual([...cloud.positions], [0, 0, 0, 0, 0, 0, 10, 20, 30]);
  assert.ok([...cloud.colors].every((value) => value >= 0 && value <= 1));
  assert.equal(cloud.sourceByteLength, encoded.byteLength);
});
```

- [ ] **Step 2: Add table-driven rejection tests**

Use these stable error codes:

```js
const rejected = [
  ["qpPos 31", { headerOverrides: { qpPos: 31 } }, "E_HEADER_SCHEMA"],
  ["trailing bytes", { trailingBytes: Uint8Array.of(1) }, "E_PAYLOAD_LENGTH"],
  ["unterminated LEB128", { rawPos: Uint8Array.of(0x80) }, "E_LEB128_UNTERMINATED"],
  ["overlong LEB128", { rawPos: Uint8Array.of(0x80, 0x00) }, "E_LEB128_OVERLONG"],
];
```

Also test bad JSON, missing fields, wrong Y/Cb/Cr lengths, invalid bounds, Morton overflow, and unused POS bytes.

- [ ] **Step 3: Run both tests and confirm RED**

Run: `node --test tests/unit/decodeMdpc2.test.mjs`

Expected: FAIL with `ERR_MODULE_NOT_FOUND`.

- [ ] **Step 4: Implement the exact decoder contract**

Implement these helpers in `decodeMdpc2.mjs`:

```js
export class Mdpc2DecodeError extends Error {
  constructor(code, message) { super(message); this.name = "Mdpc2DecodeError"; this.code = code; }
}

function readUnsignedLeb128(bytes, cursor, maxBytes) {
  let value = 0n;
  let shift = 0n;
  for (let index = 0; index < maxBytes; index += 1) {
    if (cursor >= bytes.length) {
      throw new Mdpc2DecodeError("E_LEB128_UNTERMINATED", "LEB128 reaches EOF");
    }
    const byte = bytes[cursor++];
    const payload = byte & 0x7f;
    if (index > 0 && payload === 0 && (byte & 0x80) === 0) {
      throw new Mdpc2DecodeError("E_LEB128_OVERLONG", "LEB128 is not canonical");
    }
    value |= BigInt(payload) << shift;
    if ((byte & 0x80) === 0) return { value, next: cursor };
    shift += 7n;
  }
  throw new Mdpc2DecodeError("E_LEB128_OVERLONG", "LEB128 exceeds Morton width");
}

function deinterleaveMorton(morton, qpPos) {
  const result = [0, 0, 0];
  for (let bit = 0; bit < qpPos; bit += 1) {
    for (let axis = 0; axis < 3; axis += 1) {
      result[axis] |= Number((morton >> BigInt(bit * 3 + axis)) & 1n) << bit;
    }
  }
  return result;
}

function decodeColor(y, cbByte, crByte) {
  const cb = cbByte - 128;
  const cr = crByte - 128;
  const clamp = (value) => Math.min(1, Math.max(0, value / 255));
  return [
    clamp(y + 1.402 * cr),
    clamp(y - 0.344136 * cb - 0.714136 * cr),
    clamp(y + 1.772 * cb),
  ];
}
```

`decodeMdpc2(input,{maxPoints=262144}={})` must then execute this exact sequence: parse UInt32LE header length; fatal-decode JSON; validate every required field; compute POS/Y/Cb/Cr boundaries with overflow checks; require the final boundary to equal file length; `inflateSync` each slice; require decompressed lengths; decode exactly `N` Morton deltas with the helpers above; reject Morton overflow or leftover POS bytes; dequantize positions through `bbox`; restore RGB through `chromaSub`; and return the locked interface.

- [ ] **Step 5: Verify GREEN**

Run: `node --test tests/unit/decodeMdpc2.test.mjs`

Expected: all valid and rejection cases PASS.

- [ ] **Step 6: Commit**

```bash
git add scripts/lib/decodeMdpc2.mjs tests/fixtures/buildMdpc2Fixture.mjs tests/unit/decodeMdpc2.test.mjs
git commit -m "feat: decode Shopify mdpc2 point clouds"
```

### Task 3: Add the Canonical `SPC1` Codec and Verified Browser Loader

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/lib/encodeSpc1.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/parseSpc1.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/spc1.test.mjs`

**Interfaces:**
- Produces: `encodeSpc1({positions, colors, bboxMin, bboxSize})`, `parseSpc1(input)`, and `loadSpc1(url, manifestEntry, deps)`.
- `parseSpc1` returns `{count, positions: Uint16Array, colors: Uint8Array, boundsMin: Float32Array, boundsSize: Float32Array}`.
- Consumed by: Task 5 preparation and Task 9 registry.

- [ ] **Step 1: Write the failing round-trip and manifest-verification tests**

Lock this 36-byte little-endian header:

```text
0..3    ASCII SPC1
4       version UInt8 = 1
5       reserved UInt8 = 0
6..7    headerBytes UInt16LE = 36
8..11   pointCount UInt32LE
12..23  bboxMin Float32LE × 3
24..35  bboxSize Float32LE × 3
36..    positions Uint16LE × N × 3, then colors Uint8 × N × 3
```

Test:

```js
test("round-trips SPC1 and verifies manifest metadata", async () => {
  const encoded = encodeSpc1({
    positions: Float32Array.from([0, 10, -5, 2, 20, 5]),
    colors: Float32Array.from([0, 0.5, 1, 1, 0.25, 0]),
    bboxMin: [0, 10, -5], bboxSize: [2, 10, 10],
  });
  const decoded = parseSpc1(encoded);
  assert.equal(encoded.byteLength, 36 + 2 * 9);
  assert.deepEqual([...decoded.positions], [0, 0, 0, 65535, 65535, 65535]);
  assert.deepEqual([...decoded.colors], [0, 128, 255, 255, 64, 0]);
});
```

Add fake-fetch cases that reject wrong SHA-256, byteLength, point count, bounds, magic, version, reserved byte, and trailing data.

- [ ] **Step 2: Run and confirm RED**

Run: `node --test tests/unit/spc1.test.mjs`

Expected: FAIL with missing modules.

- [ ] **Step 3: Implement encoder and parser**

Use `36 + pointCount * 9` as the only accepted size. `loadSpc1` must hash the fetched ArrayBuffer with `crypto.subtle.digest("SHA-256", bytes)` before calling `parseSpc1`, then compare count exactly and each Float32 bound to the manifest entry within absolute tolerance `1e-6`.

- [ ] **Step 4: Verify GREEN and quantization error**

Run: `node --test tests/unit/spc1.test.mjs`

Expected: PASS; maximum per-axis reconstruction error is at most `bboxSize / 65535`.

- [ ] **Step 5: Commit**

```bash
git add scripts/lib/encodeSpc1.mjs src/three/parseSpc1.js tests/unit/spc1.test.mjs
git commit -m "feat: add verified SPC1 codec"
```

### Task 4: Normalize Point Correspondence and Generate Five Procedural Targets

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/lib/processPointCloud.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/lib/generateProceduralTargets.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/processPointCloud.test.mjs`

**Interfaces:**
- Produces: `computeBounds`, `resampleDesktop`, `sampleMobile`, `stableMortonSort`, `measureTransition`, `generateProceduralTarget(stageId, count, seed)`.
- Cloud shape: `{positions: Float32Array, colors: Float32Array, seeds: Uint32Array, bboxMin: Float32Array, bboxSize: Float32Array}`.
- Consumed by: Task 5 preparation only.

- [ ] **Step 1: Write deterministic resampling and pairing tests**

Create tests that assert:

```js
const a = resampleDesktop(source65k, { targetCount: 262144, seed: 0x51f15e });
const b = resampleDesktop(source65k, { targetCount: 262144, seed: 0x51f15e });
assert.deepEqual(Buffer.from(a.positions.buffer), Buffer.from(b.positions.buffer));
assert.equal(a.positions.length, 262144 * 3);

const mobile = sampleMobile(stableMortonSort(a), { targetCount: 65536 });
assert.equal(mobile.positions.length, 65536 * 3);

const stats = measureTransition(stableMortonSort(a), stableMortonSort(target));
assert.deepEqual(Object.keys(stats), [
  "p50", "p95", "p95OverP50", "longPathFraction", "passes",
]);
assert.equal(stats.passes,
  stats.longPathFraction <= 0.01 && stats.p95OverP50 <= 3.5);
```

Also assert that 262,144-point inputs are not duplicated, Morton ties preserve stable seed order, and jitter never leaves the source bounds.

`measureTransition` defines a long path as `distance > unionBoundsDiagonal / 1.25` (80% of the joint AABB diagonal). The earlier `1.25 * unionBoundsDiagonal` wording was mathematically unreachable because any paired points inside that AABB are at most one diagonal apart.

- [ ] **Step 2: Write procedural-shape tests for all five missing chapters**

```js
for (const id of ["operations", "shop-app", "payments", "finance", "developer"]) {
  const first = generateProceduralTarget(id, 4096, 0x5e26);
  const second = generateProceduralTarget(id, 4096, 0x5e26);
  assert.deepEqual(Buffer.from(first.positions.buffer), Buffer.from(second.positions.buffer));
  assert.equal(first.positions.length, 4096 * 3);
  assert.ok([...first.colors].every((value) => value >= 0 && value <= 1));
}
```

- [ ] **Step 3: Run and confirm RED**

Run: `node --test tests/unit/processPointCloud.test.mjs`

Expected: FAIL with missing modules.

- [ ] **Step 4: Implement stable processing and exact procedural formulas**

Use a 32-bit integer hash for all randomness. Normalize each axis to 0–1023, interleave 10 bits into a 30-bit Morton key, and stable-sort by `(morton, seed)`. Resampled jitter is bounded to `0.35 / 1023 * bboxSize[axis]`.

Use these exact target families before Morton sorting:

| Stage | Position formula |
|---|---|
| Operations | Spherical shell `r=1.6+0.18h`, `theta=2πh1`, `phi=acos(1.6h2-0.8)`; keep the bright upper 80% arc and add every 16th point to one of 12 orbital bands. |
| Shop app | Torus tunnel `R=1.45`, `r=0.28+0.22h`, `u=2πh1`, `v=2πh2`; warp Z by `0.35sin(3u)`. |
| Payments | Choose one of 96 rays from the seed, set `t=h1*3.4`, radius `0.06+0.5t`, and converge all rays toward Z `-2.2`. |
| Finance | Quantize X into 24 columns and Z into 18 rows; Y is `0.14*step + 0.22sin(0.7x+z)` with a thin curved flow band every 11th seed. |
| Developer | Radial cloud `r=0.25+2.4h1²`, azimuth `2πh2`, elevation `asin(2h3-1)`; snap every 13th point to a terminal grid plane. |

Import `STAGE_PALETTES` from Task 1 for colors, with seed-based luminance variation limited to ±12%. Task 7 imports the same map, so offline target colors and runtime palettes cannot drift.

- [ ] **Step 5: Verify GREEN**

Run: `node --test tests/unit/processPointCloud.test.mjs`

Expected: all determinism, count, bounds, and transition-stat tests PASS.

- [ ] **Step 6: Commit**

```bash
git add scripts/lib/processPointCloud.mjs scripts/lib/generateProceduralTargets.mjs tests/unit/processPointCloud.test.mjs
git commit -m "feat: generate deterministic edition targets"
```

### Task 5: Build and Verify the Complete Local Three.js Asset Bundle

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/requirements-three-assets.txt`
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/convert-national2-font.py`
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/lib/renderPointCloudPreview.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/prepare-three-assets.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/verify-three-assets.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/prepareThreeAssets.test.mjs`
- Modify: `outputs/shopify-editions-spring26-clone/site/package.json`

**Interfaces:**
- Produces: `prepareThreeAssets({siteRoot,inventoryPath,fetchImpl,pythonBin,sourceSpecs,sourceFontPath})` plus reproducible `public/assets/three/manifest.json`, desktop/mobile profile manifests, 11 profile-specific `SPC1` targets, 22 preview PNGs, and `National2-Regular.typeface.json`.
- Consumed by: Task 9 `PointCloudAssetRegistry`.

- [ ] **Step 1: Lock the six captured source mappings and Python dependency**

Create `scripts/requirements-three-assets.txt`:

```text
fonttools[woff]==4.58.5
```

In `prepare-three-assets.mjs`, define the six real mappings exactly:

```js
const REAL_SOURCES = [
  ["hero", "forest-1024-v3-moretrees-512_3.bin", 262144],
  ["agentic", "1ea414f2be20f9c91d05f0ba3cc1fa70-df9.bin", 65515],
  ["sidekick", "0521_Submerged_Arches_and_Verdant_Ruins-512-df9.bin", 262144],
  ["online", "x_mj-10-pointcloud-512_2.bin", 262144],
  ["retail", "retaila-512_2_d822ff50-b555-475c-a34a-52d453fa5653-df9.bin", 262144],
  ["marketing", "minipointcloud-256-df9.bin", 65536],
];
```

Resolve each name uniquely from `../source-captures/source-asset-inventory.json`, allow only `cdn.shopify.com`, preserve version query strings, and download with concurrency 3.

- [ ] **Step 2: Write a tiny-fixture end-to-end test before orchestration exists**

The test supplies a fake inventory/fetch plus a two-point `mdpc-2` fixture. Pass six injected `sourceSpecs` whose `expectedSourcePointCount` is 2, and inject a fixture `sourceFontPath`; the production CLI alone uses fixed `REAL_SOURCES` and the real National2 path. Define this deterministic output-tree helper and use it across two runs:

```js
import { createHash } from "node:crypto";
import { lstat, readFile, readdir } from "node:fs/promises";
import path from "node:path";

const fixtureSourceSpecs = ["hero", "agentic", "sidekick", "online", "retail", "marketing"]
  .map((stageId, stageIndex) => ({
    stageId,
    stageIndex,
    file: `fixture-${stageId}.bin`,
    expectedSourcePointCount: 2,
  }));
const fixtureFontPath = path.resolve("public/assets/fonts/National2-Regular.woff2");

async function hashOutputTree(root) {
  const files = (await readdir(root, { recursive: true })).sort();
  const hash = createHash("sha256");
  for (const relative of files) {
    const absolute = path.join(root, relative);
    const stat = await lstat(absolute);
    if (stat.isFile()) hash.update(relative).update(await readFile(absolute));
  }
  return hash.digest("hex");
}

const firstResult = await prepareThreeAssets({
  siteRoot, inventoryPath, fetchImpl, pythonBin,
  sourceSpecs: fixtureSourceSpecs,
  sourceFontPath: fixtureFontPath,
});
const firstHash = await hashOutputTree(firstResult.outputRoot);
const desktopManifest = JSON.parse(await readFile(
  path.join(firstResult.outputRoot, "processed/desktop/manifest.json"), "utf8",
));
const mobileManifest = JSON.parse(await readFile(
  path.join(firstResult.outputRoot, "processed/mobile/manifest.json"), "utf8",
));
assert.equal(desktopManifest.assets.length, 11);
assert.equal(mobileManifest.assets.length, 11);
assert.ok(desktopManifest.assets.every((item) => item.drawPointCount === 262144));
assert.ok(mobileManifest.assets.every((item) => item.drawPointCount === 65536));
assert.equal(desktopManifest.transitions.length, 10);
assert.ok(desktopManifest.transitions.every((item) => item.passes));
const secondResult = await prepareThreeAssets({
  siteRoot, inventoryPath, fetchImpl, pythonBin,
  sourceSpecs: fixtureSourceSpecs,
  sourceFontPath: fixtureFontPath,
});
assert.equal(await hashOutputTree(secondResult.outputRoot), firstHash);
```

- [ ] **Step 3: Run and confirm RED**

Run: `node --test tests/unit/prepareThreeAssets.test.mjs`

Expected: FAIL with missing `prepare-three-assets.mjs` exports.

- [ ] **Step 4: Implement font conversion and point-cloud previews**

`convert-national2-font.py` must load WOFF2 with `fontTools.ttLib.TTFont`, set `font.flavor = None`, then save TTF; without clearing flavor the output remains `wOF2` and `TTFLoader` fails. The Node preparation script exports `prepareThreeAssets`, includes a direct-execution CLI guard, parses the resulting TTF with `three/addons/loaders/TTFLoader.js`, and writes stable JSON.

`renderPointCloudPreview.mjs` uses `PNG` from `pngjs` to draw 960×540 front and side projections on black, depth-sort far to near, and use decoded RGB. It returns a PNG Buffer; no Canvas/native dependency is allowed.

- [ ] **Step 5: Implement deterministic orchestration and manifests**

For each profile:

1. Decode the six real clouds.
2. Generate five procedural clouds.
3. Resample to the profile count.
4. Morton-sort every target.
5. Measure all 10 adjacent transitions and fail if a metric does not pass.
6. Encode each target to `SPC1`.
7. Write deterministic JSON without timestamps.

Each manifest entry must include:

```js
{
  stageId, stageIndex, kind: "source" | "procedural",
  file: `/assets/three/processed/${profileId}/${stageId}.spc1`,
  sha256, byteLength, sourcePointCount, drawPointCount,
  bboxMin, bboxSize, colorRange, previews: { front, side },
}
```

After encoding, immediately parse each SPC1 and serialize `bboxMin`/`bboxSize` from the parsed Float32 header, not the pre-encoding JS doubles. This guarantees the runtime `1e-6` manifest comparison accepts the asset it generated.

Lock the root manifest as:

```js
{
  schemaVersion: 1,
  profiles: {
    desktop: {
      file: "/assets/three/processed/desktop/manifest.json",
      sha256, byteLength,
    },
    mobile: {
      file: "/assets/three/processed/mobile/manifest.json",
      sha256, byteLength,
    },
  },
  font: {
    file: "/assets/three/fonts/National2-Regular.typeface.json",
    sha256, byteLength,
  },
}
```

Every runtime `file` is an absolute public URL beginning `/assets/three/`; Task 9 must not guess relative paths.

Add scripts:

```json
{
  "prepare:three-assets": "node scripts/prepare-three-assets.mjs",
  "verify:three-assets": "node scripts/verify-three-assets.mjs"
}
```

- [ ] **Step 6: Create the isolated Python environment and run the real preparation**

```bash
python3 -m venv .venv-three-assets
.venv-three-assets/bin/python -m pip install -r scripts/requirements-three-assets.txt
FONTTOOLS_PYTHON=.venv-three-assets/bin/python npm run prepare:three-assets
npm run verify:three-assets
```

Expected: six real files decode; both manifests contain 11 assets and 10 passing transitions; every SPC1 size equals `36 + drawPointCount * 9`; 22 preview PNGs and the typeface JSON exist.

- [ ] **Step 7: Inspect the real previews before runtime work**

Open `public/assets/three/previews/` and compare the six real front/side pairs with the corresponding clean Cover references. If orientation is wrong, correct only the explicit per-stage axis transform in preparation and rerun; do not disguise a decoder error with a procedural target.

- [ ] **Step 8: Verify all asset tests and commit reproducible code only**

```bash
npm run test:unit
npm run verify:three-assets
git add package.json package-lock.json scripts/requirements-three-assets.txt scripts/convert-national2-font.py scripts/prepare-three-assets.mjs scripts/verify-three-assets.mjs scripts/lib/renderPointCloudPreview.mjs tests/unit/prepareThreeAssets.test.mjs
git commit -m "feat: prepare verified Three.js assets"
```

Expected: generated assets remain local under ignored `public/assets/three/`; the preparation code and tests are committed.

### Task 6: Resolve the Complete Absolute-Scroll Timeline

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/hooks/useEditionsScrollTimeline.js`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/ScrollDirector.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/scrollTimeline.test.mjs`

**Interfaces:**
- Produces: `findStageShell(section)`, `measureEditionTimeline(root, viewportHeight)`, `resolveEditionTimeline(layout, scrollY)`, `createTimelineStore({windowObject, documentObject})`, and `new ScrollDirector({timelineStore, presets})`.
- Timeline store exposes `read()`, `subscribe(listener)`, `remeasure()`, and `dispose()`; `dispose()` disconnects ResizeObserver and removes scroll/resize/hash listeners.
- `ScrollDirector.sample(nowMs)` returns `{fromIndex,toIndex,mix,scrollVelocity,heroProgress,isStageVisible,camera,particles,ring}`.
- Consumed by: Task 10 scene lifecycle and Task 11 React integration.

`TimelineLayout` is fixed as:

```js
{
  heroStart: number,
  heroEnd: number,
  transitions: Array<{fromIndex,toIndex,start,end}>,
  visibilityWindows: Array<{stageIndex,start,end}>,
  lastStageIndex: 10,
}
```

- [ ] **Step 1: Write the failing pure timeline tests**

Use this synthetic layout and assert exact outputs before Hero, at Hero 50%, in Agentic hold, at Sidekick 50%, in a later hold, and after Developer:

```js
const layout = {
  heroStart: 0,
  heroEnd: 600,
  transitions: [
    { fromIndex: 1, toIndex: 2, start: 1800, end: 2400 },
    { fromIndex: 2, toIndex: 3, start: 3000, end: 3600 },
    { fromIndex: 3, toIndex: 4, start: 4200, end: 4800 },
    { fromIndex: 4, toIndex: 5, start: 5400, end: 6000 },
    { fromIndex: 5, toIndex: 6, start: 6600, end: 7200 },
    { fromIndex: 6, toIndex: 7, start: 7800, end: 8400 },
    { fromIndex: 7, toIndex: 8, start: 9000, end: 9600 },
    { fromIndex: 8, toIndex: 9, start: 10200, end: 10800 },
    { fromIndex: 9, toIndex: 10, start: 11400, end: 12000 },
  ],
  visibilityWindows: [
    { stageIndex: 0, start: -900, end: 900 },
    { stageIndex: 2, start: 1500, end: 2700 },
    { stageIndex: 3, start: 2700, end: 3900 },
    { stageIndex: 10, start: 11100, end: 12900 },
  ],
  lastStageIndex: 10,
};

assert.deepEqual(resolveEditionTimeline(layout, 300), {
  fromIndex: 0, toIndex: 1, mix: 0.5, heroProgress: 0.5,
  isStageVisible: true,
});
assert.deepEqual(resolveEditionTimeline(layout, 1200), {
  fromIndex: 1, toIndex: 1, mix: 0, heroProgress: 1,
  isStageVisible: false,
});
```

Add reverse-jump tests proving output depends only on absolute `scrollY`, plus overlap-midpoint trimming and invalid-width rejection.

- [ ] **Step 2: Write the Retail shell and measurement test with a minimal fake DOM**

Build a section with three direct `div` children where only the third contains an `h2`; assert `findStageShell(section) === section.children[2]`. Assert Hero end equals `offsetTop + offsetHeight - viewportHeight` and chapter windows equal `A - 0.82V` to `A - 0.18V`.

- [ ] **Step 3: Run and confirm RED**

Run: `node --test tests/unit/scrollTimeline.test.mjs`

Expected: FAIL with missing modules.

- [ ] **Step 4: Implement measurement, resolver, and store**

The store must use a passive scroll listener that only writes latest `scrollY` and marks dirty; a `ResizeObserver` triggers remeasurement. It must update `--hero-progress`, `data-hero-exited`, and `data-hero-has-exited` from the measured Hero geometry even when WebGL is reduced or failed. Unit tests must call `dispose()` and assert every listener/observer is removed.

When markup appears with a URL hash, call `document.getElementById(hash.slice(1))?.scrollIntoView()` after measurement so deep links to asynchronously injected sections settle correctly.

- [ ] **Step 5: Implement velocity-aware `ScrollDirector` sampling**

Use exponential smoothing `v = lerp(previousVelocity, deltaScroll / max(deltaMs,1), 0.18)`. Interpolate camera quaternions with `slerpQuaternions`; interpolate scalar particle/ring values linearly. Do not mutate presets.

- [ ] **Step 6: Verify GREEN and commit**

```bash
node --test tests/unit/scrollTimeline.test.mjs
git add src/hooks/useEditionsScrollTimeline.js src/three/ScrollDirector.js tests/unit/scrollTimeline.test.mjs
git commit -m "feat: resolve edition scenes from absolute scroll"
```

### Task 7: Render Morphing GPU Point Fields and Lock All Scene Presets

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/ParticleField.js`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/browserShaderSources.js`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/scenePresets.js`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/shaders/noise3d.glsl`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/shaders/particles.vert.glsl`
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/shaders/particles.frag.glsl`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/particleField.test.mjs`

**Interfaces:**
- Consumes: `registry.getStageTarget(stageId, profileId)` from Task 9 and profile contracts from Task 1.
- Produces: `new ParticleField({registry, profile, shaders})` with `object3d`, `setTransition(fromId,toId)`, `updateUniforms(renderState,time)`, `rebuild(profile)`, and `dispose()`.
- Produces: `buildScenePresets(profile)` with exactly 11 immutable presets.

- [ ] **Step 1: Write failing Geometry and update tests using an in-memory fake registry**

```js
const field = new ParticleField({
  registry,
  profile: desktopProfile,
  shaders: {
    vertexShader: "void main(){gl_Position=vec4(position,1.0);gl_PointSize=1.0;}",
    fragmentShader: "void main(){gl_FragColor=vec4(1.0);}",
  },
});
field.setTransition("hero", "agentic");
assert.equal(field.core.geometry.getAttribute("aPositionFrom").normalized, true);
assert.equal(field.core.geometry.getAttribute("aPositionTo").array,
  registry.getStageTarget("agentic", "desktop").main.positions);
assert.equal(field.core.material.depthWrite, true);
assert.equal(field.fog.material.depthWrite, false);

const version = field.core.geometry.getAttribute("aPositionFrom").version;
field.updateUniforms({ mix: 0.4, scrollVelocity: 0.7, particles: preset }, 1.25);
assert.equal(field.core.material.uniforms.uMorph.value, 0.4);
assert.equal(field.core.geometry.getAttribute("aPositionFrom").version, version);
```

Also assert that repeating the same pair does not replace Attributes, mobile creates no fog `Points`, and `dispose()` releases all Geometry and Material objects.

- [ ] **Step 2: Write failing preset and shader-source tests**

Assert 11 preset IDs match `EDITION_STAGES`; every camera/vector is finite; Hero ring opacity is 1 and all non-Hero ring opacities are 0. Read GLSL with Node `readFile`: assert the Vertex source declares every locked Attribute/Uniform and the exact `//__NOISE3D__` token, `noise3d.glsl` exports the shared noise function, and the Fragment source uses `gl_PointCoord`.

- [ ] **Step 3: Run and confirm RED**

Run: `node --test tests/unit/particleField.test.mjs`

Expected: FAIL with missing modules.

- [ ] **Step 4: Implement the 11 starting presets**

Import colors from Task 1 `STAGE_PALETTES` and use this exact starting table; later visual QA may only adjust these values, not add hidden states:

| ID | Camera position | Target | Primary palette | Noise amp/freq | Point scale | Velocity stretch |
|---|---|---|---|---|---:|---:|
| hero | `[0,0,10]` | `[0,0,0]` | `#ffffff / #4d4d4d` | `.07 / .35` | 5.0 | .20 |
| agentic | `[.2,0,7.4]` | `[0,0,-1.5]` | `#c4b8d8 / #2a2036` | `.18 / .55` | 4.5 | .80 |
| sidekick | `[-.5,.3,8.6]` | `[0,0,0]` | `#9687ff / #17142f` | `.12 / .45` | 4.4 | .35 |
| online | `[.4,.5,9]` | `[0,-.2,0]` | `#64c7a7 / #0b2d36` | `.08 / .30` | 4.2 | .25 |
| retail | `[-.3,.2,8.2]` | `[0,0,0]` | `#ffc1ac / #49303d` | `.10 / .35` | 4.5 | .30 |
| marketing | `[0,0,6.8]` | `[0,0,-1.2]` | `#ca63ff / #1e092f` | `.22 / .70` | 4.3 | .90 |
| operations | `[.7,.4,9.5]` | `[0,0,0]` | `#f2f0d8 / #3f394d` | `.08 / .25` | 4.1 | .20 |
| shop-app | `[0,0,6.5]` | `[0,0,-1]` | `#7c43ff / #1a042e` | `.18 / .60` | 4.4 | .65 |
| payments | `[-.4,.1,7.2]` | `[0,0,-1]` | `#ff8fe3 / #47215e` | `.16 / .50` | 4.2 | .75 |
| finance | `[.6,.5,9]` | `[0,0,0]` | `#5ff0c1 / #0c3a38` | `.06 / .28` | 4.0 | .20 |
| developer | `[0,0,7]` | `[0,0,-1.2]` | `#ffffff / #050505` | `.20 / .65` | 4.4 | .85 |

All presets use opacity 1. Hero ring is `{position:[0,0,0],rotation:[.14,.14,0],scale:1,opacity:1}`; Agentic ring is moved to `[0,1.2,-7]`, scale `.65`, opacity 0; later stages keep opacity 0.

- [ ] **Step 5: Implement the ShaderMaterial and normalized Attributes**

Geometry Attribute names and types are fixed:

```text
aPositionFrom  normalized Uint16 × 3
aPositionTo    normalized Uint16 × 3
aColorFrom     normalized Uint8 × 3
aColorTo       normalized Uint8 × 3
aSeed          Float32 × 1
aSize          Float32 × 1
```

The Vertex Shader must dequantize both positions from separate bounds, use `smoothstep(0,1,uMorph)`, add 3D noise scaled by preset amplitude/frequency, apply scroll-velocity displacement, project a velocity direction, and set perspective size from `uPointScale*uPixelRatio/-mvPosition.z`.

`ParticleField.js` accepts shader strings and does not import `?raw`, so Node unit tests can load it. `browserShaderSources.js` is the only module that imports all three GLSL files with `?raw`; it replaces the exact token `//__NOISE3D__` in the Vertex source with `noise3d.glsl` and exports `{vertexShader,fragmentShader}` for React/browser integration.

The Fragment Shader rotates `gl_PointCoord-.5` into the velocity direction, stretches its major axis by `1+abs(uScrollVelocity)*velocityStretch`, discards outside radius .5, uses `smoothstep(.5,.08,radius)` for the core, and multiplies the mixed point color by opacity. Core has `depthTest=true/depthWrite=true`; fog has `depthTest=true/depthWrite=false` and additive blending.

- [ ] **Step 6: Verify Attribute stability and GREEN tests**

Run:

```bash
node --test tests/unit/particleField.test.mjs
npm run build
```

Expected: unit tests PASS; Vite accepts all `?raw` shader imports.

- [ ] **Step 7: Commit**

```bash
git add src/three/ParticleField.js src/three/browserShaderSources.js src/three/scenePresets.js src/three/shaders tests/unit/particleField.test.mjs
git commit -m "feat: render GPU particle morphs"
```

### Task 8: Build Real Extruded Three.js Ring Text

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/RingText.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/ringText.test.mjs`

**Interfaces:**
- Consumes: generated typeface JSON from Task 5 and profile from Task 1.
- Produces: `computeRingMetrics({width,height,fov,distance,profileId})`, `loadRingFont(url, {fetchImpl,signal})`, `mergeGlyphGeometries(geometries)`, and `RingText.create({font,profile,viewport})`.
- `RingText` exposes `object3d`, `glyphCount`, `resize(viewport,profile)`, `apply(ringState)`, and `dispose()`.

- [ ] **Step 1: Write failing projection and geometry tests**

Use Three’s bundled Helvetiker typeface only in unit tests, loading it with `readFile(new URL("../../node_modules/three/examples/fonts/helvetiker_regular.typeface.json", import.meta.url),"utf8")` and `JSON.parse`:

```js
const metrics = computeRingMetrics({
  width: 1425, height: 891, fov: 42, distance: 10, profileId: "desktop",
});
const worldPerPx = 20 * Math.tan(THREE.MathUtils.degToRad(21)) / 891;
assert.ok(Math.abs(metrics.radius - 0.37 * 891 * worldPerPx) < 1e-6);
assert.ok(Math.abs(metrics.glyphHeight - 0.175 * 891 * worldPerPx) < 1e-6);

const ring = RingText.create({ font, profile: desktopProfile, viewport });
assert.equal(ring.glyphCount, 40);
assert.equal(ring.object3d.children.length, 1);
assert.equal(ring.mesh.material.length, 2);
assert.deepEqual([...new Set(ring.mesh.geometry.groups.map(({ materialIndex }) => materialIndex))], [0, 1]);
ring.mesh.geometry.computeBoundingBox();
assert.ok(ring.mesh.geometry.boundingBox.max.z > ring.mesh.geometry.boundingBox.min.z);
```

Also assert mobile bevel is disabled, an aborted `loadRingFont` rejects with `AbortError`, and `dispose()` releases merged Geometry and both materials.

- [ ] **Step 2: Run and confirm RED**

Run: `node --test tests/unit/ringText.test.mjs`

Expected: FAIL with missing `RingText.js`.

- [ ] **Step 3: Implement projected sizing and 40 transformed glyphs**

Use `FontLoader`, `TextGeometry`, and `mergeGeometries` from `three/addons`. Generate four `Everywhere` groups centered 90° apart; keep a 5.2° glyph step inside each group. Scale glyph Geometry so its measured height matches `glyphHeight`; use extrusion depth `glyphHeight*0.06` and desktop bevel size `glyphHeight*0.008`.

Apply each glyph matrix, then call `mergeGeometries(geometries,false)`. `mergeGlyphGeometries` must clear merged groups and replay every source TextGeometry group with its cumulative index/vertex offset while remapping materialIndex strictly to 0 for faces and 1 for sides. Assert no group uses index 2 or higher. Use two `MeshStandardMaterial` instances for front and side with `DoubleSide`, `transparent:true`, and one merged Mesh. `resize()` rebuilds only Ring Geometry.

`loadRingFont` must pass the supplied `AbortSignal` to `fetch`; StrictMode cleanup aborts an in-flight typeface request before disposing partial Ring resources.

- [ ] **Step 4: Implement Hero motion without a second animation clock**

`apply({position,rotation,scale,opacity})` updates the group from ScrollDirector output. Material opacity is the only visibility control; at Agentic completion, the ring is at Z -7 with opacity 0. Do not create internal RAF or CSS animation.

- [ ] **Step 5: Verify GREEN and commit**

```bash
node --test tests/unit/ringText.test.mjs
git add src/three/RingText.js tests/unit/ringText.test.mjs
git commit -m "feat: build extruded Three.js ring text"
```

### Task 9: Load and Verify All 11 Runtime Targets

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/PointCloudAssetRegistry.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/pointCloudAssetRegistry.test.mjs`

**Interfaces:**
- Consumes: `loadSpc1` from Task 3, `EDITION_STAGES`, and profile manifests from Task 5.
- Produces: `PointCloudAssetRegistry.load({profile,fetchImpl,cryptoImpl,signal})`.
- Exposes: `getStageTarget(stageId,profileId)`, `fontDescriptor`, `stageCount`, and `dispose()`.

- [ ] **Step 1: Write the failing all-or-nothing registry test**

Use fake manifests and 11 tiny SPC1 responses. Assert:

```js
const registry = await PointCloudAssetRegistry.load({
  profile: desktopProfile, fetchImpl, cryptoImpl, signal: controller.signal,
});
assert.equal(registry.stageCount, 11);
assert.equal(registry.getStageTarget("hero", "desktop").main.count, 8);
assert.equal(registry.getStageTarget("hero", "desktop").fog.count, 65536);
assert.equal(registry.getStageTarget("hero", "mobile"), null);
```

Reject missing stages, duplicate stages, wrong ordered indices, root/profile/font byteLength or hash mismatch, wrong profile, non-`/assets/three/` URLs, aborted fetch, and any SPC1 verification failure. A rejected load returns no partial registry.

- [ ] **Step 2: Run and confirm RED**

Run: `node --test tests/unit/pointCloudAssetRegistry.test.mjs`

Expected: FAIL with missing registry.

- [ ] **Step 3: Implement bounded parallel loading and deterministic fog**

Fetch `/assets/three/manifest.json`; select and verify the exact root `profiles[profile.id]` descriptor; verify the selected profile manifest and font descriptor; then load all 11 SPC1 files with concurrency 3. Verify every hash/count/bounds before constructing the registry. For desktop, generate one 65,536-point fog target per stage from stable seeds and stage bounds; for mobile return `fog:null`. Retain quantized CPU arrays for context restore, while `ParticleField` uploads only the active pair.

- [ ] **Step 4: Verify GREEN, abort behavior, and disposal**

Run: `node --test tests/unit/pointCloudAssetRegistry.test.mjs`

Expected: PASS; AbortError stops pending loads; `dispose()` drops all references.

- [ ] **Step 5: Commit**

```bash
git add src/three/PointCloudAssetRegistry.js tests/unit/pointCloudAssetRegistry.test.mjs
git commit -m "feat: load verified edition point targets"
```

### Task 10: Compose the Single Renderer, RAF, and Recovery Lifecycle

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/createEditionsScene.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/createEditionsScene.test.mjs`

**Interfaces:**
- Consumes: timeline store, ScrollDirector, PointCloudAssetRegistry, ParticleField, RingText, presets, and profile resolver.
- Produces:

```js
createEditionsScene({
  canvas, timelineStore, registryFactory, onStateChange, shaders,
  initialModalOpen, factories,
}) => {
  ready: Promise<void>,
  setModalOpen(open),
  requestRender(),
  snapshot(),
  dispose(),
}
```

- `onStateChange` emits only `loading`, `ready`, `lost`, or `failed`.

- [ ] **Step 1: Write failing lifecycle tests with injected fake Renderer/RAF/clock**

Assert that only one RAF can be pending; `setModalOpen(true)`, `pagehide`, and hidden visibility pause it; a scroll-store notification wakes it. Assert `dispose()` calls:

```js
renderer.setAnimationLoop(null);
renderer.dispose();
renderer.forceContextLoss();
```

and removes every canvas/window/document/store listener.

- [ ] **Step 2: Add RED tests for initialization and deep-link ordering**

With the timeline initially at Developer, resolve fake registry/font/Shader promises and assert the first pair is `developer/developer` before `ready`. Reject one target or font and assert the state sequence is `loading,failed`, never `ready`.

- [ ] **Step 3: Add RED tests for context and profile changes**

Dispatch `webglcontextlost`, assert `preventDefault()`, canceled RAF, and `lost`. Restore once and assert GPU resources rebuild from retained CPU arrays. A second restore failure remains fallback. Cross 940 px, wait the injected 180 ms debounce, and assert `registryFactory({profile:nextProfile})` loads the other manifest, `particleField.rebuild({profile:nextProfile,registry:nextRegistry})` and `ringText.resize()` run, the old registry disposes only after a successful swap, and no new Renderer is constructed.

- [ ] **Step 4: Run and confirm RED**

Run: `node --test tests/unit/createEditionsScene.test.mjs`

Expected: FAIL with missing scene factory.

- [ ] **Step 5: Implement initialization in the mandated order**

1. Resolve profile and create `WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:"high-performance"})`.
2. Create one initialization `AbortController`; load/verify all 11 targets and call `loadRingFont(font.file,{fetchImpl,signal})` with that signal.
3. Create ParticleField, RingText, presets, and ScrollDirector; add `AmbientLight(0xffffff,1.3)` plus `DirectionalLight(0xffffff,2.0)` at `[3,4,5]` so the two transparent `MeshStandardMaterial` ring surfaces are lit.
4. Remeasure current absolute scroll position.
5. Set the current target pair and Camera.
6. Await `renderer.compileAsync(scene,camera)`.
7. Render one current-state frame.
8. Resolve `ready` and emit `ready`.

If any step fails, dispose partial GPU objects, abort pending fetches, emit `failed`, and preserve static fallback.

- [ ] **Step 6: Implement the one-loop render policy**

Every tick samples ScrollDirector, changes Attributes only when `(fromIndex,toIndex)` changes, updates Uniforms/Camera/Ring, and renders. Desktop draws every rAF; mobile skips until at least 33.33 ms elapsed. Modal-open freezes `uTime`; resume does not add hidden elapsed time. If `isStageVisible=false`, render once then stop until scroll/resize/store notification. `snapshot()` returns the current `stageId`, pair, mix, paused state, and `renderer.info` without mutating the scene.

On a 940 px breakpoint crossing, keep the old frame visible while the other profile Registry loads. Swap Registry/Profile atomically, rebuild ParticleField and RingText without replacing Renderer, then dispose the old Registry. If the new profile fails verification, emit `failed`, dispose the scene, and return to static fallback; never combine arrays from two profiles.

- [ ] **Step 7: Verify GREEN and build**

```bash
node --test tests/unit/createEditionsScene.test.mjs
npm run build
```

Expected: lifecycle tests PASS; no Shader/Vite compile errors.

- [ ] **Step 8: Commit**

```bash
git add src/three/createEditionsScene.js tests/unit/createEditionsScene.test.mjs
git commit -m "feat: compose persistent Three.js scene"
```

### Task 11: Integrate React and the Complete Static Fallback State Machine

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/EditionsThreeExperience.jsx`
- Create: `outputs/shopify-editions-spring26-clone/site/playwright.config.mjs`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/e2e/three-experience.spec.mjs`
- Modify: `outputs/shopify-editions-spring26-clone/site/src/App.jsx:1-20,616-650,673-688`
- Modify: `outputs/shopify-editions-spring26-clone/site/src/styles.css:89-214,525-618,954-1011`
- Modify: `outputs/shopify-editions-spring26-clone/site/package.json`

**Interfaces:**
- Consumes: `createEditionsScene`, `createTimelineStore`, `CONTENT_STAGES`.
- Produces: `<EditionsThreeExperience markupReady modalOpen />` and the HTML state values `loading|ready|lost|failed|reduced`.

- [ ] **Step 1: Configure Playwright and write the failing ready/deep-link tests**

Configure `webServer` as `{command:"npm run dev -- --host 127.0.0.1 --port 4173",url:"http://127.0.0.1:4173",reuseExistingServer:true,timeout:120000}`, `baseURL` as `http://127.0.0.1:4173`, and Chromium args `--use-angle=swiftshader` for deterministic CI WebGL.

Test:

```js
test("mounts one ready canvas and honors deep links", async ({ page }) => {
  await page.goto("/#developer");
  await expect(page.locator("html")).toHaveAttribute("data-three-state", "ready");
  await expect(page.locator("canvas.three-experience")).toHaveCount(1);
  await expect(page.locator("article")).toHaveCount(219);
  await expect(page.locator('h1[aria-label="Everywhere"]')).toHaveCount(1);
  await expect.poll(() => page.evaluate(
    () => window.__EDITIONS_THREE_DEBUG__?.snapshot().stageId,
  )).toBe("developer");
});
```

- [ ] **Step 2: Write failing reduced-motion and interaction-preservation tests**

Emulate reduced motion, reload, and require `data-three-state="reduced"`, no active Renderer, visible static Cover, working Search, mobile menu, anchor navigation, and VideoModal. Assert the Canvas is `aria-hidden` and has `pointer-events:none`.

- [ ] **Step 3: Install the Playwright Chromium binary and confirm RED**

```bash
npx playwright install chromium
npx playwright test tests/e2e/three-experience.spec.mjs
```

Expected: FAIL because the Three experience component/state does not exist.

- [ ] **Step 4: Implement `EditionsThreeExperience` with StrictMode-safe cleanup**

Render exactly:

```jsx
<canvas ref={canvasRef} className="three-experience" aria-hidden="true" />
```

When `markupReady=false`, create neither store nor scene. Once markup is ready, always create one timeline store first, including reduced-motion mode, so fallback Hero progress and Header state still update. When reduced motion is active, set `document.documentElement.dataset.threeState="reduced"` and skip only the Renderer/scene. Otherwise import `browserShaderSources`, create one scene controller with the existing store and `shaders:browserShaderSources`, map controller state to the HTML dataset, and pass `modalOpen` through `setModalOpen`. Runtime media-query changes dispose/recreate only the scene; component cleanup always calls both `controller?.dispose()` and `timelineStore.dispose()`, then deletes the dataset. In development only, expose `Object.freeze({snapshot: controller.snapshot})` as the initial `window.__EDITIONS_THREE_DEBUG__`; Task 12 replaces it with the full probe API.

- [ ] **Step 5: Integrate the shared stage list and measured Hero progress in `App.jsx`**

Replace the local `sections` constant with `CONTENT_STAGES`. Keep the current IntersectionObserver for navigator highlighting, but remove the old `scrollY/(viewport*0.62)` listener. Mount the new component between `HeroRing` and `SiteHeader`:

```jsx
<EditionsThreeExperience
  markupReady={Boolean(markup.main)}
  modalOpen={Boolean(videoModal)}
/>
```

Do not alter `dangerouslySetInnerHTML`, event delegation, article parsing, or modal logic.

- [ ] **Step 6: Add fallback CSS after all existing Hero/Cover rules**

```css
.three-experience {
  position: fixed;
  z-index: 0;
  inset: 0;
  width: 100%;
  height: 100svh;
  pointer-events: none;
}

html[data-three-state="ready"] .global-scene,
html[data-three-state="ready"] .hero-ring-scene {
  display: none;
}

html[data-three-state="ready"] .source-page :is(
  #agentic, #sidekick, #online, #retail, #marketing,
  #operations, #shop-app, #payments, #finance, #developer
) {
  background-color: transparent;
  background-image: none;
}

html:not([data-three-state="ready"])[data-hero-exited="false"] .global-scene,
html:not([data-three-state="ready"])[data-hero-exited="false"] .hero-ring-scene {
  display: block;
}
```

Retain the pure-black final direct child for every article body; verify Retail’s exceptional children remain correct.

- [ ] **Step 7: Verify GREEN, StrictMode, and build**

```bash
npm run test:unit
npx playwright test tests/e2e/three-experience.spec.mjs
npm run build
```

Expected: one Canvas after StrictMode remount, ready deep link at Developer, reduced-motion fallback, 219 articles, and existing interactions all PASS.

- [ ] **Step 8: Commit**

```bash
git add playwright.config.mjs package.json package-lock.json src/App.jsx src/styles.css src/three/EditionsThreeExperience.jsx tests/e2e/three-experience.spec.mjs
git commit -m "feat: integrate Three.js with static fallback"
```

### Task 12: Add Debug Metrics and Automate Failure-Mode Regression

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/src/three/createPerformanceProbe.js`
- Create: `outputs/shopify-editions-spring26-clone/site/tests/unit/performanceProbe.test.mjs`
- Modify: `outputs/shopify-editions-spring26-clone/site/src/three/createEditionsScene.js`
- Modify: `outputs/shopify-editions-spring26-clone/site/tests/e2e/three-experience.spec.mjs`

**Interfaces:**
- Produces: dev-only, read-only `window.__EDITIONS_THREE_DEBUG__` with `snapshot()`, `startProbe(durationMs)`, `runScrollProbe(durationMs)`, `freezeTime(value)`, `loseContext()`, `restoreContext()`, `failNextRestore()`, and `getTimelineLayout()`.
- `snapshot()` returns `{stageId,fromIndex,toIndex,mix,frameCount,fpsMedian,fpsP5,longFrameCount,rendererInfo,contextEvents,paused}`.

- [ ] **Step 1: Write failing percentile and pause-accounting tests**

```js
const probe = createPerformanceProbe({ now: () => clock.now });
[0, 16, 32, 83, 99].forEach((time) => probe.recordFrame(time));
const stats = probe.snapshot();
assert.equal(stats.frameCount, 4);
assert.equal(stats.longFrameCount, 1);
assert.ok(stats.fpsMedian > stats.fpsP5);
probe.setBackgrounded(true);
probe.recordFrame(1000);
assert.equal(probe.snapshot().frameCount, 4);
```

- [ ] **Step 2: Run and confirm RED**

Run: `node --test tests/unit/performanceProbe.test.mjs`

Expected: FAIL with missing probe.

- [ ] **Step 3: Implement deterministic metrics and dev-only debug exposure**

Discard the first two seconds after `startProbe`; calculate FPS from positive rAF deltas, median from sorted middle, P5 from index `floor((n-1)*0.05)`, and long frames from delta >50 ms. Background/modal-paused frames do not enter samples. Define debug methods with `Object.defineProperties(...,{writable:false,configurable:true})`; delete the global on dispose and omit it in production builds. `loseContext`/`restoreContext` call `WEBGL_lose_context`; `failNextRestore` flips a one-shot test flag consumed by the restore handler; `getTimelineLayout` returns a deep-frozen copy of measured intervals for capture scripts.

- [ ] **Step 4: Add context-loss, visibility, modal, and reverse-scroll E2E cases**

Call `loseContext()` then `restoreContext()` to require `ready→lost→ready` once. Call `failNextRestore()`, then lose/restore again and require persistent static fallback. Open VideoModal and assert `paused=true`/frame time frozen; close and assert no time jump. Scroll Hero→Developer→Hero three times and assert Canvas count, Geometry count, Texture count, and program count do not grow after the first traversal. Assert `getTimelineLayout()` returns 10 ordered transition intervals.

- [ ] **Step 5: Verify GREEN and commit**

```bash
node --test tests/unit/performanceProbe.test.mjs
npx playwright test tests/e2e/three-experience.spec.mjs
git add src/three/createPerformanceProbe.js src/three/createEditionsScene.js tests/unit/performanceProbe.test.mjs tests/e2e/three-experience.spec.mjs
git commit -m "test: cover Three.js recovery and performance"
```

### Task 13: Capture, Calibrate, and Verify the Finished Experience

**Files:**
- Create: `outputs/shopify-editions-spring26-clone/site/scripts/capture-three-qa.mjs`
- Modify: `outputs/shopify-editions-spring26-clone/site/src/three/scenePresets.js`
- Modify: `outputs/shopify-editions-spring26-clone/site/design-qa.md`
- Modify when calibration requires it: `outputs/shopify-editions-spring26-clone/site/src/three/ParticleField.js`
- Modify when calibration requires it: `outputs/shopify-editions-spring26-clone/site/src/three/RingText.js`

**Interfaces:**
- Consumes: dev debug freeze, the 11 measured stage positions, and existing source/clean-cover evidence.
- Produces: deterministic desktop/mobile checkpoint screenshots in ignored `qa-output/` and an evidence-backed final QA record.

- [ ] **Step 1: Write the deterministic capture script**

The script starts Vite if needed, freezes `uTime=0`, captures desktop `1425×891` and mobile `375×812`, and writes:

```text
qa-output/desktop/hero-000.png
qa-output/desktop/hero-030.png
qa-output/desktop/hero-060.png
qa-output/desktop/{agentic..developer}-before.png
qa-output/desktop/{agentic..developer}-after.png
qa-output/mobile/hero-000.png
qa-output/mobile/{agentic..developer}-after.png
```

For chapter checkpoints, query timeline layout from debug output; do not hard-code page pixel offsets.

- [ ] **Step 2: Run the complete automated gate before visual tuning**

```bash
npm run test:unit
npm run test:e2e
npm run verify:three-assets
npm run build
node scripts/capture-three-qa.mjs
```

Expected: all commands exit 0, no browser console errors/warnings, one Canvas, 11 stages, 219 articles, and no Shopify CDN WebGL requests.

- [ ] **Step 3: Compare every frozen checkpoint to the visual truth**

Use `visual-qa/clean-cover-desktop-contact-v5.jpg`, its mobile counterpart, and the original source captures. Check composition center, palette, depth hierarchy, particle density, camera direction, and absence of static-image bleed. Hero checks must confirm full ring at 0%, visible parallax at 30%, and complete ring exit at 60%.

If a checkpoint fails, change only the matching preset’s camera/particle/ring numbers first. Change Shader logic only if the same defect appears in at least three states. Change RingText geometry only if Hero 0/30/60 all share the defect. Re-run the full checkpoint set after each category of change.

- [ ] **Step 4: Run the reproducible Safari performance gate**

On MacBook Air `Mac17,3`, Apple M5 10-core GPU, 24 GB, macOS 26.5.2, Safari 26.5.2, 1425×891 render area, DPR cap 2:

1. Warm for 2 seconds.
2. Record a 10-second stable scene: median ≥50 FPS.
3. Run the fixed 30-second Hero→Developer probe: P5 ≥35 FPS and ≤3 foreground frames over 50 ms.
4. Run 60 seconds without black frame, Shader error, or context loss.
5. Traverse Hero↔Developer three times; after 30-second settle, renderer counts stop growing and cycle-3 Safari Web Content RSS is no more than 64 MiB above cycle 1.

- [ ] **Step 5: Run or explicitly qualify the real-phone gate**

On iPhone 13/A15 or faster, iOS Safari 26, 375×812 CSS viewport: median ≥28 FPS, P5 ≥20 FPS, and 30 seconds without context loss. If that physical device is unavailable, do not claim mobile performance passed; record “desktop responsive behavior verified, physical iPhone performance unverified” as the only remaining risk.

- [ ] **Step 6: Update `design-qa.md` with new evidence**

Remove the old “accepted static WebGL approximation” as the current result. Record generated file paths, the 11-state visual results, actual FPS/P5/long-frame/RSS values, context-loss outcome, interaction regression outcome, and any qualified mobile-device risk.

- [ ] **Step 7: Run final static checks and commit QA-calibrated code**

```bash
rg -n 'cdn\.shopify\.com/.+\.bin|myshopify\.com/.+\.glb' dist src public/source-main.html
npm run test:unit
npm run test:e2e
npm run verify:three-assets
npm run build
git add scripts/capture-three-qa.mjs src/three/scenePresets.js src/three/ParticleField.js src/three/RingText.js design-qa.md
git commit -m "test: calibrate Three.js visual fidelity"
```

Expected: `rg` returns no runtime WebGL asset references; all automated gates PASS; the commit contains only files that actually changed.

## Final Execution Checklist

- [ ] 13 task commits exist after the nested baseline commit.
- [ ] `npm run test:unit`, `npm run test:e2e`, `npm run verify:three-assets`, and `npm run build` all exit 0.
- [ ] Static fallback works for reduced motion, initialization failure, and context loss.
- [ ] Exactly one Canvas, one Renderer, and one active RAF exist.
- [ ] 11 stages and all 219 articles remain present.
- [ ] Desktop visual and Safari performance gates are recorded with measured values.
- [ ] Physical iPhone status is truthfully marked passed or unverified.
