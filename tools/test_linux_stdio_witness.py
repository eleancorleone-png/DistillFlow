"""Real Linux subprocess stdio witness with independently gated ordering."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from time import monotonic, sleep
import unittest

from mcp import types
from production_read_session import TOOL
from test_production_read_session import BIND, INTENT, PROJ, SELECT, WORK

FILE = Path(__file__).with_name("witness_linux_stdio_child.py")
REQ = {"jsonrpc": "2.0", "id": 17, "method": "tools/call", "params": {"name": TOOL, "arguments": {}}}
CANCEL = {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 17}}


def send(stream, value):
    data = json.dumps(value, separators=(",", ":")).encode() + b"\n"
    assert stream.write(data) == len(data)


class Witness:
    def __init__(self, stage, cause):
        g_read, self.go = os.pipe()
        r_read, self.reader = os.pipe()
        try:
            self.proc = subprocess.Popen([sys.executable, "-B", str(FILE), stage, cause,
                                          str(g_read), str(r_read)], pass_fds=(g_read, r_read),
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, bufsize=0)
        except BaseException:
            os.close(self.go)
            os.close(self.reader)
            raise
        finally:
            os.close(g_read)
            os.close(r_read)
        self.pending, self.markers = b"", []
        send(self.proc.stdin, REQ)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(5)
        for fd in (self.go, self.reader):
            os.close(fd)
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            stream.close()

    def await_marker(self, marker):
        deadline = monotonic() + 7
        while marker not in self.markers:
            wait = deadline - monotonic()
            if wait <= 0 or not select.select([self.proc.stderr], [], [], wait)[0]:
                raise AssertionError((marker, self.markers))
            chunk = os.read(self.proc.stderr.fileno(), 4096)
            if not chunk:
                raise AssertionError((marker, self.markers, self.pending, self.proc.poll()))
            self.pending += chunk
            while b"\n" in self.pending:
                line, self.pending = self.pending.split(b"\n", 1)
                self.markers.append(line.decode())

    def revoke(self, cause):
        if cause == "eof":
            self.proc.stdin.close()
        elif cause == "cancel":
            send(self.proc.stdin, CANCEL)
        elif cause == "timeout":
            # Real monotonic timeout in the subprocess; no synthetic clock.
            sleep(1.65)
        else:
            raise ValueError(cause)

    def release(self, reader=False):
        assert os.write(self.reader if reader else self.go, b"+") == 1

    def finish(self):
        self.proc.wait(8)
        trace = self.pending + self.proc.stderr.read()
        self.markers.extend(trace.decode().splitlines())
        if self.proc.returncode != 0:
            raise AssertionError((self.proc.returncode, self.markers))
        return self.proc.stdout.read() if not self.proc.stdout.closed else b""


@unittest.skipUnless(sys.platform == "linux", "Linux atomic pipe witness; not Windows")
class PipeWitness(unittest.TestCase):
    def assert_frame(self, stdout):
        self.assertEqual(len(stdout.splitlines()), 1)
        message = types.JSONRPCMessage.model_validate_json(stdout).root
        self.assertIsInstance(message, types.JSONRPCResponse)
        self.assertEqual(message.id, REQ["id"])
        result = types.CallToolResult.model_validate(message.result)
        self.assertFalse(result.isError)
        self.assertEqual(json.loads(result.content[0].text),
                         dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", intent=INTENT))
        for value in (BIND, PROJ, SELECT, str(WORK)):
            self.assertNotIn(value, stdout.decode())

    def test_control_before_admission_has_no_read_and_no_private_write(self):
        for cause in ("eof", "cancel", "timeout"):
            with self.subTest(cause=cause), Witness("admit", cause) as peer:
                peer.await_marker("ADMISSION_GATE")
                peer.revoke(cause)
                peer.release()
                self.assertEqual(peer.finish(), b"")
                self.assertIn("GUARD_EXITED_0", peer.markers)
                self.assertIn("PUBLISH_SUPPRESSED", peer.markers)
                self.assertIn("PUBLISH_PHASE_TERMINATED", peer.markers)

    def test_control_while_reading_drains_under_guard_and_no_private_write(self):
        for cause in ("eof", "cancel", "timeout"):
            with self.subTest(cause=cause), Witness("read", cause) as peer:
                peer.await_marker("IN_FLIGHT_GATE")
                peer.revoke(cause)
                peer.release()
                peer.await_marker("GUARD_DRAIN_WAIT")
                self.assertNotIn("GUARD_EXITED_1", peer.markers)
                self.assertNotIn("READER_RETURNED", peer.markers)
                peer.release(reader=True)
                self.assertEqual(peer.finish(), b"")
                self.assertLess(peer.markers.index("GUARD_DRAIN_WAIT"), peer.markers.index("READER_RETURNED"))
                self.assertLess(peer.markers.index("READER_RETURNED"), peer.markers.index("GUARD_EXITED_1"))

    def test_control_after_ticket_before_write_suppresses_it(self):
        for cause in ("eof", "cancel", "timeout"):
            with self.subTest(cause=cause), Witness("prewrite", cause) as peer:
                peer.await_marker("PREWRITE_GATE")
                self.assertIn("READER_RETURNED", peer.markers)
                peer.revoke(cause)
                peer.release()
                self.assertEqual(peer.finish(), b"")
                self.assertIn("PUBLISH_SUPPRESSED", peer.markers)
                self.assertIn("REPLAY_SUPPRESSED", peer.markers)
                self.assertIn("GUARD_EXITED_1", peer.markers)

    def test_control_after_ticket_take_and_encoding_before_syscall_still_wins(self):
        for cause in ("eof", "cancel", "timeout"):
            with self.subTest(cause=cause), Witness("encoding", cause) as peer:
                peer.await_marker("ENCODED_GATE")
                peer.revoke(cause)
                peer.release()
                self.assertEqual(peer.finish(), b"")
                self.assertIn("PUBLISH_SUPPRESSED", peer.markers)
                self.assertIn("REPLAY_SUPPRESSED", peer.markers)
                self.assertIn("GUARD_EXITED_1", peer.markers)

    def test_control_after_atomic_send_cannot_retract_frame_and_does_not_replay(self):
        for cause in ("eof", "cancel", "timeout"):
            with self.subTest(cause=cause), Witness("after", cause) as peer:
                peer.await_marker("POSTWRITE_GATE")
                self.assertIn("PUBLISH_SENT", peer.markers)
                self.assertTrue(select.select([peer.proc.stdout], [], [], 1)[0])
                peer.revoke(cause)
                peer.release()
                self.assert_frame(peer.finish())
                self.assertIn("POSTWRITE_PHASE_TERMINATED", peer.markers)
                self.assertIn("REPLAY_SUPPRESSED", peer.markers)

    def test_foreign_id_cancellation_does_not_select_or_cancel_fixed_request(self):
        with Witness("prewrite", "foreign") as peer:
            peer.await_marker("PREWRITE_GATE")
            send(peer.proc.stdin, dict(CANCEL, params={"requestId": 18}))
            peer.release()
            self.assert_frame(peer.finish())
            self.assertIn("REPLAY_SUPPRESSED", peer.markers)
            self.assertIn("GUARD_EXITED_1", peer.markers)

    def test_no_grant_normal_entry_never_admits_or_writes(self):
        with Witness("plain", "no_grant") as peer:
            self.assertEqual(peer.finish(), b"")
            self.assertIn("GUARD_EXITED_0", peer.markers)
            self.assertIn("PUBLISH_SUPPRESSED", peer.markers)

    def test_full_pipe_has_only_test_filler_without_private_frame_or_retry(self):
        with Witness("plain", "full") as peer:
            output = peer.finish()
            marker, = [s for s in peer.markers if s.startswith("SYNTHETIC_FILL_BYTES_")]
            size = int(marker.rsplit("_", 1)[1])
            self.assertGreater(size, 0)
            self.assertEqual(output, b"X" * size)
            self.assertIn("PUBLISH_NOT_WRITTEN", peer.markers)
            self.assertIn("REPLAY_SUPPRESSED", peer.markers)

    def test_scope_valid_but_too_large_for_atomic_pipe_refuses_complete_frame(self):
        with Witness("plain", "oversize") as peer:
            self.assertEqual(peer.finish(), b"")
            self.assertIn("PUBLISH_NOT_WRITTEN", peer.markers)
            self.assertIn("REPLAY_SUPPRESSED", peer.markers)
            self.assertIn("GUARD_EXITED_1", peer.markers)


if __name__ == "__main__":
    unittest.main()
