# SDD ledger — plan: /Users/fangyuan/Documents/New project/.superpowers/sdd/gorden-ppt-incremental-phase0/plan.md

Preflight: the skill directory is entirely untracked and contains the user's existing multi-day work, so creating a separate worktree would omit the source state and risk divergence. Work remains in the existing workspace; all edits are scoped to the skill and reviewed independently.

Task 1: in progress — durable PPAM VBA-audit authority.
Task 1: review failed — forged receipt authority, root/ancestor symlink resolution, and HOME cache redirection remain open.
Task 1: fix round 1/5 in progress.
Task 1: fix round 1/5 (3 addressed, 0 open; no commits because source tree is existing untracked work).
Task 1: complete (review clean; PPAM 20/20 and full pure 195/195 reported passing).

Task 2: in progress — portable fixture identity and current evidence writer.
Task 2: review failed — real ctime-only staging mutation rejected; snapshot staging closure, provenance, suite binding, cleanup strictness, and bounded reads missing.
Task 2: Ruling: staging may change ctime only when sha256/size/mtime and device/inode remain stable and the controller flag agrees; source identity remains fully unchanged. The original brief was stricter than the documented live PowerPoint behavior. Cost if wrong: a host metadata mutation could be accepted, but content or file-identity replacement remains blocked.
Task 2: fix round 1/5 in progress.
Task 2: fix round 1/5 (4 addressed, 2 open — arbitrary-mapping provenance and real cleanup result shapes).
Task 2: Ruling: supported CLI/controller provenance is the trust boundary; the tool does not claim cryptographic protection from the same local UID importing private Python internals. Per-result random challenges and private official writers prevent model-supplied JSON promotion. Cost if wrong: a malicious local user with code execution could still forge evidence, which is outside the model-authored artifact threat boundary.
Task 2: fix round 2/5 in progress.
Task 2: fix round 2/5 (provenance addressed, one open — sparse/malformed close-stage not_running cleanup accepted).
Task 2: fix round 3/5 in progress.
Task 2: fix round 3/5 (1 addressed, 0 open).
Task 2: complete (review clean; full pure 200/200 reported passing).

Task 3: in progress — WPS 0755 trusted parent with strict private descendants.
Task 3: review failed — lock-held root was not used for payload creation/removal; wrong-owner/root-swap cleanup tests missing.
Task 3: fix round 1/5 in progress.
Task 3: fix round 1/5 (root anchoring/wrong-owner addressed, 2 open — partial-copy rollback and final per-entry delete TOCTOU).
Task 3: fix round 2/5 in progress.
Task 3: fix round 2/5 (ordinary cleanup addressed, partial-copy rollback still has final delete race; intermediate replacement test missing).
Task 3: fix round 3/5 in progress.
Task 3: fix round 3/5 (code addressed, one test-evidence gap open — ordinary intermediate directory replacement).
Task 3: fix round 4/5 in progress with fresh implementer.
Task 3: fix round 4/5 (test exposed and fixed final intermediate rmdir replacement race; 0 open).
Task 3: complete (review approved; WPS 77/77, full pure 209/209 reported passing).

Task 4: in progress — transactional WPS authaddin trust-store rollback.
Task 4: review failed — implementation accepted an abbreviated trust schema, not the actual six-field Cancel record and `_1.0.0` path.
Task 4: fix round 1/5 in progress.
Task 4: fix round 1/5 (actual Cancel schema addressed, 0 open).
Task 4: complete (review approved; WPS 90/90, full pure 222/222 reported passing).

Task 5: in progress — WPS official `main.js` entry point and transactional `jsaddinblockhost.ini` cleanup.
Task 5: Ruling: for direct offline payload on installed WPS Mac 12.1.26050, the generated entry loads `js/main.js`; use global exact `OnAddInLoad`, not the generic-doc shorthand root path or unproven `ribbon.OnAddinLoad` object callback.
Task 5: implementation complete pending independent review (WPS 98/98; full pure 230/230; no live WPS action).
Task 5: review failed — mailbox uses undocumented FileSystem signatures, and payload validation can fail before publish authority revocation.
Task 5: review also found the prepared session/action can be registered a second time after cleanup; one-time action consumption is missing.
Task 5: review also found source closure omits uid/mode/ctime, so chmod can be misreported as unchanged.
Task 5: review also found no final source identity closure at cleanup and no enforcement of exact file protocol/application name for passed probes.
Task 5: review also found close-state checks only `wpsoffice`, allowing cleanup while `kwpsjsrunner` or a WPS session child remains alive.
Task 5: fix round 1/5 in progress with a fresh implementer.
