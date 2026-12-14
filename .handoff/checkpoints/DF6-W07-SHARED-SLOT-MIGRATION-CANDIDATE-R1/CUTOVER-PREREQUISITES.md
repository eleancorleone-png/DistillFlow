# Prospective shared-slot migration candidate (not approved for live cutover)
The old namespace remains HELD. Do not mark its prior dispatched attempt SETTLED; do not reset the journal. The isolated new slot is not routed by any production entry or authorized for ETW.

Before live cutover, separately:
1. Review and obtain approval of a prospective operational retirement rule. An unreconciled historic attempt stays archived and unaccepted; a new operational epoch is not evidence that the old run qualified. No change to the frozen acceptance criteria is proposed.
2. Bind the reviewed old slot identity, exact terminal-attempt classification and immutable old journal snapshot to the new epoch. Verify that the old ETW session is stopped and that legacy launch paths can no longer start on the old route. A point-in-time process check, caller flag or renamed file alone is not fencing.
3. Switch Q02, Q03 FILE and Q03 RT through one authoritative routing change. Keep all entries parked during the change, test wrong-epoch and partial-cutover refusal, and reject commands against the prior epoch after activation. A rollback must hold both epochs closed, never reopen the old initializer.
4. Record approval and verify routing/readback before any new run. Deployment, account or Windows permission changes, and ETW execution are separate decisions. Do not promote fixture results into production evidence.
