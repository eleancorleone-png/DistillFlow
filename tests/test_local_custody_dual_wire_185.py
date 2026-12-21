"""New synthetic wire frames; no historic capture, source of authority or I/O."""

import json
import unittest

from distillflow.local_custody_reopen import verify_retained_version
from distillflow.local_custody_seal import seal_observed_exchange
from distillflow.state import canonical, digest
import test_local_custody_reopen as legacy


_PROFILE = "DF-W09-DUAL-UNSENT/1"


class DualWireTests(unittest.TestCase):
    def setUp(self):
        self.fixture = legacy.CustodyReopenTests()
        self.fixture.setUp()
        self.frame = json.loads(self.fixture.response)
        self.body = json.loads(self.frame["result"]["content"][0]["text"])
        self.body["draft_status"] = "UNSENT"
        self.fixture.reserve["wire_profile"] = _PROFILE
        self.fixture.pin["wire_profile"] = _PROFILE

    def pair(self, **changes):
        body = self.body | changes
        self.frame["result"]["content"][0]["text"] = canonical(body).decode("utf-8")
        self.fixture.response = legacy.encode(self.frame)
        self.fixture.reserve["expected_body_sha256"] = digest(legacy.encode(body))
        self.fixture.pack()

    def seal(self, **changes):
        f = self.fixture
        observed = dict(occurrence=f.reserve["occurrence"], count=len(f.response),
                        drained_to_eof=True, natural_exit=True,
                        job_active_after_exit=0, sender_exit=0, responder_exit=0)
        return seal_observed_exchange(reserve=f.reserve, request=f.request,
                                      response=f.response, observed_terminal=observed | changes)

    def retained(self, **changes):
        f = self.fixture
        return verify_retained_version(**(dict(pin=f.pin, reserve=f.reserve, version=f.pin["version"],
                                               raw=f.raw) | changes))

    def test_dual_seal_and_exact_version_keep_raw_bytes(self):
        self.pair()
        f = self.fixture
        status, raw = self.seal()
        self.assertEqual((status, raw), ("LOCAL_SEALED_CLEAN", f.raw))
        reservation, request, reply, terminal = json.loads(raw)
        self.assertEqual(json.loads(reservation)["wire_profile"], _PROFILE)
        self.assertEqual((request.encode(), reply.encode()), (f.request, f.response))
        self.assertEqual(json.loads(terminal)["response_sha256"], digest(f.response))
        self.assertEqual(self.retained(), "LOCAL_RETAINED_VERSION_MATCH")
        self.assertEqual((f.open_calls, f.calls), (0, []))

    def test_legacy_shape_cannot_be_guessed_or_labeled_dual(self):
        f = self.fixture
        self.pair()
        f.reserve.pop("wire_profile")
        f.pin.pop("wire_profile")
        f.pack()
        self.assertEqual(self.seal(), ("UNKNOWN", None))
        self.assertEqual(self.retained(), "UNKNOWN")
        self.body.pop("draft_status")
        f.reserve["wire_profile"] = f.pin["wire_profile"] = _PROFILE
        self.pair()
        self.assertEqual(self.seal(), ("UNKNOWN", None))
        self.assertEqual(self.retained(), "UNKNOWN")

    def test_known_profile_is_required_on_both_pins(self):
        self.pair()
        f = self.fixture
        stripped = {k: v for k, v in f.pin.items() if k != "wire_profile"}
        for pin in (stripped, f.pin | {"wire_profile": "caller-unknown"}):
            self.assertEqual(self.retained(pin=pin), "UNKNOWN")
            self.assertEqual(f.verify(pin=pin), "UNKNOWN")
        self.assertEqual((f.open_calls, f.calls), (0, []))
        f.reserve["wire_profile"] = f.pin["wire_profile"] = "caller-unknown"
        f.pack()
        self.assertEqual(self.seal(), ("UNKNOWN", None))
        self.assertEqual(self.retained(), "UNKNOWN")

    def test_sealed_profile_cannot_be_relabelled_and_shape_is_not_digest_only(self):
        self.pair()
        f = self.fixture
        self.assertEqual(self.retained(), "LOCAL_RETAINED_VERSION_MATCH")
        strip = lambda row: {k: v for k, v in row.items() if k != "wire_profile"}
        self.assertEqual(self.retained(pin=strip(f.pin), reserve=strip(f.reserve)), "UNKNOWN")
        f.reserve["expected_body_sha256"] = "0"*64
        f.pack()
        self.assertEqual(self.seal(), ("UNKNOWN", None))
        self.assertEqual(self.retained(), "UNKNOWN")

    def test_dual_requires_exact_unsent_revision_no_extra_fields(self):
        for change in (dict(draft_status="SENT"), dict(draft_status=False),
                       dict(status="OTHER"), dict(extra="no")):
            with self.subTest(change=change):
                self.pair(**change)
                self.assertEqual(self.seal(), ("UNKNOWN", None))
                self.assertEqual(self.retained(), "UNKNOWN")
        f = self.fixture
        f.reserve["current"] = f.pin["current"] = "ORIGINAL"
        self.pair(current="ORIGINAL")
        self.assertEqual(self.seal(), ("UNKNOWN", None))
        self.assertEqual(self.retained(), "UNKNOWN")

    def test_terminal_and_exact_occurrence_id_and_version_remain_bound(self):
        self.pair()
        f = self.fixture
        for fields in (dict(natural_exit=False), dict(responder_exit=23),
                       dict(occurrence="f"*32), dict(count=len(f.response)-1)):
            self.assertEqual(self.seal(**fields), ("UNKNOWN", None))
        self.assertEqual(self.retained(version="newer"), "UNKNOWN")
        self.assertEqual(self.retained(pin=f.pin | {"occurrence": "f"*32}), "UNKNOWN")
        self.frame["id"] = "8"
        self.pair()
        self.assertEqual(self.seal(), ("UNKNOWN", None))
        self.assertEqual(self.retained(), "UNKNOWN")

    def test_exact_dual_pin_does_not_enable_legacy_guarded_reopen(self):
        self.pair()
        f = self.fixture
        self.assertEqual(self.retained(), "LOCAL_RETAINED_VERSION_MATCH")
        self.assertEqual(f.verify(), "UNKNOWN")
        self.assertEqual((f.open_calls, f.calls), (0, []))
