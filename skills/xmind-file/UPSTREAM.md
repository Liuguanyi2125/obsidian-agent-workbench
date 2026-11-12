# Upstream

- Official repository: `https://github.com/xmindltd/xmind-cli`
- Repository `main` observed at: `8d3fe0e58379286a2cfdc47ee628b6d3e6fc6ce0`
- Skill imported from npm package: `@xmindltd/xmind-cli@0.2.3`
- Matching upstream commit: `9051636bcfcb6e1dd0de62d21092e123336a4202`
- Imported on: `2026-08-30`
- Imported Skill SHA-256: `cd8b8b11e2d2d088bbfff56e9375dc7076ce02842d903df20d6a0180e84f47cd`
- License: MIT; the upstream `LICENSE` is preserved in this directory.

## CLI companion

- npm package: `@xmindltd/xmind-cli@0.2.3`
- npm integrity: `sha512-RzaHlximCncMAy2HIK7s5PEHVZEYQnHVoqanc19KHNhrZVuVvtEyXusQ7XDE4mxRYBYJckzSbEkUeAsp/Lx5+w==`
- Downloaded package SHA-256 during intake: `d5053c359522df10b1482daf6326fcbc13fb74774cc597125701bcd05f95bfdd`
- Runtime requirement: Node.js `>=20.0.0`

The CLI is distributed separately from this Skill. Local `.xmind` file commands
require Xmind account authentication. Some richer structures or recipes can use
Xmind credits; the CLI reports actual use and any downgrade.

## Update procedure

1. Fetch the official repository and npm metadata without overwriting this source.
2. Review upstream changes, package scripts, authentication, telemetry, network access, and license.
3. Prefer the Skill bundled with the pinned npm CLI release; verify any matching repository commit and update the hashes above.
4. Reinstall the pinned CLI version, then run the workbench bridge sync and validation commands.
5. Verify `xmind --version`, authentication status, Skill discovery, and a native `.xmind` smoke test.
