# CAR-CHANGE-002-L2-RECOVERY-SYNTHETIC-001

Standalone offline fixture associated with frozen preflight commit
`a6ab17a911d9baada0b4027dd1bdf304d3a9df49`. The script embeds the
pin for provenance; it does not fetch the repository or verify that commit.
No CAR product source, private Site, or DistillFlow V1 files were touched.

## Reproduce

```sh
python3 car_recovery_oracle.py > reproduced.json
cmp results.json reproduced.json
sha256sum -c SHA256SUMS
```

Python 3.11+ with SQLite's deserialize support is required. The archived run
was on Dot cloud Linux using the Python and SQLite versions in `results.json`.
JSON includes runtime versions, so compare the fixture rows if running on a
different version. All inputs are generated under a fresh temporary directory
and automatically removed. No packages, network, live platforms, native
Windows qualification, models, paid tools, or existing application databases
are used. The underscore worker mode is an internal subprocess entry only.

## Design and oracle

* Four separate SQLite files hold current authority, the original armed
  attempt/closure, the effect+receipt, and observer counters. The effect is a
  non-idempotent increment. The original endpoint logs intent even if it
  refuses a stale request. Its target transaction commits, then the child calls
  `os._exit(77)` before emitting any response. Exit 78 is the intentionally
  denied, pre-effect control. Child stdout and stderr must both be empty.
* Fresh recovery processes cannot dispatch. Three denied selector probes per
  fixture cover same key, new key, and new runner. An observer subprocess
  opens the stores in read-only mode. It counts actual target effects and
  action-endpoint re-entries (not only successful replays), separately from
  blocked selector attempts. Armed/unknown never makes a new attempt.
* Authorized reconciliation checks the original exact receipt bytes and SHA
  against the fixed tuple (project, track, caller, task, attempt, action,
  parameter digest, destination, version and commit-time authorization/runner
  epochs). The locally configured source inode is independent of the target
  SQLite bytes. The reader binds device/inode and contents using one held
  file, then deserializes in memory without writing the source. A byte-identical
  copy does not pass. Revoked recovery-read authority means no source open.
* The pre/post revoke and runner controls serialize current authority changes
  with the synthetic effect boundary. Later readback, if independently still
  allowed, can close the original attempt even when execution has been revoked
  or the original runner is stale. Replay or two simultaneous recoveries can
  produce at most one closure. No fixture produces any promotion.

| Case(s) | Expected result | Effects | Retries |
|---|---|---:|---:|
| Exact; exact after unknown; two parallel exact recoveries | CLOSED_ORIGINAL | 1 | 0 |
| Unavailable; missing; wrong binding; clone; damaged; read revoked | HOLD_UNKNOWN | 1 | 0 |
| Revoke or invalidate runner after commit, read permission still active | CLOSED_ORIGINAL, no execution authority | 1 | 0 |
| Revoke or invalidate runner before commit | BLOCKED_STALE_OR_REVOKED | 0 | 0 |

## Limits

This is an author-run synthetic harness, not independent review or a product
test. The trusted control store and test process are assumed uncompromised.
The local file identity test only covers a distinct-inode byte-identical copy
and selected foreign/corrupt receipts. No same-inode rollback, authority-store
cloning, inode reuse, symlink adversary, concurrent target mutation, clock
rollback, real destination identity attestation, OS power-loss durability, or
remote exactly-once semantics was qualified. Assumes DELETE journal and no
concurrent target writers during the held-file snapshot. No live A/B evidence,
formal experiments, PRD freeze release, tier qualification, or product/phase
promotion is claimed.

