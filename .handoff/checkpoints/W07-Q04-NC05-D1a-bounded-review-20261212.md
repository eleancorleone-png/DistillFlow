# W07 Q04 NC05 D1a bounded source review

Scope: defensive source-only token output length and SID parser validation. Base D1 package SHA-256 `020838bbbddf54232a0cc98def046c91bef6b1341c196572cdc9969a883025a1`; candidate D1a SHA-256 `497530b502777b83b02bf4078385e406de222246568b866b35b71a03cc7b6a52`. Independent cold reviewer read both zip originals, reproduced exact diff byte-for-byte and matched both internal ledgers (2/2 and 3/3). Only original lines 65–70 and 95–110 changed. Fixed length fields now require exact returned size; variable length results reset size per call, bound group table against returned bytes, and copy separately range-checked complete SIDs before semantic API checks. No added execute path; HOLD (79) remains.

Review: bounded_static_pass. No compile, Windows execution, native permission establishment, effective role proof, accounts, keys or service changes. Native carrier, actual Windows API layout under this strict inline check, authority and protected independent evidence remain separate prerequisites. No automatic NC05, frozen build, service or Candidate dispatch. Personal and formal acceptance unchanged (false).

Both requests: GPT-6.3 Astra High; actual model, effort and quota attribution unverified.
