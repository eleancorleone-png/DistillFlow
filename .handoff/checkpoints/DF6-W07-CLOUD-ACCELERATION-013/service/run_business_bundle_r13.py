"""Hosted-only R13 resident candidate: reuse R12 immutable installation, audit each closed run."""
from csv import reader
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
from uuid import uuid4
from zipfile import ZipFile, ZIP_STORED

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/"DF6-W07-CLOUD-ACCELERATION-012/service"
helper=OLD/"run_business_bundle_r12.py"
if (helper.resolve()!=helper or helper.stat().st_size>128*1024 or
    sha256(helper.read_bytes().replace(b"\r\n",b"\n")).hexdigest()!=
    "40c95cad4d01901743366a74d6037ef4c73afe561d84c0f8830b3aeff6a0da62"):
    raise ValueError("R12 bundler drift")
spec=spec_from_file_location("fixed_bundle_r12",helper)
old=module_from_spec(spec)
spec.loader.exec_module(old)
CP,RT,CALL,GUARD,LIMIT=old.CP,old.RT,old.CALL,old.GUARD,old.LIMIT
need=old.need
MODES={"healthy":0,"partial":0xdf22,"early-exit":0xdf23,"timeout":0xdf31,"disconnect":0xdf31}
RT_CASES={"early_cancel":"CANCEL","early_eof":"DISCONNECTED","late_cancel":"CANCEL",
          "late_eof":"DISCONNECTED","normal":"DRAIN","silent":"TIMEOUT","stale":"STALE_OR_INVALID"}
META={"role","cycle","worker_pid","work_ns","scratch_released","proof_sha256","nonce"}


def canonical(row):
    return json.dumps(row,sort_keys=True,allow_nan=False).encode("ascii")


def snapshot(where):
    """Read only the bounded, flat, ordinary fixture journal. Reject residue."""
    need(where.resolve(strict=True)==where and where.is_dir(),"scratch location")
    data={}
    size=0
    # 999 native cycles x nine markers plus fixed control and terminal leaves.
    for path in where.iterdir():
        need(len(data)<9100 and old.safe(path.name) and not path.is_symlink()
             and path.resolve(strict=True)==path and path.is_file(),"unexpected journal entry")
        with path.open("rb") as stream:
            raw=stream.read(8193)
        size+=len(raw)
        need(0<len(raw)<=8192 and size<=12*1024**2,"journal bound")
        data[path.name]=raw
    return data


def audit(where,control,case):
    """Fresh observer: derive counts from the journal, not from SCM or native classify."""
    nonce=where.name
    need(re.fullmatch("[a-f0-9]{32}",nonce) and case in MODES
         and (control=="service" or (control=="foreground" and case=="healthy")),"observation scope")
    data=snapshot(where)
    digest=sha256(canonical({k:sha256(v).hexdigest() for k,v in data.items()})).hexdigest()
    pairs=sum(k.startswith("both.") and k.endswith(".healthy") for k in data)
    need((pairs==0 if case=="partial" else pairs==1 if case in ("timeout","disconnect") else pairs>=3)
         and (control!="foreground" or pairs==3)
         and (control!="service" or case!="healthy" or pairs>=8),"paired cycle count")
    pids={}
    samples={}
    clocks={}
    hashes={}

    def expect(name,kind,role,n=None):
        line=(f"W07-R12 {kind} {role} {nonce}\n" if n is None else
              f"W07-R13 {kind} {role} {nonce} {n}\n")
        need(data.pop(name,None)==line.encode("ascii"),"missing or mismatched "+name)

    def completed(role,n):
        prefix=role if n==1 else f"{role}.{n}"
        if n>1:
            expect(prefix+".go","GO",role,n)
        expect(prefix+".intent","INTENT",role,n)
        raw=data.pop(prefix+".result",None)
        need(raw,"missing workload "+prefix)
        record=json.loads(raw)
        need(isinstance(record,dict) and raw==canonical(record) and META<=record.keys()
             and record["nonce"]==nonce and record["role"]==role and type(record["cycle"]) is int
             and record["cycle"]==n and record["scratch_released"] is True
             and record["accepted"] is False,"role receipt")
        pid=record["worker_pid"]
        ns=record["work_ns"]
        need(type(pid) is int and pid>0 and pids.setdefault(role,pid)==pid and
             type(ns) is int and ns>0,"owner changed or elapsed missing")
        row={k:v for k,v in record.items() if k not in META}
        proof=sha256(canonical(row)).hexdigest()
        need(proof==record["proof_sha256"],"work proof")
        if role=="file":
            need(row["verified_signatures"]==12 and row["scope"]=="synthetic_only"
                 and row["protected_provider_bound"] is False
                 and all(row[k] is True for k in ("health","reaped","stopped","supervised")),
                 "FILE proof")
            if control=="service":
                need(row["localservice"] is True and row["same_principal"] is True and
                     row["compare_requests"]==1,"LocalService proof")
        else:
            need(row["joined"] is True and row["status"]=="HOLD" and row["cases"]==RT_CASES,"RT proof")
        if n==1:
            expect(prefix+".ready","READY",role)
        else:
            expect(prefix+".done","DONE",role,n)
        samples.setdefault(role,row)
        clocks.setdefault(role,[]).append(ns)
        hashes.setdefault(role,[]).append(proof)

    expect("run.claim","CLAIM","both")
    for n in range(1,pairs+1):
        for role in ("file","rt"):
            completed(role,n)
        expect(f"both.{n}.healthy","HEALTH","both",n)
    if case=="partial":
        completed("file",1)
        expect("rt.intent","INTENT","rt",1)
    tail=None
    if case=="healthy":
        expect("run.sealed","SEALED","both",pairs)
    if case in ("timeout","disconnect"):
        # Either the sibling stopped before admission, it retained a lone
        # intent, or it completed its already-admitted work. Never credit a pair.
        if "file.2.done" in data:
            completed("file",2)
            tail="completed_unpaired"
        else:
            expect("file.2.go","GO","file",2)
            tail="stopped_before_intent"
            if "file.2.intent" in data:
                expect("file.2.intent","INTENT","file",2)
                tail="intent_only"
        if case=="timeout":
            expect("rt.2.go","GO","rt",2)
            expect("rt.2.intent","INTENT","rt",2)
        else:
            expect("rt.2.go","GO","file",2)
            error=json.loads(data.pop("rt.error"))
            need(isinstance(error,dict),"disconnect error type")
            need(error=={"kind":"ValueError","code":None,"diagnostic_sha256":None},
                 "disconnect did not reject before intent")
    if case=="early-exit":
        expect("file.trip","TRIP","file")
    for role in ("file","rt"):
        if (case,role) in {("partial","rt"),("early-exit","file"),("disconnect","rt")}:
            continue
        expect(role+".stop","STOP",role)
        expect(role+".closed","CLOSED",role)
    need(not data and len(set(pids.values()))==len(pids),"unmatched work, shutdown or owner")
    return {"journal_sha256":digest,"paired":pairs,"same_worker_per_role":True,
            "observer_process":True,"production_observer":False,"work_ns":clocks,
            "proof_sha256":hashes,"FILE":samples["file"],"RT":samples.get("rt"),
            "unexplained_records":0,"work_directories_remaining":0,"file_tail":tail,
            "sealed":case=="healthy","rt_intent_retained":case in ("partial","timeout")}


def observe():
    need(len(sys.argv)==4 and sys.platform=="win32" and sys.flags.isolated and
         all(os.environ.get(k)==v for k,v in GUARD.items()),"observer guard")
    where=Path.cwd().resolve()
    need(where.parent.name=="scratch" and where.parents[1].name=="clean-install" and
         where.parents[2].name.startswith("DFW07R13-") and
         where.parents[3]==Path(os.environ["ProgramData"]).resolve(),"observer root")
    print(json.dumps(audit(where,*sys.argv[2:]),sort_keys=True))


def check_unsealed_copy(args,where,env,prior,verdict):
    """Classify a byte-for-byte duplicate, then an interrupted copy, not the original."""
    with tempfile.TemporaryDirectory(dir=where.parents[2],prefix="inspect-") as tmp:
        base=Path(tmp).resolve()
        exe=base/Path(args[0]).name
        shutil.copyfile(args[0],exe)
        trial=base/"scratch"/where.name
        trial.mkdir(parents=True)
        for leaf,raw in prior.items():
            with (trial/leaf).open("xb") as f:
                f.write(raw)
        cmd=[str(exe),"--classify",*args[2:]]
        need(json.loads(sp.check_output(cmd,cwd=base,env=env,timeout=12))==verdict
             and snapshot(trial)==prior,"classification copy drift")
        (trial/"run.sealed").unlink()
        partial={k:v for k,v in prior.items() if k!="run.sealed"}
        uncertain=json.loads(sp.check_output(cmd,cwd=base,env=env,timeout=12))
        need(uncertain["status"]=="HOLD_UNKNOWN" and uncertain["paired"]==verdict["paired"]
             and uncertain["retry_allowed"] is False and uncertain["accepted"] is False
             and snapshot(trial)==partial,"missing seal classified as complete")
        return uncertain


def inspect(args,where,control,case,env,row):
    """Observe from an independent script process; compare with native read-only restart."""
    root=where.parents[1]
    prior=snapshot(where)
    observer=sp.run([sys.executable,"-B","-I","-S",str(Path(__file__).resolve()),
                     "--observe",control,case],cwd=where,env=env,
                    capture_output=True,check=True,timeout=12)
    readback=json.loads(observer.stdout)
    pairs=readback["paired"]
    if control=="service":
        wanted=MODES[case]
        need(row["accepted"] is False and row["requested"] is True and row["removed"] is True
             and row["observed_terminal"] is True and row["verified"] is True
             and row["running"] is (case!="partial") and row["specific"]==wanted
             and row["terminal"]==(1066 if wanted else 0) and row["paired"]==pairs,"SCM disagreement")
        if case in ("healthy","early-exit"):
            target=8 if case=="healthy" else 3
            need(row["stable_service"] is True and row["stop_signal"] is True and
                 target<=row["live_pairs"]<=pairs,"SCM live sampling disagreement")
    verdict=json.loads(sp.check_output([args[0],"--classify",*args[2:]],cwd=root,
                                       env=env,timeout=12))
    need(verdict["accepted"] is False and verdict["retry_allowed"] is False and
         verdict["paired"]==pairs and verdict["status"]==
         ("HOLD_PRIOR_RUN" if case=="healthy" else "HOLD_UNKNOWN"),"restart classification")
    missing=None
    if case=="healthy" and control=="service":
        missing=check_unsealed_copy(args,where,env,prior,verdict)
    # The foreground path admits only healthy mode. Even with a new controller,
    # never dispatch into an old nonce. Verify after termination, not on live paths.
    denied=sp.run([args[0],"--foreground-run",*args[2:-1],"healthy"],cwd=root,
                  env=env,capture_output=True,timeout=12)
    need(denied.returncode==0xdf32 and prior==snapshot(where),"prior state consumed or changed")
    expected=sha256(canonical({k:sha256(v).hexdigest() for k,v in prior.items()})).hexdigest()
    need(readback["journal_sha256"]==expected,"observer journal disagreement")
    return dict(readback,scm=row or None,restart=verdict,restart_refused=denied.returncode,
                byte_unchanged=True,unsealed_copy=missing)


def main(out):
    deploy=sys.argv[1:]==["--deploy-only"]
    need((not sys.argv[1:] or deploy) and sys.platform=="win32" and sys.maxsize==2**63-1 and
         all(os.environ.get(k)==v for k,v in GUARD.items()) and
         (deploy or os.environ.get("VSCMD_ARG_TGT_ARCH","").lower()=="x64"),"hosted x64 guard")
    env={k:v for k,v in os.environ.items()
        if k.upper() not in {"CL","_CL_","LINK","_LINK_"} and not k.upper().startswith(("PYTHON","NODE_"))}
    workspace=Path(os.environ["GITHUB_WORKSPACE"]).resolve()
    verified=workspace/"r6-native"
    dev=verified/"dev"
    if not deploy:
        pins=json.loads((workspace/"offline-replay"/"sources.json").read_bytes())
        refs={k:v["commit"] for k,v in pins.items()}
        need(HERE==dev/CP/"DF6-W07-CLOUD-ACCELERATION-013/service","fixed staged runner only")
    py=Path(sys.executable).resolve()
    node=Path(shutil.which("node.exe") or "").resolve()
    cl=shutil.which("cl.exe")
    need(py.name.lower()=="python.exe" and node.name.lower()=="node.exe" and node.is_file()
         and (deploy or (cl and Path(cl).is_absolute())),"existing runtime dependencies missing")
    out["profile"]="fresh_artifact_replay" if deploy else "build_and_replay"
    out["python_version"]=".".join(map(str,sys.version_info[:3]))
    out["node_version"]=sp.check_output([str(node),"--version"],text=True,env=env,timeout=10).strip()
    sysdir=Path(os.environ["SystemRoot"])/"System32"
    me=sp.run([str(sysdir/"whoami.exe"),"/user","/fo","csv","/nh"],env=env,
              capture_output=True,text=True,check=True,timeout=10)
    users=list(reader(me.stdout.strip().splitlines()))
    need(len(users)==1 and len(users[0])==2 and re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+",users[0][1]),"runner SID")
    owner=users[0][1]
    area=Path(tempfile.mkdtemp(prefix="DFW07R13-",dir=Path(os.environ["ProgramData"]).resolve())).resolve()
    keep=False
    try:
        out["stage"]="acl"
        sp.run([str(sysdir/"icacls.exe"),str(area),"/inheritance:r","/grant:r",
                "*"+owner+":(OI)(CI)(F)","*S-1-5-18:(OI)(CI)(F)","*S-1-5-19:(OI)(CI)(RX)"],
               env=env,capture_output=True,check=True,timeout=15)
        if deploy:
            candidate=workspace/"incoming"/"w07-r13-windows-fixture.zip"
            need(candidate.resolve()==candidate and candidate.is_file() and candidate.stat().st_size<=LIMIT,
                 "artifact location")
            with candidate.open("rb") as f:
                raw=f.read(LIMIT+1)
            expected=os.environ.get("W07_R13_BUNDLE_SHA","")
            need(re.fullmatch("[a-f0-9]{64}",expected) and len(raw)<=LIMIT and
                 sha256(raw).hexdigest()==expected,"artifact digest")
            with ZipFile(BytesIO(raw),"r") as z:
                member=z.getinfo("bundle-manifest.json")
                need(member.file_size<512*1024 and member.compress_type==ZIP_STORED,"artifact manifest bound")
                manifest=json.loads(z.read(member))
            refs={"dev":os.environ.get("W07_R13_DEV",""),"file":os.environ.get("W07_R13_FILE","")}
            need(refs==manifest.get("sources") and all(re.fullmatch("[a-f0-9]{40}",v) for v in refs.values())
                 and manifest.get("scope")=="synthetic_only" and manifest.get("production") is False,"artifact source pins")
        else:
            build=area/"build"
            build.mkdir()
            rtbin=build/"rt-bin"
            rtbin.mkdir()
            # Only staged allowlisted ordinary text and the two corresponding PE files.
            actual={x.relative_to(verified).as_posix() for x in verified.rglob("*") if x.is_file()}
            declared={a+"/"+b:pin for a,value in pins.items() for b,pin in value["sha256"].items()}
            need(actual==declared.keys(),"staged scope drift")
            for name,pin in declared.items():
                source=verified/name
                need(source.resolve()==source and sha256(source.read_bytes()).hexdigest()==pin,
                     "staged digest drift")
            shutil.copytree(verified,build/"inputs")
            shutil.copyfile(OLD/"business_role_r12.py",build/"business_role_r12.py")
            shutil.copyfile(HERE/"business_role_r13.py",build/"business_role_r13.py")
            (build/"TEST-ONLY.txt").write_bytes(b"Disposable W07 fixtures only; external x64 CPython and Node.js required.\n"
                b"No credentials, originals, ETW capture, historical writer binary or production installation.\n")
            out["stage"]="build_native"
            common=[cl,"/nologo","/TP","/std:c++17","/EHsc","/MD","/W4","/WX","/utf-8"]
            sp.run([*common,str(HERE/"business_service_r13.cpp"),"/Fe:"+str(build/"business-service-r13.exe"),
                    "/link","advapi32.lib","/Brepro"],cwd=area,env=env,capture_output=True,check=True,timeout=80)
            sp.run([*common,str(dev/RT/"test-passive-owner.cxx"),str(dev/CALL),"/Fe:"+str(rtbin/"frame.exe"),
                    "/link","/Brepro"],cwd=area,env=env,capture_output=True,check=True,timeout=80)
            out["compiled_linked"]=True
            raw,manifest=old.build_zip(build,refs)
        out["stage"]="verified_clean_install"
        installed=area/"clean-install"
        # Demonstrate atomic refusal of modified published bytes with independent expected digests.
        try:
            old.unpack_verified(raw[:64],manifest,area/"fault-install")
        except Exception:
            need(not (area/"fault-install").exists(),"partial install published")
        else:
            raise ValueError("truncated install accepted")
        out["install_input_count"]=old.unpack_verified(raw,manifest,installed)
        out["truncated_install_no_publish"]=True
        out["installed_from_zip"]=True
        # Same-volume publish can retain the staging DACL; explicitly grant
        # read/execute on our fresh installed image, never on a real endpoint.
        sp.run([str(sysdir/"icacls.exe"),str(installed),"/grant:r","*S-1-5-19:(OI)(CI)(RX)","/T"],
               env=env,capture_output=True,check=True,timeout=20)
        scratch=installed/"scratch"
        scratch.mkdir()
        sp.run([str(sysdir/"icacls.exe"),str(scratch),"/grant:r","*S-1-5-19:(OI)(CI)(M)"],
               env=env,capture_output=True,check=True,timeout=15)
        pin=manifest["sha256"]["rt-bin/frame.exe"]
        exe=installed/"business-service-r13.exe"
        outcomes={}
        for control,case in (("foreground","healthy"),("service","healthy"),
                              ("service","partial"),("service","early-exit"),
                              ("service","timeout"),("service","disconnect")):
            label=control+"_"+case
            out["stage"]=label
            nonce=uuid4().hex
            where=scratch/nonce
            where.mkdir()
            args=[str(exe),"--"+("foreground-run" if control=="foreground" else "hosted-run"),
                  "DFW07R11_"+uuid4().hex,nonce,str(py),str(node.parent),pin,case]
            keep=control=="service"
            started=time.monotonic_ns()
            result=sp.run(args,cwd=installed,env=env,capture_output=True,check=False,timeout=300)
            elapsed=time.monotonic_ns()-started
            row={}
            if control=="service" and result.stdout:
                row=json.loads(result.stdout)
                if row.get("removed") is True: keep=False
            out["case_exit"]=result.returncode
            if row: out["case_state"]=row
            else: out.pop("case_state",None)
            out["result_leaves"]=sorted(p.name for p in where.iterdir())
            out["role_diagnostics"]={}
            for role in ("file","rt"):
                child=where/(role+".error")
                if child.is_file() and child.stat().st_size<512:
                    error=json.loads(child.read_bytes())
                    if set(error)=={"kind","code","diagnostic_sha256"}:
                        out["role_diagnostics"][role]=error
            need(result.returncode==0 and (control=="foreground" or row.get("verified") is True),
                 "candidate runtime unverified")
            outcomes[label]=dict(inspect(args,where,control,case,env,row),elapsed_ns=elapsed)
        out["stage"]="clean_uninstall"
        shutil.rmtree(installed)
        need(not installed.exists(),"isolation uninstall")
        # The bundle is a verified immutable view from the build, never a copy of scratch.
        if not deploy:
            output=workspace/"w07-r13-windows-fixture.zip"
            with output.open("xb") as f: f.write(raw)
        out.update(status="passed_synthetic_only",stage="complete",cases=outcomes,
                   deployed_fixture_uninstalled=True,bundle_sha256=sha256(raw).hexdigest(),
                   binary_sha256={k:manifest["sha256"][k] for k in ("business-service-r13.exe","rt-bin/frame.exe")},
                   sources=refs,production_deployed=False)
        out.pop("result_leaves",None);out.pop("case_exit",None);out.pop("case_state",None);out.pop("role_diagnostics",None)
    finally:
        if not keep: shutil.rmtree(area)
        out["scratch_removed"]=not area.exists()

if __name__=="__main__":
    if sys.argv[1:2]==["--observe"]:
        observe()
        raise SystemExit(0)
    o={"scope":"synthetic_only","accepted":False,"started_historical_writer":False,
       "etw_started":False,"status":"held","stage":"guard"}
    try: main(o)
    except Exception as e:
        o["error"]=type(e).__name__
        if isinstance(e,ValueError): o["detail"]=str(e)
        if isinstance(e,sp.CalledProcessError):
            raw=b"".join(x.encode() if isinstance(x,str) else x or b"" for x in (e.stdout,e.stderr))
            o["diagnostics_sha256"]=sha256(raw).hexdigest()
            o["codes"]=sorted(set(re.findall(r"\b(?:C|D|LNK)[0-9]{4}\b",raw.decode("ascii","ignore"))))[:12]
        print(json.dumps(o,sort_keys=True))
        raise SystemExit(1)
    print(json.dumps(o,sort_keys=True))
