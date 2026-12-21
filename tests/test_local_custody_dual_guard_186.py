"""Private dual custody controller with real local records and a fake exact reader."""
from contextlib import contextmanager
import os
import unittest
from unittest.mock import patch

import test_dual_pinned_continuation_preview_172 as dual_cli
import test_local_custody_dual_wire_185 as wire_fixture
from distillflow import local_verify_result as product


class DualGuardTests(unittest.TestCase):
    def setUp(self):
        self.project = dual_cli.DualPinnedContinuation()
        self.project.setUp()
        self.addCleanup(self.project.doCleanups)
        self.assertEqual(self.project.retain(self.project.approve)[0], 0)
        for path in self.project.materials.values():
            path.unlink()
        self.original = self.project.snapshot()
        self.calls = []
        self.depth = 0
        self.closed = 0
        self.fail_close = None
        self.wire = wire_fixture.DualWireTests()
        self.wire.setUp()
        # Synthetic intent matches the retained local revision, not an old host frame.
        self.wire.body["intent"] = [dict(role="goal", text="revised synthetic work"),
                                    dict(role="confirmed", text="keep the new order")]
        project_id = self.project.base[3]
        binding = self.project.revised_binding
        self.wire.fixture.reserve.update(project_id=project_id, binding=binding)
        self.wire.fixture.pin.update(project_id=project_id, binding=binding)
        self.wire.pair()
        self.assertEqual(self.wire.seal()[0], "LOCAL_SEALED_CLEAN")

    @contextmanager
    def guard(self, *args, **kwargs):
        self.depth += 1
        try:
            with self.project.past.guard(*args, **kwargs) as seal:
                yield seal
            self.closed += 1
            if self.closed == self.fail_close:
                raise ValueError("synthetic close failure")
        finally:
            self.depth -= 1

    def get(self, key, version):
        self.assertEqual(self.depth, 0)
        self.assertEqual(self.closed, 2)
        self.calls.append((key, version))
        return version, self.wire.fixture.raw

    def run_check(self, **overrides):
        f = self.wire.fixture
        p = self.project
        options = dict(installed_root=p.past.fixture.installed, guard=self.guard,
                       project_id=p.base[3], original_binding=p.past.binding,
                       review_sha256=p.review_pin, revised_binding=p.revised_binding,
                       pin=f.pin, reserve=f.reserve, get_exact_version=self.get)
        with patch.object(product, "_isolated_windows_entry", return_value=True), patch.object(
                product, "_line", side_effect=AssertionError("private route emitted output")):
            return product.verify_private_dual_custody_on_reopen(str(p.root), **(options | overrides))

    def test_exact_version_once_and_both_observations_close(self):
        self.assertEqual(self.run_check(), "LOCAL_EXACT_VERSION_MATCH")
        self.assertEqual(self.calls, [(self.wire.fixture.pin["key"], self.wire.fixture.pin["version"])])
        self.assertEqual((self.closed, self.depth), (4, 0))
        self.assertEqual(self.project.snapshot(), self.original)

    def test_pre_admission_bad_pins_or_profile_do_not_read(self):
        f = self.wire.fixture
        for change in (dict(review_sha256="0"*64), dict(original_binding="0"*64),
                       dict(revised_binding="0"*64), dict(pin=f.pin | {"wire_profile":"unknown"}),
                       dict(project_id="fc0ee3ce-327f-4d4d-880b-b2f10f223354")):
            with self.subTest(change=tuple(change)):
                self.assertEqual(self.run_check(**change), "UNKNOWN")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.project.snapshot(), self.original)

    def test_same_pins_but_wrong_expected_projection_never_reads(self):
        f = self.wire.fixture
        self.wire.body["intent"][0]["text"] = "unrelated selected goal"
        self.wire.pair()
        self.assertEqual(self.wire.seal()[0], "LOCAL_SEALED_CLEAN")
        self.assertEqual(self.run_check(pin=f.pin, reserve=f.reserve), "UNKNOWN")
        self.assertEqual(self.calls, [])

    def test_pre_observation_close_fault_has_zero_effect(self):
        self.fail_close = 2
        self.assertEqual(self.run_check(), "UNKNOWN")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.project.snapshot(), self.original)

    def test_post_observation_close_fault_never_reports_success(self):
        self.fail_close = 4
        self.assertEqual(self.run_check(), "UNKNOWN")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.project.snapshot(), self.original)

    def test_exact_same_bytes_new_object_during_read_refuses(self):
        p = self.project
        def swap(key, version):
            observation = self.get(key, version)
            other = p.root.parent / "another-object-with-same-contents"
            other.write_bytes(p.past.target.read_bytes())
            os.replace(other, p.past.target)
            return observation
        self.assertEqual(self.run_check(get_exact_version=swap), "UNKNOWN")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.project.snapshot(), self.original)

    def test_wrong_version_or_transport_failure_stops_without_recheck_or_retry(self):
        for failure in ("wrong-version", "timeout"):
            with self.subTest(failure=failure):
                self.calls.clear()
                self.closed = 0
                def failed(key, version):
                    _, raw = self.get(key, version)
                    if failure == "timeout":
                        raise TimeoutError
                    return "some-other-version", raw
                self.assertEqual(self.run_check(get_exact_version=failed), "UNKNOWN")
                self.assertEqual(len(self.calls), 1)
                self.assertEqual(self.closed, 2)
        self.assertEqual(self.project.snapshot(), self.original)

    def test_no_native_guard_never_attempts_a_read(self):
        opts = dict(installed_root="none", guard=lambda *_, **__: self.fail("guard called"),
                    project_id=None, original_binding=None, review_sha256=None, revised_binding=None,
                    pin=None, reserve=None, get_exact_version=lambda *_: self.fail("read called"))
        with patch.object(product, "_isolated_windows_entry", return_value=False):
            self.assertEqual(product.verify_private_dual_custody_on_reopen("unused", **opts), "UNKNOWN")
