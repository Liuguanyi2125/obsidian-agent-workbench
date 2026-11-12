#!/usr/bin/env node

const { sync, parseArgs } = require("./sync-agent-skills");

const { options } = parseArgs(process.argv.slice(2), "codex");
const dryRun = Boolean(options.dryRun);
const result = sync("codex", options);

console.log(`codex: ${dryRun ? "dry run" : "synced"}`);
console.log(`source skills: ${result.sourceCount}`);
console.log(`runtime skills written: ${result.writtenCount}`);
console.log(`runtime root: ${result.skillRoot}`);
console.log(`backup root: ${result.backupDir}`);
if (result.preserved.length) {
  console.log(`preserved: ${result.preserved.join(", ")}`);
}
if (result.stale.length) {
  console.log(`stale moved: ${result.stale.join(", ")}`);
}
if (result.retired.length) {
  console.log(`duplicate project skills retired: ${result.retired.length}`);
}
