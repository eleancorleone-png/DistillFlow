"""Subprocess witness only. No launcher, account, user/project, or model."""
from contextlib import nullcontext
import os
import select
import sys
from threading import Condition, Event, Thread
from time import monotonic
from unittest.mock import patch

from mcp import types
import production_read_session as product
from linux_pipe_writer import LinuxPipeWriter
from test_production_read_session import CALLER, KIT, raw

REQUEST_ID = 17


def mark(label):
    print(label, file=sys.stderr, flush=True)


def gated(fd):
    if not select.select([fd], [], [], 7)[0] or os.read(fd, 1) != b"+":
        raise RuntimeError("WITNESS_GATE_NOT_RELEASED")


def main(stage, cause, go_fd, reader_fd):
    entered = Event()
    finished = Event()
    worker_result = []
    admitted = []

    def reader(**_):
        admitted.append(1)
        entered.set()
        if stage == "read":
            gated(reader_fd)
        mark("READER_RETURNED")
        if cause == "oversize":
            rows = [dict(role=("goal" if i == 0 else "confirmed"),
                         text=str(i) + "x" * 900) for i in range(4)]
            # Produce <=4096 valid intent bytes but it can exceed a pipe
            # frame after RPC/text JSON overhead; escapes amplify quotes.
            rows = [dict(row, text=row["text"].replace("x", '"')) for row in rows]
            return raw(intent=rows)
        return raw()

    class WitnessCondition(Condition):
        def wait(self, timeout=None):
            mark("GUARD_DRAIN_WAIT")
            return super().wait(timeout)

    with patch.object(product, "Condition", WitnessCondition):
        editor, local = product.create_session(verified_reader=reader, startup_timeout=15,
                                               session_timeout=1.5 if cause == "timeout" else 12)
    os.set_blocking(0, False)
    request = None
    buffer = b""

    def drain_control():
        nonlocal buffer, request
        try:
            for _ in range(8):
                try:
                    block = os.read(0, 4096)
                except BlockingIOError:
                    return
                if not block:
                    editor.eof()
                    return
                buffer += block
                if len(buffer) > 8192:
                    break
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    wire = types.JSONRPCMessage.model_validate_json(line).root
                    if isinstance(wire, types.JSONRPCRequest) and wire.method == "tools/call":
                        if request is not None or wire.id != REQUEST_ID:
                            editor.eof()
                            return
                        request = types.CallToolRequest.model_validate(wire.model_dump())
                    elif isinstance(wire, types.JSONRPCNotification) and wire.method == "notifications/cancelled":
                        note = types.CancelledNotification.model_validate(wire.model_dump())
                        if note.params.requestId == REQUEST_ID:
                            editor.eof()
                            return
                    else:
                        editor.eof()
                        return
        except Exception:
            editor.eof()
            return
        # This tiny witness does not host a general stream. A burst too
        # large to drain within its fixed budget is terminal rather than
        # making a best guess about ordering or starving the writer.
        editor.eof()

    writer = LinuxPipeWriter(1, take_current=local.take_current, poll_phase=local.poll_phase,
                             stop=editor.eof, drain_control=drain_control)
    binder = nullcontext(False) if cause == "no_grant" else local.bind_confirmed(KIT, directory=CALLER)
    thread = None
    with binder:
        if not select.select([0], [], [], 6)[0]:
            raise RuntimeError("REQUEST_MISSING")
        drain_control()
        if request is None:
            raise RuntimeError("WITNESS_REQUEST_MISSING")
        if stage == "admit":
            if local.poll_phase() != product.READY:
                raise RuntimeError("ADMISSION_NOT_READY_BEFORE_CONTROL")
            mark("ADMISSION_GATE")
            gated(go_fd)
            drain_control()
        def do_read():
            try:
                worker_result.append(editor.invoke(request.params.name, request.params.arguments))
            finally:
                finished.set()
        # The owner handles race ordering. Only guarded invoke runs in a worker.
        thread = Thread(target=do_read)
        thread.start()
        if stage == "read":
            if not entered.wait(4):
                raise RuntimeError("READER_DID_NOT_ENTER")
            mark("IN_FLIGHT_GATE")
            gated(go_fd)
            drain_control()
            if local.poll_phase() != product.TERMINATED:
                raise RuntimeError("REVOCATION_NOT_OBSERVED")
            mark("TERMINATED_BEFORE_READER_RETURN")
        else:
            if not finished.wait(4):
                raise RuntimeError("READER_DID_NOT_FINISH")
            ticket = worker_result[0]
            if stage in ("prewrite", "encoding", "after") and ticket is None:
                raise RuntimeError("TICKET_MISSING_BEFORE_CONTROL")
            if stage == "prewrite":
                mark("PREWRITE_GATE")
                gated(go_fd)
            if cause == "full":
                filled = 0
                limit = os.fpathconf(1, "PC_PIPE_BUF")
                while filled + limit <= 1048576:
                    try:
                        filled += os.write(1, b"X" * limit)
                    except BlockingIOError:
                        break
                mark("SYNTHETIC_FILL_BYTES_" + str(filled))
            encode = types.JSONRPCResponse.model_dump_json

            def observed_encoding(frame, *args, **kwargs):
                encoded = encode(frame, *args, **kwargs)
                mark("ENCODED_GATE")
                gated(go_fd)
                return encoded

            observer = (patch.object(types.JSONRPCResponse, "model_dump_json", observed_encoding)
                        if stage == "encoding" else nullcontext())
            with observer:
                outcome = writer.publish(request_id=REQUEST_ID, ticket=ticket)
            mark("PUBLISH_" + outcome.value)
            mark("PUBLISH_PHASE_" + local.poll_phase())
            if stage == "after":
                mark("POSTWRITE_GATE")
                gated(go_fd)
                drain_control()
                mark("POSTWRITE_PHASE_" + local.poll_phase())
            mark("REPLAY_" + writer.publish(request_id=REQUEST_ID, ticket=ticket).value)
    if thread is not None:
        thread.join(3)
        if thread.is_alive():
            raise RuntimeError("GUARD_LEFT_WITH_LIVE_READER")
    mark("GUARD_EXITED_" + str(len(admitted)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])))
