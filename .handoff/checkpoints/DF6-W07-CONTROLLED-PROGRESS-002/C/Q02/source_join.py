"""Q02 narrow source adapter. No paths, trace APIs, trust or admission.

Input: contiguous, *already isolated* uncompressed generic WMI buffers, not
a whole ETL file (which normally includes other header types). The caller
provides two projections in delivery order, references and a read observation.
A byte match is not proof of capture scope, identity, clock source or STOP.
The historical two-record x64 contract is deliberately not a universal schema.

kernel_decoder_r1.py is the unchanged project decoder from 081b37b0db983b806d2660d10b3c2a75a72716d5
personal/w07-cloud-q01-q04-r1/q02-synthetic-decoder-r1/decoder.py.
Layout references (no third-party code imported):
https://github.com/fox-it/dissect.etl/blob/main/dissect/etl/c_etl.py
https://learn.microsoft.com/windows/win32/api/evntcons/ns-evntcons-event_header
"""
from struct import Struct
from typing import NamedTuple
from uuid import UUID

import kernel_decoder_r1 as kernel
from event_join import Event, compare_events
from q02_intake import MAX_BYTES, digest

# Fixed wire offsets, not pointers to SDK EVENT_RECORD memory.
_BUFFER = Struct("<I12xQ18xH4xIHH16x")  # size, timestamp, logger, filled, flags, type
_HEADER = Struct("<HHHH4xIQ16sHBBBBHQ24x")  # base header; extension checked separately
_PROVIDER = UUID(kernel.GUID).bytes_le
# Disk item size, type, link/reserved word and data size. NOT the SDK pointer.
# https://github.com/fox-it/dissect.etl/blob/447821bb0431dcd6d637cf514ac8ee0c40741970/dissect/etl/c_etl.py
# https://learn.microsoft.com/windows/win32/api/evntcons/ns-evntcons-event_header_extended_data_item
_ITEM = Struct("<HHHH")


class Expectation(NamedTuple):
    # The caller associates opaque SHA256 refs with decoder-side identities.
    # They are NOT equivalent encodings. This adapter cannot prove the mapping.
    refs_sha256: str      # binds this plan to the independent sealed_refs pin
    source_sha256: str    # file being read, distinct from the buffer stream
    request: kernel.Pin
    logger: int
    first_tick: int
    last_tick: int


class Observation(NamedTuple):
    binding: kernel.Binding
    source: bytes
    offset: int
    requested: int
    returned_data: bytes  # exact completed bytes only; never the ETW payload


def _walk_buffer(raw, i, base, head, filled, remaining):
    """The same bounded wire walk backs both streaming and projected intake."""
    pos = head
    while pos < filled:
        if not remaining or filled - pos < _HEADER.size:
            raise ValueError("EVENT_COVERAGE")
        start = base + pos
        length, marker, flags, prop, pid, tick, guid, *desc = _HEADER.unpack_from(raw, start)
        aligned = (length + 7) & ~7
        if (marker != 0xC013 or flags not in (0x40,0x41) or prop or guid != _PROVIDER
                or length <= _HEADER.size or aligned > filled - pos):
            raise ValueError("EVENT_HEADER")
        header = _HEADER.size
        if flags & 1:
            # Exactly one RelatedActivityId (GUID). Never chase a pointer,
            # accept linked items, or treat an activity ID as source trust.
            if (length <= header+24 or _ITEM.unpack_from(raw,start+header) != (24,1,0,16)):
                raise ValueError("EVENT_HEADER")
            header += 24
        span = Event(i, pos, length, tick, header)
        yield span, tuple(desc), flags, pid, start
        pos += aligned
        remaining -= 1


def _records(raw, layout, events, plan, binding):
    """Check the complete filled extents, not just two caller-picked slices."""
    spans = {}
    for i, (base, size, stamp, head, filled) in enumerate(layout):
        if head != _BUFFER.size or size % 8:
            raise ValueError("BUFFER_SHAPE")
        if _BUFFER.unpack_from(raw, base) != (size, stamp, plan.logger, filled, 0, 0):
            raise ValueError("BUFFER_HEADER")
        for span, desc, flags, pid, start in _walk_buffer(raw, i, base, head, filled, 2-len(spans)):
            if not plan.first_tick <= span.qpc <= plan.last_tick:
                raise ValueError("EVENT_HEADER")
            # R1 receives only the flat x64 UserData projection. The exact
            # extension bytes and extended header length remain in the
            # independent R1 event commitments and the raw container hash.
            spans[span] = (desc, flags & ~1, pid, raw[start + span.header:start + span.size])
    if len(events) != 2 or set(events) != spans.keys():
        raise ValueError("EVENT_COVERAGE")
    # Delivery order comes from the two compared projections. Neither a
    # timestamp sort nor physical cross-buffer order is delivery order.
    for ordinal, event in enumerate(events, 1):
        descriptor, flags, pid, data = spans[event]
        yield kernel.Record(binding, ordinal, kernel.GUID, descriptor, flags, pid, len(data), data)


def join_short_read(plan, read, *, manifest, pin, sealed, readback,
                    seal_layout, read_layout, seal_digest, read_digest,
                    seal_events, read_events, seal_event_digest, read_event_digest):
    """Correlate exactly one EOF short read with a Read and OpEnd projection."""
    def snapshot(rows):
        return list(rows) if type(rows) is list and 1 <= len(rows) <= 256 else []

    layout, events = snapshot(seal_layout), snapshot(seal_events)
    base = compare_events(manifest, pin, sealed, readback, layout, read_layout,
                          seal_digest, read_digest, events, read_events,
                          seal_event_digest, read_event_digest)
    base.update(actual_etl_read=False, source_proven=False, qualified=False,
                kernel_capture=False, qualified_bytes=None)
    if base["reason"] != "SYNTHETIC_BUFFERS_AND_EVENTS_ONLY":
        return base
    if (type(plan) is not Expectation or type(plan.request) is not kernel.Pin
            or type(plan.refs_sha256) is not str or digest(pin) != plan.refs_sha256
            or not kernel.uint(plan.logger, 16) or not kernel.uint(plan.first_tick, 64, 0)
            or not kernel.uint(plan.last_tick, 64, plan.first_tick)):
        return dict(base, reason="SOURCE_PIN")
    if (type(read) is not Observation or type(read.source) is not bytes
            or not 0 < len(read.source) <= MAX_BYTES or type(plan.source_sha256) is not str
            or digest(read.source) != plan.source_sha256
            or not kernel.uint(read.offset, 64, 0) or not kernel.uint(read.requested, 32)
            or type(read.returned_data) is not bytes
            or not 0 < len(read.returned_data) < read.requested
            or read.offset + len(read.returned_data) != len(read.source)
            or read.returned_data != read.source[read.offset:]):
        return dict(base, reason="RETURNED_RANGE")
    # Both immutable byte streams, layouts and all event locations are equal
    # at this point. Decode once. The historical decoder compares the observed
    # binding against the plan; no identity is inferred from kernel pointers.
    try:
        pair = tuple(_records(sealed, layout, events, plan, read.binding))
    except ValueError as exc:
        return dict(base, reason=str(exc))
    if (not kernel.check(plan.request, pair)["fixture_match"]
            or (read.offset, read.requested) != (plan.request.offset, plan.request.io_size)):
        return dict(base, reason="READ_PAIR")
    count = len(read.returned_data)  # not IOSize, not OpEnd.ExtraInformation
    return dict(base, reason="SYNTHETIC_READ_PAIR_ONLY", observed_bytes=count,
                returned_interval=[read.offset, read.offset + count],
                unreturned_requested_bytes=read.requested-count,
                returned_sha256=digest(read.returned_data))
