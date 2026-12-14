"""Built-in Windows SCM smoke on an explicitly disposable hosted runner."""
from csv import reader
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

BASE=Path(__file__).resolve().parent
GUARD={"GITHUB_ACTIONS":"true","RUNNER_ENVIRONMENT":"github-hosted","RUNNER_ARCH":"X64",
       "GITHUB_RUN_ATTEMPT":"1","GITHUB_EVENT_NAME":"push",
       "GITHUB_REPOSITORY":"eleancorleone-png/DistillFlow",
       "GITHUB_REF":"refs/heads/personal/w07-r4-windows-replay"}
HEALTH=b"W07 R11 FILE isolated proof health: "

def require(ok,reason):
    if not ok: raise ValueError(reason)

def digest(p):
    return sha256(p.read_bytes()).hexdigest()

def main(report):
    require(sys.platform=="win32" and sys.maxsize==2**63-1 and not sys.argv[1:],
            "hosted Windows x64 only")
    require(all(os.environ.get(k)==v for k,v in GUARD.items()) and
            os.environ.get("VSCMD_ARG_TGT_ARCH","").lower()=="x64","hosted MSVC guard")
    env={k:v for k,v in os.environ.items()
         if k.upper() not in ("CL","_CL_","LINK","_LINK_") and not k.upper().startswith(("PYTHON","NODE_"))}
    where=shutil.which("cl.exe",path=env.get("PATH"))
    require(where and Path(where).is_absolute(),"MSVC unavailable")
    system32=Path(os.environ["SystemRoot"])/"System32"
    stage=Path(os.environ["GITHUB_WORKSPACE"]).resolve()/"r6-native"
    file=stage/"file"/"personal"/"w07-q03-file-greenfield-r1"/"test_file_supervisor_r10.py"
    require(file.resolve()==file and file.is_file(),"fixed FILE health entry absent")
    report["stage"]="dependency"
    proof=subprocess.run([sys.executable,"-B","-I","-S",str(file),"--run-once"],env=env,
                         text=True,capture_output=True,check=True,timeout=75)
    claim=json.loads(proof.stdout)
    require(claim.get("verified_signatures")==12 and claim.get("scope")=="synthetic_only" and
            all(claim.get(k) is True for k in ("supervised","health","stopped","reaped")) and
            all(claim.get(k) is False for k in ("accepted","protected_provider_bound")),
            "FILE dependency unready")
    report["file_supervision"]=claim
    proof_pin=sha256(json.dumps(claim,sort_keys=True,separators=(",",":")).encode("ascii")).hexdigest()
    nonce=uuid4().hex
    payload=HEALTH+(nonce+"\n"+proof_pin+"\n").encode("ascii")
    report["file_proof_sha256"]=proof_pin
    who=subprocess.run([str(system32/"whoami.exe"),"/user","/fo","csv","/nh"],env=env,
                       text=True,capture_output=True,check=True,timeout=10)
    rows=list(reader(who.stdout.strip().splitlines()))
    require(len(rows)==1 and len(rows[0])==2 and re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+",rows[0][1]),
            "host identity unavailable")
    owner=rows[0][1]
    root=Path(os.environ["ProgramData"]).resolve()
    work=Path(tempfile.mkdtemp(prefix="DFW07R11-",dir=root)).resolve()
    keep=False
    try:
        report["stage"]="acl"
        # Narrow only this freshly created directory, never edit policy or accounts.
        subprocess.run([str(system32/"icacls.exe"),str(work),"/inheritance:r","/grant:r",
                        "*"+owner+":(OI)(CI)(F)","*S-1-5-18:(OI)(CI)(F)",
                        "*S-1-5-19:(OI)(CI)(RX)"],env=env,capture_output=True,
                       check=True,timeout=15)
        report["stage"]="build"
        src=BASE/"service-host-r11.cpp"
        image=work/"service-host-r11.exe"
        subprocess.run([where,"/nologo","/EHsc","/W4","/WX","/MT","/std:c++17",
                        str(src),"/Fe:"+str(image),"/link","advapi32.lib"],
                       cwd=work,env=env,capture_output=True,check=True,timeout=45)
        report["source_sha256"]=digest(src)
        report["image_sha256"]=digest(image)
        report["compiled_linked"]=True
        blocked=work/"owner-only-probe.txt"
        blocked.write_bytes(b"R11 disposable owner-only negative test; not an original.\n")
        subprocess.run([str(system32/"icacls.exe"),str(blocked),"/inheritance:r","/grant:r",
                        "*"+owner+":(R)","*S-1-5-18:(F)"],env=env,capture_output=True,
                       check=True,timeout=15)
        require(blocked.read_bytes().startswith(b"R11 disposable"),"owner-only negative fixture absent")
        (work/"health-input.txt").write_bytes(payload)
        report["stage"]="foreground"
        subprocess.run([str(image),"--foreground",nonce,proof_pin],cwd=work,env=env,check=True,timeout=6)
        report["foreground_healthy"]=True
        for mode in ("healthy","missing","drift"):
            if mode=="missing":
                (work/"health-input.txt").unlink()
                absent=subprocess.run([str(image),"--foreground",nonce,proof_pin],cwd=work,env=env,timeout=6)
                require(absent.returncode==2,"foreground missing file not refused")
            if mode=="drift":
                (work/"health-input.txt").write_bytes(payload[:-2]+b"x\n")
                wrong=subprocess.run([str(image),"--foreground",nonce,proof_pin],cwd=work,env=env,timeout=6)
                require(wrong.returncode==13,"foreground wrong proof not refused")
            report["stage"]="scm_"+mode
            keep=True  # In uncertainty do not erase the binary from underneath SCM.
            done=subprocess.run([str(image),"--hosted-exercise","DFW07R11_"+uuid4().hex,mode,nonce,proof_pin],
                                cwd=work,env=env,capture_output=True,check=False,timeout=70)
            try:
                result=json.loads(done.stdout)
            except ValueError:
                result={"structured":False}
            report[mode]=result
            if result.get("uninstalled") is True or result.get("scm_access") is False or result.get("scm_created") is False:
                keep=False
            require(done.returncode==0 and result.get("orderly_or_rejected") is True
                    and result.get("stopped") is True and result.get("uninstalled") is True
                    and result.get("health") is (mode=="healthy")
                    and result.get("terminal_service_specific")=={"healthy":0,"missing":0xdf11,"drift":0xdf12}[mode],
                    "SCM no eligible verified result")
    finally:
        if not keep:
            shutil.rmtree(work)
    report.update(stage="complete",status="passed_synthetic_only",scratch_removed=not work.exists(),
                  local_service_sid_checked=True,owner_only_fixture_read_denied=True)

if __name__=="__main__":
    report={"scope":"synthetic_only","stage":"guard","status":"held","accepted":False,
            "started_etw":False,"started_historical_writer":False,"production_roles":False}
    try:
        main(report)
    except Exception as e:
        report["error"]=type(e).__name__
        if isinstance(e,(subprocess.CalledProcessError,subprocess.TimeoutExpired)):
            diagnostic=b"".join(x.encode("utf-8") if isinstance(x,str) else x or b""
                                for x in (e.stdout,e.stderr))
            report["diagnostics_sha256"]=sha256(diagnostic).hexdigest()
            report["diagnostic_codes"]=sorted(set(re.findall(r"\b(?:C|D|LNK)[0-9]{4}\b",
                                     diagnostic.decode("ascii","ignore"))))[:10]
        print(json.dumps(report,sort_keys=True))
        raise SystemExit(1)
    print(json.dumps(report,sort_keys=True))
