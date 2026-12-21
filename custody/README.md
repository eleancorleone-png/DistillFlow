# Sydney S3 synthetic custody · 2026-12-21

**Pass for cross-job exact-version retrieval and effective session isolation only.**
Public GitHub-hosted Ubuntu jobs, one repository, one AWS member account, one administrative domain.
No W11, Stage 7 or V1 acceptance. No user project, model or provider traffic.

## Audit trail

- [First run 50702436134](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50702436134) at d3891d0874c7a7c343398ee02895b07c03e18624. Writer 156454180586 failed after 11 s, Reader 156454557591 skipped. Sydney CloudTrail matched request 46ec1e2b-e03e-4d10-9de5-59ac0c26e021 to AssumeRoleWithWebIdentity AccessDenied. No S3 call. The repository enforces immutable subject IDs. Initial IAM and probe comparisons omitted them.
- After separate authorization the only IAM changes were exact replacements of the two sub values. Both saved policies were read back and compared. They retain StringEquals, audience sts.amazonaws.com, GitHub provider and environment-specific subjects with prefix repo:eleancorleone-png@348854985/DistillFlow@1483442645. See [GitHub subject formats](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims).
- [Second run 50703194272](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50703194272) at [278803aef4be77a221f6a80d2f6b910bf84d498f](https://github.com/eleancorleone-png/DistillFlow/tree/278803aef4be77a221f6a80d2f6b910bf84d498f). New run, attempt 1. [Writer 156456582368](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50703194272/job/156456582368) succeeded in 18 s. [Reader 156456856938](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50703194272/job/156456856938) succeeded in 10 s. Writer log ended at 00:48:22 UTC. Reader log began at 00:49:02 UTC.
- Both environments allow only experiment/aws-custody-probe, zero tags, required reviewer eleancorleone-png, self-review permitted, no timer or administrator bypass. Codex used that account for normal approvals under Owner authorization. No second reviewer. Workflow path, previous commit and first attempt gates prevent this archive push or a rerun from performing another write.

## Evidence and scope

[Selected original UTC log lines](receipts.log) include STS identity confirmations, HTTP results, distinct request IDs, ETag, SHA-256, version digest and denial IDs. Run `python custody/review.py` at repository root for offline consistency. Compare to the linked job logs for provenance. Review does not replay the exchange or access AWS.

The Writer observer captured one deterministic JSON-RPC exchange over stdio between separate synthetic subprocesses with empty environments. Both exited zero before sealing. It retained the reserve, request, response and CLEAN seal reversibly in one UTF-8 envelope. The selector and binding derive from repository, run and commit. The private VersionId was taken from the S3 version listing and supplied via the Reader environment. Reader required its digest to match the Writer output before requesting that version. The same private operator handled this transfer. Only digests traveled via job outputs. The raw locator stays outside this public archive.

One successful If-None-Match conditional PutObject, one successful GetObject with VersionId, 1,829 bytes each, SSE-S3 AES256, matching service SHA-256 and locally recomputed digest, zero SDK retries. Reader checked the full envelope, occurrence, terminal, frame hashes and fixed semantic oracle. Three denied requests cover Writer version read, Reader unversioned read and Reader conditional PUT against the existing key. Five S3 workflow requests total. Two successful STS assumptions for 900 seconds each and two identity checks, plus the earlier failed assumption. No workflow artifacts or added services. One S3 Standard version remained for review at the final inventory check. Console inspection traffic and actual billing were not metered here. No automatic deletion or retention lock was configured by this trial.

The roles' inline grants cover the synthetic prefix. The Writer grants PutObject and Reader grants GetObjectVersion. Downscoped STS policies bind this Writer session to the unique key with the conditional header required, and this Reader session to that key and VersionId. Denials characterize these effective sessions. They do not establish role-wide enforcement of conditional creation, exclusivity to one version across future sessions, or resistance to administrators. No delete, policy-change or wrong-version cloud test. Versioning alone gives no immutability. The jobs share workflow control. The sender and responder share a runner and user. No independently installed responder or initial provider capture is proven.

## Prior work and next product increment

Used the decisions at ac3eeee9 and b39166ba, the independent evidence redesign, and the prior Sydney receipt at 07ec547. Did not replay the 41-byte or 412 test. Extracted pure checks from f8eb9afc tools/local_observation_131.py and adapted e8d0871f tools/experiments/ubuntu-occurrence-142/occurrence.py for separate stdio endpoints. No simulated Windows SIDs. The new envelope and OIDC tests cover altered terminal, occurrence and digest, version mismatch, timeout without retry, and legacy or opposite-environment subjects.

Suggested next product task for Dot is to bind the installed W09 responder's actual synthetic transaction and exit evidence to a retained version, then show verified or UNKNOWN status after reopening the task. Keep administrative independence as a separate unresolved qualification.
