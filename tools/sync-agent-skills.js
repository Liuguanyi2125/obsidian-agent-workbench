#!/usr/bin/env node

const fs = require("fs");
const os = require("os");
const path = require("path");

const WORKSPACE_ROOT = path.resolve(__dirname, "..");
const SOURCE_ROOT = path.join(WORKSPACE_ROOT, "skills");
const PORTABLE_SKILLS = new Set(["可编辑PPTX生成"]);

const TARGETS = {
  claude: {
    skillRoot: path.join(os.homedir(), ".claude", "skills"),
    backupRoot: path.join(os.homedir(), ".claude", "backups"),
    preserve: new Set(),
  },
  codex: {
    skillRoot: path.join(os.homedir(), ".codex", "skills"),
    backupRoot: path.join(os.homedir(), ".codex", "backups"),
    preserve: new Set([".system", "codex-primary-runtime"]),
  },
};

function timestamp() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return [
    d.getFullYear(),
    pad(d.getMonth() + 1),
    pad(d.getDate()),
    "-",
    pad(d.getHours()),
    pad(d.getMinutes()),
    pad(d.getSeconds()),
  ].join("");
}

function readSourceSkills() {
  if (!fs.existsSync(SOURCE_ROOT)) {
    throw new Error(`Missing source root: ${SOURCE_ROOT}`);
  }

  return fs
    .readdirSync(SOURCE_ROOT, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .filter((name) => !name.startsWith("."))
    .sort()
    .map((name) => {
      const dir = path.join(SOURCE_ROOT, name);
      const skillFile = path.join(dir, "SKILL.md");
      if (!fs.existsSync(skillFile)) {
        throw new Error(`Missing SKILL.md for ${name}`);
      }
      const text = fs.readFileSync(skillFile, "utf8");
      const frontmatter = extractFrontmatter(text, name);
      return { name, dir, skillFile, frontmatter };
    });
}

function extractFrontmatter(text, fallbackName) {
  if (!text.startsWith("---\n")) {
    throw new Error(`${fallbackName} is missing YAML frontmatter`);
  }

  const end = text.indexOf("\n---", 4);
  if (end === -1) {
    throw new Error(`${fallbackName} has unterminated YAML frontmatter`);
  }

  const frontmatter = text.slice(0, end + 5).trimEnd();
  if (!new RegExp(`^name:\\s*"?${escapeRegExp(fallbackName)}"?\\s*$`, "m").test(frontmatter)) {
    throw new Error(`${fallbackName} frontmatter name must match its directory`);
  }
  if (!/^description:\s*/m.test(frontmatter)) {
    throw new Error(`${fallbackName} frontmatter is missing description`);
  }

  return frontmatter;
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function bridgeText(skill, targetName) {
  return `${skill.frontmatter}

# ${skill.name} Bridge

This is a generated ${targetName} runtime bridge.

True source:

\`${skill.skillFile}\`

When this skill is selected, read and follow the true source file above. Resolve scripts, references, and assets relative to:

\`${skill.dir}\`

Do not edit this bridge directly. Edit the project source, then regenerate bridges with:

\`\`\`bash
node ${path.join(WORKSPACE_ROOT, "tools", "sync-claude-skills.js")}
node ${path.join(WORKSPACE_ROOT, "tools", "sync-codex-skills.js")}
\`\`\`
`;
}

function shouldCopySkillEntry(name) {
  return !name.startsWith(".") && name !== "node_modules";
}

function copyPortableSkill(skill, outDir) {
  fs.cpSync(skill.dir, outDir, {
    recursive: true,
    filter: (source) => shouldCopySkillEntry(path.basename(source)),
  });
}

function backupTarget(target, dryRun) {
  fs.mkdirSync(target.backupRoot, { recursive: true });
  const backupDir = path.join(target.backupRoot, `skills-pre-bridge-${timestamp()}`);

  if (!fs.existsSync(target.skillRoot)) {
    return backupDir;
  }

  if (!dryRun) {
    fs.cpSync(target.skillRoot, backupDir, { recursive: true });
  }
  return backupDir;
}

function sync(targetName, options = {}) {
  const dryRun = Boolean(options.dryRun);
  const target = TARGETS[targetName];
  if (!target) {
    throw new Error(`Unknown target: ${targetName}`);
  }

  const skills = readSourceSkills();
  const sourceNames = new Set(skills.map((skill) => skill.name));
  const backupDir = backupTarget(target, dryRun);
  const stale = [];
  const written = [];

  if (!dryRun) {
    fs.mkdirSync(target.skillRoot, { recursive: true });
  }

  if (fs.existsSync(target.skillRoot)) {
    for (const entry of fs.readdirSync(target.skillRoot, { withFileTypes: true })) {
      const name = entry.name;
      if (sourceNames.has(name) || target.preserve.has(name)) {
        continue;
      }

      stale.push(name);
      if (!dryRun) {
        const staleRoot = path.join(backupDir, "_stale");
        fs.mkdirSync(staleRoot, { recursive: true });
        fs.renameSync(path.join(target.skillRoot, name), path.join(staleRoot, name));
      }
    }
  }

  for (const skill of skills) {
    const outDir = path.join(target.skillRoot, skill.name);
    const outFile = path.join(outDir, "SKILL.md");
    written.push(skill.name);
    if (dryRun) {
      continue;
    }
    fs.rmSync(outDir, { recursive: true, force: true });
    if (PORTABLE_SKILLS.has(skill.name)) {
      copyPortableSkill(skill, outDir);
    } else {
      fs.mkdirSync(outDir, { recursive: true });
      fs.writeFileSync(outFile, bridgeText(skill, targetName), "utf8");
    }
  }

  const preserved = Array.from(target.preserve).filter((name) =>
    fs.existsSync(path.join(target.skillRoot, name)),
  );

  return {
    targetName,
    dryRun,
    sourceCount: skills.length,
    writtenCount: written.length,
    stale,
    preserved,
    backupDir,
    skillRoot: target.skillRoot,
  };
}

function printResult(result) {
  const mode = result.dryRun ? "dry run" : "synced";
  console.log(`${result.targetName}: ${mode}`);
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
}

function main(argv = process.argv.slice(2)) {
  const targetName = argv.find((arg) => !arg.startsWith("-"));
  const dryRun = argv.includes("--dry-run");
  if (!targetName) {
    throw new Error("Usage: node tools/sync-agent-skills.js <claude|codex> [--dry-run]");
  }
  printResult(sync(targetName, { dryRun }));
}

if (require.main === module) {
  try {
    main();
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}

module.exports = { sync };
