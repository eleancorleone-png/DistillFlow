"""Receiver-side Q03 FILE read binding. No path, grant, STOP or publication.

Use inside the effect owner with an authenticated, still-open dedicated
read-only descriptor. Never construct a pin from an untrusted handle message.
The receiver exclusively owns the descriptor until it closes it after return.
"""
from dataclasses import dataclass
from hashlib import sha256
import os

from file_authority_order import pin


@dataclass(frozen=True)
class OriginalReadPin:
    # The independently pinned enrollment context includes the original
    # controller's authenticated STOP, host, boot, clock, observer SID/image,
    # retained pre-STOP FileId and lease scope. Not a status or local receipt.
    context: bytes
    attempt: bytes
    generation: bytes
    lease: bytes
    volume: int
    file_id: bytes
    size: int
    digest: bytes

    def binding(self):
        """Local Authority.grant/step binding, NOT an E2 signing input."""
        if (not all(map(pin, (self.context, self.attempt, self.generation,
                             self.lease, self.digest)))
                or type(self.volume) is not int or not 0 < self.volume < 2**64
                or type(self.file_id) is not bytes or len(self.file_id) != 16
                or not any(self.file_id)
                or type(self.size) is not int or not 0 < self.size <= 64*1024*1024):
            raise ValueError("invalid FILE read binding")
        # Match the E2 HeldOriginal field order and integer encoding.
        fields = (self.volume.to_bytes(8, "big") + self.file_id
                  + self.size.to_bytes(8, "big") + self.digest)
        return sha256(b"DF.W07.Q03.FILE.READ_EFFECT.R1\0" + self.context
                      + self.attempt + self.generation + self.lease + fields).digest()


def _read_bound(authority, ticket, admitted, before, after, fd, *, now, floor, sample, finish_read=None):
    if type(admitted) is not OriginalReadPin or not callable(sample):
        return None
    try:
        binding = admitted.binding()
    except ValueError:
        return None
    expected = (admitted.volume, admitted.file_id)

    def same_original(descriptor):
        return sample(descriptor) == expected

    # Persist one intent before object inspection. If the delivery is wrong,
    # this invocation cannot be reissued for another object under that intent.
    return authority.read_held_once(ticket, binding, before, after, fd,
                                    admitted.size, admitted.digest, now=now, floor=floor,
                                    same_object=same_original, finish_read=finish_read)


def read_original_once(authority, ticket, admitted, before, after, fd, *, now, floor):
    """Windows-only. Returns a local commit ordinal or None (HOLD, no retry).

    The broker's lend_original_readonly supplies a separate zero-cursor handle.
    Convert it exactly once in the enrolled receiver with open_osfhandle, mode
    O_RDONLY | O_BINARY. This function borrows the resulting descriptor.
    """
    if os.name != "nt":
        return None
    import msvcrt
    from native_original_handoff import inspect_original

    def sample(descriptor):
        return inspect_original(msvcrt.get_osfhandle(descriptor))

    return _read_bound(authority, ticket, admitted, before, after, fd,
                       now=now, floor=floor, sample=sample)


def _receive_once(authority, ticket, admitted, before, after, handle, *,
                  now, floor, adopt, close_raw, sample, close_fd):
    """Internal lifetime seam; the approved receiver supplies all operations."""
    if type(handle) is not int or not 0 < handle < 2**63:
        raise ValueError("a transferred receiver-local handle is required")
    try:
        fd = adopt(handle)
    except OSError as error:
        # A reported CRT failure returned no descriptor. The raw handle
        # remains ours. Never use this path after a successful conversion.
        if not close_raw(handle):
            raise OSError("ADOPTION_CLOSE_UNKNOWN_NO_RETRY") from error
        raise OSError("ADOPTION_FAILED_NO_RETRY") from error

    pending = True
    confirmed = False

    def finish(descriptor):
        nonlocal pending, confirmed
        if not pending or descriptor != fd:
            return False
        pending = False  # even an ambiguous close must never be repeated
        confirmed = close_fd(fd) is None  # os.close returns None on success
        return confirmed

    try:
        result = _read_bound(authority, ticket, admitted, before, after, fd,
                             now=now, floor=floor, sample=sample, finish_read=finish)
    finally:
        # Revocation, mismatched delivery and errors before the final
        # in-transaction barrier also consume the owned descriptor.
        if pending:
            finish(fd)
    if not confirmed:
        raise OSError("RECEIVER_CLOSE_UNKNOWN_NO_RETRY")
    return result


def consume_original_once(authority, ticket, admitted, before, after,
                          receiver_handle, *, now, floor):
    """Consume one authenticated dedicated Windows handle, not a caller PID.

    Ownership transfers on entry for a valid Windows delivery. The caller
    must never close or reuse it, even on HOLD or an exception. Do not call
    this on a borrowed anchor. A returned ordinal is local only.
    """
    if os.name != "nt":
        raise OSError("WINDOWS_RECEIVER_REQUIRED")
    import msvcrt
    from native_original_handoff import close_handle, inspect_original

    def adopt(h):
        return msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)

    def sample(fd):
        return inspect_original(msvcrt.get_osfhandle(fd))

    return _receive_once(authority, ticket, admitted, before, after, receiver_handle,
                         now=now, floor=floor, adopt=adopt, close_raw=close_handle,
                         sample=sample, close_fd=os.close)
