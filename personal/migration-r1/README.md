# DF-PERSONAL-MIGRATION-R1 · isolated transfer drill

This is **ordinary import** of a trusted synthetic W06 R1 project. It is not
an active restoration, credential transfer, full backup, Windows qualification
or acceptance. No production data, host keys, external services or fees.
The harness uses two temporary directories on one host, not two physical PCs.

## Reproduce

Python 3.10+ with stdlib SQLite; local filesystem with hard links and a private,
trusted working parent (no concurrent writers). Keep the original Git bytes of
W06 R1 commit 963685eecf5599109d6c8837c550fdc153bff5fc. The CLI verifies
the exact SHA-256 of four source files under distillflow before importing
them in isolation. CRLF conversion is a mismatch; use a checkout without
line-ending conversion. From the W06 tree with this folder added:

    python -ISB personal/migration-r1/test_migration.py .

A nonzero exit is a failed drill. The final JSON is emitted only after test
cleanup. The test installs the CLI and the four sources twice; the only project
data moved to the new installation is the synthetic export. The source process
closes and removes its database before import. A separate process previews
the bundle; another imports it. The test then independently opens the published
SQLite file in immutable read-only mode, verifies its integrity, generation,
project identity, exact original binary artifact, omitted local-only artifact,
records, ledgers and absence of commands. New lineage is randomized; target
database hashes need not repeat. The source pin and artifact digest must match.

## Individual fixture commands

Use a new private folder for output. From this script's folder, replace BASE
with the W06 root and PIN with the source process's source_pin value:

    python -ISB migration.py BASE seed bundle.json --source p
    python -ISB migration.py BASE preview bundle.json --source p --dest q --pin PIN
    python -ISB migration.py BASE import bundle.json --source p --dest q --pin PIN --target new

The seed command creates a disposable synthetic project. A live synthetic
caller may use export_live_fixture with an already-authorized State, Session,
output Path and loaded state module. W06 refuses exports after W04 profile
configuration; this tool does not work around that restriction. Do not derive
PIN from received bytes: provenance depends on obtaining the trusted source pin
separately. A digest is not an authenticity or freshness service. This tool is
for trusted fixture inputs only (canonical JSON, maximum 8 MiB); it does not
classify secrets, encrypt archives or defend against a hostile host.

The destination project must differ from the source. The source bundle retains
configuration and memory for preview only. Only exportable user data and
inert history are copied to new/restricted.db; unknown effects/costs are not
replayed. W06 registration is in memory. Publication preserves bytes only,
not live path registration. A fresh process cannot use this file as an active
State or inherit any original permissions. No write/dispatch/takeover is
enabled. Keep the bundle and its separate pin for subsequent previews.
An interrupted import can leave a reserved directory; do not reuse or consider
it successful without an ok receipt and matching published hash. Inspect it
separately. The CLI never replaces an existing destination.
