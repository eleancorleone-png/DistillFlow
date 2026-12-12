# DistillFlow V1 independent adversarial audit — checkpoint

Baseline W06 R1 `963685eecf5599109d6c8837c550fdc153bff5fc`, frozen W07 archive `7b6a36f9134b93155a3622a40abfe1809c25c18f`. [Read-only navigation](../MAINLINE-AUDIT-NAVIGATION-20261212.md). Native agents requested GPT-6.3 Astra / High (six). Actual charged model/effort not independently verified. CAR excluded. Pristine Linux 140/140; historical Windows 138/140, not rerun here. PRD 29 requirements / 54 assertions / 68 formal experiments / 228 relationships checked against the unchanged plans. Historic formal experiments remain not_run.

## Verified defects and integration constraints
- W02 independent A/B-state mismatch in two paths: request hashing and stored nested body can diverge under controlled caller-side mutation; immutable-input candidate assessed separately.
- W04: typed event false eligibility; unknown effect not represented by unresolved summary though retries blocked; new finalized-segment allocation slips in through old-row revision; closed unknown exposure can replay and reopen; changes to unregistered-period estimates do not invalidate revision zero (actual projection recalculates; no stale value committed).
- W05 route receipt identifier collides across synthetic scenes with different outcomes. Scope is explicitly scenario-local; treat as cross-scene integration blocker, not a billing incident.
- W07 historical fixed qualification fixture's comparator imputes missing counts and silently overwrites duplicates. Original result remains partial and measured repeat delta null. This historical probe is not a replacement for the current typed ledger.
- W06 code actually depends on W05 channels; 013-P1 frozen build DAG omitted that edge. Current navigation now separately archived. Product trees for W08+ remain absent or placeholders for unimplemented functions. W04 migration is deliberately not supported by W02 export; no complete device migration or native cost savings claim.

## Isolated candidate evidence
- Strict candidate type comparison and correct unknown summary (R1); finalized coverage edge correction (D); optional SQLite test close. Independent combined Linux rerun **157/157**, plus additional targeted cases. No Windows qualification. Private cold-reviewed package SHA-256 21fd292269ffe4c79fd5c08d5e4d4c9a8d3bbf25a7e9641d103c62ec36484edd.
- First accounting replay/version candidate passed healthy-history tests and joint smoke tests, but **not approved for rollout**: two cold-review corruption cases (missing resolution row and null previous exposure) can reopen the exposure. See follow-up disposition if hardened.
- No product source merged, native experiment, paid model call, Work/Codex or acceptance change. Preserve existing W07 gates and historical evidence.
