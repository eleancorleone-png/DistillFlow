# MITA single-read evidence pilot R1

Reproduce on Linux with `python3 -B pilot.py > replay.json && cmp replay.json result.json`. No dependencies outside Python's standard library. Only a synthetic text fixture is used.

## Scope and result

The actual I/O is an eight-byte range read from one held Linux file descriptor and exact-byte readback of its serialized local receipt. Registration, authority/consumption, observed coverage, terminal status and the checkpoint are lab scaffolding in the same control domain. The synthetic verifier ran 9 fixed cases and a separate shared-restore comparison. With the modeled independent current checkpoint, it rejected the old view; presenting the old view and the matching old checkpoint made the verifier evaluate the historical read as valid. The verifier makes no dispatch, consumption, or retry calls. A match on an old view is not a new execution.

## Contract mapping and next gate

Pinned original R3 at https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml (137–195, 594–699, 1472–1481). This pilot covers the evidence shape for one actual source-byte read, not a complete arm/pair, all actual operations, nor overall Q04 precedence. A denial at first need can be a contract failure even if the negative-control denial itself is the expected outcome of this experiment. Do not confuse the two.

Before requesting a native run: identify a real test host and independent registrar, custody and verification path; establish actual control of trust-root changes, restore and the current checkpoint; show the Windows resource authority and independent observer can bind the real byte range, handle/object revision, applicable rights and effective order of one registered attempt. Native proof must include the approved read, a same-window non-read/denial control, original observation with completeness and terminal evidence, and independent sealed byte readback. Do not infer zero effects from missing evidence or retry on unknown outcome. The proposed expanded signing contract is unadopted; no qualification or release is claimed.
