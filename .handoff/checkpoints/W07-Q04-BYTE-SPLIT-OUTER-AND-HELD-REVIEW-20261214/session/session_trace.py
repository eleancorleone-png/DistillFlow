"""Post-hoc synthetic ownership grammar only, never admission or a C provider.
Base a9837cae3b452bebf436a6b52d41ede6265fbeb3, .handoff/model-tools/
q04-nc05-native-fixed-entry-r1/nc05_at_use_r1.{h,c} (C lines 84-119).
One closed, dedicated call per trace. Fixed labels represent birth-bound
process/thread incarnations, host epoch, attempt, session generation and
exclusive owner slot, NOT actual identifiers or handles. The two void(void)
calls cannot carry an owner: their labels would require independent observation.
No state between calls: cannot establish uniqueness, truth or actual cleanup.
"""
OWNER = ("process-A", "thread-A", "boot-A", "attempt-A", "session-A", "slot-A")
CHECKS = ("current_ready", "current_pending", "current_consumed")
TAIL = ("effect_point_rechecked", "fixed_call_returned")


def inspect(trace):
    """Tuple of (event, *OWNER) tuples. No input data copied into results."""
    def hold(reason):
        return dict(decision="HOLD", reason=reason, authority=False, dispatch=False,
                    cleanup=False, retry=False, verified=False, registration=False)

    if type(trace) is not tuple or not 1 <= len(trace) <= 7:
        return hold("shape")
    for row in trace:
        if (type(row) is not tuple or len(row) != 7 or
                any(type(x) is not str or len(x) > 48 for x in row)):
            return hold("shape")
        if row[1:] != OWNER:
            return hold("owner_mismatch")
    events = tuple(row[0] for row in trace)
    if events == ("enter_failed_no_lease",):
        return hold("denial_shape_only")
    if events[0] != "enter_owned":
        return hold("bad_enter")
    if events[-1] == "leave_quarantined":
        # Any unknown or interrupted state is unresolved, not a clean exit.
        return hold("reconcile_only")
    if events[-1] != "leave_recorded":
        return hold("missing_or_stale_leave")
    body = events[1:-1]
    # Allows a short pre-effect return after any prefix of current checks,
    # e.g. invalid initial ledger. No partial effect path is classified clean.
    if body == CHECKS + TAIL:
        return hold("fixed_shape_only")
    if len(body) <= 3 and body == CHECKS[:len(body)]:
        return hold("early_exit_shape_only")
    return hold("inconsistent_order")
