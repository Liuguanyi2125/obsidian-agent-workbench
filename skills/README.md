# Skills

This directory is the project source of truth for shared Claude Code and Codex skills.

Each skill lives in `skills/<name>/` and must include `SKILL.md` with frontmatter:

```yaml
---
name: skill-name
description: Use when...
---
```

When a skill references local scripts, assets, or reference files, resolve them relative to its own project source directory. The generated host bridge directories are only entry points.
