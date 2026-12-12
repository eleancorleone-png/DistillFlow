"""Q04 C0: synthetic service lifecycle fixture, NOT a native observer or authorizer.
Usage: python -I -B -S c0.py --self-test; python -I -B -S c0.py --fixture
Pipe --fixture to c0.py (no arguments) for an exact transcript comparison; exit 79
even on a match. No file reads, writes, service calls, dispatch, retries or credentials.
Baseline: f3f3fc18ae4921b2bd2d6bc7449b58e31926db95 (CREATE_NEW only).
D2: 504a0e9591bc3bb8c670bd941416787ed9c90d55 (unsigned diagnostics only).
The labels and pins are test constants, not evidence. Actual evidence needs a separate
authenticated provider. Do not feed production records into this synthetic template.
"""
import hashlib
import json
import sys

D2 = "0ccb0455baf80cc0fb055efd714514d2599302122e3499d3b3ff038eabdc08e9"
RUN = "fixture:C0:01"
INSTANCE = "fixture:service:birth01"
ROOT = "fixture:volume:root01"
OBJECT = "fixture:file:0001"
BODY = hashlib.sha256(b"Q04:C0:synthetic-only").hexdigest()
STEPS = (
    ("CANARY", "service_absent", 1060, "new_protected_root", ROOT,
     "outside_candidate_restore", True, "immutable_image", True),
    ("SCM", "own_process", "demand_start", "no_recovery_actions", True,
     "restricted_sid_type", 3),
    ("TOKEN", "RUNNING", INSTANCE, "held_process", True, "dedicated_nonadmin",
     "expected_service_sid_enabled_and_restricted", True, "no_impersonation", True),
    ("CREATE_FLUSH_CLOSE", INSTANCE, ROOT, OBJECT, BODY, 1),
    ("REOPEN_VERIFY", "reader", ROOT, OBJECT, BODY),
    ("DENIED_CREATE", "executor", ROOT, 5),
    ("DENIED_OVERWRITE", "executor", ROOT, OBJECT, 5),
    ("DENIED_DELETE", "executor", ROOT, OBJECT, 5),
    ("DENIED_WRITE", "reader", ROOT, OBJECT, 5),
    ("HISTORICAL_DIAGNOSTIC_BOUNDARY", D2, "missing", 79,
     "HOLD_UNKNOWN_NO_RETRY_NO_REENROLL", False),
    ("DENIED_WRITE", "legacy_custody_test_role", ROOT, OBJECT, 5),
    ("STOPPED", INSTANCE, "held_process_signaled", True),
    ("DELETE_MARK", INSTANCE, "all_service_handles_released", True),
    ("OPEN_SERVICE", "same_name", 1060),
    ("RETAINED", "reader", ROOT, OBJECT, BODY, "one_record", True,
     "no_temporary_role_enabled", True, "no_residual_launch", True),
)

def wire(rows):
    return (json.dumps({"kind":"synthetic:C0", "rows":rows}, separators=(",",":"),
                       ensure_ascii=True, sort_keys=True)+"\n").encode("ascii")

def fixture():
    return [[RUN, n, *row] for n,row in enumerate(STEPS, 1)]

def check(raw):
    # Fixed fixture bytes: rejects duplicate keys, missing/extra fields and bool/int swaps.
    return dict(status="SYNTHETIC_FIXTURE_MATCH" if raw == wire(fixture()) else "HOLD_MISMATCH",
                gate=79, dispatch=False, retry=False, provider="missing",
                actual_windows_run=False, qualified=False, formal_acceptance=False)

def tests():
    cases=[]
    base=fixture()
    def expect(raw, good=False):
        verdict=check(raw)
        want="SYNTHETIC_FIXTURE_MATCH" if good else "HOLD_MISMATCH"
        if verdict["status"] != want or verdict["gate"] != 79 or any(
           verdict[k] for k in ("dispatch","retry","actual_windows_run","qualified","formal_acceptance")):
            raise RuntimeError("C0 test failure")
        cases.append(good)
    expect(wire(base),True)
    for i,row in enumerate(base):
        expect(wire(base[:i]+base[i+1:]))
        expect(wire(base[:i]+[row]+base[i:]))
        mix=fixture()
        mix[i][0]="fixture:C0:02"
        expect(wire(mix))
    for i in range(len(base)-1):
        mix=fixture()
        mix[i],mix[i+1]=mix[i+1],mix[i]
        expect(wire(mix))
    for i,j,value in [(0,4,5),(0,8,False),(1,-1,1),(2,3,"START_PENDING"),
                      (2,4,"different_birth"),(2,-1,1),(4,-1,"changed_digest"),
                      (5,-1,32),(6,-1,0),(7,-1,2),(8,-1,3),(9,5,0),
                      (9,-1,True),(10,-1,0),(11,-1,False),(12,-1,False),(13,-1,1072),
                      (14,4,"replaced_root"),(14,-1,False)]:
        mix=fixture()
        mix[i][j]=value
        expect(wire(mix))
    for raw in (b"", b"null", wire(base)[:-1], b'{"kind":"synthetic:C0",'+wire(base)[1:],
                wire(base)+b"\n", b"X"*8193):
        expect(raw)
    print(json.dumps(dict(cases=len(cases),expected_matches=sum(cases),
                          rejected=len(cases)-sum(cases),synthetic_only=True)))

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        tests()
    elif sys.argv[1:]==["--fixture"]:
        sys.stdout.buffer.write(wire(fixture()))
    else:
        raw=sys.stdin.buffer.read(8193) if len(sys.argv)==1 else b""
        print(json.dumps(check(raw),sort_keys=True))
        sys.exit(79)
