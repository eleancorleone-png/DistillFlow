"""Portable Windows writer rule checks. Native WriteFile is not emulated as proof."""
from collections import deque
import json
from threading import Condition, Event, Thread
import unittest
from unittest.mock import Mock, patch

from mcp import types
import production_read_session as session
from test_production_read_session import BIND, CALLER, INTENT, KIT, PROJ, SELECT, WORK, raw
from windows_inherited_byte_pipe import Code
from windows_pipe_writer import Control, Outcome, WindowsPipeWriter


class PipeDouble:
    def __init__(self):
        self.writes = []
        self.reply = lambda frame: (Code.WRITTEN, len(frame), 0)

    def write_once(self, frame):
        self.writes.append(frame)
        return self.reply(frame)


class Orders(unittest.TestCase):
    def setup_case(self):
        self.now = [10]
        self.reader = Mock(return_value=raw())
        self.editor, self.local = session.create_session(verified_reader=self.reader,
            startup_timeout=5, session_timeout=20, clock=lambda: self.now[0])
        self.pipe, self.controls, self.drains = PipeDouble(), deque(), []

        def drain(request_id):
            self.drains.append(request_id)
            return self.controls.popleft() if self.controls else Control.CLEAR

        self.writer = WindowsPipeWriter(self.pipe, native_codes=Code, take_current=self.local.take_current,
            poll_phase=self.local.poll_phase, stop=self.editor.eof, drain_control=drain)

    def test_default_no_grant_no_read_and_no_write(self):
        self.setup_case()
        self.assertFalse(self.writer.permit_read(1))
        self.assertIsNone(self.editor.invoke(session.TOOL))
        self.assertIs(self.writer.publish(request_id=1, ticket=None), Outcome.SUPPRESSED)
        self.assertEqual(self.pipe.writes, [])
        self.reader.assert_not_called()

    def test_control_observed_before_admission_prevents_read(self):
        for event in (Control.EOF, Control.CANCEL, Control.TIMEOUT, Control.UNKNOWN):
            with self.subTest(event=event):
                self.setup_case()
                with self.local.bind_confirmed(KIT, directory=CALLER) as ready:
                    self.assertTrue(ready)
                    self.controls.append(event)
                    self.assertFalse(self.writer.permit_read(12))
                    self.assertEqual(self.local.poll_phase(), session.TERMINATED)
                    self.assertIsNone(self.editor.invoke(session.TOOL))
                    self.assertIs(self.writer.publish(request_id=12, ticket=None), Outcome.SUPPRESSED)
                self.reader.assert_not_called()
                self.assertEqual(self.pipe.writes, [])

    def test_control_after_read_before_take_prevents_publish(self):
        for event in (Control.EOF, Control.CANCEL, Control.TIMEOUT, Control.UNKNOWN):
            with self.subTest(event=event):
                self.setup_case()
                with self.local.bind_confirmed(KIT, directory=CALLER):
                    self.assertTrue(self.writer.permit_read(6))
                    ticket = self.editor.invoke(session.TOOL)
                    self.assertIsNotNone(ticket)
                    self.controls.append(event)
                    self.assertIs(self.writer.publish(request_id=6, ticket=ticket), Outcome.SUPPRESSED)
                    self.assertIsNone(self.local.take_current(ticket))
                self.reader.assert_called_once()
                self.assertEqual(self.pipe.writes, [])

    def test_control_after_take_and_real_sdk_serialization_prevents_publish(self):
        for event in (Control.EOF, Control.CANCEL, Control.TIMEOUT, Control.UNKNOWN, "deadline"):
            with self.subTest(event=event):
                self.setup_case()
                original = types.JSONRPCResponse.model_dump_json

                def observe_after_encoding(frame, *args, **kwargs):
                    encoded = original(frame, *args, **kwargs)
                    if event == "deadline":
                        self.now[0] = 30
                    else:
                        self.controls.append(event)
                    return encoded

                with self.local.bind_confirmed(KIT, directory=CALLER):
                    ticket = self.editor.invoke(session.TOOL)
                    with patch.object(types.JSONRPCResponse, "model_dump_json", observe_after_encoding):
                        self.assertIs(self.writer.publish(request_id=4, ticket=ticket), Outcome.SUPPRESSED)
                    self.assertEqual(self.local.poll_phase(), session.TERMINATED)
                    self.assertIs(self.writer.publish(request_id=4, ticket=ticket), Outcome.SUPPRESSED)
                self.reader.assert_called_once()
                self.assertEqual(self.pipe.writes, [])
                self.assertEqual(self.drains, [4, 4])

    def test_counted_full_write_is_one_sdk_result_and_already_written_is_not_retracted(self):
        self.setup_case()
        with self.local.bind_confirmed(KIT, directory=CALLER):
            self.assertTrue(self.writer.permit_read(8))
            ticket = self.editor.invoke(session.TOOL)
            self.assertIs(self.writer.publish(request_id=8, ticket=ticket), Outcome.WRITTEN)
            self.controls.append(Control.EOF)  # Observed after a terminal counted write.
            self.assertFalse(self.writer.permit_read(8))
            self.assertIs(self.writer.publish(request_id=8, ticket=ticket), Outcome.SUPPRESSED)
        (frame,) = self.pipe.writes
        self.assertEqual(len(frame.splitlines()), 1)
        msg = types.JSONRPCMessage.model_validate_json(frame).root
        self.assertIsInstance(msg, types.JSONRPCResponse)
        self.assertEqual(msg.id, 8)
        result = types.CallToolResult.model_validate(msg.result)
        self.assertFalse(result.isError)
        self.assertEqual(json.loads(result.content[0].text),
            dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", intent=INTENT))
        for value in (BIND, PROJ, SELECT, str(WORK)):
            self.assertNotIn(value, frame.decode())

    def test_every_nonfull_result_or_write_exception_is_unknown_and_terminal(self):
        def failed(_):
            raise OSError("not a diagnostic the caller should see")

        cases = ((Code.SHORT_UNKNOWN, 4, 0), (Code.NOT_WRITTEN, 0, 0),
                 (Code.UNKNOWN, 0, 109), (Code.WRITTEN, 1, 0), failed)
        for native in cases:
            with self.subTest(native=native):
                self.setup_case()
                self.pipe.reply = native if callable(native) else lambda _, n=native: n
                with self.local.bind_confirmed(KIT, directory=CALLER):
                    ticket = self.editor.invoke(session.TOOL)
                    self.assertIs(self.writer.publish(request_id=2, ticket=ticket), Outcome.UNKNOWN)
                    self.assertEqual(self.local.poll_phase(), session.TERMINATED)
                    self.assertFalse(self.writer.permit_read(3))
                    self.assertIsNone(self.editor.invoke(session.TOOL))
                    self.assertIs(self.writer.publish(request_id=3, ticket=ticket), Outcome.SUPPRESSED)
                self.reader.assert_called_once()
                self.assertEqual(len(self.pipe.writes), 1)

    def test_in_flight_control_blocks_publish_and_guard_waits_for_reader(self):
        owner_ready, entered, allow_guard_exit, entered_drain, release, guard_left = (Event() for _ in range(6))

        class ObservedCondition(Condition):
            def wait(self, timeout=None):
                entered_drain.set()
                return super().wait(timeout)

        with patch.object(session, "Condition", ObservedCondition):
            self.setup_case()

        def guard():
            with self.local.bind_confirmed(KIT, directory=CALLER):
                owner_ready.set()
                allow_guard_exit.wait(4)
            guard_left.set()

        def reader(**_):
            entered.set()
            if not release.wait(4):
                raise TimeoutError()
            return raw()

        self.reader.side_effect = reader
        out = []
        scope = Thread(target=guard)
        worker = Thread(target=lambda: out.append(self.editor.invoke(session.TOOL)))
        scope.start()
        try:
            self.assertTrue(owner_ready.wait(2))
            self.assertTrue(self.writer.permit_read(9))
            worker.start()
            self.assertTrue(entered.wait(2))
            self.controls.append(Control.CANCEL)
            self.assertIs(self.writer.publish(request_id=9, ticket=None), Outcome.SUPPRESSED)
            allow_guard_exit.set()
            self.assertTrue(entered_drain.wait(2))
            self.assertFalse(guard_left.is_set())
        finally:
            allow_guard_exit.set()
            release.set()
            scope.join(3)
            if worker.ident is not None:
                worker.join(3)
        self.assertFalse(scope.is_alive())
        self.assertFalse(worker.is_alive())
        self.assertTrue(guard_left.is_set())
        self.assertEqual(out, [None])
        self.assertEqual(self.pipe.writes, [])

    def test_foreign_thread_cannot_touch_owner_or_native_pipe(self):
        self.setup_case()
        errors = []

        def wrong_thread(ticket):
            try:
                self.writer.publish(request_id=11, ticket=ticket)
            except RuntimeError as exc:
                errors.append(str(exc))

        with self.local.bind_confirmed(KIT, directory=CALLER):
            ticket = self.editor.invoke(session.TOOL)
            outsider = Thread(target=wrong_thread, args=(ticket,))
            outsider.start()
            outsider.join(2)
            self.assertEqual(errors, ["TRANSPORT_OWNER_REQUIRED"])
            self.assertEqual(self.drains, [])
            self.assertEqual(self.pipe.writes, [])
            self.assertIs(self.writer.publish(request_id=11, ticket=ticket), Outcome.WRITTEN)


if __name__ == "__main__":
    unittest.main()
