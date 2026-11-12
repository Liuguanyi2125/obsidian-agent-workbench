# Security audit — 2026-07-16

## Verdict

Approved only as a security-hardened, evidence-and-rewrite skill. The upstream tree was not approved for
unrestricted execution.

## Scope

- Pinned tree: `f8feb65c1b7f4557c831d89a87a76a594135a29e`
- Reviewed: all 27 non-`.git` files, about 73 KB / 1,592 lines
- Validation: no submodule, symlink, binary, LFS payload, hidden bidirectional control character,
  hard-coded credential, upload logic, `eval`, `child_process`, privilege escalation, persistence, or deletion logic
- Upstream validation: `node scripts/validate-skill.mjs` passed with 0 warnings in the isolated audit copy

## Findings and local mitigations

1. **High — path traversal / arbitrary overwrite in `mirror-assets.sh`.** The upstream script does not enforce
   canonical containment for paths from its manifest. It is retained only as `scripts/mirror-assets.sh.disabled`
   and must not run.
2. **High — floating remote code and global configuration mutation.** Upstream instructions use
   `npx -y chrome-devtools-mcp@latest` and modify `~/.claude`. Those instructions were removed. This copy never
   auto-installs MCPs or modifies global configuration.
3. **Medium — unrestricted URL/redirect/output behavior in `recon.sh`.** It is retained only as
   `scripts/recon.sh.disabled` and must not run.
4. **Medium — browser/profile and prompt-injection exposure.** The local skill requires a fresh isolated profile,
   public HTTPS targets, no cookies or Authorization, and treats all page/runtime data as untrusted.
5. **Low — helper scripts accept trusted local inputs only.** `asset-closure-scan.mjs`, `split-shaders.mjs`, and
   `gl-interceptor.js` are restricted by the safety section in `SKILL.md`.

## Current Shopify use

Use only the classification, evidence tagging, trace, screenshot comparison, and L4 independent rewrite methods.
Do not copy or execute Shopify's proprietary bundle, and do not redistribute Shopify assets.
