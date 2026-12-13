# DF6-Q01-G20-WIRE-BRIDGE-R1 (NEW, isolated, HOLD_NO_LINK)

Private **offline** reproducibility: with trusted GNU C++17 and libcrypto, run
`python3 -I -B -S run.py <R4d.zip> <late-issuer-role-pin-permit-closure-source.zip> <R2/sealed_store.hpp>`.
Only two selected original headers are extracted to a fresh temporary directory after archive and member verification. The R2 journal header comes from personal/w07-cloud-dual-r1/q01 at 4f3b60514305a410cb7611b74fee8e375af6739c. No private archive, header, compiled object or executable belongs in a public artifact. Rebuilding a binary elsewhere need not reproduce the developer binary digest.

This is a NEW optional byte-consistency check prior to an authenticated G20 admission path. Only constructor_wire.h and supplement_wire.h are original ABI inputs in this build; original Q01 release code is not compiled. The checker rejects digest drift of either full byte string before using the original structural predicates and checks fixed mode, two time cutoffs and caller-retained bindings. It neither obtains nor establishes independent provenance of the pins, clock values, observer identities, signature validity or current authority. Both matching controls use intentionally invalid sentinel signature bytes; they do **not** pass authentication. An upstream consumer must not act on consistent_bytes_only. No registration or signing endpoint, legacy ABI substitute, controller or dispatch.

Linux result: 2 consistent byte controls, 27 other negative comparisons, 824 one-byte changes at fixed pins (one change per offset, not all bit patterns). This is not a native Windows, issuer or custody result.

## Distinct replacement line if originals remain unavailable

Do not create, shadow or zero-fill the missing original includes. A real rebuild needs the exact inputs or a newly versioned and reviewed contract:
* q15_presign.hpp → fixed.inc: authenticated immutable release profile, including expected artifact digests; not values inferred from this test and not self-pinned at runtime.
* q16_private.hpp → q15_bridge_final.h: agree the exact broker-private C linkage, owned lifetime and error/disposition contracts against the retained provider and worker. No guessed definitions or forwarding shims.
* claim_sql.h → deadline.h: adopt a new explicit bounded dual-clock ownership contract reviewed with the actual SQL implementation, or recover its original matching header. A time comparison in this bridge cannot substitute for SQL use-time enforcement.

Regenerate an isolated include manifest from the selected lineage; confirm the complete private build and no mixed declarations. Keep the existing D1/D2 gates, authentic original source ports, independent verification/custody, one-use consumption and no replay on unknown. Do not compare this component count to historical inventory coverage.
