# Task 2 — Portable PowerPoint fixture identity and current evidence writer

## Context

The six `assets/powerpoint/fixtures-16.112.1` files retain the exact expected content SHA-256 and size, but `fixture-manifest.json` recorded source-device/inode/mtime/ctime. After a reboot/storage remount, `st_dev` changed from `16777232` to `16777233`, so `_load_fixture_manifest()` blocks even though the packaged fixture bytes are unchanged. Separately, the successful PowerPoint 16.112.1 Phase 0 results from 2026-08-20 were only printed to the thread and never frozen as content-addressed evidence.

## Required behavior

1. A packaged fixture manifest binds portable immutable content identity only: exact allowlisted filename, SHA-256, size, fixture schema/expected graph, and suite ID. It must not bind device, inode, mtime, or ctime.
2. Runtime operations still capture full source and staging identity before/after each host call and fail on any in-session mutation.
3. Add a failing test first that proves copied/remounted packaged assets with identical bytes pass, while a byte/size change, symlink, extra file, missing file, or renamed file fails.
4. Migrate/rebuild the existing manifest without regenerating the six fixture bytes. Recompute its content-addressed suite ID.
5. Add a deterministic evidence recorder that accepts only controller-produced Phase 0 result JSON files, verifies one exact current host/version/fingerprint, fixture suite ID and source hashes, all required base stages, full group graph, picture crop tolerance, cleanup and source immutability, then writes one canonical read-only content-addressed JSON under `assets/powerpoint/`.
6. The recorder must not trust caller status alone and must reject duplicate/missing stages, mixed fingerprints/builds, stale fixtures, non-passing snapshots, missing cleanup, implicit save, crop error above 0.005, or group graph mismatch.
7. Evidence remains `evidence_only_passed`, `runtime_ready=false`, `functional_capabilities_verified=false`, `unlocks_capability=false`.
8. Do not launch/control Office and do not fabricate the missing 16.112.1 outputs. The main controller will rerun them after this code is reviewed.
9. Run targeted and full pure tests plus JSON/schema/static checks. Do not commit or touch files outside `skills/gorden-ppt-incremental/` except the report.

Write the full report to `.superpowers/sdd/gorden-ppt-incremental-phase0/task-2-report.md`.
