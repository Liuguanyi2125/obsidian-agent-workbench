#!/usr/bin/env node

// All filesystem mutations use explicit roots below os.tmpdir(); never synchronize HOME.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const vm = require("node:vm");
const { createSync, parseArgs } = require("./sync-agent-skills");

const testRoot = fs.mkdtempSync(path.join(os.tmpdir(), "skill-sync-scope-"));
let passed = 0;

function put(file, text) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
}

function snapshot(root) {
  if (!fs.existsSync(root)) return null;
  const result = {};
  function visit(file, relative) {
    const stat = fs.lstatSync(file);
    if (stat.isSymbolicLink()) {
      result[relative] = { link: fs.readlinkSync(file), ino: stat.ino, mtime: stat.mtimeMs };
    } else if (stat.isDirectory()) {
      result[relative] = { directory: true, ino: stat.ino, mtime: stat.mtimeMs };
      for (const name of fs.readdirSync(file).sort()) visit(path.join(file, name), path.join(relative, name));
    } else {
      result[relative] = { data: fs.readFileSync(file).toString("base64"), ino: stat.ino, mtime: stat.mtimeMs };
    }
  }
  visit(root, ".");
  return result;
}

function fixture(mode = "generated", preserved = []) {
  const root = fs.mkdtempSync(path.join(testRoot, "case-"));
  const sourceRoot = path.join(root, "source");
  const target = { skillRoot: path.join(root, "runtime"), backupRoot: path.join(root, "backups"), mode, preserve: new Set(preserved) };
  fs.mkdirSync(sourceRoot);
  function source(name) {
    put(path.join(sourceRoot, name, "SKILL.md"), `---\nname: ${name}\ndescription: Test ${name}.\n---\nSource text.\n`);
  }
  function runtime(name, text = "old runtime") {
    put(path.join(target.skillRoot, name, "SKILL.md"), text);
    put(path.join(target.skillRoot, name, "refs", "keep.txt"), `resource ${name}`);
  }
  return { root, sourceRoot, target, source, runtime, sync: createSync({ sourceRoot, targets: { fixture: target } }) };
}

function test(name, run) {
  run();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("explicit names rewrite only selected skills and leave unrelated/stale entries unchanged", () => {
  const f = fixture();
  for (const name of ["beiming-writing", "beiming-source-intake", "other"]) { f.source(name); f.runtime(name); }
  f.runtime("unmanaged");
  const untouched = ["beiming-source-intake", "other", "unmanaged"].map((name) => [name, snapshot(path.join(f.target.skillRoot, name))]);
  const result = f.sync("fixture", { skillNames: ["beiming-writing"] });
  assert.equal(result.sourceCount, 1);
  assert.equal(result.writtenCount, 1);
  assert.deepEqual(result.stale, []);
  assert.match(fs.readFileSync(path.join(f.target.skillRoot, "beiming-writing", "SKILL.md"), "utf8"), /generated fixture runtime bridge/);
  for (const [name, before] of untouched) assert.deepEqual(snapshot(path.join(f.target.skillRoot, name)), before);
  assert.deepEqual(fs.readdirSync(result.backupDir), ["beiming-writing"]);
});

test("prefix scope retires only matching stale entries and copies only scoped backups", () => {
  const f = fixture();
  f.source("beiming-writing"); f.runtime("beiming-writing"); f.runtime("beiming-old"); f.runtime("other-old");
  const before = snapshot(path.join(f.target.skillRoot, "other-old"));
  const result = f.sync("fixture", { prefix: "beiming-" });
  assert.deepEqual(result.stale, ["beiming-old"]);
  assert.deepEqual(snapshot(path.join(f.target.skillRoot, "other-old")), before);
  assert(fs.existsSync(path.join(result.backupDir, "_stale", "beiming-old", "SKILL.md")));
  assert(!fs.existsSync(path.join(result.backupDir, "other-old")));
});

test("Codex mode retires scoped duplicates without rewriting other project skills or preserved entries", () => {
  const f = fixture("shared-agents", [".system", "codex-primary-runtime"]);
  for (const name of ["beiming-writing", "other"]) { f.source(name); f.runtime(name); }
  f.runtime("beiming-old"); f.runtime(".system"); f.runtime("codex-primary-runtime");
  const untouched = ["other", ".system", "codex-primary-runtime"].map((name) => [name, snapshot(path.join(f.target.skillRoot, name))]);
  const result = f.sync("fixture", { prefix: "beiming-" });
  assert.deepEqual(result.retired, ["beiming-writing"]);
  assert.deepEqual(result.stale, ["beiming-old"]);
  assert.equal(result.writtenCount, 0);
  assert(fs.existsSync(path.join(result.backupDir, "_retired-duplicate-project-skills", "beiming-writing", "SKILL.md")));
  for (const [name, before] of untouched) assert.deepEqual(snapshot(path.join(f.target.skillRoot, name)), before);
});

test("Agents symlinks point to selected source; dangling unrelated symlinks remain untouched", () => {
  const f = fixture("symlink");
  f.source("beiming-writing"); f.runtime("beiming-writing");
  const external = path.join(f.root, "external"); put(path.join(external, "SKILL.md"), "external must survive");
  fs.symlinkSync(external, path.join(f.target.skillRoot, "other"));
  fs.symlinkSync(path.join(f.root, "missing"), path.join(f.target.skillRoot, "unrelated-broken"));
  const externalBefore = snapshot(external);
  f.sync("fixture", { skillNames: ["beiming-writing"] });
  assert.equal(fs.readlinkSync(path.join(f.target.skillRoot, "beiming-writing")), path.join(f.sourceRoot, "beiming-writing"));
  assert.equal(fs.readlinkSync(path.join(f.target.skillRoot, "unrelated-broken")), path.join(f.root, "missing"));
  assert.deepEqual(snapshot(external), externalBefore);
});

test("Grok scope retains user_invocable bridge contract and respects preserved skills", () => {
  const f = fixture("grok", ["beiming-built-in"]);
  f.source("beiming-writing"); f.source("beiming-built-in"); f.runtime("beiming-built-in");
  const before = snapshot(path.join(f.target.skillRoot, "beiming-built-in"));
  const result = f.sync("fixture", { prefix: "beiming-" });
  assert.equal(result.writtenCount, 1);
  assert.match(fs.readFileSync(path.join(f.target.skillRoot, "beiming-writing", "SKILL.md"), "utf8"), /user_invocable: true/);
  assert.deepEqual(snapshot(path.join(f.target.skillRoot, "beiming-built-in")), before);
});

test("scope is applied before reading unrelated malformed source skills", () => {
  const f = fixture();
  f.source("beiming-writing");
  fs.mkdirSync(path.join(f.sourceRoot, "broken-unrelated"));
  const result = f.sync("fixture", { skillNames: ["beiming-writing"] });
  assert.equal(result.writtenCount, 1);
  assert.throws(() => f.sync("fixture", { dryRun: true }), /Missing SKILL.md/);
});

test("dry-run creates no backups, runtime folders or other filesystem changes", () => {
  const f = fixture();
  f.source("beiming-writing"); f.runtime("beiming-old");
  const before = snapshot(f.root);
  const result = f.sync("fixture", { prefix: "beiming-", dryRun: true });
  assert.equal(result.writtenCount, 1);
  assert.deepEqual(result.stale, ["beiming-old"]);
  assert.deepEqual(snapshot(f.root), before);
  const empty = fixture(); empty.source("beiming-writing");
  const emptyBefore = snapshot(empty.root);
  empty.sync("fixture", { dryRun: true });
  assert.deepEqual(snapshot(empty.root), emptyBefore);
});

test("empty or unmatched explicit scopes do not fall back to full synchronization", () => {
  const f = fixture(); f.source("other"); f.runtime("other");
  const before = snapshot(f.root);
  for (const options of [{ skillNames: [] }, { prefix: "beiming-" }]) {
    const result = f.sync("fixture", options);
    assert.equal(result.sourceCount, 0);
    assert.equal(result.writtenCount, 0);
    assert.deepEqual(result.stale, []);
    assert.deepEqual(snapshot(f.root), before);
  }
});

test("no scope retains full synchronization and stale cleanup behavior", () => {
  const f = fixture(); f.source("beiming-writing"); f.source("other"); f.runtime("stale");
  const result = f.sync("fixture");
  assert.equal(result.scoped, false);
  assert.equal(result.sourceCount, 2);
  assert.equal(result.writtenCount, 2);
  assert.deepEqual(result.stale, ["stale"]);
  assert(fs.existsSync(path.join(result.backupDir, "_stale", "stale", "SKILL.md")));
});

test("explicit names and prefix form a union, including explicitly selected retired names", () => {
  const f = fixture();
  for (const name of ["beiming-writing", "other", "ignored"]) f.source(name);
  f.runtime("removed-skill");
  const result = f.sync("fixture", { prefix: "beiming-", skillNames: ["other", "removed-skill"] });
  assert.equal(result.writtenCount, 2);
  assert.deepEqual(result.stale, ["removed-skill"]);
  assert(!fs.existsSync(path.join(f.target.skillRoot, "ignored")));
});

test("CLI parser handles repeated names and rejects unsafe or incomplete selectors", () => {
  assert.deepEqual(parseArgs(["--skill", "beiming-writing", "agents", "--skill", "beiming-source-intake", "--dry-run"]), {
    targetName: "agents", options: { skillNames: ["beiming-writing", "beiming-source-intake"], dryRun: true },
  });
  assert.deepEqual(parseArgs(["--prefix", "beiming-"], "claude"), { targetName: "claude", options: { prefix: "beiming-" } });
  for (const args of [["--skill"], ["--prefix", "--dry-run"], ["--prefix", ""], ["--skill", "../other"], ["--skill", "a\\b"], ["--skill", "a\0b"], ["--wat"], ["--prefix", "a", "--prefix", "b"]]) {
    assert.throws(() => parseArgs(args, "claude"));
  }
  const f = fixture(); const before = snapshot(f.root);
  for (const options of [{ skillNames: "other" }, { skillNames: [""] }, { prefix: "" }]) assert.throws(() => f.sync("fixture", options));
  assert.deepEqual(snapshot(f.root), before);
});

test("Claude and Codex wrappers pass scope and dry-run flags through without invoking real sync", () => {
  for (const targetName of ["claude", "codex"]) {
    let captured;
    const file = path.join(__dirname, `sync-${targetName}-skills.js`);
    vm.runInNewContext(fs.readFileSync(file, "utf8"), {
      require(moduleName) {
        assert.equal(moduleName, "./sync-agent-skills");
        return { parseArgs, sync(target, options) {
          captured = { target, options };
          return { sourceCount: 1, writtenCount: 0, skillRoot: "temporary-only", backupDir: "temporary-only", stale: [], retired: [], preserved: [] };
        } };
      },
      process: { argv: ["node", file, "--prefix", "beiming-", "--skill", "extra", "--dry-run"] },
      console: { log() {} },
    }, { filename: file });
    assert.deepEqual(captured, { target: targetName, options: { prefix: "beiming-", skillNames: ["extra"], dryRun: true } });
  }
});

console.log(`${passed} scope tests passed. Temporary fixtures retained at ${testRoot}`);
