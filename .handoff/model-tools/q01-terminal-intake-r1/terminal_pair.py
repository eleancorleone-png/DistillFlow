"""Read-only Q01 D1 terminal comparison. Not a wire format or a store.

Use only under one active controller's original lock; the two observations
are independent inputs, not a request for any additional read or effect.
The caller must establish provenance, D2 read_current, and valid enrollment.
This code neither reconstructs absent historical evidence nor calls finish.
"""
from typing import NamedTuple
from terminal_intake import Expected, inspect


class Stamp(NamedTuple):
    # D1::stamp, in the same field order as commissioned_d1.inc.
    installation: bytes
    lease_id: bytes
    ledger: bytes
    observer: bytes
    db_file: bytes
    custodian: bytes
    generation: int
    fence: int
    until_tick: int
    until_qpc: int


class TerminalView(NamedTuple):
    held: Stamp
    controller: object  # borrowed local identity, never a PID or pathname
    terminal: bytes
    sender_ack: bytes


def _valid(stamp):
    return (type(stamp) is Stamp
            and all(type(b) is bytes and len(b) == 32 and any(b) for b in stamp[:6])
            and stamp.observer != stamp.custodian
            and all(type(n) is int and 0 < n < 2**64 for n in stamp[6:]))


def compare_terminal_pair(pin, controller, expected, before, after):
    """Local comparison only. Even an exact pair is not an authoritative terminal."""
    def hold(reason):
        return dict(status="HOLD_NO_LINK", reason=reason, authority=False,
                    linked=False, dispatch=False, retry=False, cleanup_proven=False)

    if not _valid(pin) or type(controller) is not object or type(expected) is not Expected:
        return hold("missing_context")
    for side, v in (("before", before), ("after", after)):
        if type(v) is not TerminalView or not _valid(v.held) or v.held != pin:
            return hold(side + "_stamp")
        if v.controller is not controller:
            return hold(side + "_controller")
        verdict = inspect(v.terminal, v.sender_ack, expected)
        if verdict["reason"] != "caller_pins_match_only_not_provenance":
            return hold(side + "_" + verdict["reason"])
    if before.terminal != after.terminal or before.sender_ack != after.sender_ack:
        return hold("different_original_bytes")
    return hold("same_pair_bytes_only_not_provenance")
