#!/usr/bin/env node

const { sync } = require("./sync-agent-skills");

const dryRun = process.argv.includes("--dry-run");
const result = sync("codex", { dryRun });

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
