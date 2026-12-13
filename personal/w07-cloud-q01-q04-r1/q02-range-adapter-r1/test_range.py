"""Run in trusted script directory: python -B test_range.py <archive-root>."""
from pathlib import Path
import sys,json
from hashlib import sha256
from range_adapter import *

def expect(x,label):
    if not x: raise AssertionError(label)

def main(root):
    receipt=(root/"personal/w07-cloud-q01-q04-r1/q02-held-etl-receipt-r1.json").read_bytes()
    workflow=(root/".github/workflows/df-personal-q02-custody-r1.yml").read_bytes()
    result=archive(receipt,workflow)
    expect(result["returned_interval"]==[3072,4096] and result["observed_bytes"]==1024 and
           result["unreturned_requested_bytes"]==7168 and result["qualified_bytes"] is None,"actual")
    n=0
    for a,b in ((workflow,receipt),(receipt+b"\n",workflow),(receipt,workflow[:-1]),
                (receipt.replace(b"49149590512",b"49149111385"),workflow)):
        try: archive(a,b)
        except ValueError: n+=1
        else: raise AssertionError("bad pin admitted")
    test_source=b"".join(bytes((13*i+j)%256 for i in range(256)) for j in range(16))
    read=test_source[3072:]
    expect([i for i in range(3073) if test_source[i:i+1024]==read]==[3072],"unique slice")
    etl=b"OPAQUE-SYNTHETIC-OBJECT-NOT-ETL"
    p=LabPin(b"a"*16,5,b"p"*16,b"n"*16,b"v"*8+b"i"*16,b"v"*8+b"e"*16,
             123,456,sha256(etl).digest(),len(etl))
    sample=p.nonce+p.input_id+b"".join(i.to_bytes(4,"little") for i in (4096,3072,8192,1024))+sha256(read).digest()
    e=LabEvent(p.attempt,5,p.provider,123,456,1,1,sample)
    args=dict(pin=p,event=e,input_id=p.input_id,etl_id=p.etl_id,source=test_source,
              data=read,sealed=etl,reread=etl)
    x=lab(**args)
    expect(x["fixture_match"] is True and all(x[k]==v for k,v in HOLD.items()),"lab")
    counter={}
    def reject(kind,**change):
        x=lab(**{**args,**change})
        expect(x["fixture_match"] is False and all(x[k]==v for k,v in HOLD.items())
               and "observed_bytes" not in x,kind)
        counter[kind]=counter.get(kind,0)+1
    for i,b in enumerate(sample):
        reject("marker_byte",event=e._replace(payload=sample[:i]+bytes([b^1])+sample[i+1:]))
    for i in range(88):
        reject("marker_truncated",event=e._replace(payload=sample[:i]))
    reject("marker_extra",event=e._replace(payload=sample+b"\0"))
    for k,b in (("attempt",b"x"*16),("generation",6),("provider",b"u"*16),("pid",555),
                ("tid",789),("version",0),("event_id",15),("version",True),("generation",False)):
        reject("event_header",event=e._replace(**{k:b}))
    for k,b in (("input_id",p.etl_id),("etl_id",p.input_id),("input_id",b"v"*8+b"t"*16),
                ("etl_id",b"v"*8+b"t"*16),("source",test_source[:4095]),("source",b"\x01"+test_source[1:]),
                ("data",test_source[0:1024]),("data",read[:-1]),("data",read+b"\0"),("data",bytes(8192)),
                ("data",etl),("sealed",etl[::-1]),("reread",etl[::-1]),("reread",b"")):
        reject("range_or_object",**{k:b})
    reject("opaque_same_changed",sealed=etl[::-1],reread=etl[::-1])
    reject("alias",pin=p._replace(etl_id=p.input_id),etl_id=p.input_id)
    reject("seal_size",pin=p._replace(etl_size=2**21+1))
    reject("zero_identity",pin=p._replace(etl_id=bytes(24)),etl_id=bytes(24))
    print(json.dumps(dict(result,archive_negative_controls=n,synthetic_sidecar_positive=1,
        synthetic_negative_controls=counter,synthetic_negative_total=sum(counter.values()),
        archive_receipt_sha256=RECEIPT,archive_workflow_sha256=WORKFLOW,
        synthetic_fixture_unique_offset=3072,host="offline_no_native_reexecution"),indent=2))

if __name__=="__main__": main(Path(sys.argv[1]))
