from q02_buffer_join import bridge
from q02_intake import inspect,digest,FIELDS
from stream_r1 import commitment
import json
def packet(b):
    m={k:digest(k.encode()) for k in FIELDS}
    m.update(schema="Q02.sealed_refs.v1",payload=digest(b))
    return json.dumps(m,sort_keys=True,separators=(",",":")).encode()
def case(n):
    data=b"abcX"*n
    pin=packet(data); m=json.loads(pin)
    t=2**53+213
    layout=[(4*i,4,t-i,1,3) for i in range(n)]
    ctx=dict(attempt=m["attempt"],generation=m["generation"],original_sha256=digest(data),intent_sha256=digest(pin))
    expected=commitment(ctx,[("buffer",i,t-i,1,3,b"abcX") for i in range(n)])
    def go(l=layout,p=pin,b=data,r=data,e=expected):
        out=bridge(inspect,commitment,p,p,b,r,l,e,e)
        if out["arm"] or out["authenticated"] or out["accepted"] or out["retry"]: raise AssertionError(out)
        return out["reason"]
    changed=data[:-1]+b"Y"
    results=[go(),go(l=[(1,4,t,1,3)]+layout[1:]),go(l=layout[:-1]),
             go(p=packet(changed),b=changed,r=changed),go(l=[(0,4,t-1,1,3)]+layout[1:])]
    if results!=["SYNTHETIC_BUFFER_JOIN_ONLY","EXTENT","COVERAGE" if n>1 else "LAYOUT","STREAM","STREAM"]:
        raise AssertionError(results)
    return results,expected
print(json.dumps({n:case(n) for n in (1,2,256)}))
