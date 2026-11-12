#!/usr/bin/env node

const fs = require("fs");
const os = require("os");
const path = require("path");

const WORKSPACE_ROOT = path.resolve(__dirname, "..");
const SOURCE_ROOT = path.join(WORKSPACE_ROOT, "skills");
const PORTABLE_SKILLS = new Set(["gstack", "可编辑PPTX生成"]);
// Installed by `npx skills add` (dontbesilent2025/dbskill, QianWenFlow/qwskill), not from project source; leave them alone.
const isExternalSkill = (name) =>
  name === "dbs" || name.startsWith("dbs-") || name === "qws" || name.startsWith("qws-");

const TARGETS = {
  claude: {
    skillRoot: path.join(os.homedir(), ".claude", "skills"),
    backupRoot: path.join(os.homedir(), ".claude", "backups"),
    preserve: new Set(),
    mode: "generated",
  },
  codex: {
    skillRoot: path.join(os.homedir(), ".codex", "skills"),
    backupRoot: path.join(os.homedir(), ".codex", "backups"),
    preserve: new Set([".system", "codex-primary-runtime"]),
    mode: "shared-agents",
  },
  agents: {
    skillRoot: path.join(os.homedir(), ".agents", "skills"),
    backupRoot: path.join(os.homedir(), ".agents", "backups"),
    preserve: new Set(),
    mode: "symlink",
  },
  grok: {
    skillRoot: path.join(os.homedir(), ".grok", "skills"),
    backupRoot: path.join(os.homedir(), ".grok", "backups"),
    preserve: new Set(["check-work", "code-review", "create-skill", "docx", "help", "imagine", "pptx", "xlsx"]),
    mode: "grok",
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

function readSourceSkills(sourceRoot = SOURCE_ROOT, inScope = () => true) {
  if (!fs.existsSync(sourceRoot)) {
    throw new Error(`Missing source root: ${sourceRoot}`);
  }

  return fs
    .readdirSync(sourceRoot, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .filter((name) => !name.startsWith("."))
    .filter(inScope)
    .sort()
    .map((name) => {
      const dir = path.join(sourceRoot, name);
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

function descriptionSummary(frontmatter, fallbackName) {
  const lines = frontmatter.split(/\r?\n/);
  const index = lines.findIndex((line) => /^description:\s*/.test(line));
  if (index === -1) {
    return `${fallbackName} runtime bridge.`;
  }

  const inline = lines[index].replace(/^description:\s*/, "").trim();
  if (inline && inline !== "|" && inline !== ">") {
    return inline.replace(/^["']|["']$/g, "");
  }

  for (let i = index + 1; i < lines.length; i += 1) {
    const line = lines[i];
    if (/^\S/.test(line)) {
      break;
    }
    const text = line.trim();
    if (text) {
      return text;
    }
  }

  return `${fallbackName} runtime bridge.`;
}

function grokBridgeText(skill) {
  const summary = descriptionSummary(skill.frontmatter, skill.name);
  return `---
name: ${skill.name}
user_invocable: true
description: |
  ${summary}
  在 Grok TUI 中可通过 /${skill.name} 触发；触发后必须先读取项目真源 SKILL.md。
source_of_truth: ${skill.skillFile}
bridge_mode: grok-passthrough
---
# ${skill.name}

## Grok Bridge

- Source of truth: ${skill.skillFile}
- Read the source-of-truth file before executing this skill.
- Follow the source file's workflow, constraints, examples, and output format.
- Resolve scripts, references, and assets relative to: ${skill.dir}
- Treat this file as a thin Grok bridge only; do not maintain long-form logic here.

## 使用说明

1. 在 Grok TUI 中输入 \`/${skill.name}\` 即可触发。
2. Grok 会优先使用本 bridge 指向的真源。
3. 如需更新，直接修改真源，再运行 \`node ${path.join(WORKSPACE_ROOT, "tools", "sync-agent-skills.js")} grok\`。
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

function writeGeneratedBridge(skill, targetName, outDir) {
  const outFile = path.join(outDir, "SKILL.md");
  fs.rmSync(outDir, { recursive: true, force: true });
  if (PORTABLE_SKILLS.has(skill.name)) {
    copyPortableSkill(skill, outDir);
  } else {
    fs.mkdirSync(outDir, { recursive: true });
    fs.writeFileSync(outFile, bridgeText(skill, targetName), "utf8");
  }
}

function writeAgentsSymlink(skill, outDir) {
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.symlinkSync(skill.dir, outDir, "dir");
}

function writeGrokBridge(skill, outDir) {
  const outFile = path.join(outDir, "SKILL.md");
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(outFile, grokBridgeText(skill), "utf8");
}

function backupTarget(target, dryRun, inScope = null) {
  const backupDir = path.join(target.backupRoot, `skills-pre-bridge-${timestamp()}`);

  if (dryRun) {
    return backupDir;
  }
  if (!fs.existsSync(target.skillRoot)) {
    if (!inScope) fs.mkdirSync(target.backupRoot, { recursive: true });
    return backupDir;
  }

  if (inScope) {
    for (const name of fs.readdirSync(target.skillRoot)) {
      if (inScope(name) && !target.preserve.has(name)) {
        fs.mkdirSync(backupDir, { recursive: true });
        fs.cpSync(path.join(target.skillRoot, name), path.join(backupDir, name), { recursive: true });
      }
    }
  } else {
    fs.mkdirSync(target.backupRoot, { recursive: true });
    fs.cpSync(target.skillRoot, backupDir, { recursive: true });
  }
  return backupDir;
}

function skillScope(options) {
  const hasNames = options.skillNames !== undefined;
  const hasPrefix = options.prefix !== undefined;
  const names = hasNames ? options.skillNames : [];
  if (!Array.isArray(names) || names.some((name) =>
    typeof name !== "string" || !name.trim() || name === "." || name === ".." || /[/\\\0]/.test(name),
  )) {
    throw new Error("skillNames must be an array of non-empty skill directory names");
  }
  if (hasPrefix && (typeof options.prefix !== "string" || !options.prefix.trim() || /[/\\\0]/.test(options.prefix))) {
    throw new Error("prefix must be a non-empty skill directory prefix");
  }
  if (!hasNames && !hasPrefix) {
    return null;
  }
  const selected = new Set(names);
  // Explicit names and the prefix form a union; an explicit empty array selects nothing.
  return (name) => selected.has(name) || (hasPrefix && name.startsWith(options.prefix));
}

function syncWithRoots(targetName, options, { sourceRoot, targets }) {
  const dryRun = Boolean(options.dryRun);
  const target = targets[targetName];
  if (!target) {
    throw new Error(`Unknown target: ${targetName}`);
  }

  const inScope = skillScope(options);
  const skills = readSourceSkills(sourceRoot, inScope || undefined);
  const sourceNames = new Set(skills.map((skill) => skill.name));
  const backupDir = backupTarget(target, dryRun, inScope);
  const stale = [];
  const written = [];
  const retired = [];

  if (!dryRun && (!inScope || skills.length)) {
    fs.mkdirSync(target.skillRoot, { recursive: true });
  }

  if (fs.existsSync(target.skillRoot)) {
    for (const entry of fs.readdirSync(target.skillRoot, { withFileTypes: true })) {
      const name = entry.name;
      if ((inScope && !inScope(name)) || target.preserve.has(name) || isExternalSkill(name)) {
        continue;
      }

      if (sourceNames.has(name)) {
        if (target.mode !== "shared-agents") {
          continue;
        }

        retired.push(name);
        if (!dryRun) {
          const retiredRoot = path.join(backupDir, "_retired-duplicate-project-skills");
          fs.mkdirSync(retiredRoot, { recursive: true });
          fs.renameSync(path.join(target.skillRoot, name), path.join(retiredRoot, name));
        }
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
    if (target.mode === "shared-agents" || (inScope && target.preserve.has(skill.name))) {
      continue;
    }

    const outDir = path.join(target.skillRoot, skill.name);
    written.push(skill.name);
    if (dryRun) {
      continue;
    }

    if (target.mode === "symlink") {
      writeAgentsSymlink(skill, outDir);
    } else if (target.mode === "grok") {
      writeGrokBridge(skill, outDir);
    } else {
      writeGeneratedBridge(skill, targetName, outDir);
    }
  }

  const preserved = Array.from(target.preserve).filter((name) =>
    fs.existsSync(path.join(target.skillRoot, name)),
  );

  return {
    targetName,
    dryRun,
    scoped: Boolean(inScope),
    sourceCount: skills.length,
    writtenCount: written.length,
    stale,
    retired,
    preserved,
    backupDir,
    skillRoot: target.skillRoot,
  };
}

function createSync({ sourceRoot, targets }) {
  if (!sourceRoot || !targets) {
    throw new Error("createSync requires explicit sourceRoot and targets");
  }
  return (targetName, options = {}) => syncWithRoots(targetName, options, { sourceRoot, targets });
}

function sync(targetName, options = {}) {
  return syncWithRoots(targetName, options, { sourceRoot: SOURCE_ROOT, targets: TARGETS });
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
  if (result.retired.length) {
    console.log(`duplicate project skills retired: ${result.retired.length}`);
  }
}

function parseArgs(argv, fixedTarget) {
  let targetName = fixedTarget;
  const options = {};
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--dry-run") {
      options.dryRun = true;
    } else if (arg === "--skill" || arg === "--prefix") {
      const value = argv[++i];
      if (!value || value.startsWith("--")) {
        throw new Error(`${arg} requires a value`);
      }
      if (arg === "--skill") {
        (options.skillNames ||= []).push(value);
      } else {
        if (options.prefix !== undefined) throw new Error("--prefix may only be specified once");
        options.prefix = value;
      }
    } else if (!arg.startsWith("-") && !targetName) {
      targetName = arg;
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  if (!targetName) {
    throw new Error("Usage: node tools/sync-agent-skills.js <claude|codex|agents|grok> [--dry-run] [--skill NAME ...] [--prefix PREFIX]");
  }
  skillScope(options);
  return { targetName, options };
}

function main(argv = process.argv.slice(2)) {
  const { targetName, options } = parseArgs(argv);
  printResult(sync(targetName, options));
}

if (require.main === module) {
  try {
    main();
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}

module.exports = { sync, createSync, parseArgs };
