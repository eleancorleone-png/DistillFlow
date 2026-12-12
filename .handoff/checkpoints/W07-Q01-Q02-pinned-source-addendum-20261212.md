# W07 source and intake addendum

Read after [native gates R2](./W07-Q01-Q03-native-gates-R2-20261212.json), commit `b737e01a1db1c62983ed83010758e6adc73d4114`. This addendum supersedes any implication that the four G20 wrappers themselves need to be written. No native operation or acceptance. The Q01 source finding below is on the original broker; historical fix independently recovered in the correction section.

## Q01 exact pinned source (static only)

R4d original bundle SHA-256 `ec03316fd5264b3af7d5fff48db974e0fa5dfae561654a060d71079e532e0e1e`. The independent lane obtained three genuine source originals and verified byte identity with the frozen package. `broker18.hpp` lines 15,16,19,22 declare the four functions, and R1.2 `provider.cpp` lines 94–146 defines their wrappers. The old G20 object set lacked definitions because it did not establish the installed provider; the real missing dependency here is the separately commissioned `q01_commissioned::{borrow,verify,live,retire}` backend. R4c names do not prove that backend exists.

`broker20.cpp` lines 78–80: when lease disposal fails with no quarantine controller before dispatch, return 72 proves neither cleanup nor transfer. If already acquired, require authoritative independent terminal proof of release or durable takeover; ambiguity is HOLD_UNKNOWN and never a retry. This is a source finding, not a witnessed failure on Windows.

## Q01 correction: existing fixed source recovered

The original broker finding is historical, not a new candidate bug. The independently recovered R1 broker patch was applied in-memory to the exact original and matched the existing derived digest; R1.2 documents inheriting it. Use these SHA-256 pins: original `0c502c4066a67d59c52505997e5e747908d6f63494bbd62d4f0282e50d58c362`; historical patch `6cdc51e06a977058713c00705b69c714ff419411045c25ea12a9457d2df904c0`; `retirement.hpp` `db2098706ca19d729d939c9683c6a55663e96cae7e10b2350c97f72ef7f76fa0`; expected derived broker `bb7d2e8af509fac2322d9c59dc5752678a1587d87547073a2037934a154d5564`. Both corrected branches permit exit only for successful disposition with no pending controller. Keep the source pins and reject the stale object; no inferred trust from a source hash. Actual `retire` authority, original terminal evidence and protected backend still required. Status `HOLD_NO_LINK`; no candidate build or original-host effect.

## Q02 external read-only intake before the frozen F0

F0 SHA-256 `2df19fc7b5f4ea692ab3a92f3957bd5c79e1b560d0e988b3d9e71bfa3cc30c72`. Independently read its source. Nine internal projected fields do not prove external trust, full file bytes or role independence.

- Bind independent pre-sealed expected manifest, approved signing anchors, non-production scope and closed original object; keep original ETL and the independent custody/readback.
- Check exact byte size (1 to 2,097,152) and SHA-256; match protected custody and volume/file identity, not name. Compare independently committed ordered raw buffer and event streams.
- For the frozen F0 shape verify x64, QPC clock, positive frequency and ordered header times; loss counters all zero, 1–256 buffers with count matching, accepted modes and two exact nonce-bound ordered markers with independently pre-sealed actual QPCs, plus the required trace header event. An observation window cannot substitute for exact event QPCs. Apply stricter F−1 profile when that provenance is claimed.
- Full outer intake only makes the sample eligible for separate review; no approved sample or capture becomes implied. No qualified specimen was received. Formal and personal acceptance remain false.

Requested agents: GPT‑6.3 Astra, Q01 high, Q02 medium. Actual execution model/effort or quota not verified.
