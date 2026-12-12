import json
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import observer as o

def encode(x):
    return json.dumps(x).encode()

n=0
def check(data,reason):
    global n
    got=o.compare(data)
    assert got==dict(status="HOLD_UNKNOWN", reason=reason, authorized=False,
                     retry=False, dispatch=False, qualified=False,
                     native_calls=0, actual_readback=False),got
    n+=1

a=o.expected()
check(encode(a),"fixed_synthetic_interval_match_only")
check(encode(a[:2]),"missing_window")
check(encode(a[::-1]),"binding_or_order")
check(b'{"a":1,"a":2}',"malformed_or_duplicate")
check(b' '*16385,"size_or_type")
for i,row in enumerate(a):
    for k in row:
        if k=="checks": continue
        t=deepcopy(a)
        t[i][k]="different"
        check(encode(t),"binding_or_order")
        del t[i][k]
        check(encode(t),"row_shape")
    for k,v in row["checks"].items():
        t=deepcopy(a)
        c=t[i]["checks"]
        del c[k]
        check(encode(t),"checks_shape")
        if i==1:
            for val in [False,1,None]:
                c[k]=val
                check(encode(t),"continuity_unknown")
        else:
            c[k]=[False,v[1]]
            check(encode(t),"api_failed")
            c[k]=[True,not v[1]]
            check(encode(t),"read_denied" if v[1] else "mutation_allowed")
            c[k]=[1,v[1]]
            check(encode(t),"decision_shape")
print(n,"synthetic checks; never authorizes")
