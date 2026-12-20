"""Linux-only direct write seam. This is not an MCP server or launcher."""
from enum import Enum
import json
import os
import stat
import sys
from threading import get_ident

from mcp import types
from production_read_session import READY


class Outcome(str, Enum):
    SUPPRESSED = "SUPPRESSED"       # No private write attempted.
    NOT_WRITTEN = "NOT_WRITTEN"    # Kernel rejected the atomic write.
    SENT = "SENT"                  # Pipe accepted the whole frame; not peer receipt.
    UNKNOWN = "UNKNOWN"            # Unexpected write outcome; terminal, no retry.


class LinuxPipeWriter:
    """One owner handles observed EOF/cancel/expiry and direct response writes.

    The owner provides a bounded, synchronous drain_control() that observes all
    currently readable terminal controls and stops the session. It must not run
    from another thread, do other work, or await. No other code may write to
    this fd, and all normal terminal decisions must be dispatched in this
    same owner. Watchdogs can still kill an unhealthy process. Logical order
    is against observed controls, not against an unknowable physical instant
    of stdin EOF; a successful kernel write cannot be revoked.
    """

    def __init__(self, fd, *, take_current, poll_phase, stop, drain_control):
        if sys.platform != "linux" or not stat.S_ISFIFO(os.fstat(fd).st_mode):
            raise ValueError("LINUX_PIPE_REQUIRED")
        # The caller exclusively owns a subprocess stdout pipe endpoint.
        self._limit = os.fpathconf(fd, "PC_PIPE_BUF")
        if self._limit <= 0:
            raise ValueError("ATOMIC_LIMIT_REQUIRED")
        os.set_blocking(fd, False)
        self._fd, self._owner = fd, get_ident()
        self._take, self._phase, self._stop, self._drain = take_current, poll_phase, stop, drain_control

    def publish(self, *, request_id, ticket):
        if get_ident() != self._owner:
            raise RuntimeError("TRANSPORT_OWNER_REQUIRED")
        try:
            self._drain()
            if ticket is None or self._phase() != READY:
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
            if len(frame) > self._limit:
                # No split frame, buffered fallback, retry, or generic SDK send.
                self._stop()
                return Outcome.NOT_WRITTEN
            # No await/concurrent owner or SDK response queue from here to
            # the single nonblocking atomic syscall. Observe controls again
            # after encoding in case they arrived during the encoding work.
            self._drain()
            if self._phase() != READY:
                return Outcome.SUPPRESSED
        except Exception:
            self._stop()
            return Outcome.SUPPRESSED
        try:
            emitted = os.write(self._fd, frame)
        except (BlockingIOError, BrokenPipeError):
            self._stop()
            return Outcome.NOT_WRITTEN
        except OSError:
            self._stop()
            return Outcome.UNKNOWN
        if emitted != len(frame):
            self._stop()
            return Outcome.UNKNOWN
        return Outcome.SENT
