"""Synthetic byte recovery; no real evidence or network calls."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from locate import Pin, Candidate, recover


class Target:
    visibility = "private"

    def __init__(self, root):
        self.path = root / "receipt"
        self.count = 0

    def create_once(self, pin, data):
        self.count += 1
        with self.path.open("xb") as f:
            f.write(data)

    def read(self, pin):
        return self.path.read_bytes()


class LocatorTests(unittest.TestCase):
    def setUp(self):
        self.data = b"synthetic fixture"
        self.pin = Pin("DF", "t", "v1", sha256(self.data).hexdigest(), len(self.data))
        self.c = Candidate("private-name", self.pin, data=self.data)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.sink = Target(Path(folder.name))

    def locate(self, **changes):
        return recover(self.pin, [replace(self.c, **changes)], {self.c.source},
                       sink=self.sink)

    def test_exact_and_repeated(self):
        first = self.locate()
        self.assertEqual(first["status"], "archived_bytes_verified")
        self.assertEqual(self.sink.path.read_bytes(), self.data)
        self.assertFalse(first["close_allowed"] or first["provenance_verified"])
        self.assertNotIn("private-name", json.dumps(first))
        self.assertEqual(self.locate()["write"], "already_exists")

    def test_alias_same_digest_wrong_version(self):
        for field, code in [("version", "version_conflict"), ("project", "binding_conflict"),
                            ("task", "binding_conflict")]:
            self.assertEqual(self.locate(pin=replace(self.pin, **{field:"other"}))["status"], code)
        self.assertFalse(self.sink.path.exists())

    def test_length_and_digest(self):
        for data in [b"", b"x"*len(self.data)]:
            self.assertEqual(self.locate(data=data)["status"], "content_conflict")
        self.assertEqual(self.locate(pin=replace(self.pin, size=99))["status"], "content_conflict")
        self.assertEqual(self.sink.count, 0)

    def test_derived_not_original(self):
        for kind in ("redacted", "extract", "derived"):
            self.assertEqual(self.locate(kind=kind)["status"], "non_original")
        self.assertFalse(self.sink.path.exists())

    def test_missing_is_bounded(self):
        for state in ("unknown","exists_denied","access_denied","absent_in_scope","reference_only"):
            self.assertEqual(self.locate(data=None,status=state)["status"], state)
        miss = replace(self.c, data=None, status="absent_in_scope")
        self.assertEqual(recover(self.pin,[miss],{miss.source,"other"})["status"],"unknown")
        self.assertEqual(recover(self.pin,[],set())["status"],"unknown")

    def test_visibility(self):
        self.sink.visibility = "public"
        self.assertEqual(self.locate()["status"], "destination_denied")
        pub = replace(self.pin, visibility="public")
        alias = replace(self.c, source="alias", pin=pub)
        status = recover(pub,[alias,self.c],{alias.source,self.c.source},target="public",sink=self.sink)
        self.assertEqual(status["status"], "publication_forbidden")
        self.assertEqual(self.sink.count, 0)

    def test_conflict_kept(self):
        self.sink.path.write_bytes(b"old")
        self.assertEqual(self.locate()["status"],"destination_conflict")
        self.assertEqual(self.sink.path.read_bytes(),b"old")

    def test_interrupted_no_retry(self):
        def interrupted(pin,data):
            self.sink.count += 1
            raise OSError("sensitive")
        self.sink.create_once = interrupted
        result = self.locate()
        self.assertEqual(result["status"], "hold_readback_only")
        self.assertNotIn("sensitive", json.dumps(result))
        self.assertEqual(self.sink.count, 1)

    def test_same_bytes_new_path(self):
        from storage import Store
        from locate import StoreSink
        self.sink = StoreSink(Store.create(self.sink.path.parent / "cas"))
        self.assertEqual(self.locate()["write"], "created")
        other = replace(self.c, source="other_location")
        r = recover(self.pin, [other], {other.source}, sink=self.sink)
        self.assertTrue(r["readback"])
        self.assertEqual(r["write"], "already_exists")
        self.assertEqual(self.sink.store.checkpoint()["generation"], 1)

    def test_nonwriting_scan(self):
        self.assertEqual(recover(self.pin,[self.c],{self.c.source})["status"],"exists_unstaged")
        for rows, scope in [([self.c],set()),([self.c,self.c],{self.c.source})]:
            with self.assertRaises(ValueError):
                recover(self.pin,rows,scope,sink=self.sink)
        self.assertFalse(self.sink.path.exists())

if __name__ == "__main__":
    unittest.main()
