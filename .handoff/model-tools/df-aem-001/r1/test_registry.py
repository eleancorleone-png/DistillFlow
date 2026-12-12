"""Synthetic contracts only: the pins below are fixtures, not real independent trust."""
import unittest
from registry import gate, canonical, digest, decode


class GateTests(unittest.TestCase):
    def record(self, i, deps=(), version="r1", supersedes=()):
        data = self.data[i] = (i + " bytes").encode()
        self.rows[i] = dict(id=i, project="DF", task="t", version=version, kind="original",
                            source="fixture:" + i, location="store:" + i, size=len(data),
                            sha256=digest(data), access="private", safety="restricted",
                            deps=list(deps), supersedes=list(supersedes), recovery_source=None)
        self.doc["records"].append(self.rows[i])

    def setUp(self):
        self.doc = dict(project="DF", task="t", version="r1", generation=1, inputs=["in"],
                        outputs=["out"], receipt=None, technical_status="actual_run", records=[])
        self.data, self.rows, self.trust = {}, {}, None
        self.record("dep")
        self.record("in", ["dep"])
        self.record("out", ["in"])
        scope = self.check("review")["review_scope"]
        self.record("ir", ["in", "out"])
        self.doc.update(receipt="ir", generation=2)
        self.receipt(scope)

    def receipt(self, scope, decision="pass"):
        self.data["ir"] = canonical(dict(schema="aem-review-v1", scope=scope,
                                         reviewer="review-fixture", decision=decision))
        self.trust = digest(self.data["ir"])
        self.rows["ir"].update(sha256=self.trust, size=len(self.data["ir"]))

    def read(self, row):
        if row["id"] not in self.data:
            raise FileNotFoundError
        return self.data[row["id"]]

    def check(self, phase="close", **kw):
        return gate(self.doc, phase, kw.pop("reader", self.read),
                    pin=kw.pop("pin", digest(canonical(self.doc))), review_pin=self.trust, **kw)

    def test_roundtrip(self):
        self.doc = decode(canonical(self.doc))
        for phase in ("start", "review", "close"):
            check = self.check(phase)
            self.assertTrue(check["allowed"], check)
            self.assertFalse(check["formal_acceptance"])
            self.assertEqual(check["independence"], "unverified")
            self.assertEqual(check["downstream"]["dep"], ["in"])
            self.assertEqual(check["observations"]["dep"]["public"], "prohibited")

    def test_phase_boundary(self):
        del self.data["out"]
        self.assertTrue(self.check("start")["allowed"])
        self.assertFalse(self.check("review")["allowed"])

    def test_no_receipt_substitution(self):
        del self.data["in"]
        r = self.check()
        self.assertEqual(r["archive_status"], "HOLD")
        self.assertEqual(r["technical_status"], "actual_run")
        self.assertEqual(r["observations"]["in"]["state"], "reference_only")

    def test_source_not_transfer(self):
        target = self.data.pop("dep")
        r = self.check(source_read=lambda row: target)
        self.assertFalse(r["allowed"])
        self.assertEqual(r["observations"]["dep"]["state"], "present_not_transferred")

    def test_wrong_content_same_name(self):
        self.data["in"] = b"xx bytes"
        self.assertEqual(self.check()["observations"]["in"]["target"], "mismatch")

    def test_moved_bytes_need_new_binding(self):
        self.rows["in"]["location"] = "store:moved"
        self.assertIn("review_rejected", self.check()["errors"])

    def test_indirect_missing(self):
        self.rows["dep"]["deps"] = ["nowhere"]
        self.assertIn("missing_dependency", self.check("start")["errors"])

    def test_denied_even_with_correct_digest(self):
        def denied(row):
            raise PermissionError("never expose this")
        r = self.check(reader=denied)
        self.assertFalse(r["allowed"])
        self.assertNotIn("never expose", str(r))

    def test_nonoriginal(self):
        for k in ("extract", "derived", "redacted"):
            self.rows["dep"]["kind"] = k
            self.assertFalse(self.check("start")["allowed"])

    def test_historical(self):
        self.record("new", version="r2", supersedes=["in"])
        self.assertIn("stale_version", self.check()["errors"])

    def test_replay_or_unpinned(self):
        old = digest(canonical(self.doc))
        self.doc.update(generation=1)
        self.assertIn("snapshot_pin_mismatch", self.check(pin=old)["errors"])
        self.trust = True
        self.assertIn("receipt_unverified", self.check()["errors"])

    def test_technical_not_a_proof(self):
        self.doc["technical_status"] = "qualified"
        self.assertFalse(self.check()["allowed"])
        self.doc["technical_status"] = "failed"
        self.receipt(self.check("review")["review_scope"])
        self.assertIn("technical_hold", self.check()["errors"])

    def test_review_failed(self):
        self.receipt(self.check("review")["review_scope"], "fail")
        self.assertIn("review_rejected", self.check()["errors"])

    def test_wrong_project(self):
        self.rows["dep"]["project"] = "CAR"
        self.assertIn("wrong_project", self.check()["errors"])

    def test_cycle(self):
        self.rows["dep"]["deps"] = ["in"]
        self.assertIn("dependency_cycle", self.check()["errors"])

    def test_privacy_error(self):
        self.rows["dep"]["access"] = "public"
        self.assertIn("unsafe_tier", self.check()["errors"])

    def test_duplicate(self):
        self.doc["records"].append(self.rows["in"])
        self.assertIn("duplicate_id", self.check()["errors"])
        with self.assertRaises(ValueError):
            decode('{"decision":"fail","decision":"pass"}')


if __name__ == "__main__":
    unittest.main()
