"""R23 fixed synthetic integrated replay. No deployment or real roles."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent

def load_replay():
    spec=importlib.util.spec_from_file_location("fixed31", HERE/"replay.py")
    r=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r)
    return r

def checked(cmd, cwd, env, timeout=240):
    p=sp.run(cmd,cwd=cwd,env=env,stdout=sp.PIPE,stderr=sp.PIPE,check=True,timeout=timeout)
    return p.stdout

def json_line(raw):
    return json.loads(raw.decode("utf-8-sig").splitlines()[-1])

def w06_copy(source,target,git,env):
    source=source.resolve(strict=True)
    def fixed(*args):
        return checked([git,"--no-replace-objects","-c","safe.directory="+source.as_posix(),
                        "-C",str(source),*args],source,env)
    if fixed("rev-parse","HEAD","HEAD^{tree}").decode("ascii").splitlines()!=[
            "963685eecf5599109d6c8837c550fdc153bff5fc","3e1853c615883903cfbd83a430e933c801635596"]:
        raise ValueError("wrong W06 revision")
    data=fixed("archive","--format=zip","HEAD","distillflow")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=z.namelist()
        if not names or any(not n.startswith("distillflow/") or ".." in n.split("/") or "\\" in n for n in names):
            raise ValueError("unexpected W06 archive entry")
        z.extractall(target)

def main(r, report):
    if sys.platform!="win32" or sys.maxsize!=2**63-1 or sys.flags.optimize:
        raise ValueError("requires unoptimized Windows x64 Python")
    if len(sys.argv)!=2:
        raise ValueError("one exact W06 checkout path required")
    w06=Path(sys.argv[1])
    report["stage"]="integrated_31"
    args=sys.argv[:]
    try:
        sys.argv[:]=sys.argv[:1]
        r.main(report["integrated_31"])
    finally:
        sys.argv[:]=args
    report["stage"]="combination_source_verify"
    with tempfile.TemporaryDirectory(prefix="r23-") as tmp:
        root=Path(tmp)
        r.verified_snapshot(root,report)
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(("PYTHON","NODE_","GIT_"))}
        env.update(TMP=tmp,TEMP=tmp,TMPDIR=tmp,GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",GIT_TERMINAL_PROMPT="0")
        py=[sys.executable,"-B","-I","-S"]
        py_path=[sys.executable,"-B","-E","-s","-S"]
        file=root/"file"/r.FILE
        bsrc=root/"file"/".handoff/model-tools/file-observer-b-r22"
        obj=root/"bin";obj.mkdir()
        dev=root/"dev"
        cl=r.program("cl")
        link=r.program("link")
        compile_flags=["/nologo","/std:c++20","/EHsc","/W4","/WX","/MT","/c"]
        report["stage"]="native_B23_build"
        bdefs=["/DDF_FILE_B_SCOPE_BYTES=32","/DDF_FILE_B_NS=file_b_r23"]
        for fname in ("file_observer_b_r22.cpp","file_e2_observer_b23.cpp"):
            checked([cl,*compile_flags,*bdefs,str(bsrc/fname),"/Fo:"+str(obj/(Path(fname).stem+".obj"))],obj,env)
        dll=obj/"df_file_e2_b23.dll"
        checked([link,"/nologo","/DLL","/OUT:"+str(dll),str(obj/"file_observer_b_r22.obj"),
                 str(obj/"file_e2_observer_b23.obj"),"bcrypt.lib"],obj,env)
        dll_sha=hashlib.sha256(dll.read_bytes()).hexdigest()
        report["dll_sha256"]=dll_sha
        report["stage"]="native_B23_to_FILE_E2"
        b23=json_line(checked(py_path+["test_file_e2_native_b23.py",str(obj),dll_sha],file,env))
        if not (b23["fixture_only"] and b23["same_e2_bundle"] and b23["no_python_fallback"] and
                not b23["accepted"] and not b23["authoritative_roles"] and b23["tests"]>0):
            raise ValueError("bad B23 fixture status")
        report["applicable_regression"]["FILE_B23_E2"]=b23
        report["stage"]="original_readonly_loan"
        loan=json_line(checked(py+["test_readonly_loan_r22.py"],file,env))
        if loan["status"]!="PASS" or loan["accepted"] or loan["protective_roles_qualified"]:
            raise ValueError("bad R22 loan status")
        report["applicable_regression"]["FILE_R22_loan"]=loan
        report["stage"]="native_R22_compatible_B"
        old=dev/".handoff/model-tools/file-observer-b-r22/test_file_observer_b_r22.cpp"
        oldobj=obj/"observer-16.obj";oldtest=obj/"observer-test-16.obj";exe=obj/"observer-16.exe"
        checked([cl,*compile_flags,str(bsrc/"file_observer_b_r22.cpp"),"/Fo:"+str(oldobj)],obj,env)
        checked([cl,*compile_flags,"/I"+str(bsrc),str(old),"/Fo:"+str(oldtest)],obj,env)
        checked([link,"/nologo","/OUT:"+str(exe),str(oldobj),str(oldtest),"bcrypt.lib","advapi32.lib"],obj,env)
        compat=json_line(checked([str(exe)],obj,env))
        if compat["status"]!="PASS" or compat["actual_roles"] or compat["accepted"]:
            raise ValueError("bad B22 compatibility verdict")
        report["applicable_regression"]["FILE_R22_B16"]=compat
        report["stage"]="fixed_W06_and_Q02"
        target=root/"w06";target.mkdir()
        w06_copy(w06,target,r.program("git"),env)
        qdir=root/"q02";qdir.mkdir()
        for rel in r.R23_DEV_INPUTS:
            source=dev/rel
            shutil.copyfile(source,qdir/source.name)
        for script,args in [
            ("test_personal_read_r19.py",[]),
            ("test_held_read_r20.py",[]),
            ("test_observe_finished_fixture_r20.py",[str(target),str(qdir)]),
            ("test_workspace_selection_r21.py",[str(target),str(qdir)]),
            ("test_selected_native_context_r22.py",[str(target)]),
            ("test_context_state_r23.py",[str(target)]),
        ]:
            report["stage"]=script
            row=json_line(checked(py+[script,*args],qdir,env))
            if row.get("accepted") is not False and row.get("old_q02_accepted") is not False:
                raise ValueError("unexpected Q02 qualification status")
            report["applicable_regression"][script]=row
    report["stage"]="complete"
    report["status"]="passed_synthetic_only"

if __name__=="__main__":
    r=load_replay()
    out={"scope":"synthetic_only","integrated_31":{"acceptance":False,"status":"failed","passed":{}},
         "applicable_regression":{},"genuine_deployment":False,"accepted":False,"status":"failed"}
    try:
        main(r,out)
    except Exception as e:
        out.update(error=type(e).__name__,baseline_stage=r.STAGE)
        if isinstance(e,(sp.CalledProcessError,sp.TimeoutExpired)):
            out["diagnostics"]=r.failure_summary(e)
        if type(e) is ValueError:
            out["reason"]=str(e)
        print(json.dumps(out,sort_keys=True))
        raise SystemExit(1)
    print(json.dumps(out,sort_keys=True))
