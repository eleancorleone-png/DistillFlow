"""FILE-only closed positive handoff. No diagnostic/process exit, grant or release.

The admitted controller and protected verifier independently reconstruct
the carrier using their respective holder inputs. No external pin or cut
may be resolved from a returned frame. Never pass the native reply to R1.
"""
from dataclasses import dataclass
from struct import Struct

from file_r3_bridge import ControllerTransfer
from file_original_custody import FileAssembly, RetainedStop, Hold, _word, pin
from file_authority_snapshot import scope_pin

_WIRE = Struct("<IIQQQQ120s280s")
_OBSERVED = 0x46313550


def _positive(note):
    if type(note) is not RetainedStop:
        raise Hold("FILE_POSITIVE_NOTE_MISSING")
    note.capture()  # original session, bracketing, counter monotonicity, RT=0, header agreement
    q, s, h = note.query.properties, note.stop.properties, note.header
    lost = _word(s, 96)
    # R3 baseline is clean. EventsLost can coexist but can never supply FILE loss.
    if (_word(q, 88) or _word(q, 96) or _word(q, 72) or _word(s, 72) or not lost
            or not 0 < int.from_bytes(h[264:272], "little") < int.from_bytes(h[16:24], "little") < 2**63):
        raise Hold("FILE_POSITIVE_PROFILE_MISMATCH")
    return lost


@dataclass(frozen=True)
class PositiveHandoff:
    retained: RetainedStop
    original_binding: bytes

    def carrier(self, assembly, *, authenticated_returned_pin):
        """Immutable reference for the borrowed R1 lane, not independent evidence."""
        lost = _positive(self.retained)
        if (type(assembly) is not FileAssembly or self.retained.enrollment != assembly.enrollment
                or not pin(authenticated_returned_pin) or not pin(self.original_binding)
                or assembly.original_binding != self.original_binding
                or assembly.returned_pin != authenticated_returned_pin
                or self.retained.returned_pin() != authenticated_returned_pin):
            raise Hold("FILE_POSITIVE_ASSEMBLY_MISMATCH")
        e = assembly.enrollment
        pins = (e.attempt, e.generation, e.lease, e.run, assembly.returned_pin,
                assembly.original_binding, assembly.bundle)
        if not all(map(pin, pins)):
            raise Hold("FILE_POSITIVE_PIN_MISSING")
        return ("DF.W07.Q03.FILE.POSITIVE.R15:" + f"{lost:08x}" + scope_pin(e).hex()
                + b"".join(pins).hex())


class PositiveTransfer(ControllerTransfer):
    """The typed native result is *not* the diag exit-zero channel."""
    def __init__(self, resolve_enrollment, retain):
        if not callable(retain):
            raise Hold("MISSING_R3_PORT")

        def checked(h, note, held):
            _positive(note)  # reject before spending a separately authorized read
            return retain(h, note, held)
        super().__init__(resolve_enrollment, checked)

    def take_closed_once(self, producer_exit, expected):
        return self._consume_closed(False, expected)

    def take_positive_once(self, result, reply, expected, *, authenticated_returned_pin):
        """Only after synchronous native return. Any failure consumes the transfer."""
        note = self._consume_closed(
            type(result) is int and result == _OBSERVED and type(reply) is bytes
            and len(reply) == _WIRE.size, expected)
        lost = _positive(note)
        q, s = note.query, note.stop
        if (not pin(authenticated_returned_pin) or note.returned_pin() != authenticated_returned_pin
                or _WIRE.unpack(reply) != (_OBSERVED, lost, q.before, q.after, s.before,
                                           s.after, s.properties, note.header)):
            raise Hold("FILE_POSITIVE_RETURN_MISMATCH")
        return PositiveHandoff(note, expected.binding())
