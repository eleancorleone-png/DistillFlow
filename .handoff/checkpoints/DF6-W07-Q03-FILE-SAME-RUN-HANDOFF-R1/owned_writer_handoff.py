"""Bridge a keeper-owned receipt writer to the existing BR004/BR003 path.

The commissioned keeper transfers one *exclusive* writer handle; never hand
this layer a borrowed or shared handle. This layer opens nothing, and does
not prove admission, ETL identity, custody independence or a signing authority.
The result records local close ordering only, not authorization to read/publish.
"""
from dataclasses import dataclass
from threading import Lock

import ctypes as c
from file_workflow_r1 import Hold
from native_file_ports_r1 import WriterPort, _handle, _windows, _prototype


@dataclass(frozen=True)
class LocalWriterHandoff:
    attempt: bytes
    generation: bytes
    receipt_object_pin: bytes
    payload_pin: bytes
    disposition: str = "FLUSHED_CLOSED_LOCAL_ONLY"


class _OwnedOnce:
    def __init__(self, transferred_handle, close, publish):
        self._handle = _handle(transferred_handle)
        self._close = close
        self._publish = publish
        self._claim = Lock()

    def _take(self):
        with self._claim:
            handle, self._handle = self._handle, None
        if handle is None:
            raise Hold("OWNED_RECEIPT_WRITER_ALREADY_CONSUMED")
        return handle

    def _close_exactly_once(self, handle):
        if hasattr(c, "set_last_error"):
            c.set_last_error(0)
        try:
            closed = self._close(handle)
        except Exception as exc:
            raise Hold("WRITER_CLOSE_UNKNOWN_NO_HANDOFF_NO_RETRY") from exc
        if not closed:
            code = c.get_last_error() if hasattr(c, "get_last_error") else None
            raise Hold(f"WRITER_CLOSE_UNKNOWN_NO_HANDOFF_NO_RETRY win32={code}")

    def abandon(self):
        """Release an unused owned handle without entering the writer journal."""
        self._close_exactly_once(self._take())

    def flush_and_close(self, journal, binding, artifact, original_receipt_bytes):
        handle = self._take()
        try:
            result = self._publish(journal, binding, artifact, handle, original_receipt_bytes)
        finally:
            # Close even after REFUSED or a durable/ambiguous failed write.
            # Never retry CloseHandle against a potentially recycled value.
            self._close_exactly_once(handle)
        if result != "FLUSHED_NOT_PUBLISHED":
            raise Hold("NO_CLEAN_FLUSH_NO_HANDOFF_NO_RETRY")
        return LocalWriterHandoff(binding.attempt, binding.generation,
                                  binding.object_pin, binding.payload_pin)


class WriterHandoffPort:
    def __init__(self, protected_install):
        k = _windows()
        self._close = _prototype(k, "CloseHandle", c.c_int, [c.c_void_p])
        self._writer = WriterPort(protected_install)

    def accept_owned_writer(self, admitted_exclusive_handle):
        """Ownership transfers on successful return only, not on constructor failure."""
        return _OwnedOnce(admitted_exclusive_handle, self._close, self._writer.publish)
