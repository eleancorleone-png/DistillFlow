# Q01 reconciliation R2 — observation only

From a trusted LF checkout of the seven source inputs, with the same compiler prerequisites as R1, run:

    python -I -B -S personal/w07-cloud-dual-r1/q01/reconcile_r2/run.py

Base: 37759239aa53f779fc59505b3b9e35890ac63e58. No edits to R1. The isolated R1 fixture creates seven separate synthetic escrows. After each producer exits, a separate inspector opens **only** that lab's fixed fixture.db with SQLITE_OPEN_READONLY, requires sqlite3_db_readonly(main)==1, and checks a single full bounded SELECT against the retained prefix and the one exact possible successor. The runner checks the entire DB SHA-256 before vs after each inspector process and the absence of extra files at the boundaries. The spent producer deliberately exits 71 after commit; no reissue. No production open, dispatch, confirmation, callback or network. Probes count comparator assertions, not independent executions or acceptances.

## Decision boundary

Every finding is HOLD. The watcher distinguishes the unchanged prefix, exact successor, unmatched data, missing observer, local-vs-observer split, and provisional release vs takeover awaiting external confirmation. A previous head does not license resubmission. Any different attempt, fence, challenge, generation, source binding, inventory, reservation, open instance, terminal or ACK changes the expected comparison. A stale snapshot can only be detected relative to a retained newer cut. Common rollback is outside this diagnostic.

All per-run expectations in watch.cpp are **synthetic**, including identity, evidence and observer digest. Neither the anchor nor the cut authenticates anything. Even mutually consistent inputs grant no rights. No effect proof, role authentication, durable partial inventory acquisition, trustworthy current source, true held controller semantics or disposition is supplied. The original port still needs to retain and authenticate actual resources, including partials, controller/slot and observer record, and ensure source-lock continuity, DB/VFS identity and freshness (a separate read-only open is not the original open). Where they are absent or unknown: hold for independent read-only recovery, no release, takeover, retry or acceptance. Original D1 finish and its nine unimplemented source operations are unchanged.

SQLite references: [opening flags](https://sqlite.org/c3ref/open.html), [DB readonly](https://sqlite.org/c3ref/db_readonly.html), [snapshot caveat](https://sqlite.org/lang_transaction.html).
