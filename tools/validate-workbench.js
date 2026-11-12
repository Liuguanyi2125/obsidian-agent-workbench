#!/usr/bin/env node

const fs = require("fs");
const os = require("os");
const path = require("path");
const childProcess = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const SOURCE_ROOT = rel("skills");
const GROK_PRESERVED_SKILLS = new Set(["check-work", "code-review", "create-skill", "docx", "help", "imagine", "pptx", "xlsx"]);

const requiredFiles = [
  "AGENTS.md",
  "CLAUDE.md",
  "SOURCE_OF_TRUTH.md",
  "_系统/仓库规则.md",
  "_系统/AI执行规则.md",
  "tools/skill-bridge-map.md",
  "tools/validate-beiming-display-names.js",
  "skills/beiming-client-liaison/SKILL.md",
  "skills/beiming-client-liaison/scripts/validate_client_liaison.py",
  "skills/beiming-client-liaison/scripts/test_validate_client_liaison.py",
  "skills/beiming-client-liaison/scripts/test_client_liaison_master_integration.py",
  "skills/beiming-client-liaison/scripts/validate_client_liaison_release.py",
  "skills/beiming-client-liaison/scripts/test_validate_client_liaison_release.py",
  "skills/beiming-client-liaison/references/client-liaison-corpus-release.json",
  "skills/beiming-writing/references/client-liaison-contract.md",
  "skills/beiming-writing/references/client-liaison-question-profiles.md",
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
  const skillsRoot = SOURCE_ROOT;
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

function runtimeEntries(root) {
  if (!fs.existsSync(root)) {
    return [];
  }
  return fs
    .readdirSync(root, { withFileTypes: true })
    .map((entry) => entry.name)
    .filter((name) => !name.startsWith("."))
    .sort();
}

function checkRuntimeSkillSet(label, root, skills, preserve = new Set()) {
  if (!fs.existsSync(root)) {
    fail(`${label} runtime root missing`, root);
    return;
  }

  const skillSet = new Set(skills);
  const entries = runtimeEntries(root);
  // Official dbskill (dbs, dbs-*) and qwskill (qws, qws-*) are installed by `npx skills add`, outside the project source.
  const isExternal = (name) => /^(dbs|qws)(-|$)/.test(name);
  const extras = entries.filter((name) => !skillSet.has(name) && !preserve.has(name) && !isExternal(name));
  if (extras.length) {
    fail(`${label} runtime has unexpected entries`, extras.slice(0, 8).join(", "));
  }

  const missing = skills.filter((skill) => !fs.existsSync(path.join(root, skill, "SKILL.md")));
  if (missing.length) {
    fail(`${label} runtime missing source skills`, missing.slice(0, 8).join(", "));
    return;
  }

  if (!extras.length) {
    ok(`${label} runtime covers all source skills: ${skills.length}`);
  }
}

function checkAgentsRuntime(skills) {
  const root = path.join(os.homedir(), ".agents", "skills");
  checkRuntimeSkillSet("Agents", root, skills);
  let validLinks = 0;

  for (const skill of skills) {
    const target = path.join(root, skill);
    const sourceDir = path.join(SOURCE_ROOT, skill);
    if (!fs.existsSync(target)) {
      continue;
    }

    const stat = fs.lstatSync(target);
    if (!stat.isSymbolicLink()) {
      fail("Agents runtime entry must be a symlink", skill);
      continue;
    }

    const resolved = fs.realpathSync(target);
    if (resolved !== sourceDir) {
      fail("Agents symlink points to wrong source", `${skill} -> ${resolved}`);
      continue;
    }

    validLinks += 1;
  }

  if (validLinks === skills.length) {
    ok(`Agents runtime symlinks point to project source: ${skills.length}`);
  }
}

function checkCodexRuntime(skills) {
  const root = path.join(os.homedir(), ".codex", "skills");
  if (!fs.existsSync(root)) {
    fail("Codex runtime root missing", root);
    return;
  }

  const duplicates = skills.filter((skill) => fs.existsSync(path.join(root, skill, "SKILL.md")));
  if (duplicates.length) {
    fail("Codex runtime still contains duplicate project skills", duplicates.slice(0, 8).join(", "));
    return;
  }

  ok(`Codex has no duplicate project skills; discovery uses ~/.agents/skills: ${skills.length}`);
}

function checkGrokRuntime(skills) {
  const root = path.join(os.homedir(), ".grok", "skills");
  checkRuntimeSkillSet("Grok", root, skills, GROK_PRESERVED_SKILLS);
  let validBridges = 0;

  for (const skill of skills) {
    const skillFile = path.join(root, skill, "SKILL.md");
    if (!fs.existsSync(skillFile)) {
      continue;
    }

    const text = fs.readFileSync(skillFile, "utf8");
    const sourceFile = path.join(SOURCE_ROOT, skill, "SKILL.md");
    try {
      parseFrontmatter(text, skill);
    } catch (error) {
      fail(`Grok bridge frontmatter invalid: ${skill}`, error.message);
      continue;
    }

    if (!/^user_invocable:\s*true\s*$/m.test(text)) {
      fail("Grok bridge missing user_invocable: true", skill);
      continue;
    }
    if (!text.includes("Grok TUI") || !text.includes(`/${skill}`)) {
      fail("Grok bridge description missing trigger guidance", skill);
      continue;
    }
    if (!text.includes(sourceFile)) {
      fail("Grok bridge missing source-of-truth path", skill);
      continue;
    }

    validBridges += 1;
  }

  if (validBridges === skills.length) {
    ok(`Grok bridges are user-invocable and point to source: ${skills.length}`);
  }
}

function runDryRun(script, args = []) {
  const result = childProcess.spawnSync(process.execPath, [rel(script), ...args, "--dry-run"], {
    cwd: ROOT,
    encoding: "utf8",
  });

  const label = [script, ...args].join(" ");
  if (result.status === 0) {
    ok(`${label} --dry-run passed`);
    const output = result.stdout.trim();
    if (output) {
      console.log(output.replace(/^/gm, "  "));
    }
    return;
  }

  fail(`${label} --dry-run failed`, result.stderr.trim() || result.stdout.trim());
}

function runPythonTest(script, args = []) {
  const result = childProcess.spawnSync("python3", [rel(script), ...args], {
    cwd: ROOT,
    encoding: "utf8",
  });
  if (result.status === 0) {
    ok(`${script} passed`);
    return;
  }
  fail(`${script} failed`, result.stderr.trim() || result.stdout.trim());
}

function runNodeTest(script, args = []) {
  const result = childProcess.spawnSync(process.execPath, [rel(script), ...args], {
    cwd: ROOT,
    encoding: "utf8",
  });
  if (result.status === 0) {
    ok(`${script} passed`);
    return;
  }
  fail(`${script} failed`, result.stderr.trim() || result.stdout.trim());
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
      "node tools/sync-agent-skills.js agents",
      "node tools/sync-agent-skills.js grok",
    ]);
    requireContains("CLAUDE.md", ["AGENTS.md", "_系统/AI执行规则.md"]);
    checkGitignore();
    const skills = checkSkills();
    checkBridgeMap(skills);
    checkRuntimeSkillSet("Claude", path.join(os.homedir(), ".claude", "skills"), skills);
    checkCodexRuntime(skills);
    checkAgentsRuntime(skills);
    checkGrokRuntime(skills);
    runDryRun("tools/sync-claude-skills.js");
    runDryRun("tools/sync-codex-skills.js");
    runDryRun("tools/sync-agent-skills.js", ["agents"]);
    runDryRun("tools/sync-agent-skills.js", ["grok"]);
    runPythonTest("skills/beiming-client-liaison/scripts/test_validate_client_liaison.py");
    runPythonTest("skills/beiming-client-liaison/scripts/test_client_liaison_master_integration.py");
    runPythonTest("skills/beiming-client-liaison/scripts/test_validate_client_liaison_release.py");
    runPythonTest("skills/beiming-client-liaison/scripts/validate_client_liaison_release.py", [
      "--manifest",
      rel("skills/beiming-client-liaison/references/client-liaison-corpus-release.json"),
    ]);
    runPythonTest("skills/beiming-writing/scripts/validate_mode_isolation.py");
    runNodeTest("tools/validate-beiming-display-names.js");
  }

  console.log(`\nChecks passed: ${checks.length}`);
  if (failures.length) {
    console.error(`Failures: ${failures.length}`);
    process.exit(1);
  }

  console.log("Workbench validation passed.");
}

main();
