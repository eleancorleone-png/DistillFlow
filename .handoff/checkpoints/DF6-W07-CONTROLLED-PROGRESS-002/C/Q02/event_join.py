"""Q02 comparison for pre-projected, contiguous, synthetic event extents.

Not an ETL parser. Compressed, fragmented or transformed event data is not
covered. No coverage, origin, native QPC or authorization is inferred. The
256-row bound is the inherited R1 synthetic commitment limit, not a new
admission criterion. Caller supplies independent descriptors and digests.
"""
import json
from typing import NamedTuple
from pair_join import compare_projections
from q02_intake import digest
from stream_r1 import commitment


class Event(NamedTuple):
    buffer: int
    offset: int  # relative to start of buffer (including buffer header)
    size: int    # used event bytes including the event header
    qpc: int
    header: int


def _project(ctx, raw, layout, events):
    spans = []
    for e in events:
        if (type(e) is not Event or any(type(i) is not int for i in e)
                or not 0 <= e.buffer < len(layout) or not 0 <= e.qpc < 2**64
                or not 1 <= e.header <= e.size):
            return None
        start, _, _, head, filled = layout[e.buffer]
        if e.offset < head or e.offset + e.size > filled:
            return None
        spans.append((start + e.offset, start + e.offset + e.size))
    # Verify bounds before copying any slice. Only the overlap check uses
    # physical order: R1 commits the observed order, never sorted timestamps.
    physical = sorted(spans)
    if any(prev[1] > cur[0] for prev, cur in zip(physical, physical[1:])):
        return None
    rows = [("event", i, e.qpc, e.header, e.size, raw[lo:hi])
            for i, (e, (lo, hi)) in enumerate(zip(events, spans))]
    return commitment(ctx, rows)


def compare_events(manifest, pin, sealed, readback, seal_layout, read_layout,
                   seal_digest, read_digest, seal_events, read_events,
                   seal_event_digest, read_event_digest):
    """Tie the R1 event commitments to the same exact buffers as round 002."""
    def snapshot(v):
        return list(v) if type(v) is list and 1 <= len(v) <= 256 else []

    a, b = snapshot(seal_layout), snapshot(read_layout)
    x, y = snapshot(seal_events), snapshot(read_events)
    base = compare_projections(manifest, pin, sealed, readback, a, b,
                               seal_digest, read_digest)
    if base["reason"] != "SYNTHETIC_BOTH_LAYOUTS_ONLY":
        return base
    m = json.loads(manifest)
    ctx = dict(attempt=m["attempt"], generation=m["generation"],
               original_sha256=m["payload"], intent_sha256=digest(pin))
    for side, raw, layout, events, expected in (
            ("SEAL", sealed, a, x, seal_event_digest),
            ("READBACK", readback, b, y, read_event_digest)):
        got = _project(ctx, raw, layout, events) if events else None
        if got is None:
            return dict(base, reason="EVENT_EXTENT", side=side)
        if type(expected) is not str or expected != got:
            return dict(base, reason="EVENT_STREAM", side=side)
    # R1 does not hash offsets. Equal slices from different regions must
    # not be treated as the same physical observation.
    if x != y:
        return dict(base, reason="EVENT_LOCATION_OR_ORDER")
    return dict(base, reason="SYNTHETIC_BUFFERS_AND_EVENTS_ONLY",
                event_stream=seal_event_digest, event_count=len(x))
