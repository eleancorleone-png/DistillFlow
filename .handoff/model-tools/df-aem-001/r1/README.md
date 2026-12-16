# DF-AEM-001 · local first candidate R1

Python standard library. No hosted API, remote writes, automatic execution, or task closure.
Do not publish the SQLite store, private registry snapshots, actual evidence, access paths, or secrets.

| Work package | Entry point |
|---|---|
| 01–02 | `aem.py index HEADS.json`; `nav.py` selects explicit pinned versions and enforces local SQLite compare-and-set updates. Refresh GitHub heads externally. |
| 03, 07 | `registry.py` validates registry, version lineage, and dependency closure; `aem.py gate-local` checks fresh reads at start/review/close using externally trusted snapshot and review pins. |
| 04–05 | `locate.py` adapts the existing W07 locator and recovers authorized, byte-exact copies to a private target. `aem.py recover-local` exercises this locally. |
| 06 | `storage.py` provides a private CAS, explicit independently supplied public digest allowlist, fresh readback, and checkpoint-pinned backup/restore. |
| 08 | `python3 -B -m unittest discover -s .` and `python3 -I -B -S fault_matrix.py` run bounded offline checks. |

Smoke path:

    python3 -B aem.py init-private /absolute/new/test-store
    python3 -B aem.py recover-local /absolute/new/test-store PROJECT TASK VERSION SHA256 SIZE /approved/file
    python3 -B aem.py gate-local /absolute/new/test-store review SNAPSHOT.json EXPECTED_SNAPSHOT_SHA256

Use `test_integration.py` and `test_registry.py` for an entirely synthetic worked example.
For close eligibility, a separately authenticated review digest is required. The caller
must obtain both trusted pins independently; do not derive them from submitted content.
An eligible diagnostic does not close a task, grant execution, attest reviewer independence,
or change W07/CAR acceptance. Local SQLite alone does not prove independent control,
host-wide rollback resistance, Windows ACL behavior, or remote storage durability.

`historical-audit.json` reuses the 8 public Git trees and the two owner audit pins.
Its index results distinguish listed paths from actual exact-byte readback samples.
Path absence is scoped, not proof of disappearance. The inventory contract trusts a caller-provided
full tree from the pinned GitHub response; it does not reconstruct Git's Merkle tree.
No historical originals recovered by this round. No private data was published.


## DF-AEM-002

[统一 Workflow 入口](../../../governance/prompt-workflow/README.md) · [手机事实包](../../../governance/prompt-workflow/aem-facts.md)。
推荐从该入口使用本目录 `aem002.py`，不是另一套 AEM。CLI 对可信公开源码读取和校验，不执行项目或模型、不发布私有数据。授权、正式验收和部署仍由各自原始事实及治理决定。
