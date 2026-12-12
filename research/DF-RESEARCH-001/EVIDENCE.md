# DF-RESEARCH-001 — Evidence and open gates (R1)

Snapshot inspected: dev-handoff, 2026-12-10; reported branch/tree identifier 1d613fee637cea214d590dbbff02d35f069e01f2. Archive receipts are not independent replication by the manuscript author. Historical records must retain original scope; later checkpoints supersede only explicitly reconciled claims.

## Source index

- E01 [R3 measurement design](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml): physical/logical separation; independent authority; event inventory; unknown propagation.
- E02 [R4 targeted overlay](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/evidence/recovered/minimal_R3_to_R4_patch.yaml): exact source range/token occurrence closure; prior coverage; qualified delta eligibility.
- E03 [R3/R4 integration receipt](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-INTEGRATION-001.yaml): 9/9 resolved operations; 15/15 reused static witnesses; 20 historical mappings; runtime not run. Exact R2 textual preservation and full IR003 receipt unverified.
- E04 [Runtime qualification receipt](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/evidence/recovered/DF6-W07-RUNTIME-QUALIFICATION-001.qualification_receipt.json): Q01–Q04 partial; 3 sends / 32 synthetic WordPiece occurrences; withheld-send known subtotal 21, qualified totals null; candidate conflict preserved 32. Full runtime acceptance false.
- E05 [Dec 9 native preflight](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/checkpoints/W07-Q01-Q02-Q04-native-preflight-run-20261209.md): Q01 G18 no dispatch; Q02 13 callbacks, 11 private markers, zero target kernel events; Q04 public crypto vector only.
- E06 [Q03 activation hold](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/checkpoints/W07-Q03-RT37-activation-hold-20261209.md): independent cold review, no runtime; NO-GO.
- E07 [Q04 native receipt boundary](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/checkpoints/W07-Q04-Guard05-native-receipt-boundary-20261209.md): 15 author on-disk tests and 6 author adapter tests; reviewer did not rerun; reviewed synthetic row digests; actual producer not connected.
- E08 [W06 R1 review](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/evidence/DF6_W06_R1_001_Independent_Rereview_Receipt.json): bounded offline synthetic pass, not W07 validation.

## Claim ledger

| Claim | Status | Basis |
|---|---|---|
| Protocol specified | static design | E01/E02 |
| R3/R4 targeted integration | bounded pass | E03 |
| Synthetic serialized measurement | bounded runtime observation | E04 |
| Unknown and loss handling | bounded fixture observation | E04 |
| Native full path/correlation | not qualified | E04/E05 |
| Native full loss visibility | not qualified | E04/E06 |
| Operational observer independence | not qualified | E04/E05/E07 |
| W07 formal acceptance | not established | E04–E07 |
| Comparative accuracy/overhead | not run | planned |
| Product token savings | not established | planned |
| Novelty | unverified | related work preliminary |

## Publication gates

- [ ] Full W07 evidence/qualification and relevant owner acceptance, or explicitly narrow claims to available evidence.
- [ ] Prior-art review with specific contribution comparison.
- [ ] Frozen evaluation plan and appropriate authorization.
- [ ] Reproducible implementation, data, commands, baselines, uncertainty and negative controls.
- [ ] Independent scholarly review of method, claims, results, limitations and references.
- [ ] Owner confirms authorship, contribution, AI disclosure, venue, licensing and public submission.

R0 contains no new runtime execution, formal experiments, product acceptance or original research result beyond existing archived evidence.

## R1 evidence increment — 2026-12-12

Pinned engineering commit: `4005c9ffa55636b9e95bb7e8bfb104da9dd5a194`. This is a selected material increment, not an exhaustive review of every changed artifact. Unreviewed changes remain unclassified and must not be skipped in future intake. Historical R0 sources retain their original scope.

- E09 [W07-Q01-exact-render-reference-token-join-20261211.md](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Q01-exact-render-reference-token-join-20261211.md) (Git blob `a725f612d2bb114701cf0c05de4891162a75fc13`): Independent offline replay; four synthetic cases; exact byte coverage and typed token vectors; no live runner.
- E10 [W07-Personal-Near-Formal-20261212/Q02-native-stager-and-exact-short-read-R1.json](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Personal-Near-Formal-20261212/Q02-native-stager-and-exact-short-read-R1.json) (Git blob `5a9bcb09774ae40889ec037106e1553bb418898e`): Reported native dry read on synthetic fixture, 8192 requested / 1024 returned at offset 3072; caller observation only, no ETW.
- E11 [W07-Q03-FILE-Dispatch-R1-20261212/runtime-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Q03-FILE-Dispatch-R1-20261212/runtime-receipt.json) (Git blob `35913329fef8604155ac56c091113fa4ec3a4249`): Author Linux synthetic runtime, 40 cases repeated under sanitizer; not 80 unique; no native ETW.
- E12 [W07-Q01-Q03-parallel-review-closures-20261212.md](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Q01-Q03-parallel-review-closures-20261212.md) (Git blob `e2f721939ed2f25c0e1ad27bfcd804da16ff5445`): Reported independent Q03 replay 41/41 plus four counterexamples; contradictory channels HOLD, raw deltas retained.
- E13 [W07-Q02-Q04-offline-counterexample-closures-20261212.md](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Q02-Q04-offline-counterexample-closures-20261212.md) (Git blob `e362b0617acd86fabca51fab81aa6fe3830e763f`): Cold synthetic replay exposed Q02 false match; R2 rejected before reader; 40/40 offline. Q04 type checks 137/137 independent rerun.
- E14 [W07-Q04-native-suspended-member-R3-20261212.md](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Q04-native-suspended-member-R3-20261212.md) (Git blob `b9bc7aa02e9e2479967275fac9312e0b22596bfe`): Reported native suspended child membership and termination, no resume, compile or measured writes; no independent custody.
- E15 [W07-Formal-First-20261212/formal-gate-review.json](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Formal-First-20261212/formal-gate-review.json) (Git blob `62d542e744aa761dafff6fa5a476ae2d27e2e129`): Formal gates HOLD; no verified independent authority/custody source; expanded signing contract not recovered in scoped review.
- E16 [W07-Personal-Near-Formal-20261212/W07-unified-github-cold-review-R1.json](https://github.com/eleancorleone-png/DistillFlow/blob/4005c9ffa55636b9e95bb7e8bfb104da9dd5a194/.handoff/checkpoints/W07-Personal-Near-Formal-20261212/W07-unified-github-cold-review-R1.json) (Git blob `6aef1f609e5b1f252265ffbfbe2c5333062968eb`): Static review of frozen inputs; all lanes native HOLD, no personal/formal acceptance; reviewer context not organizational independence.

| Incremental claim | Status | Basis |
|---|---|---|
| Exact reference token/byte binding | bounded offline independent replay | E09 |
| Native exact short read | caller-reported dry synthetic fixture | E10 |
| Identity alias rejection | bounded offline cold replay | E13 |
| FILE dispatch and loss contradiction handling | synthetic runtime / reported independent replay | E11–E12 |
| Suspended Job member termination | bounded native diagnostic | E14 |
| Formal qualification | HOLD; no promotion | E15–E16 |

No publication gate is closed by this increment. No new experiment or independent replication was performed by the manuscript updater.
