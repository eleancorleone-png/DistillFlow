import json
import subprocess
import sys
from pathlib import Path
from custody_intake import compare, fixture, MAX_BYTES

base = Path(__file__).parent
pending = (base / "pending.json").read_bytes()
example = fixture()
names = tuple(example["refs"])
assert len(names) == 14
cases = []
def encode(body):
    return json.dumps(body).encode()

def add(data, reason):
    cases.append((data, reason))

add(pending, "pinned_pending_unbound")
assert set(compare(pending)["missing"]) == set(names)
add(encode(example), "synthetic_comparison_match_only")
for name in names:
    for action, reason in (
        ("remove", "incomplete_or_extra_ref"),
        ("null", "unbound_or_ambiguous_ref"),
        ("alias", "unbound_or_ambiguous_ref"),
        ("foreign", "ref_mismatch")):
        body = fixture()
        refs = body["refs"]
        if action == "remove":
            del refs[name]
        else:
            refs[name] = {"null":None, "alias":refs[names[(names.index(name)+1)%14]],
                          "foreign":"synthetic:"+"0"*64}[action]
        add(encode(body), reason)
for name in example.keys()-{"refs"}:
    add(encode(dict(example, **{name:"OTHER"})), "wrong_original_scope_or_attempt")
for name in ("activate","retry","dispatch","grant"):
    add(encode(dict(example, **{name:True})), "unsupported_or_drifted")
add(encode(example).replace(b'"refs": {', b'"refs": {"issuer.grant_ref":"x",'),
    "invalid_json_or_duplicate")
add(b'{"attempt":"x","attempt":"x"}', "invalid_json_or_duplicate")
add(pending.replace(b'"enabled": false', b'"enabled": true'), "unsupported_or_drifted")
add(pending + b" ", "unsupported_or_drifted")
add(b"x"*(MAX_BYTES+1), "invalid_input")
add(b"\xff", "invalid_json_or_duplicate")
add(b"[", "invalid_json_or_duplicate")
for raw, reason in cases:
    result = compare(raw)
    assert result["reason"] == reason, result
    assert all(result[k] is False for k in ("activate","dispatch","retry","authorized",
                                             "acceptance","readback_run"))
    assert result["native_calls"] == 0 and result["status"] == "HOLD_UNKNOWN"
    assert result["recovery"] == "original_authoritative_readback_only"
for raw, reason in cases[:2]:
    p = subprocess.run([sys.executable, "-I", "-B", str(base/"custody_intake.py")],
                        input=raw, capture_output=True, timeout=5)
    assert p.returncode == 79 and json.loads(p.stdout) == compare(raw) and not p.stderr
print(json.dumps({"cases":len(cases), "cli_checks":2, "status":"HOLD_UNKNOWN",
                  "pinned_unbound":14,"real_readback":False}))
