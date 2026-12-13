"""Run: python -BS test_readiness.py TRANSFER_JSON SCHEMA_JSON CUSTODY_JSON"""
import copy,json,sys
from hashlib import sha256
from pathlib import Path
import readiness as r

def main():
    r.need(len(sys.argv)==4)
    for run,path in zip(r.BASIS,sys.argv[1:]):
        with open(path,"rb") as f: b=f.read(8193)
        r.need(len(b)<=8192 and sha256(b).hexdigest()==r.BASIS[run])
        prev=json.loads(b)["receipt"]
        r.need(prev["run"]==run and prev["os"]=="10.0.26100.0" and
               prev["code"]==0 and prev["qualified"] is False)
    script=Path(__file__).with_name("readiness.py").read_bytes()
    program=sha256(script).hexdigest()
    r.need(program=="ae22599140a3cb1897cbf7c203db90954cf7cd69392152d6fafc500bbf5b61bc")
    attempt="0123456789abcdef"*2
    obj=dict(schema="DF-Q02-CAPS-1",domain="hosted_r1",attempt=attempt,program_sha256=program,
             basis=dict(r.BASIS),surface=dict(version_log=[10,0,26100],process_machine=0,
             native_machine=0x8664,pointer_bytes=8,exports={x:"present" for x in r.API}))
    counts={}
    def test(o,expected="invalid_or_unavailable",domain="hosted_r1"):
        b=o if type(o) is bytes else r.wire(o)
        x=r.compare(b,domain,attempt,program)
        r.need(x["comparison"]==expected and all(x[k]==v for k,v in r.HOLD.items()))
        counts[expected]=counts.get(expected,0)+1
    test(obj,"fixed_exports_only")
    future=dict(obj,domain="future_owner_readonly_r1")
    test(future)
    test(future,"fixed_exports_only","future_owner_readonly_r1")
    test(obj,domain="future_owner_readonly_r1")
    for k,v in (("attempt","f"*32),("program_sha256","e"*64),("basis",{}),
                ("schema","DF-Q02-CAPS-2"),("allow_capture",True),("source_proven",True)):
        test({**obj,k:v})
    raw=r.wire(obj)
    for bad in (raw+b" ",b'{\"schema\":\"DF-Q02-CAPS-1\",'+raw[1:],raw[:-1],b"",b"x"*4097,b"\xff"):
        test(bad)
    for k,v,reason in (("pointer_bytes",4,"different_abi"),("native_machine",0xaa64,"different_abi"),
                       ("process_machine",0x14c,"different_abi"),("version_log",[10,0,22631],"recheck_build"),
                       ("version_log",[10,False,26100],None),("pointer_bytes",8.0,None),
                       ("process_machine",False,None),("native_machine",-1,None),("native_machine",65536,None)):
        d=copy.deepcopy(obj); d["surface"][k]=v
        test(d,reason or "invalid_or_unavailable")
    for name in sorted(r.API):
        d=copy.deepcopy(obj); del d["surface"]["exports"][name]
        test(d)
        d["surface"]["exports"][name]="export_unavailable"
        test(d,"missing_exports")
    for dll,names in r.TARGETS.items():
        d=copy.deepcopy(obj)
        for n in names: d["surface"]["exports"][dll+"!"+n]="dll_unavailable"
        test(d,"missing_exports")
        if len(names)>1:
            d["surface"]["exports"][dll+"!"+names[0]]="present"
            test(d)
    if sys.platform!="win32":
        try: r.surface()
        except ValueError: counts["non_windows_refused"]=1
        else: raise AssertionError("non-Windows")
    print(json.dumps(dict(r.HOLD,basis=r.BASIS,prior_receipts_rehashed=3,synthetic_counts=counts,
             tests=sum(counts.values()),program_sha256=program,native_run_in_this_test=False),indent=2))

if __name__=="__main__": main()
