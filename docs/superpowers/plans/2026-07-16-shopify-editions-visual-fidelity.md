# Shopify Editions Visual Fidelity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve the existing single persistent Three.js scene while restoring the source page's cinematic color, volumetric depth, and readable `Everywhere` ring at desktop size.

**Architecture:** Keep the current React/Oxygen-derived DOM, scroll geometry, one Canvas, particle targets, and section content unchanged. Convert the existing captured Hero and chapter frames into high-fidelity backing plates that remain visible beneath the transparent Canvas, then use the GPU point field as a restrained live-motion layer. Recalibrate the native Three.js glyph ring as thin, unlit, double-sided geometry instead of a thick overlapping sculpture.

**Tech Stack:** React 19, Vite 6, Three.js 0.176, GLSL, Node test runner, Playwright, existing local captured assets.

## Global Constraints

- Work only in `/Users/fangyuan/Documents/New project/outputs/shopify-editions-spring26-clone/site` on branch `codex/threejs-rebuild`.
- Preserve exactly one persistent `canvas.three-experience`; do not add another WebGL scene, iframe, video background, remote request, or original Shopify bundle.
- Treat Shopify as `application-ssr mixed`; this task is an independent L4 visual rewrite for local research, not an L2 bundle mirror and not a public deployment.
- Do not change the 21-section DOM order, the 219 article bodies, navigation/search/modal behavior, route, or canonical scroll geometry.
- Desktop at `1425 × 891` is the fidelity target. Mobile must remain functional and may use the existing degraded profile.
- Existing captured backing plates are allowed only from `public/assets/generated/`; do not download additional Shopify assets.
- Hero and chapter backing plates must remain visible when `data-three-state="ready"`; reduced-motion and failure fallbacks must remain complete.
- The Canvas must stay transparent and the live GPU point field must remain visible as a restrained motion layer; do not replace the running scene with a static screenshot.
- The Hero ring must remain native Three.js geometry with 4 `Everywhere` groups and 40 glyphs; no CSS/DOM ring may be exposed in the ready state.
- Baseline before change: `npm run test:unit` passes 213/213.

---

### Task 14: Hybrid cinematic backing plates and readable native 3D ring

**Files:**
- Modify: `src/styles.css`
- Modify: `src/three/RingText.js`
- Modify: `src/three/scenePresets.js`
- Modify: `tests/unit/ringText.test.mjs`
- Modify: `tests/e2e/three-experience.spec.mjs`

**Interfaces:**
- Consumes: existing `.global-scene`, `canvas.three-experience`, ten `public/assets/generated/section-covers/{desktop,mobile}/` images, `RingText.create()`, and `buildScenePresets()`.
- Produces: the same public APIs and DOM, plus a CSS `::before` backing-plate layer per chapter that is partially transparent only while Three.js is ready.

- [ ] **Step 1: Write failing hybrid-layer and ring calibration tests**

Update the RingText assertions to lock these desktop metrics and material semantics:

```js
assert.equal(ring.glyphCount, 40);
assert.equal(ring.mesh.geometry.userData.ring.groupCount, 4);
assert.equal(ring.mesh.geometry.userData.ring.glyphStepDegrees, 7.4);
assert.equal(ring.mesh.geometry.userData.ring.bevelEnabled, false);
assert.ok(ring.mesh.geometry.userData.ring.depth <= ring.mesh.geometry.userData.ring.glyphHeight * 0.013);
assert.ok(ring.mesh.geometry.userData.ring.radius >= metrics.worldPerPx * 0.42 * Math.min(1425, 891));
assert.ok(ring.mesh.material.every((material) => material.type === "MeshBasicMaterial"));
assert.ok(ring.mesh.material.every((material) => material.side === DoubleSide));
```

Update the ready/fallback E2E style probe so chapter cover evidence comes from `getComputedStyle(section, "::before")`, and add ready-state checks equivalent to:

```js
const heroBacking = await page.locator(".global-scene").evaluate((node) => getComputedStyle(node).display);
expect(heroBacking).not.toBe("none");

const cover = await page.locator("#agentic").evaluate((node) => {
  const style = getComputedStyle(node, "::before");
  return { image: style.backgroundImage, opacity: Number(style.opacity) };
});
expect(cover.image).toContain("/section-covers/desktop/agentic.jpg");
expect(cover.opacity).toBeGreaterThanOrEqual(0.88);
expect(cover.opacity).toBeLessThan(1);
```

- [ ] **Step 2: Run the focused tests and verify they fail for the old visual contract**

Run:

```bash
node --test tests/unit/ringText.test.mjs
npx playwright test tests/e2e/three-experience.spec.mjs --grep "fallback|ready"
```

Expected: FAIL because the old geometry uses a 5.2° step, desktop bevel, thick depth, lit materials, hides `.global-scene`, and removes chapter images in the ready state.

- [ ] **Step 3: Convert Hero and chapter frames into backing plates beneath the Canvas**

Implement the following CSS contract without changing page markup:

```css
.source-page :is(
  #agentic, #sidekick, #online, #retail, #marketing,
  #operations, #shop-app, #payments, #finance, #developer
) {
  position: relative;
  isolation: isolate;
  background-color: transparent;
  background-image: none;
}

.source-page :is(
  #agentic, #sidekick, #online, #retail, #marketing,
  #operations, #shop-app, #payments, #finance, #developer
)::before {
  position: absolute;
  z-index: -1;
  top: 0;
  right: 0;
  left: 0;
  height: calc(100svh - 50px);
  content: "";
  pointer-events: none;
  background-image: var(--chapter-cover);
  background-position: center top;
  background-repeat: no-repeat;
  background-size: 100% 100%;
  opacity: 1;
}

html[data-three-state="ready"] .source-page :is(
  #agentic, #sidekick, #online, #retail, #marketing,
  #operations, #shop-app, #payments, #finance, #developer
)::before {
  opacity: 0.9;
}
```

Assign the existing desktop/mobile paths through `--chapter-cover: url(...)` in the current ID rules. Keep the mobile height at `calc(100svh - 60px)`. Remove the ready-state rule that clears chapter backgrounds. In the ready state, hide only `.hero-ring-scene`; do not hide `.global-scene`. Existing `data-hero-exited="true"` behavior must still remove the Hero backing after the Hero transition.

- [ ] **Step 4: Recalibrate RingText as thin unlit native geometry**

Use the following locked desktop geometry contract in `RingText.js`:

```js
const GLYPH_STEP_DEGREES = 7.4;
const GLYPH_STEP_RADIANS = MathUtils.degToRad(GLYPH_STEP_DEGREES);

const glyphHeight = (mobile ? 0.14 : 0.105) * height * worldPerPx;
const bevelSize = 0;
const depth = glyphHeight * 0.012;
const radius = (mobile ? 0.45 : 0.43) * Math.min(width, height) * worldPerPx;
```

Set `bevelEnabled: false` for both profiles and preserve all 40 glyph placements. Replace both `MeshStandardMaterial` instances with transparent, double-sided `MeshBasicMaterial`; use `0xffffff` for the front and `0xf4f4f1` for the side, `depthWrite: false`, and do not add new lights or postprocessing. Store `glyphStepDegrees: 7.4` in `geometry.userData.ring`.

In `scenePresets.js`, reduce only the Hero point layer to a restrained overlay by changing its tuple to:

```js
hero: [[0, 0, 6], [-0.49, 0.81, -0.81], 0.08, 0.3, 0.82, 0.12, 0.24]
```

Do not change the other ten particle presets in this task.

- [ ] **Step 5: Run focused and full verification**

Run:

```bash
node --test tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs tests/unit/createEditionsScene.test.mjs
npm run test:unit
npm run test:e2e
npm run verify:three-assets
npm run build
```

Expected: all tests and asset verification pass; build succeeds with only the existing large-chunk warning.

- [ ] **Step 6: Self-review and commit**

Confirm the diff contains no remote URL, no second Canvas, no DOM/content reordering, and no hidden ready-state backing plate. Commit only the site-repository files with:

```bash
git add src/styles.css src/three/RingText.js src/three/scenePresets.js tests/unit/ringText.test.mjs tests/e2e/three-experience.spec.mjs
git commit -m "feat: restore cinematic Shopify visual layers"
```

---

### Task 15: Restore ring depth occlusion and near/far separation

**Files:**
- Modify: `src/three/RingText.js`
- Modify: `src/three/scenePresets.js`
- Modify: `tests/unit/ringText.test.mjs`
- Modify: `tests/unit/particleField.test.mjs`

**Interfaces:**
- Consumes: Task 14's merged native RingText mesh, two transparent basic materials, and the existing Hero scene preset.
- Produces: the same APIs and 40-glyph geometry, with solid depth self-occlusion while visible and a desktop Hero orientation that separates near and far words vertically.

- [ ] **Step 1: Write failing depth and Hero-orientation tests**

Update RingText material assertions to require `depthTest === true` and initial `depthWrite === true`. Extend the existing apply-state test to assert:

```js
ring.apply({ ...visibleState, opacity: 0.35 });
assert.ok(ring.mesh.material.every((material) => material.depthWrite === true));

ring.apply({ ...visibleState, opacity: 0 });
assert.ok(ring.mesh.material.every((material) => material.depthWrite === false));
assert.equal(ring.mesh.visible, true);

ring.apply({ ...visibleState, opacity: 1 });
assert.ok(ring.mesh.material.every((material) => material.depthWrite === true));
```

Update the exact desktop Hero preset assertion to require `rotation: [0, 0.14, 0.05]`; keep the mobile Hero rotation unchanged.

- [ ] **Step 2: Run focused tests and verify the old overdraw contract fails**

Run:

```bash
node --test tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs
```

Expected: FAIL because both RingText materials currently use `depthWrite: false`, `apply()` does not manage the depth policy, and desktop Hero still uses `rotation.x = 0.2`.

- [ ] **Step 3: Implement visible-only depth writing and desktop separation**

In `RingText.js`, initialize both materials with `depthWrite: true`. In `apply()`, keep the mesh visible and set each material's `opacity` and `depthWrite = opacity > 0`. Preserve `transparent: true`, `DoubleSide`, `MeshBasicMaterial`, the two material colors, the thin real extrusion, and all 40 placements.

In `scenePresets.js`, change only the desktop Hero ring rotation from `[0.2, 0.14, 0.05]` to `[0, 0.14, 0.05]`. Do not alter mobile rotation, ring position/scale/opacity, camera, particle tuples, or any other stage.

- [ ] **Step 4: Run verification**

Run:

```bash
node --test tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs tests/unit/createEditionsScene.test.mjs
npm run test:unit
npm run test:e2e
npm run verify:three-assets
npm run build
```

Expected: all pass; build may retain only the existing large-chunk warning.

- [ ] **Step 5: Self-review and commit**

Confirm no asset, DOM, Canvas-count, route, content, camera, particle, mobile, or fallback changes. Commit only the four files with:

```bash
git add src/three/RingText.js src/three/scenePresets.js tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs
git commit -m "fix: restore ring depth and separation"
```

---

### Task 16: Calibrate desktop ring framing to the source capture

**Files:**
- Modify: `src/three/RingText.js`
- Modify: `src/three/scenePresets.js`
- Modify: `tests/unit/ringText.test.mjs`
- Modify: `tests/unit/particleField.test.mjs`

**Evidence target:**
- Source capture: `../source-captures/source-desktop-1440x900-final.jpg` at `1425×891`.
- Current Task 15 capture: `.superpowers/visual-gap-audit/after-task15-hero.png`.
- Source ring envelope is approximately `x=434..992`, `y=216..451`; current ring is approximately 51% too wide and its desktop glyphs are visibly too large.

- [ ] **Step 1: Write failing desktop-only calibration tests**

Lock these exact desktop values while preserving the current mobile contract:

```js
assert.equal(desktopRing.geometry.userData.ring.glyphStepDegrees, 9);
assert.equal(desktopMetrics.glyphHeight, 0.085 * height * desktopMetrics.worldPerPx);
assert.equal(mobileRing.geometry.userData.ring.glyphStepDegrees, 7.4);
assert.equal(mobileMetrics.glyphHeight, 0.14 * height * mobileMetrics.worldPerPx);
```

Update the exact desktop Hero ring preset to:

```js
position: [-0.39, 0.81, -0.81]
rotation: [0, 0.5, 0.05]
scale: 0.55
opacity: 1
```

Keep the mobile Hero ring preset exactly unchanged.

- [ ] **Step 2: Run focused tests and verify RED**

Run:

```bash
node --test tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs
```

Expected: FAIL because desktop currently uses `7.4°`, glyph-height factor `0.105`, position `[-0.49, 0.81, -0.81]`, rotation Y `0.14`, and scale `0.7`.

- [ ] **Step 3: Implement profile-specific ring calibration**

In `RingText.js`, preserve mobile step `7.4°` and mobile glyph-height factor `0.14`, but use desktop step `9°` and desktop glyph-height factor `0.085`. Store the selected value in `geometry.userData.ring.glyphStepDegrees`; use the same selected radians for placements. Preserve radius, depth ratio, no-bevel geometry, 40 glyphs, depth occlusion, materials, resize and opacity behavior.

In `scenePresets.js`, change only the desktop Hero ring position, Y rotation and scale to the exact values above. Preserve desktop X/Z rotation values, opacity, camera and particles; preserve the entire mobile Hero preset and all non-Hero presets.

- [ ] **Step 4: Run verification**

Run:

```bash
node --test tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs tests/unit/createEditionsScene.test.mjs
npm run test:unit
npm run test:e2e
npm run verify:three-assets
npm run build
```

Expected: all pass, with only the existing large-chunk warning.

- [ ] **Step 5: Self-review and commit**

Confirm only the four allowed files changed and no mobile, asset, DOM, Canvas, route, content, camera, particle, fallback or dependency changes occurred. Commit with:

```bash
git add src/three/RingText.js src/three/scenePresets.js tests/unit/ringText.test.mjs tests/unit/particleField.test.mjs
git commit -m "fix: calibrate desktop ring framing"
```

---

### Task 17: Align the desktop ring word phase and final envelope

**Files:**
- Modify: `src/three/scenePresets.js`
- Modify: `tests/unit/particleField.test.mjs`

**Evidence:** Task 16 matches the source's general center but places the front-facing camera phase between repeated words, so the near arc reads as a tail/head splice. Its envelope is still wider and vertically flatter than the source.

- [ ] **Step 1: Write a failing exact-preset test**

Require the desktop Hero ring preset to be exactly:

```js
position: [-0.39, 0.81, -0.81]
rotation: [-0.04, 0.14, 0.05]
scale: 0.48
opacity: 1
```

Keep the complete mobile Hero preset and all particle/camera/non-Hero presets unchanged.

- [ ] **Step 2: Run RED**

```bash
node --test tests/unit/particleField.test.mjs
```

Expected: FAIL because Task 16 still uses rotation `[0, 0.5, 0.05]` and scale `0.55`.

- [ ] **Step 3: Apply only the locked desktop Hero ring preset**

Change only the desktop branch returned by `createRing(0, profile)` to the exact preset above. Do not change RingText geometry, materials, mobile values, camera, particles, stage transitions or any other files.

- [ ] **Step 4: Verify and commit**

```bash
node --test tests/unit/particleField.test.mjs tests/unit/ringText.test.mjs tests/unit/createEditionsScene.test.mjs
npm run test:unit
npm run test:e2e
npm run verify:three-assets
npm run build
git diff --check
```

Commit only the two files with:

```bash
git add src/three/scenePresets.js tests/unit/particleField.test.mjs
git commit -m "fix: align desktop ring phase"
```
