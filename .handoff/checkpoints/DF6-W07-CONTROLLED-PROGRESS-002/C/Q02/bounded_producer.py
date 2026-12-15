"""Q02 R15: closed-output synthetic producer, NOT a native capture provider.

Default R15 profile; R16 opt-in reserves two more records and a clock pin
(see stop_recovery_r16.py) under the SAME non-reusable namespace.
One protected-by-caller, disposable directory per synthetic experiment.
Producer outputs are a finite immutable raw image and three (R16: five)
fixed-size records. Budget counts all file payloads, including padding;
it is not a bound on filesystem metadata, verifier scratch, peer I/O, ETW,
or elapsed time. A caller callback never receives the output stream.
For the R16 native harness a trusted writer transport can additionally
restrict the payloads; its sidecar is prepaid separately by that entry.
Directory retention and no outside mutation are prerequisites, NOT proofs of
durability against power loss or rollback. Do not resume a failed producer.

MaximumBuffers controls pool memory, not aggregate writes. A sequential
size stop is not an independently observed manual stop. Do not translate
this adapter into either option.
https://learn.microsoft.com/windows/win32/api/evntrace/ns-evntrace-event_trace_properties
https://learn.microsoft.com/windows/win32/etw/logging-mode-constants
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
from typing import NamedTuple

from manifest_etl import _transport
from q02_intake import MAX_BYTES, digest
from signed_source import Current, join_signed_manifest
from source_join import _BUFFER, _walk_buffer


class Row(NamedTuple):
    # Raw *physical* offsets (including the header buffer), not event ordinals.
    offset: int
    length: int
    event_id: int
    version: int
    tick: int
    sha256: str


class Terminal(NamedTuple):
    # Supplied separately on readback. Comparison != proven observer identity.
    refs_sha256: str
    generation: int
    stop_ref: str
    raw_sha256: str
    event_sha256: str
    returned_sha256: str
    start: int
    end: int
    manual_close_count: int
    close_succeeded: bool


def _hold(reason, **details):
    return dict(status="HOLD_NOT_ARMABLE", reason=reason, synthetic=True,
                arm=False, retry=False, qualified=False, accepted=False,
                authenticated=False, source_proven=False, actual_etl_read=False,
                stopEffect="UNVERIFIED", native_bound_proven=False, **details)


def _check(ok):
    if not ok:
        raise ValueError("outside_synthetic_profile")


def _same_tuple(left, right):
    return (type(left) is type(right)
            and all(type(a) is type(b) and a == b for a, b in zip(left, right, strict=True)))


def _physical_index(raw):
    # Reuse the R13 walker over *all* filled data buffers, never two
    # caller-selected slices. This rejects extra records, including a late
    # competing record. It is not the private general-purpose P2 index.
    _, _, _, _, _, blocks = _transport(raw)
    rows = []
    for i, (base, filled) in enumerate(blocks):
        for e, desc, _, _, pos, _ in _walk_buffer(
                raw, i, base, _BUFFER.size, filled, 2-len(rows), manifest_chain=True):
            rows.append(Row(pos, e.size, desc[0], desc[1], e.qpc,
                            digest(raw[pos:pos+e.size])))
    _check(len(rows) == 2)
    return rows


def _prepare(limit, index, current, proof, packet, *, recovery=False):
    """No writes to the experiment tree. No unbounded iterator or mutable input."""
    _check(type(limit) is int and 0 < limit < 2**64)
    for key in ("sealed_chunks", "readback_chunks"):
        parts = packet[key]
        _check(type(parts) is tuple and 0 < len(parts) <= MAX_BYTES
               and all(type(x) is bytes and x for x in parts)
               and sum(map(len, parts)) <= MAX_BYTES)
    raw = b"".join(packet["sealed_chunks"])
    # One full trace (not just its final filled extents), one prior-intent,
    # one STOP intention and one terminal. No retries, overwrites or appends.
    required = len(raw) + 3 * (1 + sha256().digest_size)
    _check(type(recovery) is bool)
    if recovery:
        # Opened object, local close return, and 8-byte clock in stop-intent.
        required += 2 * (1 + sha256().digest_size) + 8
    _check(required <= limit)
    rows = _physical_index(raw)
    _check(type(index) is tuple and len(index) == 2
           and all(_same_tuple(a, b) for a, b in zip(rows, index)))
    linked = join_signed_manifest(current, proof, **packet)
    _check(linked.get("signature_verified") is True
           and linked.get("reason") == "SYNTHETIC_READ_PAIR_ONLY"
           and linked["event_count"] == 2 and linked["file_bytes"] == len(raw))
    read = packet["read"]
    refs = json.loads(packet["pin"])
    expected = Terminal(digest(packet["pin"]), read.binding.generation, refs["stop_record"],
                        digest(raw), linked["event_stream"], linked["returned_sha256"],
                        *linked["returned_interval"], 1, True)
    # Signature covers R13 refs, attempt/session/binding, raw and projected
    # digests, process interval, read observation and BOTH delivery witnesses.
    domain = b"Q02/recovery/v16\0" if recovery else b"Q02/nonactivating/v15\0"
    key = sha256(domain + proof.signature_rs
                 + json.dumps([limit, required, rows, expected],
                              separators=(",", ":")).encode("ascii")).digest()
    return raw, required, key, expected


def _once(stream, data, native_writer):
    # Never expose the stream to observe_read() or accept partial writes.
    n = stream.write(data) if native_writer is None else native_writer.write(stream, data)
    _check(type(n) is int and n == len(data))


def _record(folder, name, value, native_writer=None):
    with (folder / name).open("xb", buffering=0) as fp:
        _once(fp, value, native_writer)
        os.fsync(fp.fileno())


def _manual_close(writer):
    # Synthetic manual terminal = close exactly the originally held stream.
    # Never resolves a name, sends an OS trace control, or reopens the writer.
    writer.close()


def _evidence(root):
    # One claim per retained namespace, NOT keyed by caller-mutable generation
    # labels or budgets. A torn/empty directory is a veto, not reusable space.
    return Path(root) / "q02-synthetic-once-v15"


def _generation_key(key, info):
    # For an ordinary disposable file only. st_dev/st_ino do NOT identify
    # an ETW session, protect a directory, or prevent file ID reuse.
    _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_ino > 0)
    return sha256(b"opened\0" + key + info.st_dev.to_bytes(16, "little")
                  + info.st_ino.to_bytes(16, "little")).digest()


def _stop_key(bound, clock):
    return sha256(b"close\0" + bound + clock).digest()


def produce(root, *, limit, index, current, proof, observe_read, recovery=False,
            native_writer=None, **packet):
    """Single supervising owner. The peer returns an R13 Observation or fails.

    The peer can fail without owning STOP. Supervisor death may leave ZERO
    manual closes. Only read-only inspection after crash: inspect_closed()
    for R15; stop_recovery_r16.reconcile_after_exit() for recovery=True. NEVER
    auto-close by name or retry a possibly effective operation.
    """
    # R13 enforces monotonicity within each pair of samples. Preserve the
    # high-water mark across those pairs as well, including the peer window.
    last = None

    def continuous():
        nonlocal last
        now = current()
        _check(type(now) is Current and
               (last is None or (now[:3] == last[:3] and now.now >= last.now)))
        last = now
        return now

    try:
        raw, required, key, _ = _prepare(limit, index, continuous, proof, packet, recovery=recovery)
        verified_cut = last.now
        _check(callable(observe_read))
        if native_writer is not None:
            # Trusted native transport only. Remaining budget and any separate
            # sidecar are the responsibility of its own admission entry.
            from output_r16 import NativeWriter
            _check(type(native_writer) is NativeWriter)
        folder = _evidence(root)
    except Exception:
        return _hold("PREFLIGHT_REFUSED")
    try:
        folder.mkdir()
    except OSError:
        return _hold("RETAIN_OR_UNAVAILABLE")
    def record(name, value):
        if native_writer is None:
            _record(folder, name, value)
        else:
            _record(folder, name, value, native_writer)

    try:
        record("intent", (b"R" if recovery else b"I")+key)
        target = folder / "capture.bin"
        with target.open("xb", buffering=0) as writer:
            if recovery:
                info = os.fstat(writer.fileno())
                _check(os.path.samestat(info, target.lstat()))
                bound = _generation_key(key, info)
                record("opened", b"G"+bound)
            try:
                # Never accept unscoped bytes, even when the length and hash
                # are correct. Recheck both current authority and signed data
                # against the peer's own same-generation read before output.
                seen = observe_read()
                expected = packet["read"]
                ok = (_same_tuple(expected, seen)
                      and _same_tuple(expected.binding, seen.binding)
                      and _prepare(limit, index, continuous, proof,
                                   packet | {"read": seen}, recovery=recovery)[2] == key)
            except Exception:
                ok = False
            if ok:
                verified_cut = last.now
                # Non-seekable policy: an exact prepaid sequence, no append,
                # no rewrite and no partial-write retry, even on failure.
                remaining = len(raw)
                for part in packet["sealed_chunks"]:
                    _check(len(part) <= remaining)
                    remaining -= len(part)
                    _once(writer, part, native_writer)
                _check(remaining == 0)
            os.fsync(writer.fileno())
            _check(os.path.samestat(os.fstat(writer.fileno()), target.stat()))
            clock = b""
            if recovery:
                _check(_generation_key(key, os.fstat(writer.fileno())) == bound)
                # Last verified source-clock window, not an elapsed-time bound.
                clock = verified_cut.to_bytes(8, "little")
                key = _stop_key(bound, clock)
            record("stop-intent", b"S"+clock+key)
            _manual_close(writer)
            _check(writer.closed)
        if recovery:
            # Never infer this record from process exit or the absence of a file lock.
            record("closed", b"C"+key)
        record("terminal", (b"T" if ok else b"F")+key)
    except Exception:
        return _hold("INCOMPLETE_RETAIN")
    return _hold("CLOSED_SYNTHETIC" if ok else "PEER_FAILED_RETAIN",
                 producer_budget=limit, reserved_bytes=required)


def inspect_closed(root, *, limit, index, current, proof, terminal, **packet):
    """Read-only reconciliation; a matching simulation never upgrades HOLD."""
    try:
        raw, required, key, expected = _prepare(limit, index, current, proof, packet)
        folder = _evidence(root)
        _check(not folder.is_symlink() and folder.is_dir())
        records = {"intent": b"I"+key, "stop-intent": b"S"+key,
                   "capture.bin": raw, "terminal": b"T"+key}
        _check({p.name for p in folder.iterdir()} == records.keys())
        for name, value in records.items():
            path = folder / name
            info = path.lstat()
            _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == len(value))
            with path.open("rb") as stream:
                _check(os.path.samestat(info, os.fstat(stream.fileno())))
                _check(stream.read(len(value)+1) == value)
        _check(_same_tuple(expected, terminal))
    except Exception:
        return _hold("UNKNOWN_RETAIN")
    return _hold("MATCHED_SYNTHETIC_ONLY", reserved_bytes=required,
                 observed_bytes=expected.end-expected.start,
                 returned_sha256=expected.returned_sha256)
