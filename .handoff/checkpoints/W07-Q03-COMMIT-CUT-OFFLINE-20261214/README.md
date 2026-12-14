# Q03 offline SQLite fixture interruption check

Synthetic data only. Six bounded checks for prepare, uncertain and terminal before commit and after commit returned, before receipt. Review does not establish behavior in the middle of COMMIT, power loss, restoration freshness, Windows or ETW. No authorization or release effect.

The test expects the pinned previous R3 fixture dependencies. Use `durable.py` and `test_durable_r3.py` from [R3](../W07-Q03-DURABLE-INTERLOCK-OFFLINE-20261214/README.md) and its exact original interlock.cjs. In a disposable local fixture directory run `python -B test_cut.py`. The output is a checked scenario summary, not a source SQLite snapshot.
