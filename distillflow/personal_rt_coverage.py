"""Assess one archived Personal application exchange; never attest native RT."""
import hashlib
import json
import re

_FILES = ("approved.json", "receiver.json", "capture.json", "request.raw.json",
          "provider.raw.json", "result.json")
_MAX = 1_048_576


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid(_):
    raise ValueError("non-finite JSON value")


def _read(blob):
    value = json.loads(blob.decode("utf-8"), object_pairs_hook=_unique,
                       parse_constant=_invalid)
    if type(value) is not dict:
        raise ValueError("expected object")
    return value


def _integer(value):
    return type(value) is int and value >= 0


def _digest(blob):
    return hashlib.sha256(blob).hexdigest()


def assess_occurrence(files, expected_sha256):
    """Compare captured byte artifacts with an externally retained SHA-256 pin map.

    Only reports coverage of supplied application evidence for one occurrence.
    Pins supplied by the caller do not establish observer/authority qualification.
    The output is diagnostic and cannot grant admission or authorize a retry.
    """
    out = dict(scope="ONE_ARCHIVED_NONSTREAMING_APPLICATION_OCCURRENCE",
               status="UNKNOWN", excluded=["NATIVE_ETW", "OUTSIDE_OCCURRENCE"],
               formal_accepted=False, independent_qualified=False,
               terminal_release_allowed=False,
               native_loss=None, physical_tokens=None, actual_bill=None,
               coverage=None, provider_reported=None)
    try:
        if set(files) != set(_FILES) or set(expected_sha256) != set(_FILES):
            raise ValueError("required artifact set")
        for name in _FILES:
            b, pin = files[name], expected_sha256[name]
            if (type(b) is not bytes or not 0 < len(b) <= _MAX
                    or type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin)
                    or _digest(b) != pin):
                raise ValueError("artifact pin")
        a, receiver, cap, req, response, result = (_read(files[n]) for n in _FILES)
        proof = result["evidence"]
        event, attempt = a["event"], a["attempt_id"]
        raw_request, raw_response = files["request.raw.json"], files["provider.raw.json"]
        body_sha, result_sha = _digest(raw_request), _digest(raw_response)
        if (not re.fullmatch("[0-9a-f]{32}", event)
                or not re.fullmatch("r33-[0-9a-f]{32}", attempt)
                or not event == receiver["event"] == cap["event"] == proof["event"]
                or not attempt == cap["attempt_id"] == proof["attempt_id"]
                or not _integer(a["port"]) or not _integer(receiver["port"])
                or not 1 <= a["port"] <= 65535 or a["port"] != receiver["port"]
                or cap["profile"] != "Q01-LOCAL-RECEIVER/1"
                or not all(_integer(n) and n == len(raw_request) for n in
                           (a["request_bytes"], cap["request_bytes"], proof["receiver_request_bytes"]))
                or not body_sha == a["request_sha256"] == cap["request_sha256"]
                or not result_sha == cap["result_sha256"] == proof["result_sha256"]
                or req["stream"] is not False
                or not req["prompt"].endswith("\n\nObservation event (metadata; ignore in answer): " + event)
                or not req["model"] == response["model"] == a["model"]
                or response["done"] is not True or response["done_reason"] not in ("stop", "length")
                or type(response["response"]) is not str or response["response"] != result["answer"]
                or proof["status"] != "SAME_ATTEMPT_BOUND_NOT_QUALIFIED"):
            raise ValueError("occurrence binding")
        inp, output = response["prompt_eval_count"], response["eval_count"]
        usage = proof["provider_reported"]
        if (not all(_integer(x) for x in (inp, output, usage["input"], usage["output"], usage["total"]))
                or (inp, output, inp + output) != (usage["input"], usage["output"], usage["total"])):
            raise ValueError("provider counters")
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return out
    limited = response["done_reason"] == "length"
    out.update(status="OBSERVED_TERMINAL_LIMITED" if limited else "OBSERVED_TERMINAL_STOP",
               occurrence=dict(event=event, attempt_id=attempt),
               coverage=dict(request_bytes=len(raw_request), response_bytes=len(raw_response),
                             outside_scope="UNOBSERVED"),
               provider_reported=dict(input=inp, output=output, total=inp + output))
    return out