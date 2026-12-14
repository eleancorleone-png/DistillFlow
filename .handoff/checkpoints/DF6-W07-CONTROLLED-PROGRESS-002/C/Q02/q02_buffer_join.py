"""Q02-D2: synthetic contiguous raw-buffer bridge; not an ETL decoder."""
from hashlib import sha256
import json

def bridge(inspect, commitment, manifest, pin, sealed, readback, layout, seal_digest, read_digest):
    base=inspect(manifest,pin,sealed,readback)
    if base["reason"]!="CONSISTENT_BYTES_ONLY":
        return base
    m=json.loads(manifest)
    context=dict(attempt=m["attempt"],generation=m["generation"],
                 original_sha256=m["payload"],intent_sha256=sha256(pin).hexdigest())
    if type(layout) is not list or not 1<=len(layout)<=256:
        return dict(base,reason="LAYOUT")
    rows=[]; pos=0
    for i,desc in enumerate(layout):
        if type(desc) is not tuple or len(desc)!=5 or any(type(x) is not int for x in desc):
            return dict(base,reason="LAYOUT")
        start,size,qpc,header,filled=desc
        if start!=pos or not 1<=header<=filled<=size<=len(sealed)-pos or not 0<=qpc<2**64:
            return dict(base,reason="EXTENT")
        rows.append(("buffer",i,qpc,header,filled,sealed[pos:pos+size]))
        pos+=size
    if pos!=len(sealed):
        return dict(base,reason="COVERAGE")
    digest=commitment(context,rows)
    if type(seal_digest) is not str or digest != seal_digest:
        return dict(base,reason="STREAM")
    # This bridge compares both digests even on the initial seal-side pass.
    # Report a divergent read commitment, not the side of the current layout.
    if type(read_digest) is not str or digest != read_digest:
        return dict(base,reason="STREAM",side="READBACK")
    return dict(base,reason="SYNTHETIC_BUFFER_JOIN_ONLY",stream=digest,count=len(rows))
