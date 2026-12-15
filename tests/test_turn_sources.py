"""R39 source adapter on a real Windows held snapshot."""
from unittest.mock import patch

from distillflow.local_context import LocalContextError
from distillflow.turn_sources import LazyTurnSources, TurnSources
import test_current_source_evidence as r38


@r38.unittest.skipUnless(r38.os.name == 'nt', 'native FILE')
class TurnSourceTests(r38.unittest.TestCase):
    setUp = r38.CurrentSources.setUp

    def test_retained_mode_does_not_assert_live(self):
        sources = TurnSources(self.view)
        self.src.write_bytes(b"x=9\n")
        with patch("distillflow.turn_sources.compare_current_sources") as live:
            self.assertEqual(sources.version("main.py")["snapshot_bytes"], 4)
            self.assertEqual(sources.verify(self.pick)["live_source_state"], "UNCHECKED")
            self.assertEqual(sources.snapshot_bytes_requested, 0)
            self.assertEqual(sources.load("main.py", 0, 1), b"x")
            self.assertEqual(sources.snapshot_bytes_requested, 1)
            live.assert_not_called()

    def test_live_mode_rejects_same_length_drift_and_deletion(self):
        sources = TurnSources(self.view, source_root=self.root)
        self.assertEqual(sources.verify(self.pick)["status"], "MATCHED_CURRENT_SELECTION")
        self.src.write_bytes(b"x=8\n")
        self.assertEqual(sources.verify(self.pick)["status"], "HOLD")
        self.src.unlink()
        self.assertEqual(sources.verify(self.pick)["status"], "HOLD")
        self.assertEqual(sources.snapshot_bytes_requested, 0)

    def test_invalid_second_label_precedes_live_comparison(self):
        sources = TurnSources(self.view, source_root=self.root)
        with patch("distillflow.turn_sources.compare_current_sources") as live:
            with self.assertRaises(LocalContextError):
                sources.verify(self.pick + (("unapproved.py", 0, 1),))
            live.assert_not_called()

    def test_lazy_reopen_checks_pin_without_body_then_reads_full_once(self):
        from distillflow import FilePersonal, LocalEntry, LocalVersion, manifest_sha256
        root = self.root.parent
        files = FilePersonal.initialize(root / "lazy.p30db", principal_id="op", project_id="p")
        proof = files.deliver(files.approve_new(self.src, sha256=r38.digest(b"x=1\n"), length=4))
        entries = (LocalEntry("main.py", LocalVersion.from_delivery(proof)),)
        kwargs = dict(retained_installation=files.installation, entries=entries,
                      expected_manifest_sha256=manifest_sha256(files.installation, entries))
        with patch.object(FilePersonal, "read", autospec=True, side_effect=FilePersonal.read) as read:
            sources = LazyTurnSources(files, **kwargs)
            self.assertEqual(sources.verify(self.pick)["status"], "MATCHED_APPROVED_IMMUTABLE_SELECTION")
            read.assert_not_called()
            self.assertEqual(sources.load("main.py", 0, 1), b"x")
            self.assertEqual(sources.load("main.py", 2, 4), b"1\n")
            read.assert_called_once()
            self.assertEqual((sources.custody_reads, sources.custody_bytes,
                              sources.snapshot_bytes_requested), (1, 4, 3))
            reopened = LazyTurnSources(files, **kwargs)
            self.assertEqual(reopened.custody_reads, 0)
            self.assertEqual(reopened.version("main.py"), sources.version("main.py"))
            read.assert_called_once()

