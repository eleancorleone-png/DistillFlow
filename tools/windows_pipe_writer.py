"""Single-owner Windows publish seam, not an MCP server or launcher."""
from enum import Enum
import json
from threading import get_ident

from mcp import types
from production_read_session import READY, TERMINATED


MAX_FRAME = 16384  # Application bound, NOT a Windows atomicity or capacity promise.


class Control(Enum):
    CLEAR = "CLEAR"     # Bounded drain completed; no observed terminal control.
    EOF = "EOF"
    CANCEL = "CANCEL"   # The exact admitted request, not a foreign ID.
    TIMEOUT = "TIMEOUT"
    UNKNOWN = "UNKNOWN" # Input ambiguous or could not be drained within its bound.


class Outcome(str, Enum):
    SUPPRESSED = "SUPPRESSED"  # No private write attempted.
    WRITTEN = "WRITTEN"        # Count equals full frame, not peer receipt.
    UNKNOWN = "UNKNOWN"        # Terminal, never complete the suffix or retry.


class WindowsPipeWriter:
    """Use only from the owner of both verified inherited NOWAIT ends.

    The trusted host adapter drains currently observable input and reports
    terminal controls on this thread, including exact-request cancellation.
    There must be no other stdout writer, independent terminal handler or
    suspension/queue after the last check. This is ordering against observed
    controls, not physical simultaneity at the two pipe endpoints.
    """

    def __init__(self, pipe, *, native_codes, take_current, poll_phase, stop, drain_control):
        self._pipe, self._native_written = pipe, native_codes.WRITTEN
        self._take, self._phase, self._stop, self._drain = take_current, poll_phase, stop, drain_control
        self._owner, self._closed = get_ident(), False

    def _check_owner(self):
        if get_ident() != self._owner:
            raise RuntimeError("TRANSPORT_OWNER_REQUIRED")

    def _end(self):
        if not self._closed:
            self._closed = True
            self._stop()

    def _ready(self, request_id):
        if self._closed:
            return False
        if self._drain(request_id) is not Control.CLEAR:
            self._end()
            return False
        phase = self._phase()
        if phase == TERMINATED:
            self._closed = True
        return phase == READY

    def permit_read(self, request_id):
        """Owner's control check before dispatch; EditorPort still admits under its lock."""
        self._check_owner()
        try:
            return self._ready(request_id)
        except Exception:
            self._end()
            return False

    def publish(self, *, request_id, ticket):
        self._check_owner()
        try:
            if not self._ready(request_id) or ticket is None:
                return Outcome.SUPPRESSED
            if type(request_id) not in (int, str):
                raise ValueError("REQUEST_ID_REQUIRED")
            payload = self._take(ticket)
            if payload is None:
                return Outcome.SUPPRESSED
            result = types.CallToolResult(isError=False, content=[types.TextContent(
                type="text", text=json.dumps(payload, ensure_ascii=False, separators=(",", ":")))])
            frame = (types.JSONRPCResponse(jsonrpc="2.0", id=request_id,
                        result=result.model_dump(mode="json", by_alias=True, exclude_none=True))
                     .model_dump_json(by_alias=True, exclude_none=True).encode("utf-8") + b"\n")
            if len(frame) > MAX_FRAME:
                self._end()
                return Outcome.SUPPRESSED
            if not self._ready(request_id):
                return Outcome.SUPPRESSED
        except Exception:
            self._end()
            return Outcome.SUPPRESSED
        # The direct attempt starts here on the owner, with no SDK send queue.
        # A short/uncertain write may have already exposed a prefix.
        try:
            status, count, _native_error = self._pipe.write_once(frame)
        except Exception:
            self._end()
            return Outcome.UNKNOWN
        except BaseException:
            self._end()
            raise
        if status is not self._native_written or type(count) is not int or count != len(frame):
            self._end()
            return Outcome.UNKNOWN
        return Outcome.WRITTEN
