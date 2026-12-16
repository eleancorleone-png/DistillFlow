"""Public synthetic receipts only. Do not treat tests as independent custody."""
import hashlib
import json
import unittest

from distillflow.verify import reconcile_q04


def _wire(body):
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("ascii")


def fixture(changes=None):
    stages = (("registrar.enroll", "registrar"), ("I.grant", "issuer"),
              ("E.terminal", "executor"), ("K.seal", "custodian"),
              ("W.observe", "observer"), ("authority.tip", "authority"))
    facts = dict(project="p", task="t", attempt="a", effect_scope="review-only", epoch=1,
                 release_sha256="1"*64, manifest_sha256="2"*64, grant_id="g",
                 authority_head="3"*64, revocation_head="4"*64)
    originals, bindings = [], []
    terminal = None
    for i, (stage, role) in enumerate(stages):
        source = f"source-{i}"
        body = dict(facts, profile="DF.W07.Q04.PERSONAL.REVIEW/0.1", stage=stage,
                    role=role, source=source, at=10+i)
        if i == 1:
            body["expires"] = 16
        if i == 2:
            body.update(outcome="COMPLETED", result_sha256="5"*64)
        if i in (3, 4):
            body["terminal_sha256"] = terminal
        if i == 5:
            body["decision"] = "ACTIVE"
        body.update((changes or {}).get(i, {}))
        raw = _wire(body)
        sha = hashlib.sha256(raw).hexdigest()
        if i == 2:
            terminal = sha
        pin = dict(task="t", attempt="a", stage=stage, role=role, source=source,
                   sha256=sha, size=len(raw), kind="original", access="private")
        bindings.append(pin)
        originals.append((pin.copy(), raw))
    return dict(expected=dict(facts, bindings=bindings), originals=originals, cutoff=15)


class ProtectedReceiptReview(unittest.TestCase):
    def assert_safe(self, report):
        for key in ("authorized", "retry", "qualified", "accepted", "physical_measurement"):
            self.assertIs(report[key], False)
        self.assertEqual(report["legacy_history"], "NOT_REVIEWED_UNCHANGED")

    def assert_hold(self, fixture_):
        report = reconcile_q04(**fixture_)
        self.assert_safe(report)
        self.assertEqual(report["status"], "HOLD")
        self.assertNotIn("terminal_outcome", report)
        self.assertNotIn("terminal_sha256", report)

    def test_current_matches_for_review_only(self):
        f = fixture()
        report = reconcile_q04(**f)
        self.assert_safe(report)
        self.assertEqual(report["status"], "MATCHED_FOR_REVIEW_ONLY")
        self.assertEqual(report["terminal_outcome"], "COMPLETED")
        self.assertEqual(report["terminal_sha256"], f["expected"]["bindings"][2]["sha256"])
        self.assertEqual(report["matched_stages"], tuple(b["stage"] for b in f["expected"]["bindings"]))

    def test_observed_failure_is_not_success_or_permission(self):
        report = reconcile_q04(**fixture({2: {"outcome": "FAILED"}}))
        self.assert_safe(report)
        self.assertEqual((report["status"], report["terminal_outcome"]), ("MATCHED_FOR_REVIEW_ONLY", "FAILED"))

    def test_bad_but_independently_pinned_bodies(self):
        for change in ({5: {"decision": "REVOKED"}}, {5: {"at": 14}}, {5: {"at": 16}},
                       {1: {"expires": 15}}, {2: {"outcome": "UNKNOWN"}}, {2: {"at": True}},
                       {3: {"at": 11}}, {3: {"terminal_sha256": "0"*64}}, {4: {"attempt": "old"}},
                       {4: {"effect_scope": "other"}}, {4: {"epoch": 2}},
                       {4: {"release_sha256": "a"*64}}, {5: {"revocation_head": "b"*64}}):
            with self.subTest(change=change):
                self.assert_hold(fixture(change))

    def test_observed_source_mismatch_and_missing_receipt(self):
        f = fixture()
        f["originals"][4][0]["source"] = "operator-substitution"
        self.assert_hold(f)
        f = fixture()
        f["originals"].pop()
        self.assert_hold(f)

    def test_raw_bytes_changed(self):
        f = fixture()
        pin, raw = f["originals"][2]
        f["originals"][2] = pin, raw.replace(b"COMPLETED", b"WITHDRAWN")
        self.assert_hold(f)

    def test_noncanonical_and_duplicate_keys_even_if_repinned(self):
        for insertion in (b" ", b'"decision":"ACTIVE",'):
            f = fixture()
            pin, raw = f["originals"][5]
            raw = raw[:1] + insertion + raw[1:]
            new_pin = dict(pin, size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            f["expected"]["bindings"][5] = new_pin
            f["originals"][5] = (new_pin.copy(), raw)
            self.assert_hold(f)

    def test_observer_cannot_reuse_another_source_identity_in_packet(self):
        f = fixture()
        pin, raw = f["originals"][4]
        body = json.loads(raw)
        body["source"] = f["expected"]["bindings"][3]["source"]
        raw = _wire(body)
        new_pin = dict(pin, source=body["source"], size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        f["expected"]["bindings"][4] = new_pin
        f["originals"][4] = (new_pin.copy(), raw)
        self.assert_hold(f)

    def test_invalid_integer_and_non_bytes_fail_closed(self):
        f = fixture()
        f["cutoff"] = True
        self.assert_hold(f)
        f = fixture()
        pin, raw = f["originals"][2]
        f["originals"][2] = (pin, bytearray(raw))
        self.assert_hold(f)
