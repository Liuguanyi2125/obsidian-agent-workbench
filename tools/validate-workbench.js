#!/usr/bin/env node

const fs = require("fs");
const os = require("os");
const path = require("path");
const childProcess = require("child_process");

const ROOT = path.resolve(__dirname, "..");

const requiredFiles = [
  "AGENTS.md",
  "CLAUDE.md",
  "SOURCE_OF_TRUTH.md",
  "_系统/仓库规则.md",
  "_系统/AI执行规则.md",
  "tools/skill-bridge-map.md",
  ".gitignore",
];

const checks = [];
const failures = [];

function rel(...parts) {
  return path.join(ROOT, ...parts);
}

function read(file) {
  return fs.readFileSync(rel(file), "utf8");
}

function ok(label) {
  checks.push(label);
  console.log(`[ok] ${label}`);
}

function fail(label, detail) {
  failures.push({ label, detail });
  console.error(`[fail] ${label}${detail ? `: ${detail}` : ""}`);
}

function requireFile(file) {
  if (fs.existsSync(rel(file))) {
    ok(`required file exists: ${file}`);
  } else {
    fail(`required file missing`, file);
  }
}

function requireContains(file, needles) {
  const text = read(file);
  for (const needle of needles) {
    if (text.includes(needle)) {
      ok(`${file} references ${needle}`);
    } else {
      fail(`${file} missing required reference`, needle);
    }
  }
}

function checkGitignore() {
  const lines = read(".gitignore")
    .split(/\r?\n/)
    .map((line) => line.trim());
  if (lines.includes(".trash/")) {
    ok(".gitignore ignores .trash/");
  } else {
    fail(".gitignore must contain .trash/");
  }
}

function parseFrontmatter(text, skillName) {
  if (!text.startsWith("---\n")) {
    throw new Error("missing YAML frontmatter");
  }

  const end = text.indexOf("\n---", 4);
  if (end === -1) {
    throw new Error("unterminated YAML frontmatter");
  }

  const frontmatter = text.slice(4, end).trim();
  const nameLine = frontmatter.split(/\r?\n/).find((line) => /^name:\s*/.test(line));
  if (!nameLine) {
    throw new Error("missing name");
  }

  const name = nameLine
    .replace(/^name:\s*/, "")
    .trim()
    .replace(/^["']|["']$/g, "");
  if (name !== skillName) {
    throw new Error(`name "${name}" does not match directory "${skillName}"`);
  }

  if (!/^description:\s*/m.test(frontmatter)) {
    throw new Error("missing description");
  }
}

function sourceSkills() {
  const skillsRoot = rel("skills");
  if (!fs.existsSync(skillsRoot)) {
    fail("skills directory missing", "skills/");
    return [];
  }

  return fs
    .readdirSync(skillsRoot, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .filter((name) => !name.startsWith("."))
    .sort();
}

function checkSkills() {
  const skills = sourceSkills();
  let validCount = 0;
  for (const skill of skills) {
    const skillFile = rel("skills", skill, "SKILL.md");
    if (!fs.existsSync(skillFile)) {
      fail(`skill missing SKILL.md`, skill);
      continue;
    }

    try {
      parseFrontmatter(fs.readFileSync(skillFile, "utf8"), skill);
      validCount += 1;
    } catch (error) {
      fail(`skill frontmatter invalid: ${skill}`, error.message);
    }
  }
  if (validCount === skills.length) {
    ok(`skill frontmatter valid: ${skills.length} skills`);
  } else {
    fail("some skill frontmatter checks failed", `${validCount}/${skills.length} valid`);
  }
  return skills;
}

function checkBridgeMap(skills) {
  const bridgeMap = read("tools/skill-bridge-map.md");
  let coveredCount = 0;
  for (const skill of skills) {
    const expectedPath = `skills/${skill}`;
    if (bridgeMap.includes(expectedPath)) {
      coveredCount += 1;
    } else {
      fail("bridge map missing source skill", expectedPath);
    }
  }
  if (coveredCount === skills.length) {
    ok(`bridge map covers all source skills: ${skills.length}`);
  } else {
    fail("bridge map coverage incomplete", `${coveredCount}/${skills.length} covered`);
  }
}

function checkLegacyAgentsSkills() {
  const legacyRoot = path.join(os.homedir(), ".agents", "skills");
  if (!fs.existsSync(legacyRoot)) {
    ok("legacy ~/.agents/skills is absent");
    return;
  }

  const liveSkills = fs
    .readdirSync(legacyRoot, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .filter((name) => fs.existsSync(path.join(legacyRoot, name, "SKILL.md")))
    .sort();

  if (liveSkills.length === 0) {
    ok("legacy ~/.agents/skills has no live skill bridges");
    return;
  }

  fail(
    "legacy ~/.agents/skills must stay empty",
    `${liveSkills.length} live skills found: ${liveSkills.slice(0, 8).join(", ")}`,
  );
}

function runDryRun(script) {
  const result = childProcess.spawnSync(process.execPath, [rel(script), "--dry-run"], {
    cwd: ROOT,
    encoding: "utf8",
  });

  if (result.status === 0) {
    ok(`${script} --dry-run passed`);
    const output = result.stdout.trim();
    if (output) {
      console.log(output.replace(/^/gm, "  "));
    }
    return;
  }

  fail(`${script} --dry-run failed`, result.stderr.trim() || result.stdout.trim());
}

function main() {
  console.log("Workbench validation\n");

  for (const file of requiredFiles) {
    requireFile(file);
  }

  if (failures.length === 0) {
    requireContains("AGENTS.md", [
      "_系统/AI执行规则.md",
      "SOURCE_OF_TRUTH.md",
      "skills/",
      "node tools/sync-claude-skills.js",
      "node tools/sync-codex-skills.js",
    ]);
    requireContains("CLAUDE.md", ["AGENTS.md", "_系统/AI执行规则.md"]);
    checkGitignore();
    const skills = checkSkills();
    checkBridgeMap(skills);
    checkLegacyAgentsSkills();
    runDryRun("tools/sync-claude-skills.js");
    runDryRun("tools/sync-codex-skills.js");
  }

  console.log(`\nChecks passed: ${checks.length}`);
  if (failures.length) {
    console.error(`Failures: ${failures.length}`);
    process.exit(1);
  }

  console.log("Workbench validation passed.");
}

main();
