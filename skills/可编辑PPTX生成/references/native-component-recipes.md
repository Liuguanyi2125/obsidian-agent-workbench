# Native Component Recipes

这个 reference 给 `beauty-first-hybrid` PPTX 使用。目标是让 PPT 原生 shape/text 具备接近 ImageGen 的视觉层次，同时保持可编辑。

## 总原则

- 一个视觉组件不要只用一个 shape。核心卡片、节点、结论块至少 4 层：阴影、主体、内描边、文字。
- 用透明度模拟材质：浅色纸卡用低透明暖白，深色重点卡用深绿实体 + 金色描边。
- 用重复节奏制造高级感：每个节点共享同一套 halo、badge、stem、card、caption 结构。
- 用少量强调色，不要让每个元素都抢焦点。
- 预览像线框稿时，优先增加层次和留白，不要只换颜色。

## 纸卡节点

推荐元素顺序：

```text
1. halo: ellipse, deep primary fill, transparency 70-88
2. ring: ellipse, no fill, brass line, lineTransparency 15-45
3. shadow-soft: roundRect, dark fill, transparency 84-92
4. shadow-tight: roundRect, accent fill, transparency 88-94
5. outer-card: roundRect, warm surface fill, brass line
6. inner-stroke: roundRect, no fill, lighter brass line
7. shine-strip: rect, white fill, transparency 35-90
8. badge: ellipse, primary or accent fill
9. stem: line, brass
10. number: text
11. label: text
12. caption: text
```

适合用于流程、链路、模型节点、决策路径。

## 深色重点节点

用于最终结果、结论、风险、机会、关键动作：

```text
outer-card.fill = primary dark green / graphite / navy
outer-card.line = brass / highlight color
inner-stroke.line = brass with lineTransparency 10-25
label.color = warm paper
badge.fill = accent
badge text.color = dark primary
```

## 连接器

推荐元素顺序：

```text
1. connector-line: line, brass, strokeWidth 1.0-1.4
2. puck-shadow: ellipse, dark fill, transparency 85-92
3. puck: ellipse, warm paper fill, brass line
4. arrow: text "→" or native arrow shape, accent color
```

连接器要承担阅读节奏，不能只是普通箭头。

## 结论卡

推荐元素顺序：

```text
1. panel-shadow: roundRect, dark fill, transparency 70-85
2. deep-panel: roundRect, primary fill
3. accent-bar: rect, accent fill
4. inner-stroke: roundRect, no fill, accent line
5. conclusion: native text, bold, warm paper color
6. optional-subline: native text, muted accent color
```

结论卡要明显高于普通节点，承担页面最后落点。

## 标题区

推荐元素顺序：

```text
1. title-panel-shadow
2. title-panel
3. vertical-accent-bar
4. eyebrow
5. main-title
6. subtitle
7. rule
```

标题区不要过度装饰，但必须和底图产生稳定对比。

## 质量门槛

生成后检查：

- 组件是否能被单独选中。
- 文字是否全是 native text。
- 背景图中是否没有流程骨架、标签槽位、表格或坐标轴。
- 卡片是否有至少 4 层 native 对象。
- 重点节点是否有明显视觉权重差异。
- 连接器是否形成阅读节奏。
- 预览是否比 all-native 线框稿明显更接近 Claude Design 的美感。
