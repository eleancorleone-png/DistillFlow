"""Offline only. python -IBS test_handoff.py <sibling readiness dir> [archive via stdin]."""
from pathlib import Path
import sys,json,hashlib
p=Path(__file__).with_name("owner.py")
src=p.read_bytes()
ns={"__name__":"offline_test","__file__":str(p)}
exec(compile(src,"owner.py","exec"),ns)
d=Path(sys.argv[1])
program=ns["small"](d/"readiness.py")
archive=sys.stdin.buffer.read(8193) if len(sys.argv)==3 and sys.argv[2]=="-" else ns["small"](d/"windows-receipt.json")
r,cloud=ns["load"](program,archive)
wire=r["wire"]
t="01"*16
seen={}
def check(ok,k):
    if not ok: raise AssertionError(k)
    seen[k]=seen.get(k,0)+1
def rejects(fn,*args):
    try: fn(*args)
    except ValueError: check(True,"rejected")
    else: raise AssertionError("admitted")
for a,b in ((program+b"\n",archive),(program,archive+b" "),(archive,program)):
    rejects(ns["load"],a,b)
for pin in (ns["HOSTED"],"a"*31,"0"*32,"F"*32):
    rejects(ns["ticket"],pin)
for args in ([],["--trace",t],[ns["FLAG"],t,"path"],["--compare",ns["HOSTED"]]):
    rejects(ns["main"],args)
if sys.platform!="win32": rejects(ns["main"],[ns["FLAG"],t])
def inspect(raw): return ns["inspect"](r,cloud,t,raw)
arch=json.loads(archive)["receipt"]["manifest"].encode()
rejects(inspect,arch)
# Synthetic only. No real host data or native function call in these tests.
obj=dict(json.loads(arch),attempt=t,domain=ns["OWNER"])
for suffix in (b"",b"\n",b"\r\n"):
    out=inspect(wire(obj)+suffix)
    check(not out["changed_fields"] and all(out[k]==v for k,v in ns["HOLD"].items()),"report_framing")
for b in (wire(obj)+b"\n\n",wire(obj)*2,wire(obj)+b"\x00",b"",b" "*4097,
          wire(dict(obj,domain="hosted_r1")),wire(dict(obj,attempt="bb"*16)),wire(dict(obj,accepted=True))):
    rejects(inspect,b)
for name,value,expected in (("version_log",[10,0,22631],"recheck_build"),
        ("process_machine",332,"different_abi"),("native_machine",43620,"different_abi"),
        ("pointer_bytes",4,"different_abi"),("exports",{**cloud["exports"],
        "kernel32.dll!ReOpenFile":"export_unavailable"},"missing_exports")):
    out=inspect(wire(dict(obj,surface={**cloud,name:value})))
    check(out["changed_fields"]==[name] and out["comparison"]==expected and
          all(out[k]==v for k,v in ns["HOLD"].items()),"drift")
print(json.dumps(dict(ns["HOLD"],test_scope="offline_only",
      hosted_reference=ns["REF"],hosted_archive_sha256=ns["ARCHIVE"],script_sha256=hashlib.sha256(src).hexdigest(),
      tests=seen,total=sum(seen.values()),original_host="not_run"),indent=2))
