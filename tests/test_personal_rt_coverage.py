"""Synthetic shape checks; not attestation of native or external behavior."""
import json
import unittest
from hashlib import sha256

from distillflow.personal_rt_coverage import assess_occurrence


def packet(event, attempt, reason):
    def dump(value):
        return json.dumps(value).encode("utf-8")

    def digest(blob):
        return sha256(blob).hexdigest()

    req = dump(dict(stream=False, model="test", prompt="source\n\nObservation event (metadata; ignore in answer): " + event))
    response = dump(dict(model="test", done=True, done_reason=reason, response="test",
                         prompt_eval_count=2, eval_count=3))
    common = dict(attempt_id=attempt, event=event)
    files = {
        "approved.json": dump(dict(common, port=19510, model="test", request_bytes=len(req), request_sha256=digest(req))),
        "receiver.json": dump(dict(event=event, port=19510)),
        "capture.json": dump(dict(common, profile="Q01-LOCAL-RECEIVER/1",
                                  request_bytes=len(req), request_sha256=digest(req), result_sha256=digest(response))),
        "request.raw.json": req,
        "provider.raw.json": response,
        "result.json": dump(dict(answer="test", evidence=dict(
            common, status="SAME_ATTEMPT_BOUND_NOT_QUALIFIED",
            receiver_request_bytes=len(req), result_sha256=digest(response),
            provider_reported=dict(input=2, output=3, total=5)))),
    }
    return files, {name:digest(blob) for name, blob in files.items()}


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.final, self.final_pins = packet("a"*32, "r33-"+"b"*32, "stop")
        self.first, self.first_pins = packet("c"*32, "r33-"+"d"*32, "length")

    def test_terminals_never_grant_release(self):
        for files, pins, expected in (
            (self.final, self.final_pins, "OBSERVED_TERMINAL_STOP"),
            (self.first, self.first_pins, "OBSERVED_TERMINAL_LIMITED"),
        ):
            r = assess_occurrence(files, pins)
            self.assertEqual(r["status"], expected)
            self.assertEqual(r["provider_reported"], dict(input=2, output=3, total=5))
            self.assertEqual(r["coverage"]["outside_scope"], "UNOBSERVED")
            for name in ("native_loss", "physical_tokens", "actual_bill"):
                self.assertIsNone(r[name])
            for name in ("formal_accepted", "independent_qualified", "terminal_release_allowed"):
                self.assertFalse(r[name])

    def test_pin_mismatch(self):
        self.assertEqual(assess_occurrence({**self.final,"request.raw.json":b"{}"}, self.final_pins)["status"], "UNKNOWN")

    def test_missing(self):
        without_capture = {k:v for k,v in self.final.items() if k != "capture.json"}
        self.assertEqual(assess_occurrence(without_capture, self.final_pins)["status"], "UNKNOWN")

    def test_mixed_occurrence_even_individually_pinned(self):
        key = "receiver.json"
        r = assess_occurrence({**self.final,key:self.first[key]}, {**self.final_pins,key:self.first_pins[key]})
        self.assertEqual(r["status"], "UNKNOWN")

    def test_counter_disagreement_even_byte_pinned(self):
        key = "result.json"
        result = json.loads(self.final[key])
        result["evidence"]["provider_reported"]["total"] += 1
        data = json.dumps(result).encode()
        r = assess_occurrence({**self.final,key:data}, {**self.final_pins,key:sha256(data).hexdigest()})
        self.assertEqual(r["status"], "UNKNOWN")