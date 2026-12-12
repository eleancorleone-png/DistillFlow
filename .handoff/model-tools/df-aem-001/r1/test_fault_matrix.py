import unittest
from unittest.mock import patch

import fault_matrix as fm


class MatrixControls(unittest.TestCase):
    def test_unavailable(self):
        self.assertEqual(fm.check("test_nav.TestNavigation.test_absent_method"), "not_run")

    def test_omission_is_not_success(self):
        with patch.object(fm, "CASES", {}):
            r = fm.run()
        self.assertEqual(r["total"], 15)
        self.assertEqual(r["covered"], 0)
        self.assertFalse(r["all_passed"])

    def test_skip_and_failure_not_coverage(self):
        with patch.object(fm, "CASES", {1: ("a", "b"), 2: ("c",)}), \
                patch.object(fm, "check", side_effect=["passed", "skipped", "failed"]):
            self.assertEqual(fm.run()["covered"], 0)

    def test_source_change_invalidates(self):
        with patch.object(fm, "CASES", {1: ("a",)}), \
                patch.object(fm, "check", return_value="passed"), \
                patch.object(fm, "sources", side_effect=[{"a": "v1"}, {"a": "v2"}]):
            r = fm.run()
        self.assertEqual(r["covered"], 0)
        self.assertFalse(r["task_closed"])
        self.assertFalse(r["formal_acceptance"])
        self.assertFalse(r["stable_sources"])




class IntegrationFaults(unittest.TestCase):
    """Synthetic fixtures only; not a GitHub inventory or a real permission change."""
    def test_branch_fallback_forbidden(self):
        import nav
        import inventory
        branch, pin = nav.BASELINES["W07"]
        branches = {"main": "d" * 40, branch: pin}
        target = nav.select(branches, "W07", "observed", "fixtures/file.txt")
        self.assertEqual(target["commit"], pin)
        sample = (("1" * 64) + "  file.txt\n").encode()
        entry = {"type": "blob", "mode": "100644", "path": "fixtures/file.txt"}
        def scan(ref, rows):
            return inventory.inventory(sample, dict(sha=ref, truncated=False, tree=rows),
                                       ref, "fixtures")
        self.assertEqual(scan(branches["main"], [])["listed_regular"], 0)
        exact = scan(target["commit"], [entry])
        self.assertEqual(exact["listed_regular"], 1)
        self.assertFalse(exact["actual_readback"])
        self.assertFalse(exact["ready_to_close"])

    def fresh(self):
        import test_registry
        subject = test_registry.GateTests("test_roundtrip")
        subject.setUp()
        self.assertTrue(subject.check()["allowed"])
        return subject

    def test_revoked_after_read(self):
        subject = self.fresh()
        def revoked(row):
            if row["id"] == "out":
                raise PermissionError
            return subject.read(row)
        result = subject.check(reader=revoked)
        self.assertFalse(result["allowed"])
        self.assertEqual(result["observations"]["out"]["target"], "access_denied")

    def test_complete_without_dependencies(self):
        subject = self.fresh()
        subject.rows["dep"]["deps"] = ["not-in-registry"]
        result = subject.check()
        self.assertFalse(result["allowed"])
        self.assertEqual(result["technical_status"], "actual_run")
        self.assertIn("missing_dependency", result["errors"])

    def test_no_ai_close(self):
        subject = self.fresh()
        subject.doc["ai_claim"] = {"completed": True}
        result = subject.check()
        self.assertFalse(result["allowed"])
        self.assertFalse(result["formal_acceptance"])
        self.assertIn("bad_document", result["errors"])


if __name__ == "__main__":
    unittest.main()
