"""Native Windows end-to-end tests using disposable ordinary files (not ETW)."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import uuid

from distillflow import FilePersonal, FileMode, FilePersonalError
from distillflow.local_context import LocalContext, LocalContextError, LocalEntry, LocalVersion, manifest_sha256


@unittest.skipUnless(os.name == "nt", "R31 FILE is Windows native")
class LocalContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="lc-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.path = Path(cls.temp.name)
        cls.files = FilePersonal.initialize(cls.path / "lc.p30db", principal_id="op", project_id="p")
        cls.pin = cls.files.installation
        cls.current = b"import pkg.util\nimport unknown\nfrom . import skip\n\nclass Test:\n    pass\n"
        cls.old = b"import pkg.util\n"
        cls.dep = b"def helper():\n    pass\n"
        cls.main = cls.deliver("main", cls.current)
        cls.prior = cls.deliver("old", cls.old)
        cls.lib = cls.deliver("lib", cls.dep)
        cls.bad = cls.deliver("bin", b"\xff not python")
        cls.entries = (LocalEntry("main.py", cls.main, cls.prior),
                       LocalEntry("pkg/util.py", cls.lib),
                       LocalEntry("bad.py", cls.bad))
        cls.manifest = manifest_sha256(cls.pin, cls.entries)
        # The approval's source files can go away. Frozen deliveries remain.
        for label in ("main", "old", "lib", "bin"):
            (cls.path / (label + ".dat")).unlink()

    @classmethod
    def deliver(cls, label, data):
        path = cls.path / (label + ".dat")
        path.write_bytes(data)
        approval = cls.files.approve_new(path, sha256=sha256(data).hexdigest(), length=len(data))
        return LocalVersion.from_delivery(cls.files.deliver(approval))

    def opened(self, entries=None, digest=None, files=None):
        return LocalContext.open(files or self.files, retained_installation=self.pin,
                                 entries=self.entries if entries is None else entries,
                                 expected_manifest_sha256=self.manifest if digest is None else digest)

    def test_discover_only_pinned_scope(self):
        context = self.opened()
        self.assertEqual([r["label"] for r in context.find()["rows"]],
                         ["main.py", "pkg/util.py", "bad.py"])
        r = context.find(symbol="Test", imported="pkg.util")
        self.assertEqual(r["rows"][0]["symbols"], (("Test", 5, 6),))
        self.assertEqual(r["unparsed"], ("bad.py",))
        r = context.find(symbol="unseen")
        self.assertEqual((r["rows"], r["coverage_elsewhere"]), ((), "UNKNOWN"))
        with self.assertRaises(LocalContextError):
            context.find(label="not-approved.py")

    def test_diff_bound_provenance(self):
        context = self.opened()
        result = context.diff("main.py")
        self.assertEqual(result["change"], dict(changed=True, previous=(len(self.old), len(self.old)),
                                                current=(len(self.old), len(self.current))))
        self.assertEqual(result["order"], "OPERATOR_SELECTED")
        self.assertEqual(result["previous"]["sha256"], sha256(self.old).hexdigest())
        self.assertEqual(context.diff("bad.py")["status"], "UNKNOWN_NO_PREVIOUS")

    def test_supplement_preserves_exact_bytes_and_scope(self):
        context = self.opened()
        self.assertEqual(context.read("main.py", offset=1, length=6)["data"], self.current[1:7])
        r = context.read("main.py", offset=0, length=len(self.old), previous=True)
        self.assertEqual(r["data"], self.old)
        self.assertEqual(r["returned_context_bytes"], len(self.old))
        self.assertEqual(r["physical_io"], "UNKNOWN")
        for args in ((True, 0), (0, len(self.current)+1), (-1, 0), (0, -1)):
            with self.assertRaises(LocalContextError):
                context.read("main.py", offset=args[0], length=args[1])
        with self.assertRaises(LocalContextError):
            context.read("bad.py", offset=0, length=0, previous=True)

    def test_bounded_dependency_prefetch(self):
        context = self.opened()
        result = context.prefetch("main.py", max_bytes=len(self.dep))
        self.assertEqual(result["items"][0]["data"], self.dep)
        self.assertEqual(result["returned_context_bytes"], len(self.dep))
        self.assertEqual(result["unknown"], ("unknown", "."))
        self.assertEqual(result["omitted"], ())
        result = context.prefetch("main.py", max_bytes=len(self.dep)-1)
        self.assertEqual((result["items"], result["omitted"], result["returned_context_bytes"]),
                         ((), ("pkg/util.py",), 0))
        self.assertEqual(context.prefetch("bad.py", max_bytes=0)["status"], "UNKNOWN_SYNTAX")

    def test_close_stops_future_plaintext(self):
        with self.opened() as context:
            first = context.read("main.py", offset=0, length=1)
        self.assertEqual(first["data"], b"i")
        for query in (context.find, lambda: context.diff("main.py"),
                      lambda: context.read("main.py", offset=0, length=1),
                      lambda: context.prefetch("main.py", max_bytes=20)):
            with self.assertRaisesRegex(LocalContextError, "CONTEXT_CLOSED"):
                query()

    def test_query_uses_only_snapshot_after_open(self):
        with patch.object(FilePersonal, "read", autospec=True, side_effect=FilePersonal.read) as read:
            context = self.opened()
            self.assertEqual(read.call_count, 4)
            context.find()
            context.diff("main.py")
            context.prefetch("main.py", max_bytes=200)
            context.read("main.py", offset=0, length=2)
            self.assertEqual(read.call_count, 4)

    def test_case_collision_and_reordered_revisions_refuse_before_read(self):
        variants = (
            self.entries + (LocalEntry("MAIN.py", self.lib),),
            (LocalEntry("main.py", self.prior, self.main), *self.entries[1:]),
            (self.entries[1], self.entries[0], self.entries[2]),
        )
        with patch.object(FilePersonal, "read", autospec=True) as read:
            for entries in variants:
                with self.assertRaises(LocalContextError):
                    self.opened(entries=entries)
            read.assert_not_called()

    def test_receipt_cannot_be_bound_to_two_labels_or_roles(self):
        cases = (
            self.entries + (LocalEntry("alias.py", self.main),),
            (LocalEntry("main.py", self.main, self.main),),
        )
        with patch.object(FilePersonal, "read", autospec=True) as read:
            for entries in cases:
                with self.assertRaisesRegex(LocalContextError, "DUPLICATE_TASK"):
                    self.opened(entries=entries)
            read.assert_not_called()

    def test_scope_and_all_rows_validate_before_effect(self):
        delivery = json.loads(self.lib.delivery_json)
        delivery["receipt"]["store"] = "other"
        bad = LocalVersion.from_delivery(delivery)
        other = replace(self.pin, principal_id="other")
        with patch.object(FilePersonal, "read", autospec=True) as read:
            with self.assertRaisesRegex(LocalContextError, "DELIVERY_RECEIPT"):
                self.opened(entries=(*self.entries[:2], LocalEntry("bad.py", bad)))
            with self.assertRaisesRegex(LocalContextError, "INSTALLATION_SCOPE"):
                LocalContext.open(self.files, retained_installation=other, entries=self.entries,
                                  expected_manifest_sha256=self.manifest)
            read.assert_not_called()

    def test_live_installation_scope_rejects_other_project(self):
        other_files = FilePersonal.initialize(self.path / "other.p30db", principal_id="op", project_id="other")
        with self.assertRaisesRegex(LocalContextError, "INSTALLATION_SCOPE"):
            self.opened(files=other_files)

    def test_read_only_reopen_with_separately_retained_pins(self):
        recovered = FilePersonal(self.pin, principal_id="op", project_id="p", mode=FileMode.RECOVERY)
        context = self.opened(files=recovered)
        self.assertEqual(context.read("main.py", offset=0, length=len(self.current))["data"], self.current)
        self.assertEqual(context.find()["manifest_sha256"], self.manifest)
        with self.assertRaisesRegex(FilePersonalError, "RECOVERY_READ_ONLY"):
            recovered.approve_new("unused", sha256="0" * 64, length=0)

    def test_unknown_and_unconfirmed_deliveries_do_not_open_sources(self):
        task = "p30:" + str(uuid.uuid4())
        self.assertEqual(self.files.reconcile(task)["status"], "UNKNOWN")
        unknown = LocalVersion.from_delivery(self.files.reconcile(task))
        with self.assertRaises(LocalContextError):
            self.opened(entries=(LocalEntry("main.py", unknown),))
        fake = json.loads(self.main.delivery_json)
        fake["task"] = fake["receipt"]["task"] = task
        wire = json.dumps(fake["receipt"], sort_keys=True, separators=(",", ":")).encode()
        fake["receipt_sha256"] = sha256(wire).hexdigest()
        entries = (LocalEntry("main.py", LocalVersion.from_delivery(fake)),)
        pin = manifest_sha256(self.pin, entries)
        with patch.object(FilePersonal, "deliver", autospec=True) as deliver:
            with self.assertRaisesRegex(FilePersonalError, "RECEIPT_OR_CONTENT_MISMATCH"):
                self.opened(entries=entries, digest=pin)
            deliver.assert_not_called()
        self.assertEqual(self.files.reconcile(task)["status"], "UNKNOWN")

    def test_version_limit_preflight(self):
        version = self.deliver("large", b"\n" * 8193)
        entries = (LocalEntry("large.py", version),)
        with patch.object(FilePersonal, "read", autospec=True) as read:
            with self.assertRaisesRegex(LocalContextError, "DELIVERY_SCOPE_OR_LIMIT"):
                self.opened(entries=entries)
            read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
