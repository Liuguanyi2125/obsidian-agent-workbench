---
name: remotion-animation
description: Standard workflow for chart-first programmatic animation work in Remotion or Office PPTX. Use when Codex needs to create, repair, or replicate animation effects such as sequential chart/bar growth, slide-object entrance timing, click-controlled section builds, bottom-up reveals from an x-axis, connected trend lines, animated data visualizations, or when a user asks for Remotion-style animation logic, PPT/PPTX animation XML, Office 365 animation behavior, chart animation planning, or "remotion做动画".
---

# Remotion Animation

## Core Principle

Treat every animation request as a playback contract, not an effect name. For chart/data animation, first confirm the chart type is right for the analytical goal; then write down the initial state, trigger, per-object order, motion geometry, end state, and validation checks before editing files.

For PPTX work, prefer native editable OpenXML objects and timing. For actual Remotion video work, use Remotion primitives and keep the same contract.

If the user provides a target or failure video, treat the video as the source of truth for playback. Extract frames first, identify the milestone states, then edit. Do not keep guessing from XML alone.

## Workflow

1. **Select or confirm the chart**
   - If the user provides data or an analytical goal and the chart type is not fixed, apply chart-picker logic before animating.
   - Pick exactly one visualization: single chart or one compound chart in the same frame.
   - Detect dual-task requests first: amount + rate, actual + target, total + composition, stage count + conversion, current + cumulative.
   - Prefer readable charts for normal audiences: bar, horizontal bar, line, scatter, pie/donut, map, funnel, bar+line combo, bar+reference line.
   - If this is primarily a "which chart should I use" request, use chart-picker directly and do not build animation yet.

2. **Extract the playback contract**
   - State what is visible on slide/frame entry.
   - State what user action or frame starts the animation.
   - State the order: click, after previous, with previous, or frame offsets.
   - If there are separate narrative sections, decide how many user clicks exist before writing XML. Example: one click for the left panel, another click for the middle panel, another click for the right panel.
   - State what must persist after each step.
   - State the physical mechanism: height growth, scale, crop, motion, opacity, or true chart build.

3. **Choose the animation mechanism**
   - Use geometry for growth/reveal from an axis.
   - Use opacity only for fade-in/fade-out, not for "growing" objects.
   - Avoid masking unless the final hidden/visible state can be proven to persist in the target runtime.
   - Avoid PowerPoint chart-internal category animation when exact per-bar behavior matters; split bars into editable shapes if needed.

4. **Implement with target-native primitives**
   - PPTX: use Presentations skill plus OpenXML package edits. Keep output editable.
   - Remotion: use `<Sequence>`, `interpolate`, and transforms. Keep visual state deterministic by frame.

5. **Validate mechanically**
   - Inspect generated XML or component code for the contract, not just for syntactic validity.
   - Confirm object targets, timing order, formulas, and final-state persistence.
   - For PPTX, confirm `clickEffect` count and targets match the requested click behavior.
   - If a user provides a video, extract frames and compare against the contract. If no video is available, do not claim full Office playback verification; report OpenXML checks.

## Chart Animation Planning

When animating data, match animation to the chart's reading job:

- **Comparison**: reveal bars/items in sorted or left-to-right order; use axis growth for bars, not opacity.
- **Trend**: draw the line over time, then reveal points/labels; avoid fading the whole line at once.
- **Composition**: reveal parts in a meaningful order and keep total context visible; avoid over-animating pie/donut slices when labels carry the message.
- **Distribution**: build bins/dots progressively only if order teaches something; otherwise use a simple reveal and highlight the outlier/range.
- **Relationship**: fade/plot points by group or sequence; animate connecting lines only after nodes are visible.
- **Flow/funnel**: reveal stages in process order; annotate conversion after each stage appears.
- **Compound charts**: animate the primary question first, then the secondary layer. Example: bars for amount first, line for rate second.

Load [references/animated-chart-selection.md](references/animated-chart-selection.md) when the chart type is unclear, the request involves dual-task data, or the animation should explain why one chart form was chosen.

## PPTX Click Build Pattern

For "I click once to animate the left section, click again for the middle, click again for the right":

- Use multiple `nodeType="clickEffect"` roots: one for each user-controlled section.
- Use `afterEffect` inside each section for ordered steps.
- Use `withEffect` only for objects that must appear in the same beat as the previous object, such as text inside a row whose background just appeared.
- Do not use `withEffect` to compress an entire panel's contents; PowerPoint will make the panel feel like it appeared all at once.
- Add every delayed object to `<p:bldLst>` so it is hidden on slide entry.
- Validate the exact click targets. Example: `clickEffect` targets should be `Panel 1 Card`, `Panel 2 Card`, `Panel 3 Card`, not only the first object.

## PPTX Trend Line Pattern

For bar + line combo charts, final visual continuity matters more than the reveal trick:

- Do not split a line into many tiny visible segments if the final line must look continuous. It can look broken in Office playback.
- Do not draw an upward sloped PowerPoint line with a normal `line` shape and negative height. PowerPoint/PptxGenJS can flip it and disconnect the endpoints.
- Use one full line object for each pair of data points. For rising segments, use `lineInv`; for falling segments, use `line`. Always set positive height.
- Avoid `wipe` on diagonal lines; direction is runtime-specific. Fade full line segments or use a true editable freeform/path when exact stroke drawing is required.

PptxGenJS helper:

```js
function trendLine(slide, pptx, x1, y1, x2, y2, opts = {}) {
  const rises = y2 < y1;
  slide.addShape(rises ? pptx.ShapeType.lineInv : pptx.ShapeType.line, {
    x: x1,
    y: Math.min(y1, y2),
    w: x2 - x1,
    h: Math.abs(y2 - y1),
    line: { color: opts.color, width: opts.width },
    objectName: opts.name,
  });
}
```

Validate generated PPTX XML:

- Rising line segments have `a:prstGeom prst="lineInv"`.
- Falling line segments have `a:prstGeom prst="line"`.
- Every trend-line `a:ext/@cy` is positive.
- There are no leftover tiny segment targets if the contract says the line should be continuous.

## PPTX Bar Grow Pattern

For "columns appear one by one from the x-axis upward" in Office 365:

- Hide original chart series fill if replacing chart bars with shapes.
- Add editable rectangle shapes for bars and text shapes for labels.
- Add all animated shapes to `<p:bldLst>` so they are hidden on slide entry.
- First bar uses `nodeType="clickEffect"`; subsequent bars and labels use `nodeType="afterEffect"`.
- For each bar, set visibility then animate geometry:
  - `style.visibility -> visible`
  - `ppt_h: 0 -> #ppt_h`
  - `ppt_y: #ppt_y+#ppt_h/2 -> #ppt_y`
- Do **not** add `fade` or `wipe` to the bar itself.
- Fade labels only after their bar finishes.

Load [references/pptx-bar-grow-openxml.md](references/pptx-bar-grow-openxml.md) when editing PPTX animation XML by hand or diagnosing Office playback mismatches.

Reusable script:

```bash
python scripts/add_pptx_bar_grow_animation.py input.pptx output.pptx --slide 3 --chart 1
```

The script assumes a simple single-series vertical bar/column chart and may need geometry offsets adjusted for a different chart style.

## Remotion Equivalent

For actual Remotion implementations of the same visual idea:

```tsx
const local = frame - startFrame;
const progress = interpolate(local, [0, duration], [0, 1], {
  extrapolateLeft: 'clamp',
  extrapolateRight: 'clamp',
});

<div
  style={{
    height,
    transform: `scaleY(${progress})`,
    transformOrigin: 'bottom',
  }}
/>
```

Use `<Sequence from={barIndex * stagger}>` or explicit `startFrame` values to ensure "bar 2 starts only after bar 1 ends". Keep label opacity separate and start it after the bar's growth duration.

## Known Traps

- `wipe` direction is runtime-specific and easy to invert; it is not the right primitive for exact axis growth.
- A bar with `fade` will look like the entire final rectangle gradually appears.
- PowerPoint `ppt_y` animation uses center semantics in this pattern; use `#ppt_y+#ppt_h/2`, not `#ppt_y+#ppt_h`.
- Exit animations on masks may not keep masks hidden after later effects.
- `withEffect` is useful for grouping a row's text with its background, but overusing it collapses staggered builds into one burst.
- PPTX diagonal lines with negative height can disconnect visually. Use `lineInv` with positive height for rising segments.
- Many tiny faded line segments can look like a broken or dashed line. Prefer complete connected segments, or a true path if the target runtime supports it.
- Passing `unzip -t` only proves package integrity, not animation correctness.
