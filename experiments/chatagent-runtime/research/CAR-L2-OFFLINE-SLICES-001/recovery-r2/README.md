# CAR offline recovery oracle R2

Targeted follow-up to the immutable author-run v1 at frozen preflight pin
`a6ab17a911d9baada0b4027dd1bdf304d3a9df49`. No product files or live interfaces
are involved. Reproduce with Python 3.11+ and SQLite deserialize support:

```sh
python3 car_recovery_oracle.py > reproduced.json
cmp results.json reproduced.json
sha256sum -c SHA256SUMS
```

R2 retains v1's 13 fixtures and adds counter tamper, byte-corrupt same-inode
database, and missing-schema cases. The authorized same held image supplies
both the precise receipt and the one-row integer effect counter. SQLite
integrity/schema/query failure and counter mismatch are typed reasons
persisted atomically with HOLD_UNKNOWN in the separate CAR authority
database, never with a receipt closure. Repeated observations do not append
duplicate reason rows. The preexisting HOLD followed by a later exact read
can close only the original attempt and retains the historical reason.

The separate committed-effect witness precedes the injected ACK-loss exit;
a separate observer reads it and the endpoint intent counters. It also reads
the target counter when available, reporting null for unreadable data. Thus a
tampered counter of 2 or an unreadable counter does not change the ground
truth of one authorized effect in these fixtures. This independent path is
part of the same harness, not independent review. The effect witness is not
atomic with the target transaction and no pre-witness crash cut or
production exactly-once guarantee is claimed. Target source validity is
specific to this fixture's fixed schema and 1 MB bound. No native Windows,
model/API, site/plugin, live A/B, formal acceptance or promotion evidence.
