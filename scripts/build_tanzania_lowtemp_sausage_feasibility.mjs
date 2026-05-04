import fs from "node:fs/promises";
import path from "node:path";

const repoRoot = "/Users/fangyuan/Documents/New project";
const projectName = "tanzania-lowtemp-sausage-feasibility";
const outputDir = path.join(repoRoot, "outputs/pptx", projectName);
const sourceTitle = "坦桑尼亚低温烤肠生产加工项目可行性研究报告";
const deckTitle = "坦桑尼亚低温烤肠生产加工项目可行性研究汇报";
const deckSubtitle = "从进口依赖到本土化生产：2000 万总投资、7200 吨/年产能、4 个月落地";
const audience = "跨境投资 / 项目决策层";

const theme = {
  fonts: {
    heading: "PingFang SC",
    body: "PingFang SC",
    mono: "Menlo",
  },
  colors: {
    background: "#F4F3EF",
    surface: "#FFFFFF",
    ink: "#17211B",
    muted: "#5F6B63",
    primary: "#0F6B57",
    accent: "#C7952D",
    soft: "#E7EFE9",
    line: "#C8D3CC",
  },
  radius: 0.12,
  margin: 0.56,
  iconStyle: "thin-line-svg",
};

const C = theme.colors;

const data = {
  snapshot: {
    land: "8000㎡",
    built: "5000㎡",
    capacity: "7200 吨/年",
    investment: "2000 万元",
    schedule: "4 个月",
    team: "50 人",
  },
  market: {
    population: "6380 万",
    age: "17.6 岁",
    urban: "38.5%",
    eacMarket: "48 亿美元",
    growth: "18%+",
    demand2030: "2.8 万吨",
    importGap: "80%+ 依赖进口",
    costAdvantage: "40%+ 成本优势",
  },
  site: {
    port: "18 公里",
    city: "22 公里",
    lease: "20 年",
    water: "200m³/日",
    power: "1250kVA",
    logistics: "A7 / T1 直达东非",
    supply: "冷链、包装、维修齐备",
  },
  production: {
    zones: "16 个功能分区",
    standard: "HACCP / ISO22000",
    shelfLife: "6 个月",
    daily: "24 吨/日",
    hourly: "1 吨/小时",
    annual: "7200 吨/年",
  },
  ramp: ["20%", "40%", "60%", "80%", "100%"],
  direct: {
    revenue: "10125 万元",
    profit: "6142.5 万元",
    payback: "6.5 个月",
    irr: "286.5%",
    price: "67500 元/吨",
    unitProfit: "40950 元/吨",
    daily: "5 吨",
    dailyProfit: "20.475 万元/日",
    channel: "500+ 终端网点",
  },
  distributor: {
    revenue: "3075 万元",
    profit: "1260 万元",
    payback: "11.5 个月",
    irr: "82.3%",
    price: "20500 元/吨",
    unitProfit: "12000 元/吨",
    daily: "5 吨",
    dailyProfit: "6 万元/日",
    channel: "5 个销售区域",
  },
  impact: {
    directJobs: "50 个",
    indirectJobs: "200+ 个",
    tax: "地方财政税源",
    industry: "食品工业化升级",
  },
};

function pct(x, y, w, h) {
  return { unit: "percent", x, y, w, h };
}

function shape(shapeName, x, y, w, h, fill, line = fill, opts = {}) {
  return {
    type: "shape",
    ...pct(x, y, w, h),
    shape: shapeName,
    zIndex: opts.zIndex ?? 10,
    role: opts.role || "structure-shape",
    style: {
      fill,
      line,
      transparency: opts.transparency ?? 0,
      lineTransparency: opts.lineTransparency ?? 0,
      radius: opts.radius,
    },
  };
}

function text(content, x, y, w, h, opts = {}) {
  return {
    type: "text",
    ...pct(x, y, w, h),
    content,
    zIndex: opts.zIndex ?? 60,
    role: opts.role || "editable-text",
    style: {
      fontFace: opts.fontFace || theme.fonts.body,
      fontSize: opts.fontSize ?? 12,
      color: opts.color || C.ink,
      bold: Boolean(opts.bold),
      italic: Boolean(opts.italic),
      align: opts.align,
      fit: opts.fit || "shrink",
      valign: opts.valign || "mid",
      breakLine: opts.breakLine ?? false,
      charSpace: opts.charSpace,
    },
  };
}

function chart(labels, values, x, y, w, h, opts = {}) {
  return {
    type: "chart",
    ...pct(x, y, w, h),
    chartType: opts.chartType || "bar",
    zIndex: opts.zIndex ?? 36,
    role: opts.role || "data-object",
    data: {
      labels,
      values,
      seriesName: opts.seriesName || "Series",
    },
    style: {
      color: opts.color || C.primary,
      axis: opts.axis || C.muted,
      grid: opts.grid || C.line,
      fontFace: opts.fontFace || theme.fonts.body,
      valAxisMaxVal: opts.valAxisMaxVal,
    },
  };
}

function table(rows, x, y, w, h, opts = {}) {
  return {
    type: "table",
    ...pct(x, y, w, h),
    zIndex: opts.zIndex ?? 36,
    role: opts.role || "data-object",
    rows,
    style: {
      border: opts.border || C.line,
      headerFill: opts.headerFill || C.primary,
      headerColor: opts.headerColor || "#FFFFFF",
      fill: opts.fill || C.surface,
      color: opts.color || C.ink,
      fontFace: opts.fontFace || theme.fonts.body,
      fontSize: opts.fontSize || 8.8,
    },
  };
}

function bg() {
  return shape("rect", 0, 0, 100, 100, C.background, C.background, { zIndex: 0, role: "background" });
}

function footer(sectionLabel) {
  return [
    shape("rect", 5.2, 94.7, 89.6, 0.18, C.line, C.line, { zIndex: 5, role: "structure-shape" }),
    text(`${sectionLabel}  ·  ${sourceTitle}  ·  2026.03`, 5.2, 95.4, 68, 2.0, {
      fontSize: 7.8,
      color: C.muted,
      zIndex: 62,
    }),
  ];
}

function header(kicker, title, claim, opts = {}) {
  const titleSize = opts.titleSize || 26;
  return [
    text(kicker, 5.2, 4.8, 28, 2.2, {
      fontSize: 8.5,
      bold: true,
      color: C.primary,
      charSpace: 1.1,
      zIndex: 62,
    }),
    text(title, 5.2, 7.0, 56, opts.titleH || 9.5, {
      fontSize: titleSize,
      bold: true,
      color: C.ink,
      fontFace: theme.fonts.heading,
      zIndex: 62,
    }),
    text(claim, 5.2, opts.claimY || 16.2, 58, opts.claimH || 7.0, {
      fontSize: opts.claimSize || 13.2,
      color: C.muted,
      zIndex: 62,
      fit: "shrink",
    }),
  ];
}

function chip(x, y, w, h, label, fill = C.surface, line = C.line, color = C.ink, opts = {}) {
  return [
    shape("roundRect", x, y, w, h, fill, line, { zIndex: opts.zIndex ?? 20, role: "structure-shape", radius: 0.10 }),
    text(label, x + 0.9, y + 0.5, w - 1.8, h - 1.0, {
      fontSize: opts.fontSize || 9.2,
      color,
      bold: Boolean(opts.bold),
      align: "center",
      zIndex: opts.zIndex ? opts.zIndex + 1 : 21,
      fit: "shrink",
    }),
  ];
}

function metricCard(x, y, w, h, label, value, sub, accent = C.primary, opts = {}) {
  return [
    shape("roundRect", x, y, w, h, C.surface, C.line, { zIndex: 16, radius: 0.12 }),
    shape("rect", x, y, w, 0.45, accent, accent, { zIndex: 18 }),
    text(label, x + 1.0, y + 1.0, w - 2.0, 2.0, {
      fontSize: 8.0,
      color: C.muted,
      zIndex: 22,
      charSpace: 0.6,
    }),
    text(value, x + 1.0, y + 3.0, w - 2.0, 3.8, {
      fontSize: opts.valueSize || 24,
      bold: true,
      color: C.ink,
      fontFace: theme.fonts.heading,
      zIndex: 22,
      fit: "shrink",
    }),
    text(sub, x + 1.0, y + h - 2.2, w - 2.0, 1.3, {
      fontSize: 8.6,
      color: C.muted,
      zIndex: 22,
      fit: "shrink",
    }),
  ];
}

function infoCard(x, y, w, h, title, body, accent = C.primary, opts = {}) {
  return [
    shape("roundRect", x, y, w, h, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    shape("rect", x, y, 0.45, h, accent, accent, { zIndex: 16 }),
    text(title, x + 1.0, y + 0.9, w - 1.5, 2.2, {
      fontSize: 12.5,
      bold: true,
      color: C.ink,
      fontFace: theme.fonts.heading,
      zIndex: 20,
    }),
    text(body, x + 1.0, y + 3.0, w - 1.5, h - 4.0, {
      fontSize: opts.bodySize || 10.8,
      color: C.muted,
      zIndex: 20,
      fit: "shrink",
      valign: "top",
    }),
  ];
}

function bulletPanel(x, y, w, h, title, bullets, accent = C.primary, opts = {}) {
  const elements = [
    shape("roundRect", x, y, w, h, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    shape("rect", x, y, w, 0.38, accent, accent, { zIndex: 16 }),
    text(title, x + 1.0, y + 0.9, w - 2.0, 2.0, {
      fontSize: 12.8,
      bold: true,
      color: C.ink,
      fontFace: theme.fonts.heading,
      zIndex: 20,
    }),
  ];
  bullets.slice(0, 5).forEach((bullet, index) => {
    elements.push(
      shape("ellipse", x + 1.0, y + 3.2 + index * 1.05, 0.35, 0.35, accent, accent, { zIndex: 18 }),
      text(bullet, x + 1.6, y + 3.0 + index * 1.05, w - 2.4, 0.9, {
        fontSize: opts.bodySize || 10.6,
        color: C.ink,
        zIndex: 20,
        fit: "shrink",
      }),
    );
  });
  return elements;
}

function stepPill(x, y, w, h, label, fill = C.surface, line = C.line, color = C.ink, opts = {}) {
  return [
    shape("roundRect", x, y, w, h, fill, line, { zIndex: opts.zIndex ?? 18, radius: 0.12 }),
    text(label, x + 0.6, y + 0.45, w - 1.2, h - 0.9, {
      fontSize: opts.fontSize || 9.3,
      color,
      bold: Boolean(opts.bold),
      zIndex: (opts.zIndex ?? 18) + 1,
      fit: "shrink",
      align: "center",
    }),
  ];
}

function labelTag(x, y, w, h, label, fill, color = "#FFFFFF", opts = {}) {
  return [
    shape("roundRect", x, y, w, h, fill, fill, { zIndex: opts.zIndex ?? 24, radius: 0.12 }),
    text(label, x + 0.5, y + 0.25, w - 1.0, h - 0.5, {
      fontSize: opts.fontSize || 8.5,
      color,
      bold: true,
      align: "center",
      zIndex: (opts.zIndex ?? 24) + 1,
      fit: "shrink",
    }),
  ];
}

function lineRect(x, y, w, h, color, opts = {}) {
  return shape("rect", x, y, w, h, color, color, { zIndex: opts.zIndex ?? 12, transparency: opts.transparency ?? 0 });
}

function slideCover() {
  const elements = [
    bg(),
    shape("rect", 0, 0, 100, 100, C.background, C.background, { zIndex: 1 }),
    shape("rect", 0, 0, 100, 100, C.soft, C.soft, { zIndex: 2, transparency: 40 }),
    shape("parallelogram", 57, 10, 35, 72, C.primary, C.primary, { zIndex: 8, transparency: 86 }),
    shape("roundRect", 61, 14, 29, 18, "#FFFFFF", C.line, { zIndex: 10, radius: 0.10 }),
    shape("roundRect", 68, 35, 22, 11, C.surface, C.line, { zIndex: 12, radius: 0.10 }),
    shape("roundRect", 61, 50, 29, 17, C.surface, C.line, { zIndex: 12, radius: 0.10 }),
    shape("roundRect", 64, 69, 24, 12, C.surface, C.line, { zIndex: 12, radius: 0.10 }),
    shape("rect", 58, 16, 4.5, 3, C.accent, C.accent, { zIndex: 11, transparency: 10 }),
    shape("rect", 58, 23, 9, 1.1, C.primary, C.primary, { zIndex: 11, transparency: 20 }),
    shape("rect", 58, 26, 13, 1.1, C.primary, C.primary, { zIndex: 11, transparency: 32 }),
    shape("rect", 58, 29, 18, 1.1, C.primary, C.primary, { zIndex: 11, transparency: 42 }),
    ...labelTag(5.2, 5.0, 20, 3.8, "FEASIBILITY REPORT", C.primary, "#FFFFFF", { fontSize: 8.5 }),
    text("坦桑尼亚低温烤肠\n生产加工项目", 5.2, 10.2, 42, 16, {
      fontSize: 28,
      bold: true,
      fontFace: theme.fonts.heading,
      color: C.ink,
      zIndex: 62,
    }),
    text("可行性研究汇报", 5.2, 29.2, 25, 6.8, {
      fontSize: 17,
      color: C.muted,
      zIndex: 62,
    }),
    text(deckSubtitle, 5.2, 37.5, 41, 8.8, {
      fontSize: 12.8,
      color: C.muted,
      zIndex: 62,
    }),
    text("达累斯萨拉姆 · 基加博尼工业园区", 5.2, 48.8, 28, 4.0, {
      fontSize: 11.4,
      bold: true,
      color: C.primary,
      zIndex: 62,
    }),
    text("2026.03", 5.2, 55.0, 10, 3.0, {
      fontSize: 10.2,
      color: C.muted,
      zIndex: 62,
    }),
    text("8000㎡  ·  5000㎡  ·  2000万元  ·  7200吨/年", 5.2, 78.0, 44, 4.2, {
      fontSize: 10.8,
      color: C.ink,
      bold: true,
      zIndex: 62,
    }),
    ...chip(5.2, 84.0, 11, 4.2, "8000㎡ 用地", C.surface, C.line, C.ink, { bold: true }),
    ...chip(17.2, 84.0, 11, 4.2, "4 个月工期", C.surface, C.line, C.ink, { bold: true }),
    ...chip(29.2, 84.0, 11, 4.2, "50 人团队", C.surface, C.line, C.ink, { bold: true }),
    text("本土化生产、全渠道布局、品牌化运营", 62.5, 17.5, 22, 10, {
      fontSize: 13.5,
      bold: true,
      color: C.primary,
      zIndex: 62,
      align: "center",
    }),
    text("1 吨/小时", 72.0, 42.0, 11, 4.5, {
      fontSize: 22,
      bold: true,
      fontFace: theme.fonts.heading,
      color: C.ink,
      zIndex: 62,
      align: "center",
    }),
    text("24 吨/日", 72.0, 54.0, 11, 4.5, {
      fontSize: 15,
      color: C.muted,
      zIndex: 62,
      align: "center",
    }),
    text("7200 吨/年", 68.5, 72.0, 18, 4.5, {
      fontSize: 18,
      bold: true,
      color: C.primary,
      zIndex: 62,
      align: "center",
    }),
    text("标准化工厂 / 冷链 / 终端 / 经销", 61.0, 82.5, 28, 5.5, {
      fontSize: 10.3,
      color: C.muted,
      zIndex: 62,
      align: "center",
    }),
  ];
  return { id: "slide-01-cover", kind: "custom", title: deckTitle, notes: "封面采用原生形状与文本，避免整页位图。", minObjects: 12, elements };
}

function slideSummary() {
  const elements = [
    bg(),
    ...header("01 / 项目概览", "六个数字先讲清楚这件事", "这不是单一产线扩建，而是用本土化工厂把进口依赖、渠道控制和财务回报同时做起来。", {
      titleSize: 24,
      claimY: 16.8,
      claimH: 5.4,
      claimSize: 12.8,
    }),
    ...metricCard(5.2, 25.0, 18.4, 16.0, "项目用地", data.snapshot.land, "约 12 亩", C.primary, { valueSize: 22 }),
    ...metricCard(25.0, 25.0, 18.4, 16.0, "建筑规模", data.snapshot.built, "单层钢结构厂房+配套", C.accent, { valueSize: 22 }),
    ...metricCard(44.8, 25.0, 18.4, 16.0, "设计产能", data.snapshot.capacity, "三班倒日产 24 吨", C.primary, { valueSize: 20 }),
    ...metricCard(5.2, 43.5, 18.4, 16.0, "总投资", data.snapshot.investment, "全部自有资金", C.accent, { valueSize: 22 }),
    ...metricCard(25.0, 43.5, 18.4, 16.0, "建设周期", data.snapshot.schedule, "3-5 个月可灵活调整", C.primary, { valueSize: 22 }),
    ...metricCard(44.8, 43.5, 18.4, 16.0, "配置团队", data.snapshot.team, "中方 5 / 本地 45", C.accent, { valueSize: 22 }),
    ...infoCard(66.8, 24.8, 27.8, 34.6, "三条核心判断", "1. 坦桑尼亚低温烤肠市场存在显著供给空白。\n2. 本地原料、园区基础设施与中国技术都能接上。\n3. 双模式销售让利润和回收速度都可被验证。", C.primary, { bodySize: 11.2 }),
    shape("roundRect", 5.2, 65.2, 89.4, 11.5, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("一句话结论", 7.0, 67.0, 12, 2.0, {
      fontSize: 9.0,
      bold: true,
      color: C.primary,
      charSpace: 0.8,
      zIndex: 20,
    }),
    text("项目的关键不是“有没有产线”，而是“能不能把本地原料、渠道和品牌一起装进一个可复制的经营模型”。", 7.0, 69.6, 77, 4.2, {
      fontSize: 13.4,
      bold: true,
      color: C.ink,
      zIndex: 20,
      fit: "shrink",
    }),
    ...labelTag(82.2, 67.2, 11.5, 4.2, "本土化", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    ...labelTag(82.2, 71.8, 11.5, 4.2, "全渠道", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
  ];
  return { id: "slide-02-summary", kind: "custom", title: "六个数字先讲清楚这件事", notes: "项目总览页。", minObjects: 12, elements: [...elements, ...footer("02 / 项目概览")] };
}

function slideMarket() {
  const elements = [
    bg(),
    ...header("02 / 市场窗口", "需求在长，供给还没跟上", "坦桑尼亚的人口结构、城市化和消费升级，已经把低温烤肠推到一个可规模化切入的窗口。", {
      titleSize: 24,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    ...metricCard(5.2, 25.0, 16.3, 15.5, "总人口", data.market.population, "年轻人口基数大", C.primary, { valueSize: 21 }),
    ...metricCard(22.4, 25.0, 16.3, 15.5, "平均年龄", data.market.age, "消费行为更年轻化", C.accent, { valueSize: 21 }),
    ...metricCard(39.6, 25.0, 16.3, 15.5, "城市化率", data.market.urban, "城市消费快速扩张", C.primary, { valueSize: 21 }),
    ...metricCard(5.2, 42.2, 16.3, 15.5, "东非市场规模", data.market.eacMarket, "2025 年", C.accent, { valueSize: 18 }),
    ...metricCard(22.4, 42.2, 16.3, 15.5, "年均增速", data.market.growth, "低温肉制品更快", C.primary, { valueSize: 22 }),
    ...metricCard(39.6, 42.2, 16.3, 15.5, "2030 需求量", data.market.demand2030, "年均增速 18%+", C.accent, { valueSize: 20 }),
    ...infoCard(61.6, 25.0, 32.2, 32.8, "市场机会的三层逻辑", "人口年轻化\n消费升级\n城市化提升", C.primary, { bodySize: 13 }),
    text("→", 71.0, 33.3, 4.0, 4.0, { fontSize: 24, color: C.primary, bold: true, align: "center", zIndex: 22 }),
    text("→", 71.0, 41.3, 4.0, 4.0, { fontSize: 24, color: C.accent, bold: true, align: "center", zIndex: 22 }),
    shape("roundRect", 64.0, 49.0, 25.0, 6.4, C.soft, C.soft, { zIndex: 15, radius: 0.10 }),
    text("本土化生产成为替代进口的现实路径", 65.2, 51.0, 22.5, 2.5, {
      fontSize: 12.5,
      bold: true,
      color: C.primary,
      zIndex: 22,
      align: "center",
    }),
    ...labelTag(64.0, 57.0, 10.4, 4.0, data.market.importGap, C.primary, "#FFFFFF", { fontSize: 8.5, zIndex: 20 }),
    ...labelTag(75.1, 57.0, 10.4, 4.0, data.market.costAdvantage, C.accent, "#FFFFFF", { fontSize: 8.5, zIndex: 20 }),
    text("报告判断：进口产品与本地小作坊并存，但缺少规模化、标准化、品牌化的本土生产者。", 5.2, 66.5, 89.0, 5.0, {
      fontSize: 11.8,
      color: C.muted,
      zIndex: 22,
      fit: "shrink",
    }),
    ...footer("03 / 市场窗口"),
  ];
  return { id: "slide-03-market", kind: "custom", title: "需求在长，供给还没跟上", notes: "市场窗口页。", minObjects: 12, elements };
}

function slideModes() {
  const leftBullets = [
    "工厂生产 → 自有冷链配送 → 自营 / 合作终端 → 消费者",
    "铺设 500+ 终端网点，覆盖商超、便利店、餐饮、学校食堂",
    "赚取从生产到终端的全部利润",
    "渠道建设周期约 3 个月",
  ];
  const rightBullets = [
    "工厂生产 → 区域经销商 → 终端网点 → 消费者",
    "坦桑尼亚划分 5 个销售区域，逐步铺货",
    "市场拓展更快，回款更稳",
    "渠道建设周期约 6 个月",
  ];
  const elements = [
    bg(),
    ...header("03 / 商业模式", "项目不是单一工厂，而是可切换的双模式平台", "同一条产线可以先走经销商放量，再逐步把利润端抬到终端。", {
      titleSize: 23,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    ...bulletPanel(5.2, 25.0, 42.2, 39.0, "模式一 · 工厂直供终端", leftBullets, C.primary, { bodySize: 10.8 }),
    ...bulletPanel(52.6, 25.0, 42.2, 39.0, "模式二 · 工厂批发经销商", rightBullets, C.accent, { bodySize: 10.8 }),
    ...labelTag(36.0, 66.5, 28.0, 4.4, "同一底盘，两种打法", C.soft, C.primary, { fontSize: 9.2 }),
    text("前期用经销商模式快速铺货，后期提高直供终端占比，利润最大化。", 10.0, 73.2, 80.0, 4.0, {
      fontSize: 12.1,
      color: C.ink,
      bold: true,
      align: "center",
      zIndex: 22,
    }),
    ...footer("04 / 商业模式"),
  ];
  return { id: "slide-04-modes", kind: "custom", title: "项目不是单一工厂，而是可切换的双模式平台", notes: "商业模式页。", minObjects: 10, elements };
}

function slideSite() {
  const elements = [
    bg(),
    ...header("04 / 选址与要素", "选址决定的是速度、成本和合规", "基加博尼工业园区同时满足港口、物流、基础设施和外资优惠。", {
      titleSize: 24,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    shape("roundRect", 5.2, 25.0, 42.0, 50.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    shape("rect", 6.4, 26.4, 10.0, 2.6, C.primary, C.primary, { zIndex: 16, transparency: 16 }),
    text("达累斯萨拉姆\n基加博尼工业园区", 6.9, 27.0, 9.0, 4.8, {
      fontSize: 13.3,
      bold: true,
      color: C.ink,
      zIndex: 22,
      align: "center",
    }),
    ...labelTag(6.4, 33.0, 12.0, 4.2, `港口 ${data.site.port}`, C.soft, C.primary, { fontSize: 8.6, zIndex: 20 }),
    ...labelTag(19.4, 33.0, 12.0, 4.2, `市中心 ${data.site.city}`, C.soft, C.primary, { fontSize: 8.6, zIndex: 20 }),
    ...labelTag(32.4, 33.0, 12.0, 4.2, "工业用地 8000㎡", C.soft, C.primary, { fontSize: 8.6, zIndex: 20 }),
    ...labelTag(6.4, 38.2, 13.4, 4.2, data.site.lease, C.surface, C.accent, { fontSize: 8.6, zIndex: 20 }),
    text("国家级工业园区 · 食品加工重点产业 · 20 年租赁协议", 6.8, 45.0, 34.0, 4.8, {
      fontSize: 11.6,
      color: C.muted,
      zIndex: 22,
      fit: "shrink",
    }),
    text(data.site.logistics, 6.8, 51.5, 34.0, 4.0, {
      fontSize: 12.2,
      bold: true,
      color: C.primary,
      zIndex: 22,
      align: "center",
    }),
    text(data.site.supply, 6.8, 56.8, 34.0, 4.0, {
      fontSize: 10.8,
      color: C.muted,
      zIndex: 22,
      align: "center",
    }),
    ...metricCard(52.6, 25.0, 17.4, 15.8, "供水能力", data.site.water, "满足生产、生活和消防", C.primary, { valueSize: 20 }),
    ...metricCard(70.8, 25.0, 17.4, 15.8, "供电条件", data.site.power, "配套 1250kVA 变压器", C.accent, { valueSize: 20 }),
    ...metricCard(52.6, 42.0, 17.4, 15.8, "物流条件", data.site.logistics, "直连中国 / 东非市场", C.primary, { valueSize: 16 }),
    ...metricCard(70.8, 42.0, 17.4, 15.8, "产业配套", data.site.supply, "周边冷链、包装、维修", C.accent, { valueSize: 16 }),
    ...infoCard(52.6, 59.0, 35.6, 16.0, "原料要素", "鸡肉、猪肉、牛肉本地供应充足，价格比国内低 30%-40%。\n原料、辅料、包材均可做成双渠道保障。", C.primary, { bodySize: 10.9 }),
    ...footer("05 / 选址与要素"),
  ];
  return { id: "slide-05-site", kind: "custom", title: "选址决定的是速度、成本和合规", notes: "选址与要素保障页。", minObjects: 12, elements };
}

function slideProduction() {
  const steps = ["原料验收", "低温解冻", "斩拌腌制", "灌肠成型", "蒸煮冷却"];
  const elements = [
    bg(),
    ...header("05 / 技术与设备", "5000㎡厂房要装下的是一条标准化、可追溯的食品链", "工艺、冷链、质量和环保一起设计，才能支撑规模化和东非标准。", {
      titleSize: 22,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    shape("roundRect", 5.2, 25.0, 53.0, 32.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("生产流程", 7.0, 26.7, 10, 2.0, {
      fontSize: 10.0,
      bold: true,
      color: C.primary,
      charSpace: 0.7,
      zIndex: 20,
    }),
  ];
  steps.forEach((step, index) => {
    const x = 7.0 + index * 9.85;
    elements.push(
      ...stepPill(x, 31.0, 8.3, 10.0, step, index % 2 === 0 ? C.soft : C.surface, C.line, index % 2 === 0 ? C.primary : C.ink, { fontSize: 8.7, bold: true }),
    );
    if (index < steps.length - 1) {
      elements.push(text("→", x + 8.35, 35.0, 1.2, 2.0, { fontSize: 18, color: C.primary, bold: true, align: "center", zIndex: 22 }));
    }
  });
  elements.push(
    ...chip(7.0, 44.6, 10.0, 4.2, `16 个功能分区`, C.surface, C.line, C.primary, { bold: true }),
    ...chip(18.0, 44.6, 11.6, 4.2, `HACCP / ISO22000`, C.surface, C.line, C.primary, { bold: true }),
    ...chip(30.6, 44.6, 10.0, 4.2, `保质期 6 个月`, C.surface, C.line, C.accent, { bold: true }),
    ...chip(41.6, 44.6, 13.0, 4.2, `标准化、自动化、可追溯`, C.soft, C.soft, C.primary, { bold: true }),
    table(
      [
        ["设备 / 工程", "投资（万元）", "作用"],
        ["核心生产设备", "560", "主生产线"],
        ["冷库建设", "240", "原料与成品冷链"],
        ["车间装修与洁净工程", "225", "食品级环境"],
        ["制冷系统", "200", "稳定低温链条"],
        ["速冻库及单冻机", "80", "快速降温与锁鲜"],
        ["终端烤肠机配套", "26", "门店终端设备"],
        ["备品备件 / 工具", "50", "维护与保障"],
      ],
      61.0,
      25.0,
      33.8,
      38.2,
      { fontSize: 8.4, zIndex: 36 },
    ),
    text("关键指标：1 吨/小时 · 24 吨/日 · 7200 吨/年", 5.2, 68.0, 48.0, 3.0, {
      fontSize: 11.6,
      bold: true,
      color: C.ink,
      zIndex: 22,
    }),
    ...footer("06 / 技术与设备"),
  );
  return { id: "slide-06-production", kind: "custom", title: "5000㎡厂房要装下的是一条标准化、可追溯的食品链", notes: "技术与设备页。", minObjects: 12, elements };
}

function slideTimeline() {
  const elements = [
    bg(),
    ...header("06 / 建设与组织", "4 个月不是压缩质量，而是把动作并行化", "土建、设备、清关、安装和试产同时推进，才能把窗口期吃下来。", {
      titleSize: 22,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    shape("roundRect", 5.2, 25.0, 59.0, 29.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("建设工期 4 个月 / 120 天", 7.0, 26.5, 22, 2.0, {
      fontSize: 10.0,
      bold: true,
      color: C.primary,
      charSpace: 0.7,
      zIndex: 20,
    }),
  ];
  const phases = [
    { label: "前期准备 / 许可", x: 7.0, w: 12.0 },
    { label: "土建施工 / 公用工程", x: 19.3, w: 12.8 },
    { label: "设备海运 / 清关", x: 32.3, w: 10.0 },
    { label: "安装调试 / 培训", x: 42.6, w: 10.2 },
    { label: "试产 / 达产爬坡", x: 53.1, w: 8.0 },
  ];
  elements.push(
    lineRect(7.0, 30.0, 54.0, 0.4, C.line, { zIndex: 15 }),
    text("M1", 7.0, 27.5, 4.0, 2.0, { fontSize: 8.0, color: C.muted, zIndex: 20 }),
    text("M2", 20.5, 27.5, 4.0, 2.0, { fontSize: 8.0, color: C.muted, zIndex: 20 }),
    text("M3", 34.0, 27.5, 4.0, 2.0, { fontSize: 8.0, color: C.muted, zIndex: 20 }),
    text("M4", 47.0, 27.5, 4.0, 2.0, { fontSize: 8.0, color: C.muted, zIndex: 20 }),
  );
  phases.forEach((phase, index) => {
    elements.push(
      ...stepPill(phase.x, 31.2, phase.w, 9.2, phase.label, index % 2 === 0 ? C.soft : C.surface, C.line, C.ink, { fontSize: 8.2, bold: true }),
    );
  });
  elements.push(
    shape("roundRect", 5.2, 56.0, 59.0, 17.2, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("达产爬坡", 7.0, 57.6, 12, 2.0, { fontSize: 10.0, bold: true, color: C.accent, zIndex: 20, charSpace: 0.7 }),
  );
  const rampWidths = [8.0, 11.0, 14.5, 18.0, 22.0];
  data.ramp.forEach((v, index) => {
    const x = 7.0 + index * 9.7;
    elements.push(
      shape("roundRect", x, 61.0 - index * 0.6, 7.5, rampWidths[index] * 0.22, index % 2 === 0 ? C.primary : C.accent, index % 2 === 0 ? C.primary : C.accent, { zIndex: 18, radius: 0.10, transparency: 12 }),
      text(v, x, 66.3, 7.5, 2.0, { fontSize: 10, bold: true, color: C.ink, align: "center", zIndex: 22 }),
    );
  });
  elements.push(
    ...metricCard(67.0, 25.0, 11.0, 13.0, "第 1 个月", "20%", "日均 5 吨", C.primary, { valueSize: 18 }),
    ...metricCard(79.0, 25.0, 11.0, 13.0, "第 3 个月", "40%", "渠道铺开", C.accent, { valueSize: 18 }),
    ...metricCard(67.0, 39.5, 11.0, 13.0, "第 6 个月", "60%", "产能释放", C.primary, { valueSize: 18 }),
    ...metricCard(79.0, 39.5, 11.0, 13.0, "第 12 个月", "80%", "基本成熟", C.accent, { valueSize: 18 }),
    ...metricCard(67.0, 54.0, 23.0, 17.0, "团队配置", data.snapshot.team, "中方 5 + 本地 45", C.primary, { valueSize: 20 }),
    text("生产、品控、销售、物流、财务同步搭建", 69.0, 63.2, 18.5, 4.0, { fontSize: 10.8, color: C.muted, zIndex: 22, align: "center" }),
    ...footer("07 / 建设与组织"),
  );
  return { id: "slide-07-timeline", kind: "custom", title: "4 个月不是压缩质量，而是把动作并行化", notes: "建设与组织页。", minObjects: 14, elements };
}

function slideOperations() {
  const elements = [
    bg(),
    ...header("07 / 运营模型", "供应链和渠道要同步搭起来", "原料、辅料、包材和销售端，必须在同一时间锁定。", {
      titleSize: 23,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    shape("roundRect", 37.0, 35.0, 20.0, 16.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("生产基地", 40.0, 39.0, 14.0, 4.0, { fontSize: 14.5, bold: true, color: C.primary, align: "center", zIndex: 22 }),
    text("质量追溯 / 冷链 / 品牌", 38.0, 44.5, 18.0, 3.0, { fontSize: 9.6, color: C.muted, align: "center", zIndex: 22 }),
    shape("roundRect", 12.0, 24.0, 18.0, 10.0, C.soft, C.soft, { zIndex: 14, radius: 0.10 }),
    text("本地养殖屠宰\n3-5 家长期合作", 13.5, 26.0, 15.0, 5.0, { fontSize: 11, bold: true, color: C.ink, align: "center", zIndex: 22 }),
    shape("roundRect", 69.0, 24.0, 18.0, 10.0, C.soft, C.soft, { zIndex: 14, radius: 0.10 }),
    text("中国进口\n辅料 / 包材", 70.6, 26.0, 14.0, 5.0, { fontSize: 11, bold: true, color: C.ink, align: "center", zIndex: 22 }),
    shape("roundRect", 12.0, 60.0, 18.0, 10.0, C.soft, C.soft, { zIndex: 14, radius: 0.10 }),
    text("直供终端\n500+ 网点", 13.5, 62.0, 15.0, 5.0, { fontSize: 11, bold: true, color: C.ink, align: "center", zIndex: 22 }),
    shape("roundRect", 69.0, 60.0, 18.0, 10.0, C.soft, C.soft, { zIndex: 14, radius: 0.10 }),
    text("经销商网络\n5 个区域", 70.6, 62.0, 14.0, 5.0, { fontSize: 11, bold: true, color: C.ink, align: "center", zIndex: 22 }),
    lineRect(30.5, 29.0, 6.0, 0.4, C.line, { zIndex: 12 }),
    lineRect(57.0, 29.0, 12.0, 0.4, C.line, { zIndex: 12 }),
    lineRect(30.5, 64.0, 6.0, 0.4, C.line, { zIndex: 12 }),
    lineRect(57.0, 64.0, 12.0, 0.4, C.line, { zIndex: 12 }),
    lineRect(49.5, 34.0, 0.4, 1.0, C.line, { zIndex: 12 }),
    lineRect(49.5, 50.0, 0.4, 1.0, C.line, { zIndex: 12 }),
    ...infoCard(5.2, 24.0, 23.5, 12.0, "原料体系", "鸡肉、猪肉、牛肉来自本地规模化养殖与屠宰体系。\n辅料、包材使用本地采购 + 中国进口的双渠道结构。", C.primary, { bodySize: 10.3 }),
    ...infoCard(71.0, 74.0, 23.8, 12.0, "数字化管控", "MES、WMS、CRM 贯通生产、库存、销售和回款。\n每批产品可追溯到原料、工序和配送。", C.accent, { bodySize: 10.3 }),
    ...footer("08 / 运营模型"),
  ];
  return { id: "slide-08-operations", kind: "custom", title: "供应链和渠道要同步搭起来", notes: "运营模型页。", minObjects: 14, elements };
}

function slideFinanceDirect() {
  const elements = [
    bg(),
    ...header("08 / 财务测算 A", "直供终端模式的收益弹性最高", "当渠道掌控力建立起来，利润和回收速度都明显优于批发模式。", {
      titleSize: 23,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    ...metricCard(5.2, 25.0, 17.0, 16.0, "年营业收入", data.direct.revenue, "1500 吨销量", C.primary, { valueSize: 20 }),
    ...metricCard(23.2, 25.0, 17.0, 16.0, "年净利润", data.direct.profit, "达产年", C.accent, { valueSize: 20 }),
    ...metricCard(41.2, 25.0, 17.0, 16.0, "静态回收期", data.direct.payback, "含 3 个月渠道建设", C.primary, { valueSize: 19 }),
    ...metricCard(59.2, 25.0, 17.0, 16.0, "税后 IRR", data.direct.irr, "项目计算期 10 年", C.accent, { valueSize: 19 }),
    ...infoCard(5.2, 44.0, 41.0, 29.0, "单位经济", `终端销售单价：${data.direct.price}\n生产成本：8500 元/吨\n吨净利润：${data.direct.unitProfit}\n日均销售：${data.direct.daily}\n日均净利润：${data.direct.dailyProfit}`, C.primary, { bodySize: 11.0 }),
    ...infoCard(48.0, 44.0, 47.2, 29.0, "渠道特征", `铺设 ${data.direct.channel}\n覆盖商超、餐饮、学校食堂和街头网点。\n品牌直接触达消费者，利润空间最大。`, C.accent, { bodySize: 11.0 }),
    text("报告前置结论：模式一利润最好，也是项目在市场成熟后最值得放大的方向。", 5.2, 77.8, 90.0, 4.5, {
      fontSize: 12.0,
      bold: true,
      color: C.ink,
      zIndex: 22,
      align: "center",
    }),
    ...footer("09 / 财务测算 A"),
  ];
  return { id: "slide-09-finance-direct", kind: "custom", title: "直供终端模式的收益弹性最高", notes: "财务测算 A 页。", minObjects: 12, elements };
}

function slideFinanceCompare() {
  const elements = [
    bg(),
    ...header("09 / 财务测算 B", "经销商模式回报更稳，但上限较低", "两种模式不是二选一，而是先经销、后直供。", {
      titleSize: 23,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    shape("roundRect", 5.2, 25.0, 31.0, 24.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("税后 IRR 对比", 7.0, 26.7, 14, 2.0, { fontSize: 10.0, bold: true, color: C.primary, zIndex: 20, charSpace: 0.7 }),
    text("直供终端", 7.0, 31.5, 6.0, 1.6, { fontSize: 9.0, color: C.muted, zIndex: 20 }),
    text("批发经销商", 7.0, 36.8, 6.0, 1.6, { fontSize: 9.0, color: C.muted, zIndex: 20 }),
    shape("roundRect", 13.2, 31.3, 19.0, 2.6, C.soft, C.soft, { zIndex: 16, radius: 0.10 }),
    shape("roundRect", 13.2, 36.6, 19.0, 2.6, C.soft, C.soft, { zIndex: 16, radius: 0.10 }),
    shape("roundRect", 13.2, 31.3, 18.1, 2.6, C.primary, C.primary, { zIndex: 17, radius: 0.10 }),
    shape("roundRect", 13.2, 36.6, 5.2, 2.6, C.accent, C.accent, { zIndex: 17, radius: 0.10 }),
    text("286.5%", 32.2, 31.2, 3.2, 2.0, { fontSize: 10.0, bold: true, color: C.primary, zIndex: 20, align: "right" }),
    text("82.3%", 32.2, 36.5, 3.2, 2.0, { fontSize: 10.0, bold: true, color: C.accent, zIndex: 20, align: "right" }),
    text("直供终端的回报强度明显更高。", 7.0, 42.2, 24.0, 2.2, { fontSize: 9.4, color: C.muted, zIndex: 20 }),
    shape("roundRect", 40.5, 25.0, 53.0, 24.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("模式对比", 42.2, 26.5, 12, 2.0, { fontSize: 10.0, bold: true, color: C.primary, zIndex: 20, charSpace: 0.7 }),
    table(
      [
        ["模式", "年收入", "年净利润", "静态回收期", "税后 IRR"],
        ["直供终端", data.direct.revenue, data.direct.profit, data.direct.payback, data.direct.irr],
        ["批发经销商", data.distributor.revenue, data.distributor.profit, data.distributor.payback, data.distributor.irr],
      ],
      42.2,
      29.0,
      53.0,
      16.8,
      { fontSize: 8.4, zIndex: 36 },
    ),
    ...metricCard(5.2, 52.5, 17.8, 14.0, "出厂价 / 吨", data.distributor.price, "批发模式", C.accent, { valueSize: 18 }),
    ...metricCard(24.0, 52.5, 17.8, 14.0, "吨利润", data.distributor.unitProfit, "更稳健", C.primary, { valueSize: 18 }),
    ...metricCard(42.8, 52.5, 17.8, 14.0, "渠道周期", "6 个月", "完成全国经销网络", C.accent, { valueSize: 18 }),
    ...metricCard(61.6, 52.5, 17.8, 14.0, "敏感性结论", "仍高于 10% 基准", "抗风险能力强", C.primary, { valueSize: 15 }),
    ...labelTag(5.2, 70.2, 14.6, 4.2, "收入 -10% 仍有 228.3%", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    ...labelTag(20.6, 70.2, 14.6, 4.2, "成本 +10% 仍有 235.6%", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    ...labelTag(36.0, 70.2, 14.6, 4.2, "固定资产 +10% 仍有 258.7%", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    text("报告判断：经销商模式是更稳健的起量方式，直供终端才是长期利润上限。", 53.5, 70.8, 40.0, 4.0, {
      fontSize: 11.3,
      bold: true,
      color: C.ink,
      zIndex: 22,
      align: "center",
    }),
    ...footer("10 / 财务测算 B"),
  ];
  return { id: "slide-10-finance-compare", kind: "custom", title: "经销商模式回报更稳，但上限较低", notes: "财务测算 B 页。", minObjects: 14, elements };
}

function slideImpactRisk() {
  const riskBullets = {
    policy: "政策变化 / 审批进度",
    market: "价格战 / 品牌认知",
    supply: "原料 / 冷链 / 包材",
    fx: "汇率波动 / 通胀",
  };
  const elements = [
    bg(),
    ...header("10 / 影响与风险", "项目的外溢价值大于工厂本身", "就业、产业链、税收和食品安全，构成了项目的公共价值。", {
      titleSize: 23,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    ...infoCard(5.2, 25.0, 21.0, 14.0, "直接就业", `${data.impact.directJobs}\n本地员工与管理团队`, C.primary, { bodySize: 10.2 }),
    ...infoCard(28.0, 25.0, 21.0, 14.0, "间接就业", `${data.impact.indirectJobs}\n带动养殖、物流、包装`, C.accent, { bodySize: 10.2 }),
    ...infoCard(5.2, 41.0, 21.0, 14.0, "地方税源", `${data.impact.tax}\n带动财政收入增长`, C.primary, { bodySize: 10.2 }),
    ...infoCard(28.0, 41.0, 21.0, 14.0, "产业外溢", `${data.impact.industry}\n推动本地食品工业升级`, C.accent, { bodySize: 10.2 }),
    shape("roundRect", 53.0, 25.0, 42.0, 30.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("核心风险与对策", 55.0, 26.5, 12, 2.0, { fontSize: 10.0, bold: true, color: C.primary, zIndex: 20, charSpace: 0.7 }),
    ...chip(55.0, 31.0, 16.0, 4.2, riskBullets.policy, C.soft, C.line, C.ink, { bold: true, fontSize: 8.4 }),
    ...chip(72.0, 31.0, 20.0, 4.2, "正式协议 / 律师审核 / 备案前置", C.surface, C.line, C.primary, { bold: true, fontSize: 8.2 }),
    ...chip(55.0, 36.2, 16.0, 4.2, riskBullets.market, C.soft, C.line, C.ink, { bold: true, fontSize: 8.4 }),
    ...chip(72.0, 36.2, 20.0, 4.2, "双渠道 / 本地化品牌 / 动态定价", C.surface, C.line, C.primary, { bold: true, fontSize: 8.2 }),
    ...chip(55.0, 41.4, 16.0, 4.2, riskBullets.supply, C.soft, C.line, C.ink, { bold: true, fontSize: 8.4 }),
    ...chip(72.0, 41.4, 20.0, 4.2, "长协 / 安全库存 / 双渠道包材", C.surface, C.line, C.primary, { bold: true, fontSize: 8.2 }),
    ...chip(55.0, 46.6, 16.0, 4.2, riskBullets.fx, C.soft, C.line, C.ink, { bold: true, fontSize: 8.4 }),
    ...chip(72.0, 46.6, 20.0, 4.2, "远期结售汇 / 多币种 / 成本控制", C.surface, C.line, C.primary, { bold: true, fontSize: 8.2 }),
    shape("roundRect", 5.2, 60.8, 89.8, 13.0, C.soft, C.soft, { zIndex: 14, radius: 0.10 }),
    text("绿色承诺", 7.0, 63.0, 10, 2.0, { fontSize: 10.0, bold: true, color: C.primary, zIndex: 20 }),
    text("污染物达标排放，资源能源利用效率处于行业先进水平，低碳运营模式符合绿色发展理念。", 17.0, 63.0, 62.0, 3.5, {
      fontSize: 11.0,
      color: C.ink,
      zIndex: 22,
      fit: "shrink",
    }),
    text("后续可分步扩至 1.5 万吨 / 年，辐射肯尼亚、乌干达、卢旺达等东非市场。", 7.0, 67.8, 80.0, 3.0, {
      fontSize: 10.8,
      color: C.muted,
      zIndex: 22,
      fit: "shrink",
    }),
    ...footer("11 / 影响与风险"),
  ];
  return { id: "slide-11-impact-risk", kind: "custom", title: "项目的外溢价值大于工厂本身", notes: "影响与风险页。", minObjects: 14, elements };
}

function slideConclusion() {
  const steps = [
    "完成备案、土地、许可、环评",
    "锁定设备采购与原材料长协",
    "同步铺设终端与经销渠道",
    "一期投产后分步扩至 1.5 万吨",
  ];
  const elements = [
    bg(),
    ...header("12 / 结论与建议", "结论很清楚：可以做，而且值得快做", "政策、市场、方案、财务、风险五个维度都通过，下一步是把手续和渠道同步落地。", {
      titleSize: 23,
      claimY: 16.8,
      claimSize: 12.8,
    }),
    shape("roundRect", 5.2, 25.0, 44.0, 44.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("建议推进实施", 7.0, 27.0, 16, 2.0, { fontSize: 10.0, bold: true, color: C.primary, zIndex: 20, charSpace: 0.7 }),
    text("这是一个典型的“先把窗口期拿下来，\n再把利润端做厚”的跨境食品工业项目。", 7.0, 31.0, 34.0, 10.0, {
      fontSize: 12.5,
      bold: true,
      color: C.ink,
      fontFace: theme.fonts.heading,
      zIndex: 22,
      fit: "shrink",
    }),
    text("项目的关键动作不在工厂本身，而在于：\n1. 前置审批\n2. 原料锁定\n3. 渠道铺设\n4. 本土化团队", 7.0, 41.5, 34.0, 12.0, {
      fontSize: 11.1,
      color: C.muted,
      zIndex: 22,
      valign: "top",
      fit: "shrink",
    }),
    ...labelTag(7.0, 56.8, 14.5, 4.2, "政策已通", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    ...labelTag(22.2, 56.8, 14.5, 4.2, "市场已通", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    ...labelTag(37.4, 56.8, 9.8, 4.2, "财务已通", C.soft, C.primary, { fontSize: 8.5, zIndex: 20 }),
    shape("roundRect", 52.8, 25.0, 42.0, 44.0, C.surface, C.line, { zIndex: 14, radius: 0.10 }),
    text("下一步节奏", 54.8, 27.0, 12, 2.0, { fontSize: 10.0, bold: true, color: C.accent, zIndex: 20, charSpace: 0.7 }),
    ...steps.map((step, index) => [
      shape("ellipse", 55.2, 32.0 + index * 7.5, 0.55, 0.55, index % 2 === 0 ? C.primary : C.accent, index % 2 === 0 ? C.primary : C.accent, { zIndex: 18 }),
      text(`${index + 1}`, 55.25, 31.95 + index * 7.5, 0.45, 0.45, { fontSize: 8.0, color: "#FFFFFF", bold: true, align: "center", zIndex: 22 }),
      text(step, 57.0, 31.6 + index * 7.5, 34.0, 1.8, { fontSize: 11.0, color: C.ink, bold: index === 0, zIndex: 22, fit: "shrink" }),
    ]).flat(),
    shape("rect", 55.4, 33.0, 0.18, 22.0, C.line, C.line, { zIndex: 16, transparency: 0 }),
    shape("roundRect", 5.2, 72.6, 89.8, 9.0, C.soft, C.soft, { zIndex: 14, radius: 0.10 }),
    text("目标：把设备、原料、渠道、团队同步落地，让投产即达产成为可执行的经营结果。", 7.0, 75.0, 85.0, 4.0, {
      fontSize: 11.6,
      bold: true,
      color: C.primary,
      zIndex: 22,
      align: "center",
      fit: "shrink",
    }),
    ...footer("12 / 结论与建议"),
  ];
  return { id: "slide-12-conclusion", kind: "custom", title: "结论很清楚：可以做，而且值得快做", notes: "结论与建议页。", minObjects: 14, elements };
}

function buildSpec() {
  return {
    projectName,
    title: deckTitle,
    subtitle: deckSubtitle,
    audience,
    ratio: "16:9",
    outputDir: `outputs/pptx/${projectName}`,
    theme,
    slides: [
      slideCover(),
      slideSummary(),
      slideMarket(),
      slideModes(),
      slideSite(),
      slideProduction(),
      slideTimeline(),
      slideOperations(),
      slideFinanceDirect(),
      slideFinanceCompare(),
      slideImpactRisk(),
      slideConclusion(),
    ],
  };
}

const docs = {
  "claude-design-brief.md": `# Claude Design Brief

- 任务：把《${sourceTitle}》从 132 页可研报告压缩成一份可直接汇报的 PPTX。
- 体验目标：像一份跨境投资委员会 memo，先给结论，再给证据，再给行动。
- 强约束：暖白底、深绿/暖金强调、细边框、原生文本/形状/表格/图表可编辑。
- 风格禁区：模板化卡片堆叠、整页图片、营销海报感、过度渐变、无意义装饰。
- 审美标准：每页只有一个主判断；文字和数字都能直接编辑；3 秒能看懂主旨。
`,
  "route-decision.md": `# Route Decision

- 路线：**理性专业线**
- 主导 skill：**自由的晶体**
- 辅助 skill：**罗耀**

理由：这是一个跨境食品工厂可研汇报，核心是政策、市场、产能、财务和风险的判断，不是纯视觉展示。罗耀只用于控制重心、留白和对比，不接管商业论证。

` + `- 不使用 imagegen：本 deck 以决策信息为主，所有关键内容都应保持原生可编辑对象；照片型主视觉不会提升判断效率。
`,
  "storyline.md": `# Storyline

| 页 | 主题 | 核心判断 | 关键证据 |
|---|---|---|---|
| 1 | 封面 | 项目是坦桑尼亚低温烤肠本土化工厂 | 地点、产能、投资、工期 |
| 2 | 项目概览 | 六个数字先把项目讲明白 | 8000㎡ / 5000㎡ / 7200吨 / 2000万 / 4个月 / 50人 |
| 3 | 市场窗口 | 需求在长，供给还没跟上 | 6380万人口、17.6岁、38.5%城市化、2030年2.8万吨 |
| 4 | 商业模式 | 同一条产线可切换两种打法 | 直供终端 vs 批发经销商 |
| 5 | 选址与要素 | 选址决定速度、成本和合规 | 港口18km、20年租赁、水电物流齐备 |
| 6 | 技术与设备 | 5000㎡厂房要装下标准化食品链 | 工艺流程、16分区、HACCP / ISO22000、设备投资 |
| 7 | 建设与组织 | 4个月靠并行推进而不是顺序等待 | 施工、清关、安装、试产、50人团队 |
| 8 | 运营模型 | 供应链和渠道要同步搭起来 | 本地原料 + 双渠道 + 数字化管控 |
| 9 | 财务测算 A | 直供终端模式收益最好 | 10125万收入、6142.5万利润、6.5个月回收 |
| 10 | 财务测算 B | 经销商模式更稳，但上限较低 | 3075万收入、1260万利润、11.5个月回收、IRR对比 |
| 11 | 影响与风险 | 项目外溢价值大于工厂本身 | 50个直接岗位、200+间接岗位、政策/市场/供应链/汇率风险 |
| 12 | 结论与建议 | 建议尽快推进实施 | 备案、原料锁定、渠道铺设、本土团队、产能扩张 |
`,
  "visual-direction-matrix.md": `# Visual Direction Matrix

| 方向 | 体验目标 | 视觉机制 | 风险 | 结论 |
|---|---|---|---|---|
| A. 咨询董事会 memo | 像投资委员会审阅资料，先看结论再看证据 | 暖白底、深绿主色、暖金强调、细边框、模块并置 | 略克制，但最稳 | **采用** |
| B. 工业地图图谱 | 强化坦桑尼亚港口、园区和供应链的空间感 | 深蓝底、地图线、金色数据点、地理标签 | 容易压暗，阅读负担高 | 不采用 |
| C. 经营台账 / dashboard | 更像运营仪表盘，强调效率和数值密度 | 浅灰底、蓝绿面板、状态标签、表格化布局 | 容易过像产品后台 | 备选 |
`,
  "imagegen-prompts.md": `# Imagegen Prompts

- 本 deck **不使用 bitmap 主视觉**。
- 原因：这是一个以可研判断为中心的 PPTX，最重要的是可编辑、可核对、可复用；照片或合成主视觉会降低判断效率。
- 替代机制：封面、章节页和数据页全部用原生形状、文本、表格和图表完成。

如果后续一定要补位图，才考虑一张“东非食品加工厂 / 冷链物流”的无文字主视觉，但本版不需要。
`,
  "page-design-contract.md": `# Page Design Contract

| 页 | densityTarget | panelMap | primaryMechanism | annotationStrategy | imagegen | 3 秒失败条件 |
|---|---|---|---|---|---|---|
| 1 | low | 左标题 + 右工业构成 | 强标题 + 抽象工业几何 | 少量标签 | 不用 | 看不出主题 |
| 2 | medium | 6 卡片 + 结论条 | 数字先行 | 卡片底部短注 | 不用 | 数字太散 |
| 3 | medium-high | 左统计卡 + 右机会链 | 人口/市场/替代关系 | 流程箭头 | 不用 | 看不出窗口 |
| 4 | medium | 双栏模式卡 | 两种商业模式对照 | 每卡 4 条以内 | 不用 | 看不出差异 |
| 5 | medium | 左站点面板 + 右资源卡 | 选址即优势 | 小标签 + 距离信息 | 不用 | 位置不清楚 |
| 6 | high | 左工艺流 + 右设备表 | 流程 + 表格 | 表格列短、标题短 | 不用 | 工艺/设备混乱 |
| 7 | medium | 上时间轴 + 下爬坡条 + 右团队卡 | 时间节奏 | 时间节点简注 | 不用 | 4个月不成立 |
| 8 | medium | 中心工厂 + 四向网络 | 供应链/渠道网络图 | 节点标题短 | 不用 | 看不出闭环 |
| 9 | high | 左财务卡 + 右单位经济卡 | 财务结果优先 | 数字型注释 | 不用 | 回报逻辑不成立 |
| 10 | high | 左 IRR 图 + 右比较表 + 底部敏感性 | 模式对比 | 表格与标签 | 不用 | 两模式差异不清 |
| 11 | medium-high | 左影响卡 + 右风险卡 | 正向外溢 + 风险控制 | 风险对策一一对应 | 不用 | 风险过于泛化 |
| 12 | medium | 左结论 + 右步骤带 | 决策收口 | 行动清单短句 | 不用 | 看不出下一步 |
`,
  "layout-audit.md": `# Layout Audit

## Preflight
- 每页先看标题是否能在一眼内读完。
- 每页必须有一个主视觉机制：数字、对比、流程、表格、网络、结论之一。
- 所有长文本都要拆成短句或卡片，不允许整段堆叠。
- 底部来源行必须低存在感，不抢正文。

## Postflight
- 检查卡片边界是否重叠。
- 检查表格字号是否能读。
- 检查 chart / table 是否仍是原生对象，不是截图。
- 检查整个 deck 是否避免模板味和单一色块堆砌。
`,
};

async function writeOutputs() {
  await fs.mkdir(outputDir, { recursive: true });
  const spec = buildSpec();
  for (const [fileName, content] of Object.entries(docs)) {
    await fs.writeFile(path.join(outputDir, fileName), content, "utf8");
  }
  const inputPath = path.join(outputDir, "input.json");
  await fs.writeFile(inputPath, `${JSON.stringify(spec, null, 2)}\n`, "utf8");
  return { spec, inputPath };
}

const { inputPath } = await writeOutputs();
console.log(JSON.stringify({ outputDir, inputPath, projectName, slides: 12 }, null, 2));
