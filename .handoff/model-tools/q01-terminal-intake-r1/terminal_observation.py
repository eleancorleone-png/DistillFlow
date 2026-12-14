"""Adapt the hosted Q1WTEST1 diagnostic envelope to D1/D2 comparisons.

Format: 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f, q01-terminal-store-r1/
windows-probe.py (d8c35d10e8c786f8a4650ec6875aa73e2d65a6d5081d7c604aeea88d8840ee41).
Not the Linux DFQ1TST1 fixture or a new production format. The terminal
object's FILE_ID_INFO is not the DB's identity or a same-open witness.
"""
from struct import Struct
from typing import NamedTuple

from terminal_intake import SIZE, Expected
from terminal_pair import TerminalView
from terminal_window import _matches_shape, compare_windowed_pair

HEADER = Struct(">8s16sQ32sI")


class PacketPin(NamedTuple):
    attempt: bytes  # distinct field from Q01END02's nonce
    keyset: bytes
    file_id: bytes  # raw Win32 FILE_ID_INFO, not a serialized handle
    expected: Expected


class Observation(NamedTuple):
    file_id: bytes
    packet: bytes
    controller: object


def compare_observations(held, controller, pin, floor, before, after, first, last):
    """Compare both held reads. No path open, sender inference, or dispatch."""
    def hold(reason):
        return dict(reason=reason, status="HOLD_NO_LINK", authority=False, linked=False,
                    dispatch=False, retry=False, cleanup_proven=False)

    def present(data, n):
        return type(data) is bytes and len(data) == n and any(data)

    if (not _matches_shape(held) or type(pin) is not PacketPin
            or not present(pin.attempt, 16) or not present(pin.keyset, 32)
            or not present(pin.file_id, 24) or not any(pin.file_id[:8])
            or not any(pin.file_id[8:]) or type(pin.expected) is not Expected):
        return hold("invalid_packet_context")

    views = []
    for side, obs in (("before", first), ("after", last)):
        if (type(obs) is not Observation or type(obs.file_id) is not bytes
                or obs.file_id != pin.file_id):
            return hold(side + "_terminal_object")
        data = obs.packet
        if type(data) is not bytes or not HEADER.size + SIZE < len(data) <= HEADER.size + SIZE + 65536:
            return hold(side + "_packet_size")
        magic, attempt, generation, keyset, n = HEADER.unpack_from(data)
        if (magic != b"Q1WTEST1" or attempt != pin.attempt
                or generation != held.frozen.generation or keyset != pin.keyset
                or n != len(data) - HEADER.size - SIZE):
            return hold(side + "_packet_binding")
        body = data[HEADER.size:]
        views.append(TerminalView(held.frozen, obs.controller, body[:SIZE], body[SIZE:]))
    return compare_windowed_pair(held, controller, pin.expected, floor, before, after, *views)
