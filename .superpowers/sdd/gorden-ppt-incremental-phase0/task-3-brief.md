# Task 3 — WPS 0755 parent / private payload descriptor boundary

## Reproduced failure

With the real signed WPS container, `jsaddons` is owner-controlled mode 0755. A prepared temporary payload is mode 0700. `register_temporary_session()` copies it, then `_bounded_owner_read(target_fixture, root=jsaddons_root)` applies exact 0700 to the root and fails before writing `publish.xml`:

`registered fixture before-state root must have mode 0700`

Rollback was clean: no publish.xml, Gorden payload, lock, WPS process, or Office call remains.

## Required behavior

1. Descriptor-relative traversal must support a WPS-owned root policy distinct from its controller-owned descendants:
   - trusted `jsaddons_root`: current UID, regular directory, non-symlink, not group/world writable; 0755 is valid and must never be chmodded;
   - every controller-owned payload/mailbox descendant directory: current UID, non-symlink, exact 0700;
   - controller files: current UID, regular non-symlink, not group/world writable, existing specific mode rules preserved.
2. Do not implement this by setting one relaxed flag for the whole chain. Root and descendants must use separate policies in descriptor traversal and unchanged-chain checks.
3. Apply the boundary consistently to registration fixture before-read, publish recovery, result response/working-fixture reads, cleanup receipt/payload checks, and all private-file helpers that anchor at `jsaddons_root`.
4. A 0755 root plus 0700 descendants succeeds in pure fake registration/read_result/unregister tests. Root 0775/0777, wrong owner, root symlink, descendant 0755, descendant symlink, and parent-swap races remain blocked.
5. Registration failure must retain existing rollback guarantees: never leave an own node without its hash-locked payload; never delete a foreign race winner; lock identity and publish CAS remain intact.
6. No chmod on any pre-existing WPS directory, no Office launch/control, no real registration, no process termination.
7. Add tests first and observe the real 0755 failure. Run WPS targeted and full pure suite plus JS/schema checks.

Modify only `skills/gorden-ppt-incremental/` and append report to `.superpowers/sdd/gorden-ppt-incremental-phase0/task-3-report.md`. Do not commit.
