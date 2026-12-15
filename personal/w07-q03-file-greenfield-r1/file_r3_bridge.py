"""Synchronous controller-side R3 borrowed-anchor ABI for the existing E2 join.

Call only inside an admitted owner, never with an externally supplied address,
handle or enrollment. This module loads no writer and installs no endpoint.
"""
import ctypes as c
import struct
from threading import Lock

from file_original_custody import FileEnrollment, HeldOriginal, Hold, RetainedR3, ReturnedControl
from file_original_effect import OriginalReadPin

Sink = c.CFUNCTYPE(c.c_int, c.c_uint32, c.c_size_t, c.c_void_p, c.c_uint32)
_CONTROL = struct.Struct("<Q16sIIQQ120s")
_TAIL = struct.Struct("<280sQ32s")


class ControllerTransfer:
    """One serialized delivery. The controller owns both handles and closure.

    The already admitted custody port may lend a dedicated read-only cursor
    during retain(h, note, held), never store or close h. It must independently
    authorize the exact operation and return True only on confirmed transfer.
    A failed acknowledgement cannot prove absence of an effect.
    """
    def __init__(self, resolve_enrollment, retain):
        # The original controller generates its session and file after
        # entry. Resolve from the independently admitted same-attempt source
        # at QUERY delivery, never by enrolling the fields of this frame.
        if not callable(resolve_enrollment) or not callable(retain):
            raise Hold("MISSING_R3_PORT")
        self._resolve = resolve_enrollment
        self._retain = retain
        self._stage = 0
        self._anchor = None
        self._lock = Lock()
        self.sink = Sink(self._receive)  # keep alive through native return

    def _receive(self, stage, handle, address, length):
        # Never hold a lock across a foreign call. A concurrent or nested
        # call consumes the in-flight token, even if the outer callback says yes.
        try:
            token = object()
            with self._lock:
                previous, self._stage = self._stage, -1
                if stage == 3 and previous == 2 and not (handle or address or length):
                    self._stage = 3
                    return 1
                if (stage not in (1, 2) or previous != stage-1 or not address
                        or length != (_CONTROL.size if stage == 1 else _CONTROL.size + _TAIL.size)):
                    return 0
                self._stage = token
            if stage == 1:
                admitted = self._resolve()
                if type(admitted) is not FileEnrollment:
                    raise Hold("R3_ENROLLMENT_NOT_BOUND")
                admitted.check()
                self._admitted = admitted
            packet = c.string_at(address, length)
            volume, file_id, *fields = _CONTROL.unpack_from(packet)
            if (volume, file_id) != (self._admitted.volume, self._admitted.file_id):
                raise Hold("R3_IDENTITY_DRIFT")
            returned = ReturnedControl(*fields)
            if stage == 1:
                self._holder = RetainedR3(self._admitted, returned, handle)
                self._anchor = handle
            else:
                if handle != self._anchor:
                    raise Hold("R3_ANCHOR_DRIFT")
                header, count, digest = _TAIL.unpack_from(packet, _CONTROL.size)
                held = HeldOriginal(volume, file_id, count, digest)
                held.fields()
                note = self._holder.finish_after_stop(returned, header)
                self._anchor = None
                with self._lock:
                    if self._stage is not token:
                        return 0
                if self._retain(handle, note, held) is not True:
                    raise Hold("R3_TRANSFER_UNRESOLVED")
                self._note, self._held = note, held
            with self._lock:
                if self._stage is not token:
                    return 0
                self._stage = stage
            return 1
        except BaseException:
            with self._lock:
                self._stage = -1
            return 0

    def take_closed_once(self, producer_exit, expected):
        """After native return only. Not a trusted seal or R1 settlement.

        Compare the independently pinned effect, then pass the result to
        assemble_retained_once with the separately authenticated return pin.
        """
        return self._consume_closed(type(producer_exit) is int and producer_exit == 0, expected)

    def _consume_closed(self, valid_return, expected):
        with self._lock:
            previous, self._stage = self._stage, -1
        if previous != 3 or valid_return is not True or type(expected) is not OriginalReadPin:
            raise Hold("R3_TRANSFER_UNRESOLVED")
        expected.binding()
        e = self._admitted
        if ((expected.attempt, expected.generation, expected.lease) != (e.attempt, e.generation, e.lease)
                or self._held != HeldOriginal(expected.volume, expected.file_id, expected.size, expected.digest)):
            raise Hold("R3_TRANSFER_MISMATCH")
        return self._note
