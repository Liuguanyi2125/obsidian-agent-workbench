#!/usr/bin/env node

const { sync } = require("./sync-agent-skills");

const dryRun = process.argv.includes("--dry-run");
const result = sync("claude", { dryRun });

console.log(`claude: ${dryRun ? "dry run" : "synced"}`);
console.log(`source skills: ${result.sourceCount}`);
console.log(`runtime skills written: ${result.writtenCount}`);
console.log(`runtime root: ${result.skillRoot}`);
console.log(`backup root: ${result.backupDir}`);
if (result.stale.length) {
  console.log(`stale moved: ${result.stale.join(", ")}`);
}
