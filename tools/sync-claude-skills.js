#!/usr/bin/env node

const { sync, parseArgs } = require("./sync-agent-skills");

const { options } = parseArgs(process.argv.slice(2), "claude");
const dryRun = Boolean(options.dryRun);
const result = sync("claude", options);

console.log(`claude: ${dryRun ? "dry run" : "synced"}`);
console.log(`source skills: ${result.sourceCount}`);
console.log(`runtime skills written: ${result.writtenCount}`);
console.log(`runtime root: ${result.skillRoot}`);
console.log(`backup root: ${result.backupDir}`);
if (result.stale.length) {
  console.log(`stale moved: ${result.stale.join(", ")}`);
}
