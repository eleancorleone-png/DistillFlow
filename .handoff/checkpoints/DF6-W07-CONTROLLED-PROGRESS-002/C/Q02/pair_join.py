"""Dual Q02 contiguous-buffer projection, no capture or authorization.

Composes the original v1 sealed_refs intake, historical D2 bridge and R1
synthetic commitment. Both layouts must be supplied; the seal side's
description is never used to stand in for the observer's description.
"""
from q02_buffer_join import bridge
from q02_intake import inspect
from stream_r1 import commitment


def compare_projections(manifest, pin, sealed, readback, seal_layout,
                        read_layout, seal_digest, read_digest):
    # Snapshot descriptor order. D2 checks every tuple and its integer fields.
    def layout(rows):
        return list(rows) if type(rows) is list and 1 <= len(rows) <= 256 else []

    a, b = layout(seal_layout), layout(read_layout)
    for side, rows in (("SEAL", a), ("READBACK", b)):
        result = bridge(inspect, commitment, manifest, pin, sealed, readback,
                        rows, seal_digest, read_digest)
        if result["reason"] != "SYNTHETIC_BUFFER_JOIN_ONLY":
            return dict(result, side=result.get("side", side))
    # Header/fill and committed portions do not encode the length of an
    # unfilled tail. Equal bytes/digests alone cannot pin all buffer bounds.
    if a != b:
        return dict(inspect(manifest, pin, sealed, readback), reason="LAYOUT_CONFLICT")
    return dict(result, reason="SYNTHETIC_BOTH_LAYOUTS_ONLY")
