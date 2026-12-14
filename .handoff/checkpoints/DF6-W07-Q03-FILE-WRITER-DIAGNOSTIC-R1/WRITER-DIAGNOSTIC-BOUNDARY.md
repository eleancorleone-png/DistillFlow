# Q03 FILE writer-attribution diagnostic

Not an acceptance run. A Windows controller token, file owner, PID 4, or
successful StartTrace does not identify the effective writer. If available,
use a narrow, authorized read of successful [Security event 4663](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4663)
for the exact diagnostic file. Bound by the pinned spelling, previous
event record ID, original host boot, exact create-through-STOP interval and
a verified process lifetime. Match the EventData subject SID/logon and
ProcessId/image/handle plus file WriteData/AppendData; do not guess from
path aliases, owner, directory AddFile or System execution metadata.
This is local observed access; it cannot establish sole writer, persistence,
complete audit coverage, independently governed custody or E2 results.

Read-only preflight: the current non-elevated caller could not query policy
(1314). Read-only privileged policy lookup succeeded and machine-wide
File System success auditing was disabled (No Auditing). The Security
channel is enabled. No Security event was queried. Per-user override and a
new leaf's matching SACL were not established.
[Microsoft's audit guidance](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/audit-file-system)
requires successful object access auditing and an applicable SACL.
Do not enable auditing broadly or set privilege/group policies by inference.

For a separately approved synthetic-only candidate: exact existing
controller identity, one new isolated test directory, one unique run-owned
namespace/session owned by its returned handle, one provider and one
constant marker; strict sequential file mode, a fixed small run, no load
pressure. If planning any Security audit-policy or SACL change, show the
exact change, collateral Security log scope, previous-state restoration
and approval separately beforehand; setting a SACL alone is insufficient
with the machine-wide policy off. Missing writer evidence: WRITER_UNVERIFIED.
STOP result 234 or unknown: HOLD, no replay. A built EXE is not a trusted
collector, qualified endpoint, or physical-host independence proof.
