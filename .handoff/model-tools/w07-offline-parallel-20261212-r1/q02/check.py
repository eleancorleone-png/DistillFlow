"""Run: python3 -B check.py [original-dry-receipt.json]"""
import sys
import json
from q02_intake import FIELDS, DRY, inspect, digest

body = b"synthetic; not ETL"
refs = {k: digest(k.encode()) for k in FIELDS}
refs.update(schema="Q02.sealed_refs.v1", payload=digest(body))
def wire(**patch):
    return json.dumps({**refs, **patch}, sort_keys=True, separators=(",", ":")).encode()

count = 0
def check(reason, m=wire(), p=wire(), a=body, b=body):
    global count
    out = inspect(m, p, a, b)
    if out != dict(reason=reason, gate="HOLD_NOT_ARMABLE", authenticated=False,
                   accepted=False, retry=False, arm=False, stopEffect="UNVERIFIED"):
        raise AssertionError((reason, out))
    count += 1

check("CONSISTENT_BYTES_ONLY")
for k in FIELDS:
    check("PIN_MISMATCH", wire(**{k: "a"*64}))
    for value in (None, True, "0"*64, "z"*64):
        check("SCHEMA", wire(**{k: value}))
for k, j in (("producer","custodian"), ("producer","observer"), ("custodian","observer")):
    x = wire(**{k:refs[j]})
    check("ROLE_ALIAS", x, x)
check("SCHEMA", wire(schema="Q03.sealed_refs.v1"))
check("SCHEMA", wire(stopEffect="STOPPED"))
check("NONCANONICAL", wire()+b" ")
check("NONCANONICAL", b'{"schema":"other",'+wire()[1:])
for k, v in (("m","MANIFEST_SIZE"), ("p","PIN_SIZE")):
    for b in (None,b"",b" "*16385):
        check(v,**{k:b})
    check("PARSE",**{k:b"[bad"})
for a,b in ((b"",b""),(None,body),(body,bytearray(body))):
    check("NO_BYTES", a=a, b=b)
for a,b in ((body,body[:-1]), (body+b"!",body), (b"x",b"x")):
    check("BYTE_MISMATCH", a=a,b=b)
limit = b"x" * 2097152
extra = limit + b"x"
pinned = wire(payload=digest(limit))
check("CONSISTENT_BYTES_ONLY", pinned, pinned, limit, limit)
check("BYTE_LIMIT", pinned, pinned, extra, limit)
check("BYTE_LIMIT", pinned, pinned, limit, extra)
over = wire(payload=digest(extra))
check("BYTE_LIMIT", over, over, extra, extra)
print("synthetic", count)
if len(sys.argv) == 2:
    with open(sys.argv[1],"rb") as f:
        dry = f.read(16385)
    if digest(dry) != DRY:
        raise AssertionError("original bytes do not match")
    check("ARCHIVED_DRY_ONLY",dry)
    wrapped = wire(payload=DRY)
    check("ARCHIVED_DRY_ONLY",wrapped,wrapped,dry,dry)
    print("archive 1; synthetic wrapper 1; total", count)
