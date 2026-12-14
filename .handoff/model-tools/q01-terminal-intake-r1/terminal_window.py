"""Join the Q01 terminal pair to D2's held-open and clock projections.

Local synthetic diagnostics only, not a D2 principal check, wire layout or
authority. The enrollment-record digest is an equality pin, never evidence
of a verified enrollment. Use only observations from the same retained
open, not a second DB open. No clocks, files or production callbacks used.
"""
from typing import NamedTuple
from terminal_pair import Stamp, _valid, compare_terminal_pair


class HeldOpen(NamedTuple):
    frozen: Stamp
    reservation: bytes
    warrant_record: bytes
    enrollment_record: bytes
    db_path: bytes
    vfs_object: bytes
    slot: bytes
    endpoint: bytes
    open_generation: int
    frequency: int


class Cut(NamedTuple):
    held: HeldOpen
    tick: int
    qpc: int
    status: str


def _matches_shape(h):
    return (type(h) is HeldOpen and _valid(h.frozen)
            and h.frozen.until_qpc < 2**63
            and all(type(d) is bytes and len(d) == 32 and any(d) for d in h[1:8])
            and h.warrant_record != h.enrollment_record
            and type(h.open_generation) is int and 0 < h.open_generation < 2**64
            and type(h.frequency) is int and 0 < h.frequency < 2**63)


def compare_windowed_pair(held, controller, expected, floor, before, after, first, last):
    """Require a prior bracket plus both observations within the same window.

    D2 uses unsigned 64-bit ticks and positive signed 64-bit QPC values.
    No conversion to floating point or assumption of unique timestamps.
    Q01END02's internal fields are not interpreted as local clock values.
    """
    def hold(why):
        return dict(reason=why, status="HOLD_NO_LINK", authority=False, linked=False,
                    dispatch=False, retry=False, cleanup_proven=False)

    if not _matches_shape(held):
        return hold("invalid_open_pin")
    previous_tick = previous_qpc = 0
    for label, cut in (("floor", floor), ("before", before), ("after", after)):
        if (type(cut) is not Cut or not _matches_shape(cut.held)
                or cut.held != held):
            return hold(label + "_open_changed")
        if type(cut.status) is not str or cut.status != "consumed_here":
            return hold(label + "_ledger")
        if (type(cut.tick) is not int or not 0 < cut.tick < held.frozen.until_tick
                or type(cut.qpc) is not int or not 0 < cut.qpc < held.frozen.until_qpc
                or cut.tick < previous_tick or cut.qpc < previous_qpc):
            return hold(label + "_clock")
        previous_tick, previous_qpc = cut.tick, cut.qpc
    pair = compare_terminal_pair(held.frozen, controller, expected, first, last)
    if pair["reason"] != "same_pair_bytes_only_not_provenance":
        return pair
    return hold("window_and_pair_consistent_only")
