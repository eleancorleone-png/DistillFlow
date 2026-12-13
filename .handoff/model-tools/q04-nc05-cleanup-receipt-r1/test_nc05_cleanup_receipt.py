import hashlib
import json
import unittest
from copy import deepcopy

from nc05_cleanup_receipt import classify_cleanup


class CleanupReceiptTest(unittest.TestCase):
    def setUp(self):
        self.scope = {"attempt": "a" * 64, "actor": "launcher", "observer": "reader",
                      "resources": ["server.map", "client.event", "pipe.slot"]}
        self.local = {"attempt": self.scope["attempt"], "actor": "launcher",
                      "after_action_seq": 4,
                      "items": {"server.map": "closed", "client.event": "closed",
                                "pipe.slot": "not_created_proven"}}
        self.obs = {"attempt": self.scope["attempt"], "observer": "reader",
                    "after_action_seq": 4, "read_seq": 5,
                    "items": dict.fromkeys(self.scope["resources"], "absent")}

    def classify(self, raw=None, pin=None):
        if raw is None:
            raw = json.dumps(self.obs).encode()
        if pin is None:
            pin = hashlib.sha256(raw).hexdigest()
        return classify_cleanup(self.scope, self.local, raw, pin)

    def assert_unknown(self, result):
        self.assertEqual(result["readback"], "unknown")
        self.assertFalse(result["cleanup_evidence_complete"])

    def test_local_only_never_proves_cleanup(self):
        result = classify_cleanup(self.scope, self.local, None, None)
        self.assertEqual(result["local_close"], "complete")
        self.assert_unknown(result)

    def test_readback_joins_after_local_action(self):
        self.assertEqual(self.classify(), {"local_close": "complete",
            "readback": "absent_observed", "cleanup_evidence_complete": True})

    def test_present_beats_local_close(self):
        self.obs["items"]["pipe.slot"] = "present"
        self.obs["items"]["client.event"] = "unknown"
        self.assertEqual(self.classify(), {"local_close": "complete",
            "readback": "residual", "cleanup_evidence_complete": False})

    def test_denied_or_ambiguous_remains_unknown(self):
        self.obs["items"]["pipe.slot"] = "unknown"
        self.assert_unknown(self.classify())

    def test_absence_observed_but_journal_incomplete(self):
        for status in ("failed", "unknown"):
            with self.subTest(status=status):
                self.local["items"]["client.event"] = status
                self.assertEqual(self.classify(), {"local_close": "incomplete",
                    "readback": "absent_observed", "cleanup_evidence_complete": False})

    def test_wrong_attempt(self):
        self.obs["attempt"] = "b" * 64
        self.assert_unknown(self.classify())

    def test_same_client_actor_cannot_replace_reader(self):
        self.obs["observer"] = self.local["actor"]
        self.assert_unknown(self.classify())
        self.scope["observer"] = self.local["actor"]
        self.assert_unknown(self.classify())

    def test_wrong_cleanup_sequence(self):
        for seq in (3, 4, 6, False):
            with self.subTest(seq=seq):
                self.obs["read_seq"] = seq
                self.obs["after_action_seq"] = 3 if seq == 6 else 4
                self.assert_unknown(self.classify())

    def test_missing_extra_or_alias_resource(self):
        original = deepcopy(self.obs["items"])
        del self.obs["items"]["pipe.slot"]
        self.assert_unknown(self.classify())
        self.obs["items"]["other.slot"] = "absent"
        self.assert_unknown(self.classify())
        self.obs["items"] = original
        self.scope["resources"].append("pipe.slot")
        self.assert_unknown(self.classify())

    def test_pinned_digest_without_original_bytes(self):
        pin = hashlib.sha256(json.dumps(self.obs).encode()).hexdigest()
        self.assert_unknown(classify_cleanup(self.scope, self.local, None, pin))
        self.assert_unknown(self.classify(pin="0" * 64))

    def test_duplicate_json_fields_never_accepted(self):
        raw = json.dumps(self.obs).replace('"pipe.slot": "absent"',
                     '"pipe.slot": "absent", "pipe.slot": "present"').encode()
        self.assert_unknown(self.classify(raw))

    def test_invalid_or_oversized_raw_readback(self):
        for raw in (b"", b"\xff", b" " * 16385, b"null"):
            with self.subTest(size=len(raw)):
                self.assert_unknown(self.classify(raw))

    def test_local_status_not_coerced(self):
        for status in (True, [], "not_created"):
            with self.subTest(status=status):
                self.local["items"]["pipe.slot"] = status
                self.assert_unknown(self.classify())


if __name__ == "__main__":
    unittest.main()
