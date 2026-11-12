# Upstream provenance

- Repository: `https://github.com/img2threejs/img2threejs`
- Installed from: `main` commit `6e60b5e22419464b4853e01ddb6c0e6f6659a733`
- Installed on: `2026-09-09`
- Local source of truth: `/Users/fangyuan/Documents/New project/skills/img2threejs`
- Installer: Codex system `skill-installer`, downloaded from the fixed Git commit
- License: Apache-2.0

## Local compatibility patch

- Moved the upstream top-level `version: 2.0.0` frontmatter field to `metadata.version`. The bundled Codex Skill validator allows `metadata` but rejects a top-level `version` key. The runtime instructions and declared version are unchanged.
- Did not fabricate the referenced `runtime/scripts/export_mesh_geometry.mjs`; that path is absent from the pinned upstream tree, so workflows reaching the off-axis mesh-export gate must stop and report the upstream limitation.
- Added a local safety boundary requiring separate authorization before optional integrations upload images, download models, read credentials or `.env` files, or execute plugin subprocesses. The default remains the local standard-library `forge/` path.

## Local runtime policy

The repository is kept as one shared checkout. Runtime entries are generated from this directory by the workbench sync scripts. Codex discovers the shared entry through `~/.agents/skills/img2threejs`; no duplicate project copy is kept in `~/.codex/skills/`.

The core `forge/` pipeline requires Python 3.10+ and uses the standard library only. Optional integrations, the separate `img2` harness, and domain plugins are not installed as part of the base Skill installation.

## Installation verification

- Codex `quick_validate.py`: pass after the local frontmatter compatibility patch.
- Core help and PNG probe smoke tests: pass with the machine's default Python 3.14.4.
- Isolated core suite: 1,416 tests run; 1,352 passed and 64 skipped; 0 failures and 0 errors. The test environment exposed Node.js but not `npm` or `npx`, and did not install optional dependencies.
