# W07 three-lane offline interlock fixture (R3)

No Windows or ETW access. This fixture cannot authorize dispatch. Uses separate temp-local SQLite files and the exact frozen [interlock.cjs](https://github.com/eleancorleone-png/DistillFlow/blob/27e6076410da9767fa9cbf8561bb30c146528a59/.handoff/checkpoints/W07-Shared-ETW-Interlock-R1-20261212/interlock.cjs). Place that exact file next to the two Python files. In an offline disposable directory, run `python3 -B test_durable_r3.py` with Node available. This is an archival fixture, not a product integration or native handoff.

[Actual cloud result and exact hashes](./result.json). One reservation among three distinct synchronized processes; unknown retained across a new worker; same-generation readback semantics and RT natural drain exercised only with synthetic values. Production must prove controlled object custody, exact native authority and freshness; no backup rollback or external writer protection was tested. R3 static cold review bounded pass, no independent test rerun.

[W07 four-lane index](../W07-PERSONAL-RESUME-INDEX-20261214.md).