# Task 5 report — WPS Mac entry contract and opaque blockhost rollback

Date: 2026-08-27 (Asia/Shanghai)

## Scope and authority reconciled

Implementation followed the installed-build/official research in
`task-5-research.md`, not the generic shorthand in the original brief:

- exact installed WPS Mac 12.1.26050 generates `index.html` and loads
  `js/main.js`;
- the staged source must omit `index.html`;
- a ribbon-only bridge does not need the partial `manifest.xml`;
- `ribbon.xml` uses plain global `OnAddInLoad`, `GetVisible`, and `OnAction`
  callback names, with the official `OnAddInLoad` spelling/case;
- `jsaddinblockhost.ini` is undocumented and is therefore always opaque.

The historical backend ID `gorden.wps.taskpane-filemailbox.v1` is preserved so
this task does not create a second protocol or evidence trust path. The payload
it names no longer creates a task pane.

## TDD evidence

### Entry/layout RED

The first two new fake-host tests failed before production changes because the
staged payload still contained `index.html`, `manifest.xml`, `taskpane.js`,
`bootstrap.js`, `session-config.js`, and `taskpane.html`, while `js/main.js` was
missing. The negative scenarios also failed by opening a missing
`payload/js/main.js`. This was the intended missing-feature failure.

### Blockhost RED

Five initial blockhost tests failed before implementation: cleanup left a
session-created blockhost file, no blockhost receipt/state existed, unknown
opaque state did not block cleanup, and doctor had no blockhost field. The
doctor-to-lock race test then failed because registration proceeded after the
file appeared.

Two further mutation checks exposed retry bugs before their fixes:

- a CAS-replaced foreign blockhost could be removed by a later cleanup retry;
- a foreign blockhost appearing after a successful cleanup could be removed by
  an idempotent retry.

Both now remain inert blockers. Retry can proceed only after an absent pre-run
baseline has actually been restored to absence.

## Implementation

### Exact Mac loader entry

- Fixed source layout is exactly `ribbon.xml` plus `js/main.js`.
- Source `index.html`, `manifest.xml`, `taskpane.html`, `taskpane.js`, and
  `bootstrap.js` were removed.
- `js/main.js` is one synchronous fixed bridge with one audited session-config
  marker. Preparation replaces that marker once with canonical controller-owned
  config, audits the generated source, and binds its SHA-256/size in the payload
  manifest. The raw session token remains only in the private payload/request;
  plans, records, registration receipts, cleanup receipts, and adapter results
  expose hashes or `redacted`, never the token.
- Global `OnAddInLoad` calls the idempotent bridge start. Repeated callbacks do
  not write a second response. `GetVisible` and `OnAction` are global, fixed,
  and inert.
- The source audit exact-allowlists both paths, rejects extra/missing/symlinked
  entries, unsafe XML declarations, remote/dynamic capabilities, and every
  callback mismatch.

### Pure fake-WPS-host integration

`tests/wps_addin_fake_host.js` loads the generated `js/main.js` in an isolated
Node VM, invokes the exact global callback, waits only for the exact fixture,
and verifies one bound probe response. It covers:

- normal polling then exact-fixture readiness;
- repeated `OnAddInLoad`;
- bad token correlation;
- expiration;
- unexpected/second document;
- pre-existing response preservation;
- missing host APIs;
- no call to supplied fetch/XHR/WebSocket/EventSource traps;
- no task-pane creation.

### Opaque `jsaddinblockhost.ini` transaction

- Doctor reports any present/unsafe blockhost as a clean-start blocker.
- Under the same lock-held, identity-bound `jsaddons` root used for
  registration, the controller snapshots exact pre-run bytes/stat/hash into a
  private session file. It never parses or synthesizes the file.
- A file present at doctor time, appearing before the lock-held snapshot, or
  appearing after the snapshot but before publish authority causes fail-closed
  registration and exact payload/publish rollback.
- With an absent baseline, cleanup may remove the one session-created current
  file only by bounded owner read plus no-follow/root-bound compare-and-swap.
- Symlink, oversize, root/leaf identity change, CAS replacement, prior blocked
  cleanup, or later opaque state is retained. Publish authority is revoked
  first and the exact payload stays inert for audit/retry.
- Cleanup receipts record only state and before/current/final SHA-256 values.
  A prior blocked or completed blockhost phase forms an idempotency barrier, so
  retries never reinterpret a later foreign file as session-created.

## Documentation

`references/wps-host.md` now describes the WPS-generated index, packaged
`js/main.js`, exact global callback, absent source manifest/task pane/CSP, and
opaque blockhost transaction. It explicitly says static forbidden-pattern
checks are defense in depth only. The controller mailbox creates no listener,
but live WPS host/process sockets are sampled separately and currently fail the
zero-network gate.

## Verification

Final local pure verification (no Office launch and no real WPS-container
access):

- targeted WPS suite: 98/98 passed;
- full Gorden pure suite: 230/230 passed;
- source and fake-host JavaScript: `node --check` passed;
- fake-host functional and negative scenarios: passed inside the WPS suite;
- 11 JSON schemas parsed successfully;
- `git diff --check`: passed;
- changed-file trailing-whitespace scan: clean.

## Preserved blockers

This task does not claim live WPS success. It did not launch/control WPS, touch
the real WPS container, modify network/security settings, or issue functional
evidence. Existing live monitoring observed WPS outbound sockets/listeners, so
`zero_network`, `runtime_ready`, functional capability, and production-unlock
flags remain false. A new explicitly authorized disposable diagnostic is still
required to prove that the corrected exact bytes load in WPS Mac.
