# DF6-W14-NONPUBLISHING-KIT-PIN-REGRESSION-115

**PASS_BOUNDED_NONPUBLISHING_KIT_PIN_REGRESSION**. [First and only regression run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50556341304) passed for exact tooling `599eea52dba8a649d8d9c6e2b05c60f83b6f8ef4`.

The witness now distinguishes the independently pinned kit source from the commit executing the witness. On Ubuntu Actions the real unpacker accepted the exact kit with different witness and tooling commits, accepted two legacy scope checks and refused 10 incorrect or malformed input cases without staging. It did not run the product on Windows or publish a projection. Positive kit validation still requires the exact outer, inner, installer and manifest values.

114 remains at its original failure. No repeat of 114, new Windows run, model consumption, package release or formal acceptance. The 0.89.0 product did not change.

[Run receipt](integration-receipt.json) · [Independent review](independent-review.json)
