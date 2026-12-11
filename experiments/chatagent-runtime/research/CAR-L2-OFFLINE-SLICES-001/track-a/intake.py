"""CAR A intake: structural/synthetic checks only. Reads stdin, never writes."""
import hashlib
import json
import sys

LIMIT = 32768
VERSION = "car-a-intake-fixture-v1"
CASES = {"android": ("android_app", "fixture-android-session", 7),
         "web": ("ordinary_web", "fixture-web-session", 13)}
ORIGIN = {"android_app": "fixture-observer-android",
          "ordinary_web": "fixture-observer-web"}
ADAPTER = "fixture-adapter-log"
READBACK = "fixture-readback-log"
BINDING = ("attempt_id", "task_id", "challenge", "surface", "session_id")
TRANSFER = ("claim_synthetic_task", "run_fixed_test", "submit_verifiable_receipt")

class Reject(ValueError):
    pass

def insist(predicate, reason):
    if not predicate:
        raise Reject(reason)

def pairs(items):
    obj = {}
    for k, v in items:
        insist(k not in obj, "DUPLICATE_KEY")
        obj[k] = v
    return obj

def no_number(_):
    raise Reject("NON_INTEGER_NUMBER")

def parse(raw):
    insist(type(raw) is bytes and len(raw) <= LIMIT, "INPUT_LIMIT")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=no_number, parse_float=no_number)
    except Reject:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise Reject("INVALID_JSON") from exc

def shape(obj, *fields):
    insist(type(obj) is dict and set(obj) == set(fields), "INVALID_SHAPE")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def fixture(case):
    surface, session, n = CASES[case]
    binding = dict(attempt_id="fixture-attempt-" + case, task_id="fixture-task-" + case,
                   challenge=digest(("fixture-challenge-" + case).encode("ascii")),
                   surface=surface, session_id=session)
    return binding, n

def same_binding(actual, expected):
    shape(actual, *BINDING)
    insist(all(type(actual[k]) is str and actual[k] == expected[k] for k in BINDING),
            "WRONG_BINDING")

def field(src, expected):
    insist(type(src) is str and src == expected, "WRONG_FIXTURE_SOURCE")

def evidence_seq(event, expected):
    insist(type(event) is int and event == expected, "WRONG_SEQUENCE")

def assess(case, raw):
    report = {"scope": "synthetic_structure_only", "live_acceptance": False,
              "provenance_verified": False, "production_authorized": False}
    try:
        insist(type(case) is str and case in CASES, "UNKNOWN_FIXTURE")
        expected, n = fixture(case)
        data = parse(raw)
        shape(data, "schema", "mode", "events", "readback")
        insist(data["schema"] == VERSION and data["mode"] == "synthetic_fixture",
               "FIXTURE_ONLY")
        events = data["events"]
        insist(type(events) is list, "INVALID_SHAPE")
        if any(type(e) is dict and e.get("kind") in (
                "permission_prompt", "manual_relay", "session_switch", "second_start")
               for e in events):
            raise Reject("HOLD_UI_ACTION")
        insist(len(events) == 5, "MISSING_OR_EXTRA_EVENT")
        result = n * n + 1
        payload = {"binding": expected, "result": result}
        receipt = digest(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii"))
        fields = ("seq", "kind", "source", "binding")
        start, claim, run, submit, terminal = events
        for idx, (event, kind, source, extra) in enumerate((
                (start, "start", ORIGIN[expected["surface"]], ("mode",)),
                (claim, TRANSFER[0], ADAPTER, ("input",)),
                (run, TRANSFER[1], ADAPTER, ("input", "result")),
                (submit, TRANSFER[2], ADAPTER, ("result", "receipt_sha256")),
                (terminal, "terminal", ORIGIN[expected["surface"]], ("receipt_sha256",)),
        ), 1):
            insist(type(event) is dict and event.get("kind") == kind, "WRONG_TOOL_ORDER")
            shape(event, *fields, *extra)
            evidence_seq(event["seq"], idx)
            field(event["source"], source)
            same_binding(event["binding"], expected)
        insist(start["mode"] == "ordinary_chat", "WRONG_CHAT_MODE")
        for entry, key, value in ((claim, "input", n), (run, "input", n),
                                  (run, "result", result), (submit, "result", result)):
            insist(type(entry[key]) is int and entry[key] == value, "FIXED_ORACLE_MISMATCH")
        for entry in (submit, terminal):
            insist(entry["receipt_sha256"] == receipt, "RECEIPT_MISMATCH")
        readback = data["readback"]
        shape(readback, "source", "seq", "rows")
        field(readback["source"], READBACK)
        evidence_seq(readback["seq"], 6)
        rows = readback["rows"]
        insist(type(rows) is list, "INVALID_SHAPE")
        insist(bool(rows), "HOLD_UNKNOWN")
        insist(len(rows) == 1, "DUPLICATE_OR_AMBIGUOUS_ROW")
        row = rows[0]
        shape(row, "binding", "result", "receipt_sha256")
        same_binding(row["binding"], expected)
        insist(type(row["result"]) is int and row["result"] == result
               and row["receipt_sha256"] == receipt, "READBACK_MISMATCH")
        return dict(report, status="SYNTHETIC_MATCH", fixture=case, receipt_sha256=receipt)
    except Reject as exc:
        return dict(report, status="NO_MATCH", reason=str(exc))

def main():
    report = assess(sys.argv[1] if len(sys.argv) == 2 else None,
                    sys.stdin.buffer.read(LIMIT + 1))
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "SYNTHETIC_MATCH" else 2

if __name__ == "__main__":
    sys.exit(main())
