# W07 personal handoff: preflight, not release

This pack verifies 14 pinned source and review records across Q01, Q02, Q03-FILE,
Q03-RT and Q04. Run on a trusted, quiescent checkout or a byte-exact materialization
of the pinned public archive. It reads only listed files and emits JSON; it neither
runs candidates nor collects Windows events or touches role configuration.

`python -IB preflight.py PATH_TO_DISTILLFLOW_REPO_ROOT`

Exit 0 means every archive byte pin matched, never a native admission or an
authorization. Exit 2 means missing, changed or disallowed evidence, or wrong
manifest. Neither path turns on the original PC or changes state. This does not
defend against concurrent mutation of the verifier or authenticate a mutable root.

## First original session (only after explicit Owner resume)

1. Read the approved environment/version and already-registered, exact object/role
   references. An absent reference means HOLD; do not scan or re-create it.
2. Keep Q01 commissioned storage/authority and same-attempt terminal evidence
   separate from Linux/Windows fixtures. Do not replay uncertain historical attempts.
3. Q02: distinguish source isolation, decoder input and independent same-attempt
   observation. Passing metadata or synthetic decoding is not kernel collection.
4. Serialize Q02/Q03 eventual authorized ETW tests. Q03 FILE and RT require separate
   native counters, state and receipts. Do not translate zero, event loss or queue
   loss into a positive buffer-loss result.
5. Q04: before any live operation, verify exact original principals, single-use
   authority and revocation, same-object read lease, and protected evidence
   destination. Do not use hosted temporary accounts. Check live authorization at
   the point of effect; preserve original evidence before cleanup.

Current archive-only result: all pins match, all five lane rows HOLD.
No original host run and no V1/personal/formal acceptance. See lane-local source
and cold reviews for each tested claim. Do not treat new reports as authority.

## Lane-specific tools (all are non-authorizing)

- [Q01 fixed inventory and allowed read-only inputs](../q01-original-inventory-r1/contract.json)
- [Q02 Windows capability/readback](../q02-readiness-r1/README.md)
- [Q03 separate FILE and RT plan comparator](../q03-native-handoff-r1/README.md)
- [Q04 original role and one-use grant input contract](../q04-commissioning-intake-r1/contract.json)

The baseline report and test receipt are included. No captures, transfers,
candidate processes, registry edits or administrator actions are started.
