"""python -IB test_inventory.py /trusted/public/archive ; or '-' and UTF8 JSON map of public blobs."""
import json,sys
from hashlib import sha256
from pathlib import Path

base=Path(__file__).resolve().parent
module=(base/"inventory.py").read_bytes()
contract=(base/"contract.json").read_bytes()
ns={}
exec(compile(module,"inventory.py","exec"),ns)
if ns["digest"](contract)!=ns["CONTRACT"]:
    raise ValueError("contract drift")
c=json.loads(contract)
if sys.argv[1]=="-":
    archive={k:v.encode() for k,v in json.loads(sys.stdin.buffer.read(262145)).items()}
else:
    root=Path(sys.argv[1])
    archive={}
    for k in c["archive_sha256"]:
        with (root/k).open("rb") as f:
            archive[k]=f.read(65537)
cases=[]
def check(expected,con=contract,src=archive,**kw):
    x=ns["inspect"](con,src,**kw)
    if (x["finding"]!=expected or x["decision"]!="HOLD_NO_LINK" or
        any(x[k] is not False for k in ("dispatch","retry","enroll","personal_acceptance",
                                         "formal_acceptance","sealed_backend_verified"))):
        raise ValueError(expected,x)
    cases.append(expected)
    return x

baseline=check("REFERENCE_AND_FIXTURES_ONLY")
d1=next(v for k,v in archive.items() if k.endswith("commissioned_d1.inc"))
mapping=next(json.loads(v) for k,v in archive.items() if k.endswith("field-map.json"))
if not (len(baseline["unresolved"])==5 and c["read_only_first"]==mapping["next_read_only"] and
        all(v["signature"].encode() in d1 and v==dict(mapping["obligations"][k],signature=v["signature"])
            for k,v in c["unresolved"].items())):
    raise ValueError("source mismatch")
check("CONTRACT_DRIFT",contract+b" ")
def pins(src):
    return {k:sha256(v).digest() for k,v in src.items()}
bad="HOLD_INCOMPLETE_OR_MISMATCH"
for key,data in archive.items():
    check("ARCHIVE_DRIFT",src={**archive,key:data+b" "})
    check("ARCHIVE_DRIFT",src={k:v for k,v in archive.items() if k!=key})
    public=dict(root=data,history=b"trial")
    if check(bad,originals=public,retained=pins(public))["evidence"]["root"]!="KNOWN_PUBLIC_REFERENCE_NOT_ORIGINAL":
        raise ValueError("public scope")
fake=dict(root=b"fixture A",history=b"fixture B")
p=pins(fake)
check("EXPLICIT_BYTES_FOR_PROVENANCE_REVIEW_ONLY",originals=fake,retained=p)
same=dict(root=b"X",history=b"X")
check("RECORD_REUSED_UNPROVEN",originals=same,retained=pins(same))
check("UNEXPECTED_SELECTOR",originals=dict(path="X"))
check("UNEXPECTED_SELECTOR",retained=dict(authority=True))
check(bad,retained=p)
check(bad,originals=fake)
for k in fake:
    for invalid in (True,None,bytes(0),bytes(2097153),b"replacement"):
        check(bad,originals={**fake,k:invalid},retained=p)
    for invalid in (False,bytes(32),p[k].hex(),p[k][:-1],p[k]+b"x"):
        check(bad,originals=fake,retained={**p,k:invalid})
print(json.dumps(dict(baseline,tests=len(cases),archive_objects=len(archive),
    archive_commit=c["revision"],contract_sha256=ns["CONTRACT"],
    program_sha256=ns["digest"](module),test_sha256=ns["digest"](Path(__file__).read_bytes()),
    scope_note="All extra input cases use test bytes only. No original supplied or probed."),
    indent=2,sort_keys=True))

