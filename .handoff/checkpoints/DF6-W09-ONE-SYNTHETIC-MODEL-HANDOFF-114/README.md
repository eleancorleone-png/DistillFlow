# DF6-W09-ONE-SYNTHETIC-MODEL-HANDOFF-114

**HOLD_WITNESS_MANIFEST_PIN_MISMATCH**. [Run 50555663833](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50555663833) completed with failure on its only attempt, fixed commit `7b78ce9841bf5952e92a3c9247943d00b066ca87`. The ordinary Windows witness stopped at `MANIFEST_INFORMATION_MATCH` before staging/executing the product. Raw log had zero runtime `DF114_APPROVED_HANDOFF` records, no synthetic projection was published, and the new model was not dispatched.

The workflow deliberately rebuilds the frozen outer kit using `c8ec97fb3548548e64733e0c0ef78e18a1836ae1` as kit tooling provenance. The ordinary consumer's inherited comparison instead requires that field to equal witness GITHUB_SHA `7b78ce9841bf5952e92a3c9247943d00b066ca87`. The verified domains were incorrectly conflated.

A qualified future correction would compare the exact separately expected tooling pin in this narrowly scoped witness, *without* dropping or replacing the integrity comparison or altering the 0.89.0 product. No corrective CI, repush, repeated publication attempt, or model experiment was started. Existing 112/113 evidence still stands. This tells us nothing about the model's ability to consume the proposed 114 output.

[Fixed observation and receipt](integration-receipt.json) · [Independent cold review](independent-review.json)
