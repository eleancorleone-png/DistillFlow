"""No-effect local integration only. Synthetic E/K/W do NOT establish role control."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from distillflow.q04_future_authority import AuthorityHold, FutureAuthority
from distillflow.verify import reconcile_q04


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


def synthetic_ekw(facts, at, outcome="COMPLETED"):
    """Three public test records, never an independent source of originals."""
    pins, originals = [], []
    for stage, role in (("E.terminal", "executor"), ("K.seal", "custodian"),
                        ("W.observe", "observer")):
        source = "synthetic-lab-" + role
        body = dict(facts, profile="DF.W07.Q04.PERSONAL.REVIEW/0.1",
                    stage=stage, role=role, at=at, source=source)
        if stage == "E.terminal":
            body.update(outcome=outcome, result_sha256=sha(b"synthetic-no-effect"))
        else:
            body.update(terminal_sha256=pins[0]["sha256"])
        raw = wire(body)
        pin = dict(task=facts["task"], attempt=facts["attempt"], source=source,
                   stage=stage, role=role, sha256=sha(raw), size=len(raw),
                   kind="original", access="private")
        pins.append(pin)
        originals.append((pin.copy(), raw))
    return dict(pins=pins, originals=originals)


class FutureAuthorityTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name).resolve() / "control.db"
        self.now = 1720000000
        self.options = dict(release_sha256=sha(b"lab-build"),
                            manifest_sha256=sha(b"lab-manifest"),
                            ttl_seconds=30, clock=lambda: self.now)
        self.store = FutureAuthority.create(self.path, **self.options)
        self.registration = self.store.registration_sha256
        self.first = self.store.snapshot()
        self.facts = self.first["facts"]
        self.ekw = synthetic_ekw(self.facts, self.now)

    def reopen(self):
        return FutureAuthority.open(self.path, registration_sha256=self.registration,
                                    clock=self.options["clock"])

    def check(self, report, status="HOLD"):
        self.assertEqual(report["status"], status)
        for field in ("authorized", "retry", "qualified", "accepted", "physical_measurement"):
            self.assertIs(report[field], False)
        self.assertEqual(report["legacy_history"], "NOT_REVIEWED_UNCHANGED")
        if status == "HOLD":
            self.assertNotIn("terminal_outcome", report)
            self.assertNotIn("terminal_sha256", report)

    def test_control_bytes_and_live_join_match_the_existing_reader(self):
        self.now += 3
        snap = self.reopen().snapshot()
        self.assertEqual(snap["cutoff"], self.now)
        self.assertEqual(snap["facts"], self.facts)
        self.assertEqual(snap["originals"][:2], self.first["originals"][:2])
        self.assertNotEqual(snap["originals"][2], self.first["originals"][2])
        self.assertEqual([p["stage"] for p in snap["bindings"]],
                         ["registrar.enroll", "I.grant", "authority.tip"])
        for pin, (observed, raw) in zip(snap["bindings"], snap["originals"]):
            self.assertEqual(pin, observed)
            self.assertEqual((pin["sha256"], pin["size"]), (sha(raw), len(raw)))
            self.assertEqual(raw, wire(json.loads(raw)))
        self.assertEqual(json.loads(snap["originals"][1][1])["expires"],
                         self.first["cutoff"] + self.options["ttl_seconds"])
        pins = list(snap["bindings"])
        records = list(snap["originals"])
        pins[2:2] = self.ekw["pins"]
        records[2:2] = self.ekw["originals"]
        direct = reconcile_q04(expected=dict(self.facts, bindings=pins),
                               originals=records, cutoff=self.now)
        self.check(direct, "MATCHED_FOR_REVIEW_ONLY")
        self.assertEqual(direct["terminal_sha256"], self.ekw["pins"][0]["sha256"])
        self.assertEqual(direct, self.store.review(**self.ekw))

    def test_no_control_snapshot_or_caller_cutoff_as_live_input(self):
        with self.assertRaises(TypeError):
            self.store.review(cutoff=self.first["cutoff"], **self.ekw)
        with self.assertRaises(TypeError):
            self.store.review(expected=self.facts, **self.ekw)
        self.check(self.store.review(pins=self.first["bindings"],
                                     originals=self.first["originals"]))

    def test_live_review_does_not_reuse_snapshot_after_revocation(self):
        reviewer = self.reopen()
        self.check(reviewer.review(**self.ekw), "MATCHED_FOR_REVIEW_ONLY")
        self.store.revoke()  # Same timestamp: wall-clock equality is not freshness.
        self.check(reviewer.review(**self.ekw))
        with self.assertRaises(AuthorityHold):
            reviewer.snapshot()
        with self.assertRaises(AuthorityHold):
            reviewer.revoke()
        with self.assertRaises(AuthorityHold):
            FutureAuthority.create(self.path, **self.options)
        with self.assertRaises(AuthorityHold):
            self.reopen().snapshot()

    def test_revocation_persists_with_missing_or_regressed_clock(self):
        issued = self.now
        for failure in (None, issued + 4):
            with self.subTest(clock=failure):
                self.now = issued
                path = self.path.with_name(f"revoke-at-{failure}.db")
                controller = FutureAuthority.create(path, **self.options)
                registration = controller.registration_sha256
                clock = self.options["clock"]
                snapshot = controller.snapshot()
                terminal = synthetic_ekw(snapshot["facts"], issued)
                self.now = issued + 5
                self.check(controller.review(**terminal), "MATCHED_FOR_REVIEW_ONLY")
                self.now = failure
                controller.revoke()
                self.now = issued + 6
                reopened = FutureAuthority.open(path, registration_sha256=registration, clock=clock)
                self.check(reopened.review(**terminal))
                with self.assertRaises(AuthorityHold):
                    reopened.snapshot()

    def test_clock_regression_after_restart(self):
        self.now += 29
        self.check(self.store.review(**self.ekw), "MATCHED_FOR_REVIEW_ONLY")
        self.now -= 1
        with self.assertRaises(AuthorityHold):
            self.reopen().snapshot()
        self.check(self.store.review(**self.ekw))

    def test_expiry_survives_clock_rollback(self):
        self.now += 30
        self.check(self.store.review(**self.ekw))
        self.now -= 1
        self.check(self.reopen().review(**self.ekw))
        with self.assertRaises(AuthorityHold):
            self.store.snapshot()

    def test_one_registration_no_cross_scope_substitution(self):
        with self.assertRaises(AuthorityHold):
            FutureAuthority.create(self.path, **self.options)
        other = FutureAuthority.create(self.path.with_name("new.db"), **self.options)
        second = other.snapshot()["facts"]
        self.assertTrue(second["effect_scope"].startswith("future.no-effect."))
        for key in ("project", "task", "attempt", "grant_id", "effect_scope"):
            self.assertNotEqual(self.facts[key], second[key])
        self.check(other.review(**self.ekw))
        with self.assertRaises(AuthorityHold):
            FutureAuthority.open(self.path, registration_sha256=other.registration_sha256,
                                 clock=self.options["clock"]).snapshot()
        self.check(self.reopen().review(**self.ekw), "MATCHED_FOR_REVIEW_ONLY")

    def test_same_shape_rebound_to_wrong_task_scope_or_heads(self):
        for field, value in (("task", "different-task"), ("effect_scope", "different-scope"),
                             ("authority_head", sha(b"stale-authority")),
                             ("revocation_head", sha(b"stale-revocation"))):
            with self.subTest(field=field):
                records = synthetic_ekw(dict(self.facts, **{field: value}), self.now)
                self.check(self.store.review(**records))

    def test_incomplete_and_inconsistent_terminal_evidence(self):
        self.check(self.store.review())
        for i in range(3):
            with self.subTest(missing=i):
                partial = synthetic_ekw(self.facts, self.now)
                partial["pins"].pop(i)
                partial["originals"].pop(i)
                self.check(self.store.review(**partial))
        self.ekw["originals"][2][0]["sha256"] = sha(b"wrong-witness")
        self.check(self.store.review(**self.ekw))
        for state in ("UNKNOWN", "HOLD"):
            self.check(self.store.review(**synthetic_ekw(self.facts, self.now, state)))
        failed = self.store.review(**synthetic_ekw(self.facts, self.now, "FAILED"))
        self.check(failed, "MATCHED_FOR_REVIEW_ONLY")
        self.assertEqual(failed["terminal_outcome"], "FAILED")

    def test_undetermined_clock_and_out_of_window_events(self):
        for at in (self.now - 1, self.now + 1):
            self.check(self.store.review(**synthetic_ekw(self.facts, at)))
        self.now = None
        self.check(self.store.review(**self.ekw))
        with self.assertRaises(AuthorityHold):
            self.store.snapshot()

    def test_missing_store_never_provisioned_on_review(self):
        self.path.rename(self.path.with_name("held.db"))
        self.check(self.store.review(**self.ekw))
        with self.assertRaises(AuthorityHold):
            self.reopen().snapshot()
        self.assertFalse(self.path.exists())

    def test_corrupt_store_is_not_recovered_as_new(self):
        broken = b"incomplete lab store"
        self.path.write_bytes(broken)
        self.check(self.store.review(**self.ekw))
        with self.assertRaises(AuthorityHold):
            self.reopen().snapshot()
        with self.assertRaises(AuthorityHold):
            FutureAuthority.create(self.path, **self.options)
        self.assertEqual(self.path.read_bytes(), broken)
