# CAR-P2-LOCAL-FAULT-ORACLE-001

**PASS_BOUNDED_SYNTHETIC · one Owner-approved offline run · unchanged P2/P3 authority.**

The harness used a cloud Linux process and two separate temporary local SQLite stores (SQLite 3.53.1, `DELETE + synchronous=EXTRA`, overlay filesystem). It first committed a single armed attempt to the authority store. A separate process committed one effect to a non-idempotent synthetic counter store, then exited at the deliberately injected pre-receipt boundary with status 77 and no receipt output. A fresh recovery process was given only the authority store; the readback channel was intentionally unavailable. The final observer queried both stores read-only. This is a separate observer path within the same harness, not independent review.

| Assertion | Observed |
| --- | --- |
| Runs | 1 |
| Dispatcher attempts | 1 |
| Effects persisted in the synthetic target | 1 |
| Retry count | 0 |
| Receipt observed by authority | false |
| State after restarting worker | HOLD_UNKNOWN |
| Promotion | false |
| Harness exit / stderr | 0 / 0 bytes |

Source SHA-256: `f25f578b14b4662f9fe4f72d11c99c452f4e4055f5ab1984714ce75348ae7a49`. Receipt SHA-256: `002ece0623d23d98ad40f436a4dd7e727f3e9d1f017637f8184bdc8461b97404`.

This exercised exactly one fixed synthetic transition, not production exactly-once delivery, real destination readback, another crash cut, a Windows run, model/API inference, genuine OS isolation, A/B qualification, or formal product acceptance. No automatic rerun, no P3, no candidate or DistillFlow V1 change.
