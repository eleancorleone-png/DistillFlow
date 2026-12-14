# Successor FILE reservation under the shared interlock

The in-process FILE entry reads one pinned set of ticket, history and route handles. It checks all three lanes in that same route and opens the existing journal exclusively **before** consulting readiness or single-use grant consumption. This avoids consuming a grant when another cooperative caller takes the slot between admission and reservation. The public parked reader remains read-only. Neither a lock nor a PARKED answer authorizes dispatch.

Only after the separately trusted grant port approves the exact pinned scope may the entry append HELD, flush and reread it on the same R1 stream. The writer borrows that stream. Only the existing independently verified terminal path may append SETTLED. Both post-consumption uncertainty and a lost response require same-attempt reconciliation, not another grant or replay. The pristine-successor restriction remains in force; this is not a migration or a general subsequent-attempt policy.

Run `pwsh -NoProfile -NonInteractive -File ./Invoke-W07FileTerminalFixture.ps1 -OuterLeaseFixture` on an approved ordinary Windows scratch host. Run it again without the outer switch for the separate terminal cases. On Linux append `-PortableFixture` to each command. The Linux version substitutes only the Windows opener; its contention checks are nested cooperating callers on temporary files, not Windows interprocess or original-host evidence. The tests install no endpoints and launch no tracing.

The original R1 module remains byte-for-byte unchanged. This integration does not establish a protected Windows namespace, OS-wide exclusion, rollback resistance, endpoint enrollment, actual capture authorization, or FILE acceptance.
