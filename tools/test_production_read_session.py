"""Portable rule/SDK tests. Mocks are not Windows or actual local consent."""
import asyncio
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import PureWindowsPath
from threading import Condition, Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import production_read_session as product

ROOT = PureWindowsPath("C:/Local/fixture-with-private-name")
WORK = ROOT / "project"
INSTALL = ROOT / "install" / "preview" / "launch.py"
CALLER = ROOT / "caller"
PROJ = "d0abc111-5613-4980-a448-25f410ac2299"
SELECT = "a" * 32
BIND = "b" * 64
KIT = SimpleNamespace(launcher=INSTALL, workspace=WORK, project=PROJ, selector=SELECT, binding=BIND)
INTENT = [dict(role="goal", text="Count cards."), dict(role="confirmed", text="Keep the north pile last.")]


def raw(**updates):
    return json.dumps(dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1", status="LOCAL_PREVIEW_ONLY",
                           current="REVISION", binding_sha256=BIND, draft_status="UNSENT",
                           local_verdict="LOCAL_CANDIDATE_MATCHED", origin="UNVERIFIED",
                           verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN",
                           intent=INTENT) | updates)


class Rules(unittest.TestCase):
    def setup_case(self, response=None):
        self.clock = [10]
        self.read = Mock(return_value=raw() if response is None else response)
        return product.create_session(verified_reader=self.read, startup_timeout=5,
                                      session_timeout=20, clock=lambda: self.clock[0])

    def test_editor_cannot_grant_and_no_preconsent_read(self):
        editor, controller = self.setup_case()
        self.assertEqual(controller.poll_phase(), product.NO_GRANT)
        self.assertEqual(editor.list_tools(), [])
        self.assertIsNone(editor.invoke(product.TOOL))
        self.assertFalse(hasattr(editor, "bind_confirmed"))
        self.read.assert_not_called()

    def test_only_context_held_metadata_shows_and_reuses_exact_original_reader(self):
        editor, controller = self.setup_case()
        with controller.bind_confirmed(KIT, directory=CALLER) as ready:
            self.assertTrue(ready)
            self.assertEqual(controller.poll_phase(), product.READY)
            self.assertEqual(editor.list_tools()[0]["inputSchema"],
                             dict(type="object", properties={}, additionalProperties=False))
            # Intentional editor-supplied selectors/paths never reach the reader.
            self.assertIsNone(editor.invoke(product.TOOL, {"selector": SELECT, "project": str(WORK)}))
            self.assertIsNone(editor.invoke("open_file", {}))
            self.read.assert_not_called()
            ticket = editor.invoke(product.TOOL, {})
            self.assertIsNotNone(ticket)
            self.assertNotIn(INTENT[0]["text"], repr(ticket))
            self.assertFalse(hasattr(editor, "take_current"))
            self.assertIsNone(editor.invoke(product.TOOL))
            result = controller.take_current(ticket)
            self.assertIsNone(controller.take_current(ticket))
            self.assertEqual(result, dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", intent=INTENT))
            for private in (BIND, SELECT, PROJ, str(WORK), str(INSTALL)):
                self.assertNotIn(private, repr(result))
            self.read.assert_called_once_with(launcher=INSTALL, workspace=WORK, project_id=PROJ,
                selected=SELECT, supplied=SELECT, expected_binding=BIND, binding=BIND, directory=CALLER)
        self.assertEqual(controller.poll_phase(), product.TERMINATED)
        self.assertEqual(editor.list_tools(), [])

    def test_refusal_eof_and_startup_deadline_make_late_grant_terminal(self):
        for cause in ("decline", "eof", "startup"):
            with self.subTest(cause=cause):
                editor, controller = self.setup_case()
                if cause == "decline":
                    controller.decline()
                elif cause == "eof":
                    editor.eof()
                else:
                    self.clock[0] = 15
                with controller.bind_confirmed(KIT, directory=CALLER) as ready:
                    self.assertFalse(ready)
                    self.assertIsNone(editor.invoke(product.TOOL))
                self.assertEqual(controller.poll_phase(), product.TERMINATED)
                self.read.assert_not_called()

    def test_active_deadline_and_rebind_are_terminal(self):
        for cause in ("deadline", "rebind"):
            with self.subTest(cause=cause):
                editor, controller = self.setup_case()
                with controller.bind_confirmed(KIT, directory=CALLER):
                    if cause == "deadline":
                        self.clock[0] = 30
                    else:
                        with controller.bind_confirmed(KIT, directory=CALLER) as ready:
                            self.assertFalse(ready)
                    self.assertIsNone(editor.invoke(product.TOOL))
                    self.assertEqual(controller.poll_phase(), product.TERMINATED)
                self.read.assert_not_called()

    def test_invalid_guarded_projection_or_unknown_outcome_never_reissues(self):
        for reply in (None, raw(binding_sha256="d"*64), raw(path=str(WORK)),
                      raw(intent=[*INTENT, dict(role="confirmed", text=str(WORK))]),
                      raw(intent=[*INTENT, dict(role="confirmed", text=SELECT)]),
                      raw().replace('"status":', '"status":"LOCAL_PREVIEW_ONLY","status":', 1)):
            with self.subTest(reply=(reply or "unknown")[:35]):
                editor, controller = self.setup_case(raw())
                self.read.return_value = reply
                with controller.bind_confirmed(KIT, directory=CALLER):
                    self.assertIsNone(editor.invoke(product.TOOL))
                    self.assertIsNone(editor.invoke(product.TOOL))
                    self.assertEqual(controller.poll_phase(), product.TERMINATED)
                    self.read.assert_called_once()

    def test_unverifiable_kit_does_not_open_or_revive(self):
        editor, controller = self.setup_case()
        bad = SimpleNamespace(**{**vars(KIT), "binding": "not a binding"})
        with controller.bind_confirmed(bad, directory=CALLER) as ready:
            self.assertFalse(ready)
        with controller.bind_confirmed(KIT, directory=CALLER) as ready:
            self.assertFalse(ready)
        self.assertEqual(editor.list_tools(), [])
        self.read.assert_not_called()

    def test_exception_does_not_surface_path_or_allow_another_read(self):
        editor, controller = self.setup_case()
        self.read.side_effect = OSError(str(WORK))
        with controller.bind_confirmed(KIT, directory=CALLER):
            self.assertIsNone(editor.invoke(product.TOOL))
            self.assertIsNone(editor.invoke(product.TOOL))
        self.read.assert_called_once()

    def test_ready_eof_before_admission_prevents_read(self):
        editor, controller = self.setup_case()
        with controller.bind_confirmed(KIT, directory=CALLER) as ready:
            self.assertTrue(ready)
            editor.eof()
            self.assertIsNone(editor.invoke(product.TOOL))
            self.read.assert_not_called()

    def test_eof_deadline_and_guard_exit_discard_unclaimed_ticket(self):
        for cause in ("eof", "deadline", "closed_context"):
            with self.subTest(cause=cause):
                editor, controller = self.setup_case()
                with controller.bind_confirmed(KIT, directory=CALLER):
                    ticket = editor.invoke(product.TOOL)
                    self.assertIsNotNone(ticket)
                    if cause == "eof":
                        editor.eof()
                    elif cause == "deadline":
                        self.clock[0] = 30
                    if cause != "closed_context":
                        self.assertIsNone(controller.take_current(ticket))
                self.assertIsNone(controller.take_current(ticket))
                self.read.assert_called_once()

    def test_ticket_does_not_transfer_between_ready_sessions(self):
        editor, controller = self.setup_case()
        other_editor, other = self.setup_case()
        with controller.bind_confirmed(KIT, directory=CALLER), other.bind_confirmed(KIT, directory=CALLER):
            ticket = editor.invoke(product.TOOL)
            different_ticket = other_editor.invoke(product.TOOL)
            self.assertIsNone(other.take_current(ticket))
            self.assertIsNotNone(other.take_current(different_ticket))
            self.assertIsNotNone(controller.take_current(ticket))

    def test_cancellation_at_projection_hook_disposes_read_before_ticket(self):
        editor, controller = self.setup_case()
        original = product._public_projection

        def projection_hook(raw_value, selection):
            value = original(raw_value, selection)
            editor.eof()
            return value

        with controller.bind_confirmed(KIT, directory=CALLER):
            with patch.object(product, "_public_projection", side_effect=projection_hook):
                self.assertIsNone(editor.invoke(product.TOOL))
            self.assertEqual(controller.poll_phase(), product.TERMINATED)
            self.assertIsNone(editor.invoke(product.TOOL))
        self.read.assert_called_once()

    def test_eof_during_read_revokes_delivery_without_waiting(self):
        editor, controller = self.setup_case()
        began, unblock = Event(), Event()
        views = []

        def slow(**kw):
            began.set()
            if not unblock.wait(3):
                raise TimeoutError
            return raw()
        self.read.side_effect = slow
        with controller.bind_confirmed(KIT, directory=CALLER):
            runner = Thread(target=lambda: views.append(editor.invoke(product.TOOL)))
            runner.start()
            try:
                self.assertTrue(began.wait(3))
                self.assertIsNone(editor.invoke(product.TOOL))
                editor.eof()
                self.assertEqual(controller.poll_phase(), product.TERMINATED)
            finally:
                unblock.set()
                runner.join(3)
            self.assertFalse(runner.is_alive())
            self.assertEqual(views, [None])
        self.read.assert_called_once()


    def test_async_waiter_cancellation_does_not_release_guard_before_reader_returns(self):
        begin_exit, drain_wait, guard_released, accepted, unblock = (Event() for _ in range(5))

        class ObservedCondition(Condition):
            def wait(self, timeout=None):
                drain_wait.set()
                return super().wait(timeout)

        with patch.object(product, "Condition", ObservedCondition):
            editor, controller = self.setup_case()

        def local_guard():
            with controller.bind_confirmed(KIT, directory=CALLER) as ready:
                if ready:
                    accepted.set()
                begin_exit.wait(5)
            guard_released.set()

        owner = Thread(target=local_guard)
        owner.start()

        async def exercise():
            loop = asyncio.get_running_loop()
            reader_started = asyncio.Event()

            def reader(**kw):
                loop.call_soon_threadsafe(reader_started.set)
                if not unblock.wait(4):
                    raise TimeoutError()
                return raw()

            self.read.side_effect = reader

            async def trusted_future_dispatcher():
                try:
                    return await asyncio.to_thread(editor.invoke, product.TOOL)
                except asyncio.CancelledError:
                    editor.eof()
                    raise

            try:
                self.assertTrue(accepted.wait(2))
                waiter = asyncio.create_task(trusted_future_dispatcher())
                await asyncio.wait_for(reader_started.wait(), 2)
                waiter.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await waiter
                self.assertEqual(controller.poll_phase(), product.TERMINATED)
                begin_exit.set()
                self.assertTrue(await asyncio.to_thread(drain_wait.wait, 2))
                self.assertFalse(guard_released.is_set())
                self.assertIsNone(editor.invoke(product.TOOL))
            finally:
                begin_exit.set()
                unblock.set()

        try:
            asyncio.run(exercise())
        finally:
            begin_exit.set()
            unblock.set()
            owner.join(3)
        self.assertFalse(owner.is_alive())
        self.assertTrue(guard_released.is_set())
        self.read.assert_called_once()

    def test_guard_exit_itself_first_revokes_then_drains(self):
        editor, controller = self.setup_case()
        entered, read_began, exit_request, guard_released, unblock = (Event() for _ in range(5))
        results = []

        def local_guard():
            with controller.bind_confirmed(KIT, directory=CALLER) as ready:
                if ready:
                    entered.set()
                exit_request.wait(5)
            guard_released.set()

        def reader(**kw):
            read_began.set()
            if not unblock.wait(4):
                raise TimeoutError()
            return raw()

        self.read.side_effect = reader
        owner = Thread(target=local_guard)
        worker = Thread(target=lambda: results.append(editor.invoke(product.TOOL)))
        owner.start()
        try:
            self.assertTrue(entered.wait(2))
            worker.start()
            self.assertTrue(read_began.wait(2))
            exit_request.set()
            limit = monotonic() + 2
            while controller.poll_phase() == product.READY and monotonic() < limit:
                sleep(.005)
            self.assertEqual(controller.poll_phase(), product.TERMINATED)
            self.assertFalse(guard_released.is_set())
            self.assertIsNone(editor.invoke(product.TOOL))
        finally:
            exit_request.set()
            unblock.set()
            owner.join(3)
            if worker.ident is not None:
                worker.join(3)
        self.assertFalse(owner.is_alive())
        self.assertFalse(worker.is_alive())
        self.assertTrue(guard_released.is_set())
        self.assertEqual(results, [None])
        self.read.assert_called_once()


class PinnedSDK(unittest.TestCase):
    def test_real_sdk_without_writer_denies_even_during_local_ready(self):
        try:
            if version("mcp") != "1.30.0":
                self.skipTest("MCP SDK pin not installed")
        except PackageNotFoundError:
            self.skipTest("MCP SDK pin not installed")
        import anyio
        from mcp import ClientSession

        reader = Mock(return_value=raw())

        async def control():
            editor, controller = product.create_session(verified_reader=reader,
                                                        startup_timeout=5, session_timeout=25)
            server, options = product.sdk_server()
            cw, sr = anyio.create_memory_object_stream(0)
            sw, cr = anyio.create_memory_object_stream(0)
            with anyio.fail_after(5):
                async with anyio.create_task_group() as group:
                    group.start_soon(server.run, sr, sw, options)
                    async with ClientSession(cr, cw) as client:
                        init = await client.initialize()
                        self.assertFalse(init.capabilities.tools.listChanged)
                        self.assertEqual((await client.list_tools()).tools, [])
                        refused = await client.call_tool(product.TOOL, {})
                        self.assertTrue(refused.isError)
                        self.assertEqual(refused.content[0].text, product.HOLD)
                        reader.assert_not_called()
                        with controller.bind_confirmed(KIT, directory=CALLER):
                            tools = (await client.list_tools()).tools
                            self.assertEqual(controller.poll_phase(), product.READY)
                            self.assertEqual(tools, [])
                            for args in ({"binding": BIND}, {}):
                                blocked = await client.call_tool(product.TOOL, args)
                                self.assertTrue(blocked.isError)
                                self.assertEqual(blocked.content[0].text, product.HOLD)
                            reader.assert_not_called()
                            editor.eof()
                            self.assertEqual((await client.list_tools()).tools, [])
                            self.assertTrue((await client.call_tool(product.TOOL, {})).isError)
                        reader.assert_not_called()
                    await cw.aclose()
        asyncio.run(control())


if __name__ == "__main__":
    unittest.main()
