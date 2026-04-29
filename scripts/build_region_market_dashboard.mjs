import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "/Users/fangyuan/Documents/New project/outputs/20260423_region_market_visualization";
const outputPath = `${outputDir}/区域市场表现分析_可视化.xlsx`;
const previewPath = `${outputDir}/dashboard_preview.png`;

const rows = [
  { region: "华东", rank: 1, sales: 4650, target: 4100, yoy: 0.285 },
  { region: "华南", rank: 2, sales: 3280, target: 3000, yoy: 0.285 },
  { region: "华北", rank: 3, sales: 2150, target: 2300, yoy: 0.152 },
  { region: "华中", rank: 4, sales: 1890, target: 1850, yoy: 0.188 },
  { region: "西南", rank: 5, sales: 1560, target: 1500, yoy: 0.22 },
  { region: "东北", rank: 6, sales: 620, target: 750, yoy: 0.085 },
  { region: "西北", rank: 7, sales: 380, target: 400, yoy: 0.125 },
];

const totalSales = rows.reduce((sum, row) => sum + row.sales, 0);
const totalTarget = rows.reduce((sum, row) => sum + row.target, 0);
const avgGrowth = rows.reduce((sum, row) => sum + row.yoy, 0) / rows.length;
const completion = totalSales / totalTarget;
const gap = totalSales - totalTarget;
const topRegion = rows[0];

function pct(value) {
  return value * 100;
}

function applyBlockStyle(range, fill, fontColor = "#172033") {
  range.format = {
    fill,
    font: { name: "Arial", size: 11, color: fontColor },
    borders: { preset: "outside", style: "thin", color: "#CAD3DF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
  };
}

function mergeSet(sheet, address, value, format = {}) {
  const range = sheet.getRange(address);
  range.merge();
  if (typeof value === "string" && value.startsWith("=")) {
    range.formulas = [[value]];
  } else {
    range.values = [[value]];
  }
  range.format = format;
  return range;
}

function makeKpi(sheet, labelAddress, valueAddress, label, formula, fill, accent) {
  mergeSet(sheet, labelAddress, label, {
    fill,
    font: { name: "Arial", size: 10, bold: true, color: "#4E5F72" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    borders: { preset: "outside", style: "thin", color: "#D7DEE8" },
  });
  mergeSet(sheet, valueAddress, formula, {
    fill,
    font: { name: "Arial", size: 19, bold: true, color: accent },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    borders: { preset: "outside", style: "thin", color: "#D7DEE8" },
  });
}

const workbook = Workbook.create();
const dashboard = workbook.worksheets.add("Dashboard");
const data = workbook.worksheets.add("区域数据");

dashboard.showGridLines = false;
data.showGridLines = false;

dashboard.getRange("A:J").format.columnWidthPx = 112;
dashboard.getRange("1:45").format.rowHeightPx = 24;
dashboard.getRange("1:2").format.rowHeightPx = 30;
dashboard.getRange("4:6").format.rowHeightPx = 30;

mergeSet(dashboard, "A1:J1", "2025 年度各区域市场表现 Dashboard", {
  fill: "#172033",
  font: { name: "Arial", size: 20, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "left",
  verticalAlignment: "center",
});
mergeSet(dashboard, "A2:J2", "全国七大区域销售额、目标完成率、同比增长与排名视图", {
  fill: "#EEF4FA",
  font: { name: "Arial", size: 11, color: "#405268" },
  horizontalAlignment: "left",
  verticalAlignment: "center",
});

makeKpi(
  dashboard,
  "A4:B4",
  "A5:B6",
  "全国销售额",
  '=TEXT(\'区域数据\'!C9,"#,##0")&" 万元"',
  "#F3F7FB",
  "#0F5C8F",
);
makeKpi(
  dashboard,
  "C4:D4",
  "C5:D6",
  "目标完成率",
  '=TEXT(\'区域数据\'!E9,"0.0%")',
  "#F3F7FB",
  completion >= 1 ? "#1C7C54" : "#B54708",
);
makeKpi(
  dashboard,
  "E4:F4",
  "E5:F6",
  "目标差额",
  '=IF(\'区域数据\'!G9>=0,"+"&TEXT(\'区域数据\'!G9,"#,##0"),TEXT(\'区域数据\'!G9,"#,##0"))&" 万元"',
  "#F3F7FB",
  gap >= 0 ? "#1C7C54" : "#B42318",
);
makeKpi(
  dashboard,
  "G4:H4",
  "G5:H6",
  "平均同比增长",
  '=TEXT(\'区域数据\'!F9,"0.0%")',
  "#F3F7FB",
  "#7A3E9D",
);
makeKpi(
  dashboard,
  "I4:J4",
  "I5:J6",
  "销售额第一",
  '=\'区域数据\'!A2&" "&TEXT(\'区域数据\'!C2,"#,##0")&" 万元"',
  "#F3F7FB",
  "#9A5A00",
);

const headers = ["区域", "排名", "销售额（万元）", "目标（万元）", "完成率", "同比增长", "超额/缺口（万元）", "销售占比"];
data.getRange("A1:H1").values = [headers];
data.getRange("A2:D8").values = rows.map((row) => [row.region, row.rank, row.sales, row.target]);
data.getRange("F2:F8").values = rows.map((row) => [row.yoy]);
data.getRange("E2:E8").formulas = rows.map((_, i) => [`=C${i + 2}/D${i + 2}`]);
data.getRange("G2:G8").formulas = rows.map((_, i) => [`=C${i + 2}-D${i + 2}`]);
data.getRange("H2:H8").formulas = rows.map((_, i) => [`=C${i + 2}/$C$9`]);
data.getRange("A9:B9").values = [["全国合计", "—"]];
data.getRange("C9:H9").formulas = [[
  "=SUM(C2:C8)",
  "=SUM(D2:D8)",
  "=C9/D9",
  "=AVERAGE(F2:F8)",
  "=C9-D9",
  "=SUM(H2:H8)",
]];

data.getRange("A1:H9").format = {
  font: { name: "Arial", size: 10, color: "#172033" },
  borders: { preset: "all", style: "thin", color: "#D6DEE8" },
  verticalAlignment: "center",
};
data.getRange("A1:H1").format = {
  fill: "#172033",
  font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  borders: { preset: "all", style: "thin", color: "#172033" },
};
data.getRange("A9:H9").format = {
  fill: "#EAF2F8",
  font: { name: "Arial", size: 10, bold: true, color: "#172033" },
  borders: { preset: "all", style: "thin", color: "#AEBBCD" },
};
data.getRange("C2:D9").format.numberFormat = "#,##0";
data.getRange("G2:G9").format.numberFormat = "#,##0";
data.getRange("E2:F9").format.numberFormat = "0.0%";
data.getRange("H2:H9").format.numberFormat = "0.0%";
data.getRange("A:H").format.columnWidthPx = 120;
data.getRange("1:9").format.rowHeightPx = 24;
data.freezePanes.freezeRows(1);
try {
  const table = data.tables.add("A1:H9", true);
  table.name = "区域市场表现表";
} catch {
  // Table creation is visual polish; the formatted range remains the source.
}

mergeSet(dashboard, "A39:J39", "区域明细热力表", {
  fill: "#172033",
  font: { name: "Arial", size: 12, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "left",
  verticalAlignment: "center",
});
dashboard.getRange("A40:H40").values = [headers];
dashboard.getRange("A41:H47").values = rows.map((row) => [
  row.region,
  row.rank,
  row.sales,
  row.target,
  row.sales / row.target,
  row.yoy,
  row.sales - row.target,
  row.sales / totalSales,
]);
dashboard.getRange("A40:H47").format = {
  font: { name: "Arial", size: 10, color: "#172033" },
  borders: { preset: "all", style: "thin", color: "#D6DEE8" },
  verticalAlignment: "center",
  horizontalAlignment: "center",
};
dashboard.getRange("A40:H40").format = {
  fill: "#EAF2F8",
  font: { name: "Arial", size: 10, bold: true, color: "#172033" },
  borders: { preset: "all", style: "thin", color: "#AEBBCD" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
};
dashboard.getRange("C41:D47").format.numberFormat = "#,##0";
dashboard.getRange("G41:G47").format.numberFormat = "#,##0";
dashboard.getRange("E41:F47").format.numberFormat = "0.0%";
dashboard.getRange("H41:H47").format.numberFormat = "0.0%";

for (let i = 0; i < rows.length; i++) {
  const rowNo = 41 + i;
  const current = rows[i];
  const completionFill = current.sales / current.target >= 1 ? "#E7F4EC" : "#FBEDEA";
  const gapFill = current.sales - current.target >= 0 ? "#E7F4EC" : "#FBEDEA";
  dashboard.getRange(`E${rowNo}:E${rowNo}`).format.fill = completionFill;
  dashboard.getRange(`G${rowNo}:G${rowNo}`).format.fill = gapFill;
}

const categories = rows.map((row) => row.region);
const sales = rows.map((row) => row.sales);
const targets = rows.map((row) => row.target);
const completions = rows.map((row) => pct(row.sales / row.target));
const growth = rows.map((row) => pct(row.yoy));
const gaps = rows.map((row) => row.sales - row.target);
const share = rows.map((row) => pct(row.sales / totalSales));

dashboard.charts.add("bar", {
  title: "区域销售额与目标对比",
  titleTextStyle: { fontSize: 14, bold: true },
  categories,
  series: [
    { name: "销售额", values: sales },
    { name: "目标", values: targets },
  ],
  hasLegend: true,
  legend: { position: "top" },
  barOptions: { direction: "column" },
  yAxis: { title: "万元" },
  dataLabels: { showValue: false },
  from: { row: 7, col: 0 },
  extent: { widthPx: 540, heightPx: 285 },
});

dashboard.charts.add("bar", {
  title: "完成率与同比增长",
  titleTextStyle: { fontSize: 14, bold: true },
  categories,
  series: [
    { name: "完成率（%）", values: completions },
    { name: "同比增长（%）", values: growth },
  ],
  hasLegend: true,
  legend: { position: "top" },
  barOptions: { direction: "column" },
  yAxis: { title: "%" },
  dataLabels: { showValue: false },
  from: { row: 7, col: 5 },
  extent: { widthPx: 540, heightPx: 285 },
});

dashboard.charts.add("bar", {
  title: "销售额排名",
  titleTextStyle: { fontSize: 14, bold: true },
  categories,
  series: [{ name: "销售额", values: sales }],
  hasLegend: false,
  barOptions: { direction: "bar" },
  xAxis: { title: "万元" },
  dataLabels: { showValue: true },
  from: { row: 23, col: 0 },
  extent: { widthPx: 540, heightPx: 285 },
});

dashboard.charts.add("bar", {
  title: "区域目标超额 / 缺口",
  titleTextStyle: { fontSize: 14, bold: true },
  categories,
  series: [
    { name: "超额/缺口", values: gaps },
    { name: "销售占比（%）", values: share },
  ],
  hasLegend: true,
  legend: { position: "top" },
  barOptions: { direction: "column" },
  yAxis: { title: "万元 / %" },
  dataLabels: { showValue: false },
  from: { row: 23, col: 5 },
  extent: { widthPx: 540, heightPx: 285 },
});

mergeSet(dashboard, "A36:J37", `洞察：${topRegion.region}以 ${topRegion.sales.toLocaleString("en-US")} 万元居首，贡献 ${pct(topRegion.sales / totalSales).toFixed(1)}% 销售额；全国销售额较目标${gap >= 0 ? "超额" : "缺口"} ${Math.abs(gap).toLocaleString("en-US")} 万元，整体完成率 ${pct(completion).toFixed(1)}%。`, {
  fill: "#FFF7E6",
  font: { name: "Arial", size: 11, bold: true, color: "#5A3B00" },
  horizontalAlignment: "left",
  verticalAlignment: "center",
  wrapText: true,
  borders: { preset: "outside", style: "thin", color: "#E1C27A" },
});

dashboard.freezePanes.freezeRows(3);

const dashboardCheck = await workbook.inspect({
  kind: "table",
  range: "Dashboard!A1:J47",
  include: "values,formulas",
  tableMaxRows: 12,
  tableMaxCols: 10,
});
console.log(dashboardCheck.ndjson);

const errorCheck = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
console.log(errorCheck.ndjson);

await fs.mkdir(outputDir, { recursive: true });
const preview = await workbook.render({ sheetName: "Dashboard", range: "A1:J47", scale: 1.5 });
await fs.writeFile(previewPath, Buffer.from(await preview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);

console.log(JSON.stringify({
  outputPath,
  previewPath,
  totals: {
    totalSales,
    totalTarget,
    completion,
    gap,
    avgGrowth,
  },
}));
