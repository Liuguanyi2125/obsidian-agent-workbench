# PPTX Bar Grow OpenXML Reference

Use this reference when implementing or debugging Office 365 PPTX bar/column chart animation where bars should appear one by one from the x-axis upward.

## Correct Contract

- On slide entry: no animated bars or labels are visible.
- On click: first bar grows from the x-axis upward.
- After first bar finishes: first label appears; second bar starts; repeat.
- End state: all bars and labels remain visible.

## Recommended Structure

Add replacement bar shapes after the chart frame and hide the original chart series:

```xml
<c:ser>
  <c:spPr>
    <a:noFill/>
    <a:ln><a:noFill/></a:ln>
    <a:effectLst/>
  </c:spPr>
</c:ser>
```

Use `<p:bldLst>` to register animated bars and labels:

```xml
<p:bldLst>
  <p:bldP spid="23" grpId="0" animBg="1"/>
  <p:bldP spid="24" grpId="0" animBg="1"/>
</p:bldLst>
```

For each bar, use `style.visibility`, `ppt_y`, and `ppt_h`.

```xml
<p:set>
  <p:cBhvr>
    <p:cTn id="7" dur="1" fill="hold"/>
    <p:tgtEl><p:spTgt spid="23"/></p:tgtEl>
    <p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>
  </p:cBhvr>
  <p:to><p:strVal val="visible"/></p:to>
</p:set>

<p:anim calcmode="lin" valueType="num">
  <p:cBhvr>
    <p:cTn id="8" dur="620" fill="hold"/>
    <p:tgtEl><p:spTgt spid="23"/></p:tgtEl>
    <p:attrNameLst><p:attrName>ppt_y</p:attrName></p:attrNameLst>
  </p:cBhvr>
  <p:tavLst>
    <p:tav tm="0"><p:val><p:strVal val="#ppt_y+#ppt_h/2"/></p:val></p:tav>
    <p:tav tm="100000"><p:val><p:strVal val="#ppt_y"/></p:val></p:tav>
  </p:tavLst>
</p:anim>

<p:anim calcmode="lin" valueType="num">
  <p:cBhvr>
    <p:cTn id="9" dur="620" fill="hold"/>
    <p:tgtEl><p:spTgt spid="23"/></p:tgtEl>
    <p:attrNameLst><p:attrName>ppt_h</p:attrName></p:attrNameLst>
  </p:cBhvr>
  <p:tavLst>
    <p:tav tm="0"><p:val><p:fltVal val="0"/></p:val></p:tav>
    <p:tav tm="100000"><p:val><p:strVal val="#ppt_h"/></p:val></p:tav>
  </p:tavLst>
</p:anim>
```

## Validation Checklist

- Every animated bar and label appears in `p:bldLst`.
- First bar is `clickEffect`; subsequent bars are `afterEffect`.
- Bars contain no `animEffect` with `filter="fade"` or `filter="wipe(...)"`.
- Bars contain `ppt_y` and `ppt_h`.
- `ppt_y` starts at `#ppt_y+#ppt_h/2`.
- `ppt_h` starts at `0`.
- Labels may use `fade`, but only after their bar finishes.
- Original chart bars are hidden with `a:noFill`.
- Package validates with `unzip -t`.

## Click and Trend-Line Extensions

When the slide has independent sections, each user-controlled section needs its own `clickEffect`. Do not put all panels under the first click unless the user asked for one-click playback.

For connected line charts or bar + line combo charts:

- Use full line segments between data points, not many tiny segments, unless the target explicitly needs a dashed/stuttered build.
- Use `lineInv` for rising segments and `line` for falling segments.
- Keep every segment height positive in `a:xfrm/a:ext/@cy`.
- Fade complete segments if needed; avoid diagonal `wipe`.

PptxGenJS coordinate pattern:

```js
const rises = y2 < y1;
slide.addShape(rises ? pptx.ShapeType.lineInv : pptx.ShapeType.line, {
  x: x1,
  y: Math.min(y1, y2),
  w: x2 - x1,
  h: Math.abs(y2 - y1),
  line: { color, width },
  objectName,
});
```

## Failure Modes From Prior Work

- Native `bldChart` category animation may animate the entire chart instead of each bar.
- Entrance `wipe` can look like top-down reveal or whole-object reveal depending on Office interpretation.
- Mask exit animations can fail to persist hidden state, causing previous bars to disappear again.
- Using `#ppt_y+#ppt_h` pushes the animated bar center below the x-axis; use `#ppt_y+#ppt_h/2`.
- A normal `line` shape with negative height can flip rising diagonal segments in Office and make a trend line fail to connect.
- Too many short faded trend-line pieces can look broken. Use complete connected segments for the final line.
- Overusing `withEffect` makes detailed panel builds appear all at once instead of following the intended sequence.
