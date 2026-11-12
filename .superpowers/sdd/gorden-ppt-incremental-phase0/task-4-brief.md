# Task 4 — WPS authaddin trust-store transactional rollback

## Live observation

A successfully registered temporary Add-in opened the exact disposable fixture. Before the Add-in ran, WPS displayed “首次加载，是否信任？”. Clicking Cancel still changed:

`~/Library/Containers/com.kingsoft.wpsoffice.mac.global/Data/.kingsoft/wps/jsaddons/authaddin.json`

from SHA-256 `ddde04846fc5cd56ffee1860fcdba995483b795982a5ea2471fb82519155f3e9` / `{ "wpp": { "namelist": null } }` to a single own disabled entry (`enable:false`, own random Add-in name/path). The controller removed its publish node/payload and manually CAS-restored the exact original 48 bytes. No WPS process or registration remains.

## Required behavior

1. Registration must snapshot `authaddin.json` before WPS launch via the same lock-held jsaddons root descriptor: bounded, owner, non-symlink, exact bytes/hash/stat; absent is allowed. Store the original bytes only in the private controller session mode 0600 and bind its SHA/identity in the registration receipt. Never log trust contents or tokens.
2. Cleanup runs only after WPS is confirmed closed. Revoke the own `publish.xml` node first. Validate current `authaddin.json` descriptor-relatively.
3. If unchanged, record `unchanged`. If changed only by exactly one own trust entry and the matching `namelist` delta while every pre-existing entry/value is byte/semantically unchanged, restore the exact original bytes using CAS under the lock-held root; if originally absent, remove only a newly created exact own-only file. Preserve original mode.
4. Any unrelated/concurrent/schema-unknown/auth-file identity change must never be overwritten. With publish authority already removed, retain the inert trust record, report an explicit blocker, and preserve payload/receipts as required for audit.
5. Restoration must be descriptor-relative/no-follow, bounded, owner/mode checked, directory identity pinned, and post-write/read verified. Failure must not re-add publish authority.
6. Cleanup receipt includes before/current/restored hashes and state, never raw trust bytes. Doctor reports an own residual trust entry as a blocker even when publish/payload are absent.
7. Test first: observed cancel delta restores; accept-equivalent own delta restores; originally absent own-only file removes; unrelated added/modified existing entry blocks without overwrite; symlink/oversize/root-swap/post-read replacement blocks; registration failure before launch leaves trust unchanged.
8. Do not start/control real WPS or touch the real authaddin file in tests. Keep snapshot/preview/apply blocked and runtime/functionality false.
9. Run WPS targeted, full Gorden-venv pure suite, JS/schema/static checks. Do not commit.

Append full report to `.superpowers/sdd/gorden-ppt-incremental-phase0/task-4-report.md`.
