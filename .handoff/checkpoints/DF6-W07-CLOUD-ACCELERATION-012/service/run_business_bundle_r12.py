"""Build, verify, install and exercise a disposable Windows SCM fixture bundle."""
from csv import reader
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
from uuid import uuid4
from zipfile import ZipFile, ZipInfo, ZIP_STORED

HERE=Path(__file__).resolve().parent
CP=Path(".handoff/checkpoints")
RT=CP/"DF6-W07-CLOUD-ACCELERATION-002/rt"
CALL=CP/"DF6-W07-CONTROLLED-PROGRESS-008/q03_rt_passive_008.cpp"
GUARD={"GITHUB_ACTIONS":"true","RUNNER_ENVIRONMENT":"github-hosted","RUNNER_ARCH":"X64",
       "GITHUB_RUN_ATTEMPT":"1","GITHUB_EVENT_NAME":"push",
       "GITHUB_REPOSITORY":"eleancorleone-png/DistillFlow",
       "GITHUB_REF":"refs/heads/personal/w07-r4-windows-replay"}
MAX_ITEM=16*1024**2
LIMIT=32*1024**2

def need(ok,why):
    if not ok:raise ValueError(why)

def safe(path):
    return path and len(path)<240 and path.isascii() and all(
        re.fullmatch("[A-Za-z0-9_.-]+",x) and x not in (".","..") for x in path.split("/"))

def build_zip(root,refs):
    entries={}
    for f in sorted(root.rglob("*")):
        name=f.relative_to(root).as_posix()
        need(safe(name) and f.resolve()==f,"package input path")
        if f.is_file():
            need(f.stat().st_size<=MAX_ITEM,"package input bound")
            entries[name]=f.read_bytes()
    manifest={"scope":"synthetic_only","production":False,"external_runtime":["x64 CPython","Node.js","Microsoft VC++ runtime"],
              "sources":refs,"sha256":{k:sha256(v).hexdigest() for k,v in entries.items()}}
    entries["bundle-manifest.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode("ascii")
    target=BytesIO()
    with ZipFile(target,"x",allowZip64=False) as z:
        for name,body in sorted(entries.items()):
            row=ZipInfo(name,(2020,1,1,0,0,0))
            row.create_system=3
            row.external_attr=0o100644<<16
            z.writestr(row,body,compress_type=ZIP_STORED)
    return target.getvalue(),manifest

def unpack_verified(raw,manifest,new):
    need(len(raw)<=LIMIT and not os.path.lexists(new),"install path")
    expected=dict(manifest["sha256"])
    with ZipFile(BytesIO(raw),"r") as z:
        rows=z.infolist()
        need([x.filename for x in rows]==sorted([*expected,"bundle-manifest.json"]),"install file set")
        need(sum(x.file_size for x in rows)<=LIMIT,"install aggregate bound")
        pending={}
        for x in rows:
            need(safe(x.filename) and x.file_size<=MAX_ITEM and x.compress_type==ZIP_STORED
                 and x.external_attr>>16==0o100644,"install entry type")
            with z.open(x) as f:
                data=f.read(MAX_ITEM+1)
            if x.filename=="bundle-manifest.json":
                need(json.loads(data)==manifest,"install manifest")
            else:
                need(sha256(data).hexdigest()==expected[x.filename],"install input digest")
            pending[x.filename]=data
    # No package member is written before all members and exact digests match.
    with tempfile.TemporaryDirectory(prefix="stage-",dir=new.parent) as tmp:
        stage=Path(tmp).resolve()/"image"
        for name,data in pending.items():
            file=stage/name
            file.parent.mkdir(parents=True,exist_ok=True)
            with file.open("xb") as f:
                f.write(data)
        stage.rename(new)
    return len(expected)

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
        need(HERE==dev/CP/"DF6-W07-CLOUD-ACCELERATION-012/service","fixed staged runner only")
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
    area=Path(tempfile.mkdtemp(prefix="DFW07R12-",dir=Path(os.environ["ProgramData"]).resolve())).resolve()
    keep=False
    try:
        out["stage"]="acl"
        sp.run([str(sysdir/"icacls.exe"),str(area),"/inheritance:r","/grant:r",
                "*"+owner+":(OI)(CI)(F)","*S-1-5-18:(OI)(CI)(F)","*S-1-5-19:(OI)(CI)(RX)"],
               env=env,capture_output=True,check=True,timeout=15)
        if deploy:
            candidate=workspace/"incoming"/"w07-r12-windows-fixture.zip"
            need(candidate.resolve()==candidate and candidate.is_file() and candidate.stat().st_size<=LIMIT,
                 "artifact location")
            with candidate.open("rb") as f:
                raw=f.read(LIMIT+1)
            expected=os.environ.get("W07_R12_BUNDLE_SHA","")
            need(re.fullmatch("[a-f0-9]{64}",expected) and len(raw)<=LIMIT and
                 sha256(raw).hexdigest()==expected,"artifact digest")
            with ZipFile(BytesIO(raw),"r") as z:
                member=z.getinfo("bundle-manifest.json")
                need(member.file_size<512*1024 and member.compress_type==ZIP_STORED,"artifact manifest bound")
                manifest=json.loads(z.read(member))
            refs={"dev":os.environ.get("W07_R12_DEV",""),"file":os.environ.get("W07_R12_FILE","")}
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
            shutil.copyfile(HERE/"business_role_r12.py",build/"business_role_r12.py")
            (build/"TEST-ONLY.txt").write_bytes(b"Disposable W07 fixtures only; external x64 CPython and Node.js required.\n"
                b"No credentials, originals, ETW capture, historical writer binary or production installation.\n")
            out["stage"]="build_native"
            common=[cl,"/nologo","/TP","/std:c++17","/EHsc","/MD","/W4","/WX","/utf-8"]
            sp.run([*common,str(HERE/"business_service_r12.cpp"),"/Fe:"+str(build/"business-service-r12.exe"),
                    "/link","advapi32.lib","/Brepro"],cwd=area,env=env,capture_output=True,check=True,timeout=80)
            sp.run([*common,str(dev/RT/"test-passive-owner.cxx"),str(dev/CALL),"/Fe:"+str(rtbin/"frame.exe"),
                    "/link","/Brepro"],cwd=area,env=env,capture_output=True,check=True,timeout=80)
            out["compiled_linked"]=True
            raw,manifest=build_zip(build,refs)
        out["stage"]="verified_clean_install"
        installed=area/"clean-install"
        # Demonstrate atomic refusal of modified published bytes with independent expected digests.
        try:
            unpack_verified(raw[:64],manifest,area/"fault-install")
        except Exception:
            need(not (area/"fault-install").exists(),"partial install published")
        else:
            raise ValueError("truncated install accepted")
        out["install_input_count"]=unpack_verified(raw,manifest,installed)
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
        exe=installed/"business-service-r12.exe"
        outcomes={}
        for control,case in (("foreground","healthy"),("service","healthy"),
                              ("service","partial"),("service","early-exit")):
            label=control+"_"+case
            out["stage"]=label
            nonce=uuid4().hex
            where=scratch/nonce
            where.mkdir()
            args=[str(exe),"--"+("foreground-run" if control=="foreground" else "hosted-run"),
                  "DFW07R11_"+uuid4().hex,nonce,str(py),str(node.parent),pin,case]
            keep=control=="service"
            result=sp.run(args,cwd=installed,env=env,capture_output=True,check=False,timeout=140)
            row={}
            if control=="service" and result.stdout:
                row=json.loads(result.stdout)
                if row.get("removed") is True: keep=False
            out["case_exit"]=result.returncode
            if row: out["case_state"]=row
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
            f=json.loads((where/"file.result").read_bytes())
            need(f["verified_signatures"]==12 and f["accepted"] is False and f["health"] and f["reaped"],
                 "FILE work receipt")
            if control=="service": need(f.get("localservice") is True,"service SID")
            rt=None
            if case=="partial":
                need(not (where/"rt.result").exists() and (where/"file.closed").is_file(),"partial rollback")
            else:
                rt=json.loads((where/"rt.result").read_bytes())
                need(rt["joined"] and rt["status"]=="HOLD" and (where/"rt.closed").is_file(),"RT work receipt")
                need((where/"file.closed").exists()==(case!="early-exit"),"FILE shutdown disposition")
            outcomes[label]={"scm":row or None,"FILE":f,"RT":rt,"outputs":sorted(p.name for p in where.iterdir())}
        out["stage"]="clean_uninstall"
        shutil.rmtree(installed)
        need(not installed.exists(),"isolation uninstall")
        # The bundle is a verified immutable view from the build, never a copy of scratch.
        if not deploy:
            output=workspace/"w07-r12-windows-fixture.zip"
            with output.open("xb") as f: f.write(raw)
        out.update(status="passed_synthetic_only",stage="complete",cases=outcomes,
                   deployed_fixture_uninstalled=True,bundle_sha256=sha256(raw).hexdigest(),
                   binary_sha256={k:manifest["sha256"][k] for k in ("business-service-r12.exe","rt-bin/frame.exe")},
                   sources=refs,production_deployed=False)
        out.pop("result_leaves",None);out.pop("case_exit",None);out.pop("case_state",None);out.pop("role_diagnostics",None)
    finally:
        if not keep: shutil.rmtree(area)
        out["scratch_removed"]=not area.exists()

if __name__=="__main__":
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
