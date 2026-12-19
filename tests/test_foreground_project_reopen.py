"""104 portable approval sequencing tests, not a Windows identity witness."""
import unittest
from unittest.mock import Mock
from uuid import UUID

from distillflow.foreground_project_reopen import LocalProjectError, _OneView


PROJECT = "3c532e4f-abc2-40dc-a129-7fa2efe2b2eb"
OTHER = "0ae6ef3a-b4c1-47e5-961d-eafe1b617922"
METADATA = {"project_id": PROJECT, "name": "Synthetic Cedar", "revision": 0}


class ForegroundProjectReopenTest(unittest.TestCase):
    def resolve_with(self, *, decision=True, live=(True, True, True, True),
                     ack=True, metadata=None):
        view = _OneView(PROJECT)
        trace = Mock()
        trace.live.side_effect = live
        trace.confirm.return_value = decision
        trace.acknowledge.return_value = ack
        trace.read.return_value = METADATA.copy() if metadata is None else metadata
        callbacks = {"live": trace.live, "confirm": trace.confirm,
                     "acknowledge": trace.acknowledge, "read": trace.read}
        return view, trace, callbacks

    def assert_consumed(self, view, trace, callbacks):
        before = trace.mock_calls.copy()
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assertEqual(trace.mock_calls, before)

    def assert_trace(self, trace, events):
        self.assertEqual([(name, args, kwargs) for name, args, kwargs in trace.mock_calls],
                         [(name, args, {}) for name, args in events])

    def test_exact_confirmation_then_liveness_then_one_metadata_read(self):
        view, trace, callbacks = self.resolve_with()
        self.assertEqual(view.resolve(**callbacks), METADATA)
        self.assert_trace(trace, [
            ("live", ()), ("confirm", (PROJECT,)), ("live", ()), ("acknowledge", ()),
            ("live", ()), ("read", (PROJECT,)), ("live", ()),
        ])
        self.assert_consumed(view, trace, callbacks)

    def test_decline_never_acknowledges_or_reads(self):
        view, trace, callbacks = self.resolve_with(decision=False)
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assert_trace(trace, [("live", ()), ("confirm", (PROJECT,))])
        self.assert_consumed(view, trace, callbacks)

    def test_disconnected_before_confirmation_never_shows_project(self):
        view, trace, callbacks = self.resolve_with(live=(False,))
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assert_trace(trace, [("live", ())])
        self.assert_consumed(view, trace, callbacks)

    def test_disconnected_after_confirmation_never_acknowledges_or_reads(self):
        view, trace, callbacks = self.resolve_with(live=(True, False))
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assert_trace(trace, [("live", ()), ("confirm", (PROJECT,)), ("live", ())])
        self.assert_consumed(view, trace, callbacks)

    def test_missing_acknowledgment_never_reads(self):
        view, trace, callbacks = self.resolve_with(ack=False)
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assert_trace(trace, [("live", ()), ("confirm", (PROJECT,)), ("live", ()),
                                 ("acknowledge", ())])
        self.assert_consumed(view, trace, callbacks)

    def test_disconnected_after_acknowledgment_never_reads(self):
        view, trace, callbacks = self.resolve_with(live=(True, True, False))
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assert_trace(trace, [("live", ()), ("confirm", (PROJECT,)), ("live", ()),
                                 ("acknowledge", ()), ("live", ())])
        self.assert_consumed(view, trace, callbacks)

    def test_after_read_disconnect_discards_metadata_and_consumes(self):
        view, trace, callbacks = self.resolve_with(live=(True, True, True, False))
        with self.assertRaises(LocalProjectError):
            view.resolve(**callbacks)
        self.assert_trace(trace, [
            ("live", ()), ("confirm", (PROJECT,)), ("live", ()), ("acknowledge", ()),
            ("live", ()), ("read", (PROJECT,)), ("live", ()),
        ])
        self.assert_consumed(view, trace, callbacks)

    def test_invalid_uuid_is_rejected(self):
        for invalid in ("not-a-uuid", PROJECT.upper(), UUID(PROJECT).hex, None):
            with self.subTest(invalid=invalid), self.assertRaises(LocalProjectError):
                _OneView(invalid)

    def test_wrong_identity_extra_fields_and_nonliteral_revision_are_rejected(self):
        for metadata in ({**METADATA, "project_id": OTHER}, {**METADATA, "extra": "synthetic"},
                         {**METADATA, "revision": False}, {**METADATA, "revision": 1}):
            with self.subTest(metadata=metadata):
                view, trace, callbacks = self.resolve_with(metadata=metadata)
                with self.assertRaises(LocalProjectError):
                    view.resolve(**callbacks)
                self.assert_consumed(view, trace, callbacks)


if __name__ == "__main__":
    unittest.main()
