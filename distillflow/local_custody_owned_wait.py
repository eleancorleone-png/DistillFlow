"""Terminal sampling for a pair of processes directly owned by the observer.

Call after the existing native reader drains and while the observer still owns
both Popen objects. Do not reopen PIDs, infer exit codes from an empty Job,
or call after forced cleanup. This helper is not an authority or a transport.
"""
import subprocess
from time import monotonic

from .local_custody_seal import seal_observed_exchange


def seal_after_owned_wait(*, reserve, request, response, counted_bytes, drained_to_eof,
                          sender, responder, active_job_members, forced_cleanup_started, timeout):
    """Wait on two original process handles; return UNKNOWN on missing evidence.

    The caller owns the deadline/containment fallback, Job query, and raw capture.
    This adapter neither starts nor terminates a process and never replays a request.
    """
    if (type(sender) is not subprocess.Popen or type(responder) is not subprocess.Popen
            or sender is responder or sender.pid == responder.pid
            or type(timeout) not in (float, int) or not (0 < timeout <= 15)
            or drained_to_eof is not True or forced_cleanup_started is not False
            or type(reserve) is not dict):
        return "UNKNOWN", None
    until = monotonic() + timeout
    try:
        sender_exit = sender.wait(timeout=max(0, until - monotonic()))
        responder_exit = responder.wait(timeout=max(0, until - monotonic()))
        active = active_job_members()
    except (subprocess.TimeoutExpired, TimeoutError, OSError, ValueError):
        return "UNKNOWN", None
    if monotonic() > until:
        return "UNKNOWN", None
    return seal_observed_exchange(
        reserve=reserve, request=request, response=response,
        observed_terminal=dict(occurrence=reserve.get("occurrence"),count=counted_bytes,
            drained_to_eof=drained_to_eof,natural_exit=True,job_active_after_exit=active,
            sender_exit=sender_exit,responder_exit=responder_exit))
