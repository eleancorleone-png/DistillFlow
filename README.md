# DistillFlow W02 isolated candidate R1

Parent: W02-001 candidate, with accepted W01 skeleton. R1 addresses only DF6-W02-IR-01/02/03. D2 L-direct comparison target, not Windows-qualified. Standard-library SQLite state preserves project-scoped immutable BLOBs, CAS and exact replay, three synthetic observation ledgers and four-category export/backup. Strict schema, identity, hash, domain and revision validation precedes preview or materialization.

Recovery publishes a separate restricted SQLite file without overwrite, with current fixture ACL checks, and retains original bytes, records, ledgers and command history. Ordinary import uses a distinct target project, copies user data and inert history only, and never restores active authority; configuration and memory remain preview-only. Reopening requires the independent in-memory fixture's path/content registration and current permissions. A single-project, complete zero-gap current checkpoint can be promoted only by explicit synthetic owner scope, old writer fence and drained lease, current ACL and absence of unknown effect/cost; new generation is unique. Stale, incomplete, multi-project or unresolved exposure cannot promote. No real dispatch, provider, credential handling, fee settlement, acceptance issuance or deployment authority exists.

FixtureAuthority is trusted in-process test infrastructure, not production authentication, durable external fencing, independent real-effect evidence or cross-process security. Persistence refers to the isolated SQLite data file, not external authority restart. Crash and publication tests use exception injection, not actual process/power failure. Hard-link publication and SQLite behavior observed on Linux only. Real export classification, object-level ACL, external stores, partial/gapped continuity reconstruction, real budget and runtime qualification remain unestablished. All U gates remain open. Original W01 inventory remains parent evidence.

Validation: `python -S -B -m unittest discover -s tests -p 'test_W02_remediation.py' -v`; existing affected W02 `test_state_recovery.py` and W01 `test_synthetic.py` suites only. No formal experiments or automatic W03 transition.

### W03 isolated authorization candidate

`control.FixturePolicy` and `execution.SyntheticBroker` implement only trusted,
in-process virtual operations. The same authority serializes grant changes with
SQLite State writes, recovery publication and the virtual broker effect. See
`contracts/W03_scope.json` for exact scope and limits. No OS tool, actual file
broker, real egress, production approval, runtime gate or formal acceptance is
activated. Run `python -S -B -m unittest discover -s tests -v` offline.

### W04 isolated lifecycle and metering candidate

`Lifecycle` and `Meter` use the existing State transaction and fixture authority lock. `FixtureEvidence` is a separate trusted synthetic observer registry; `IndependentCollector` seals per-arm physical event directories and reconciles candidate logs. See `contracts/W04_scope.json` for the exact bounded interface and deferred limitations. W04 logical export/backup is deliberately blocked after profile configuration, because the W02 format cannot represent shared accounting or qualify W04 recovery. No W03 broker integration, actual dispatch, provider billing, deployment qualification or acceptance issuance. Run `python -S -B -m unittest discover -s tests -p 'test_W04.py' -v` for the W04 fixture suite.
