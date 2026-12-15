"""Offline, after owner exit only. No ETW calls, admission, or repeat action.

R15's protected-by-caller **test** directory and prior intent remain the
only reservation. Preconditions: one retained namespace, owner quiesced,
no concurrent writers, renames, file-ID reuse or rollback. File fsync is
not proof of directory durability or power-failure safety. An ordinary-file
open / close is not a trace start / control or a protected receipt.

STOP return/status projections are inert inputs to the existing
W07-Q02-CAL-ROUTE-01-20261212/route.cjs; no conversion of absence to STOP.
https://learn.microsoft.com/windows/win32/api/evntrace/nf-evntrace-controltracew
"""
import os
import stat
from typing import NamedTuple

import bounded_producer as bp
from bounded_producer import _check


class Reply(NamedTuple):
    # Independently supplied *simulation* of a separate response. The caller
    # must not reconstruct this from the local terminal. Not a trust anchor.
    refs_sha256: str
    generation: int
    stop_ref: str
    calls: int
    code: int
    device: int
    file_id: int


# WinError.h -> the old router's symbolic input, not a new decision table.
# https://learn.microsoft.com/windows/win32/debug/system-error-codes
_SYMBOL = {0: "ERROR_SUCCESS", 5: "ERROR_ACCESS_DENIED", 234: "ERROR_MORE_DATA",
           2402: "ERROR_ACTIVE_CONNECTIONS", 4201: "ERROR_WMI_INSTANCE_NOT_FOUND"}


def _plain(info):
    return not (getattr(info, "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _read(path, maximum):
    info = path.lstat()
    _check(_plain(info) and stat.S_ISREG(info.st_mode)
           and info.st_nlink == 1 and info.st_size <= maximum)
    with path.open("rb") as fp:
        _check(os.path.samestat(info, os.fstat(fp.fileno())))
        value = fp.read(maximum + 1)
        _check(len(value) == info.st_size)
    return info, value


_ORDER = ("intent", "capture.bin", "opened", "stop-intent", "closed", "terminal")


def _prefix(folder, expected_raw, key, start, now):
    # Return the strongest *retained local prefix*. Missing tail never
    # proves that a call did not happen. Reject holes, extras and torn rows.
    info = folder.lstat()
    _check(_plain(info) and stat.S_ISDIR(info.st_mode))
    names = set()
    for p in folder.iterdir():
        _check(p.name in _ORDER)
        names.add(p.name)
    n = len(names)
    _check(names == set(_ORDER[:n]))

    def record(name, length=33):
        return _read(folder / name, length)[1]

    if n:
        _check(record("intent") == b"R"+key)
    if n >= 2:
        file_info, raw = _read(folder / "capture.bin", len(expected_raw))
        _check(expected_raw.startswith(raw))
    if n < 3:
        _check(n < 2 or not raw)
        return "NO_DURABLE_BINDING", None
    bound = bp._generation_key(key, file_info)
    _check(record("opened") == b"G"+bound)
    if n < 4:
        return "BOUND_NO_STOP_RECORD", None
    _check(raw in (b"", expected_raw))
    stop = record("stop-intent", 41)
    clock = stop[1:9]
    _check(start <= int.from_bytes(clock, "little") <= now)
    close = bp._stop_key(bound, clock)
    _check(stop == b"S"+clock+close)
    if n < 5:
        # Crash before the call AND crash after the effect but before
        # acknowledgement have this prefix. Neither permits another call.
        return "STOP_INTENT_EFFECT_UNKNOWN", file_info
    _check(record("closed") == b"C"+close)
    if n < 6:
        return "LOCAL_CLOSE_NO_TERMINAL", file_info
    _check(record("terminal") == (b"T" if raw else b"F")+close)
    return ("LOCAL_TERMINAL" if raw else "PEER_FAILURE"), file_info


def reconcile_after_exit(root, *, limit, index, current, proof, reply=None,
                         terminal=None, **packet):
    """Never resumes produce(), writes retained state, or claims a native effect.

    Revalidate the v3 source, the local retained object and its control
    sequence, then require a separate terminal AND single reply in scope.
    Even an exact match remains synthetic, HOLD, read-only, no release.
    """
    def result(reason, prefix, **data):
        return bp._hold(reason, retained_prefix=prefix, release=False,
                        etw_action="NONE", **data)

    try:
        samples = []

        def sample():
            v = current()
            samples.append(v)
            return v

        raw, required, key, expected = bp._prepare(
            limit, index, sample, proof, packet, recovery=True)
        folder = bp._evidence(root)
        prefix, info = _prefix(folder, raw, key, proof.start, samples[0].now)
        # Clock, scope, and revocation must still agree after disk I/O.
        after = current()
        _check(type(after) is bp.Current and after.enabled is True
               and type(after.now) is int and samples[-1].now <= after.now < proof.end
               and bp._same_tuple(after, samples[-1]._replace(now=after.now)))
        if prefix == "PEER_FAILURE" and reply is None and terminal is None:
            return result("PEER_FAILED_RETAIN", prefix)
        if reply is None or prefix not in ("STOP_INTENT_EFFECT_UNKNOWN",
                                           "LOCAL_CLOSE_NO_TERMINAL", "LOCAL_TERMINAL"):
            return result("UNKNOWN_RETAIN", prefix)
        _check(type(reply) is Reply and type(reply.code) is int and 0 <= reply.code < 2**32)
        _check(bp._same_tuple(reply, Reply(expected.refs_sha256, expected.generation,
                                           expected.stop_ref, 1, reply.code,
                                           info.st_dev, info.st_ino)))
        projection = dict(raw_code=reply.code, route_input=dict(
            kind="terminal", stop=_SYMBOL.get(reply.code, "UNKNOWN")))
        if (prefix != "LOCAL_TERMINAL" or reply.code != 0
                or not bp._same_tuple(expected, terminal)):
            return result("UNKNOWN_RETAIN", prefix, **projection)
        return result("MATCHED_SYNTHETIC_ONLY", prefix, **projection,
                      reserved_bytes=required, observed_bytes=expected.end-expected.start,
                      returned_sha256=expected.returned_sha256)
    except Exception:
        return result("UNKNOWN_RETAIN", "UNVERIFIED")
