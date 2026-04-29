import { Workbook } from "@oai/artifact-tool";

const workbook = Workbook.create();

for (const query of [
  "worksheet.add",
  "worksheet.getRange",
  "range.values",
  "range.format",
  "chart",
  "worksheet.charts.add",
  "chart.series.add",
  "worksheet.freezePanes",
  "range.conditionalFormats",
]) {
  const result = await workbook.help(query, {
    include: "index,examples,notes",
    maxChars: 2400,
  });
  console.log(`\n### ${query}`);
  console.log(result.ndjson);
}
