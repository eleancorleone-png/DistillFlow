import hashlib
import json
import unittest

from distillflow.verify import review_retained_q04_terminal


def join_retained(scope, launcher_raw, launcher_pin, captured_raw, observer_raw, observer_pin):
    result = review_retained_q04_terminal(scope=scope, launcher_raw=launcher_raw,
        launcher_pin=launcher_pin, captured_raw=captured_raw,
        observer_raw=observer_raw, observer_pin=observer_pin)
    for key in ('authorized', 'retry', 'qualified', 'accepted', 'physical_measurement'):
        assert result.pop(key) is False
    assert result.pop('legacy_history') == 'NOT_REVIEWED_UNCHANGED'
    return result


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(record):
    return json.dumps(record, sort_keys=True).encode("utf-8")


class RetainedReceiptTests(unittest.TestCase):
    def setUp(self):
        self.scope = {"attempt": "a" * 64, "actor": "launcher",
                      "observer": "reader",
                      "images": {"server": "b" * 64, "client": "c" * 64}}
        self.outputs = {"server": b"synthetic server", "client": b"synthetic client"}
        self.launch = {"attempt": self.scope["attempt"], "actor": "launcher",
                       "terminal_seq": 8, "roles": {}}
        for role, obj in (("server", "d"), ("client", "e")):
            self.launch["roles"][role] = {
                "image_sha256": self.scope["images"][role],
                "terminal": "held_process_signaled", "held_object": obj * 64,
                "query": "direct_sampled_match", "exit_code": 0,
                "stdout_terminal": "eof_confirmed", "stdout_sha256": digest(self.outputs[role]),
            }
        self.read = {"attempt": self.scope["attempt"], "observer": "reader",
                     "terminal_seq": 8, "read_seq": 9}

    def join(self, bad_pin=False, omit_readback=False, corrupt_join=False):
        launch = encode(self.launch)
        observed = dict(self.read, launcher_sha256=digest(launch),
                        stdout={k: v["stdout_sha256"] for k, v in self.launch["roles"].items()})
        if corrupt_join:
            observed["launcher_sha256"] = "0" * 64
        read = encode(observed)
        return join_retained(self.scope, launch, "0" * 64 if bad_pin else digest(launch),
                             self.outputs, None if omit_readback else read, digest(read))

    def assert_hold(self, result):
        self.assertEqual(result, {"status": "hold", "retained_terminal_evidence_bound": False,
                                  "direct_query_matches_bound": 0})

    def test_join_distinct_held_roles_and_originals(self):
        result = self.join()
        self.assertTrue(result["retained_terminal_evidence_bound"])
        self.assertEqual(result["direct_query_matches_bound"], 2)
        self.assertEqual(set(result), {"status", "retained_terminal_evidence_bound",
                                       "direct_query_matches_bound"})

    def test_one_suspended_empty_and_other_proven_absent_preservable_not_dual(self):
        self.outputs["server"] = b""
        self.launch["roles"]["server"]["stdout_sha256"] = digest(b"")
        self.outputs["client"] = None
        self.launch["roles"]["client"].update(
            terminal="never_started_proven", held_object=None, query="not_applicable",
            exit_code=None, stdout_terminal="not_applicable", stdout_sha256=None)
        result = self.join()
        self.assertTrue(result["retained_terminal_evidence_bound"])
        self.assertEqual(result["direct_query_matches_bound"], 1)

    def test_unverified_direct_query_does_not_erase_failed_retained_original(self):
        self.launch["roles"]["server"]["query"] = "unverified"
        self.launch["roles"]["server"]["exit_code"] = 74
        result = self.join()
        self.assertTrue(result["retained_terminal_evidence_bound"])
        self.assertEqual(result["direct_query_matches_bound"], 1)

    def test_direct_query_alone_never_implies_terminal(self):
        self.launch["roles"]["client"]["terminal"] = "unknown"
        self.assert_hold(self.join())

    def test_both_zero_codes_without_observer_do_not_pass(self):
        self.assert_hold(self.join(omit_readback=True))

    def test_digest_must_be_out_of_band_and_match(self):
        self.assert_hold(self.join(bad_pin=True))
        self.assert_hold(self.join(corrupt_join=True))

    def test_wrong_reader_or_actor_same_as_reader(self):
        self.read["observer"] = "launcher"
        self.assert_hold(self.join())
        self.scope["observer"] = "launcher"
        self.assert_hold(self.join())

    def test_wrong_attempt_or_stale_read(self):
        self.read["attempt"] = "f" * 64
        self.assert_hold(self.join())
        self.read["attempt"] = self.scope["attempt"]
        self.read["read_seq"] = self.launch["terminal_seq"]
        self.assert_hold(self.join())

    def test_swapped_images_or_duplicate_held_object(self):
        record = self.launch["roles"]["client"]
        record["image_sha256"] = self.scope["images"]["server"]
        self.assert_hold(self.join())
        record["image_sha256"] = self.scope["images"]["client"]
        record["held_object"] = self.launch["roles"]["server"]["held_object"]
        self.assert_hold(self.join())

    def test_missing_or_changed_role_original(self):
        original = self.outputs["server"]
        for raw in (None, original + b"\n", b""):
            with self.subTest(raw=raw):
                self.outputs["server"] = raw
                self.assert_hold(self.join())

    def test_bytes_without_confirmed_stream_terminal_do_not_pass(self):
        self.launch["roles"]["client"]["stdout_terminal"] = "unknown"
        self.assert_hold(self.join())

    def test_partial_or_duplicate_structured_records(self):
        self.launch["roles"]["server"]["exit_code"] = False
        self.assert_hold(self.join())
        self.launch["roles"]["server"]["exit_code"] = 0
        malformed = encode(self.launch).replace(b'"actor": "launcher",',
                                              b'"actor": "launcher", "actor": "launcher",')
        self.assert_hold(join_retained(self.scope, malformed, digest(malformed),
                                       self.outputs, b"{}", digest(b"{}")))


if __name__ == "__main__":
    unittest.main()
