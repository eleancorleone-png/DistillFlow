"""Local observer codec for the existing four-part custody envelope.

The caller must be an admitted observer of already-authorized traffic. The
codec does not open a pipe, start a process, retry, talk to storage, or attest
the observation source. The caller retains raw evidence separately on UNKNOWN.
"""
from .local_custody_reopen import _CAUGHT, _MAX, _OCCURRENCE, _encode, _hex, _need, _pair, _wire_profile
from .personal_draft_workspace import _project_id
from .state import digest


def seal_observed_exchange(*, reserve, request, response, observed_terminal):
    """Return ('LOCAL_SEALED_CLEAN', envelope) or ('UNKNOWN', None).

    Supply this terminal from the existing owner's counted native write and
    separate drain/wait observer, not from the child response or JSON-RPC body.
    Do not use output as a second write permit or as independent evidence.
    """
    try:
        _need(type(reserve) is dict)
        reserve = dict(reserve)
        _wire_profile(reserve)
        _need(reserve["current"] in ("ORIGINAL", "REVISION")
              and _hex(reserve["occurrence"], _OCCURRENCE)
              and _hex(reserve["binding"]) and _hex(reserve["expected_body_sha256"]))
        _project_id(reserve["project_id"])
        _need(type(request) is bytes and type(response) is bytes
              and 0 < len(request) <= 16385 and 0 < len(response) <= 16384)
        _need(type(observed_terminal) is dict and observed_terminal.keys() == {
            "occurrence", "count", "drained_to_eof", "natural_exit",
            "job_active_after_exit", "sender_exit", "responder_exit",
        })
        _need(observed_terminal["occurrence"] == reserve["occurrence"]
              and observed_terminal["drained_to_eof"] is True
              and observed_terminal["natural_exit"] is True
              and all(type(observed_terminal[field]) is int for field in
                      ("count", "job_active_after_exit", "sender_exit", "responder_exit"))
              and observed_terminal["count"] == len(response)
              and all(observed_terminal[field] == 0 for field in
                      ("job_active_after_exit", "sender_exit", "responder_exit")))
        _pair(request, response, reserve)
        before = _encode(reserve)
        end = _encode(dict(occurrence=reserve["occurrence"], terminal="CLEAN",
                           reserve_sha256=digest(before), request_sha256=digest(request),
                           response_sha256=digest(response), sender_exit=0, responder_exit=0))
        raw = _encode([part.decode("utf-8") for part in (before, request, response, end)])
        _need(0 < len(raw) <= _MAX)
    except _CAUGHT:
        return "UNKNOWN", None
    return "LOCAL_SEALED_CLEAN", raw
