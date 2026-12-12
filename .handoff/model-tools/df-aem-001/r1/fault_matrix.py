"""AEM-08 offline scenario runner. Run only on a reviewed, clean source tree:
python3 -I -B -S fault_matrix.py > local-receipt.json
No discovery, plugin, network, shell or externally supplied test IDs.
Exit 0 = selected synthetic regression cases passed, NOT task qualification.
Missing/skipped cases, source changes during the run, or test errors return exit 1.
Verify the initial source hashes against an externally pinned version separately.
This is a rerunnable observation, not a signed receipt or an independent review.
"""
import contextlib
import hashlib
import importlib
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
SCENARIOS = (
    "original_absent_review_present", "same_name_different_bytes",
    "same_bytes_new_path", "default_branch_gap", "hash_known_bytes_inaccessible",
    "concurrent_archive", "interrupted_archive", "duplicate_submit",
    "index_corruption", "stale_version", "access_revoked", "privacy_mislabel",
    "incomplete_dependency", "restore_rollback", "false_completion_claim",
)
# Explicit test IDs are reviewed against the fault, not inferred from test names.
CASES = {
    1: ("test_registry.GateTests.test_no_receipt_substitution",),
    2: ("test_registry.GateTests.test_wrong_content_same_name",),
    3: ("test_registry.GateTests.test_moved_bytes_need_new_binding",
        "test_locate.LocatorTests.test_same_bytes_new_path"),
    4: ("test_nav.TestNavigation.test_branch_omitted",
        "test_fault_matrix.IntegrationFaults.test_branch_fallback_forbidden"),
    5: ("test_registry.GateTests.test_denied_even_with_correct_digest",),
    6: ("test_storage.StorageTests.test_concurrent_class_conflict",
        "test_nav.TestNavigation.test_concurrent"),
    7: ("test_storage.StorageTests.test_interruption",
        "test_storage.StorageTests.test_lost_ack_verify_only",
        "test_locate.LocatorTests.test_interrupted_no_retry"),
    8: ("test_nav.TestNavigation.test_duplicate_and_isolation",
        "test_storage.StorageTests.test_readback_and_duplicate",
        "test_storage.StorageTests.test_concurrent_duplicates",
        "test_locate.LocatorTests.test_exact_and_repeated"),
    9: ("test_nav.TestNavigation.test_damaged_index",),
    10: ("test_nav.TestNavigation.test_movement", "test_nav.TestNavigation.test_history",
         "test_registry.GateTests.test_historical"),
    11: ("test_fault_matrix.IntegrationFaults.test_revoked_after_read",),
    12: ("test_registry.GateTests.test_privacy_error",
         "test_storage.StorageTests.test_private_cannot_be_promoted",
         "test_locate.LocatorTests.test_visibility"),
    13: ("test_fault_matrix.IntegrationFaults.test_complete_without_dependencies",),
    14: ("test_storage.StorageTests.test_stale_backup_restore",),
    15: ("test_fault_matrix.IntegrationFaults.test_no_ai_close",
         "test_registry.GateTests.test_technical_not_a_proof"),
}


class Recorded(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.passed = []

    def addSuccess(self, test):
        self.passed.append(test.id())
        super().addSuccess(test)


def check(test_id):
    """A skip/expected failure or empty suite is not a positive result."""
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            module, cls, method = test_id.split(".")
            klass = getattr(importlib.import_module(module), cls)
            if not callable(getattr(klass, method)):
                return "not_run"
            test = klass(method)
            if not isinstance(test, unittest.TestCase) or test.id() != test_id:
                return "invalid"
            r = Recorded()
            unittest.TestSuite([test]).run(r)
        if r.skipped:
            return "skipped"
        if r.testsRun == 1 and r.wasSuccessful() and r.passed == [test_id]:
            return "passed"
        return "failed"
    except (ImportError, AttributeError):
        return "not_run"
    except (Exception, SystemExit):
        return "error"


def sources():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(ROOT.glob("*.py")) if p.is_file() and not p.is_symlink()}


def run():
    initial = sources()
    rows = []
    for i, name in enumerate(SCENARIOS, 1):
        tests = {tid: check(tid) for tid in CASES.get(i, ())}
        rows.append({"case": "AEM08-%02d" % i, "fault": name, "tests": tests,
                     "passed": bool(tests) and all(s == "passed" for s in tests.values())})
    required = {"fault_matrix.py", "test_fault_matrix.py", "inventory.py"}
    for module in ("locate", "nav", "registry", "storage"):
        required.update({module + ".py", "test_" + module + ".py"})
    stable = required <= initial.keys() and initial == sources()
    passed = sum(r["passed"] for r in rows) if stable else 0
    return dict(schema="DF-AEM-001/faults/1", scope="offline_synthetic",
                source_sha256=initial, stable_sources=stable, scenarios=rows,
                covered=passed, total=len(rows), all_passed=passed == 15,
                independent_review="unverified", formal_acceptance=False, task_closed=False)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    receipt = run()
    print(json.dumps(receipt, sort_keys=True, indent=2))
    sys.exit(0 if receipt["all_passed"] else 1)
