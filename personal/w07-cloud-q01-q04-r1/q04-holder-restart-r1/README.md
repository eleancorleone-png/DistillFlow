# Q04 holder restart R1 (isolated research fixture)

Run: `python -I -B holder_restart.py` with Python 3.12+ from this directory.
No packages or project data. The two records, epoch, and working directory are
fresh on each run, so digests differ. Compare the named verdicts, not run hashes.
The 33-byte frame convention and stdio process isolation come from worker_restart.py R1.

One writer process publishes two different synthetic originals plus canonical
metadata chained by SHA-256. Each file is flushed with fsync; latest is replaced
in the temporary directory. The original holder exits. Fresh read-only workers
verify the entire prefix and latest against a precomputed frozen pin in the
surviving parent. No recovery path advances or issues a lease. Fault cases
modify discarded copies, never an existing project artifact.

The parent represents a *hypothetical* current-head service; its pinned tuple is
not persistent beyond the parent, not authenticated by hardware, and not
protected against its own administrator. A known change from the caller's pin or
a same-controller replacement presented to the intact caller is rejected.
The final negative control for trust deliberately supplies the reader both an
old snapshot and its matching stale pin without the intact caller gate:
READBACK_ONLY is the known failure to detect rollback of the trust source too,
not a successful anti-rollback result. The source label is not an authenticator.

Only clean process exit/restart in private, quiescent scratch was exercised.
No hostile pathname race, service reset, power-loss durability, administrator
independence, real credential issuance, Candidate dispatch, or Windows claim.
