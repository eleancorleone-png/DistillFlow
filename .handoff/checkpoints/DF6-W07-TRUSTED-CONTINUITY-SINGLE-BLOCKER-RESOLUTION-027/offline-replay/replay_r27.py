"""R27 continuity replay on the frozen R26 substrate. No real roles."""
import hashlib
import importlib.util
import io
import json
import os
import re
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
W06_COMMIT="963685eecf5599109d6c8837c550fdc153bff5fc"
W06_TREE="3e1853c615883903cfbd83a430e933c801635596"
MANIFEST_SHA256="8b13795e0e3f7bb30418c993240d6eb6a8f41667a503e9bce89ab9e8f82cabc3"

def validate_temp(raw):
    # Same conservative grammar as frozen FILE R1; reject before any build.
    if not re.fullmatch(r"[A-Za-z]:\\[A-Za-z0-9_. -]+(?:\\[A-Za-z0-9_. -]+)*",raw,re.ASCII):
        raise ValueError("set process TEMP/TMP to an approved non-redirected ASCII local directory")
    if any(part in (".","..") or part.endswith((" ",".")) for part in raw[3:].split("\\")):
        raise ValueError("noncanonical TEMP path")

def require_false_flags(row, names):
    present=[name for name in names if name in row]
    if not present or any(row[name] is not False for name in present):
        raise ValueError("unexpected fixture qualification status")

def require_isolated(row):
    require_false_flags(row,("accepted","old_q02_accepted"))
    for name in ("accepted","old_q02_accepted","production","qualified","production_bound",
                 "real_role","released","nc05_run","roles_qualified","authoritative"):
        if name in row and row[name] is not False:
            raise ValueError("unexpected positive qualifier: "+name)

def check_pins():
    spec=importlib.util.spec_from_file_location("pin_contract_r24",HERE/"pin_contract_r24.py")
    pin=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pin)
    current=pin.verify_manifest((HERE/"sources.json").read_bytes(), MANIFEST_SHA256,W06_COMMIT,W06_TREE)
    prior=pin.verify_manifest((HERE/"sources-r26.json").read_bytes(),
                              "4c985927e1a4843597f73e3baef9069f70a20b0720f56cbdaaa0a55fa8204818",
                              W06_COMMIT,W06_TREE)
    for lane in prior:
        if any(current[lane]["sha256"].get(k)!=v for k,v in prior[lane]["sha256"].items()):
            raise ValueError("an inherited R26 source pin changed or disappeared")
    return current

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
            W06_COMMIT,W06_TREE]:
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
    if len(sys.argv)!=4:
        raise ValueError("exact W06 checkout and fixed libsodium and SQLite ZIPs required")
    report["stage"]="manifest_pin_contract"
    check_pins()
    report["pin_contract_verified"]=True
    report["stage"]="canonical_fixture_temp"
    validate_temp(tempfile.gettempdir())
    w06=Path(sys.argv[1])
    vendor=Path(sys.argv[2]).resolve(strict=True)
    archive=vendor.read_bytes()
    sqlite_vendor=Path(sys.argv[3]).resolve(strict=True)
    sqlite_bytes=sqlite_vendor.read_bytes()
    if hashlib.sha256(sqlite_bytes).hexdigest()!="1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032":
        raise ValueError("wrong fixed SQLite ZIP")
    if hashlib.sha256(archive).hexdigest()!= "0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b":
        raise ValueError("wrong fixed R18 libsodium ZIP")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        dll_bytes=z.read("libsodium/x64/Release/v143/dynamic/libsodium.dll")
    if hashlib.sha256(dll_bytes).hexdigest()!= "cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9":
        raise ValueError("wrong fixed x64 sodium binary")
    report["stage"]="integrated_31"
    args=sys.argv[:]
    try:
        sys.argv[:]=sys.argv[:1]
        r.main(report["integrated_31"])
    finally:
        sys.argv[:]=args
    report["stage"]="combination_source_verify"
    with tempfile.TemporaryDirectory(prefix="r27-") as tmp:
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
        report["stage"]="FILE_delivery_R24"
        (obj/"libsodium.dll").write_bytes(dll_bytes)
        file24=json_line(checked(py_path+["test_file_delivery_r24.py",str(obj),dll_sha],file,env))
        if file24["status"]!="PASS" or file24["scope"]!="synthetic_only" or any(
               file24[k] is not False for k in ("accepted","released","real_role")):
            raise ValueError("unexpected FILE delivery acceptance")
        report["applicable_regression"]["FILE_delivery_R24"]=file24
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
        for rel in r.R23_DEV_INPUTS + r.R24_DEV_INPUTS[:2] + r.R25_Q02 + r.R26_Q02:
            source=dev/rel
            shutil.copyfile(source,qdir/source.name)
        for script,args in [
            ("test_personal_read_r19.py",[]),
            ("test_held_read_r20.py",[]),
            ("test_observe_finished_fixture_r20.py",[str(target),str(qdir)]),
            ("test_workspace_selection_r21.py",[str(target),str(qdir)]),
            ("test_selected_native_context_r22.py",[str(target)]),
            ("test_context_state_r23.py",[str(target)]),
            ("test_context_reconcile_r24.py",[str(target)]),
            ("test_context_coverage_r25.py",[str(target)]),
            ("test_selected_index_r26.py",[str(target)]),
        ]:
            report["stage"]=script
            row=json_line(checked(py+[script,*args],qdir,env))
            require_isolated(row)
            if script in ("test_context_coverage_r25.py","test_selected_index_r26.py") and row["status"]!="PASS":
                raise ValueError("unexpected Q02 scope witness status")
            report["applicable_regression"][script]=row
        report["stage"]="shared_held_policy_R24"
        qshared=root/"policy";qshared.mkdir()
        for rel in (r.R24_DEV_INPUTS[-3:] + [p for p in r.R23_DEV_INPUTS
                                             if p.endswith("/held_acl_r20.py")]):
            source=dev/rel
            shutil.copyfile(source,qshared/source.name)
        helper=root/"file"/".handoff/model-tools/q04-nc05-held-primary-probe-r1/q04_held_primary_probe.py"
        shutil.copyfile(helper, qshared/helper.name)
        native_loan=file/"native_original_handoff.py"
        shutil.copyfile(native_loan, qshared/native_loan.name)
        policy=json_line(checked(py+["test_held_policy_r24.py"],qshared,env))
        if policy["status"]!="passed_synthetic_only" or any(
                policy[k] is not False for k in ("qualified","production","accepted")):
            raise ValueError("unexpected held policy scope")
        report["applicable_regression"]["shared_held_policy_R24"]=policy
        for rel in r.R25_SHARED:
            src=dev/rel
            shutil.copyfile(src,qshared/src.name)
        report["stage"]="shared_held_reader_R25"
        held=json_line(checked(py+["test_held_reader_r25.py"],qshared,env))
        require_isolated(held)
        if held["status"]!="passed_synthetic_only" or held["policy_positive_observed"] is not False: raise ValueError("unexpected held-reader status")
        report["applicable_regression"]["shared_held_reader_R25"]=held
        report["stage"]="FILE_ordered_delivery_R25"
        file25=json_line(checked(py_path+["test_ordered_delivery_r25.py",str(obj),dll_sha,str(qshared)],file,env))
        require_isolated(file25)
        if file25["status"]!="PASS": raise ValueError("unexpected FILE R25 status")
        report["applicable_regression"]["FILE_ordered_delivery_R25"]=file25
        for rel in r.R26_SHARED:
            src=dev/rel
            shutil.copyfile(src,qshared/src.name)
        report["stage"]="shared_state_continuity_R26"
        cont=json_line(checked(py+["test_state_continuity_r26.py"],qshared,env))
        require_isolated(cont)
        if (cont["suite"]!="continuity-r26" or cont["ok"] is not True or cont["synthetic"] is not True\
                or cont["host_restore"]!="UNPROVEN_REQUIRES_EXTERNAL_ANCHOR"):
            raise ValueError("continuity suite or restore boundary mismatch")
        report["applicable_regression"]["shared_state_continuity_R26"]=cont
        report["stage"]="FILE_commission_R26"
        file26=json_line(checked(py_path+["test_file_commission_r26.py",str(obj),dll_sha,str(qshared)],file,env,240))
        require_isolated(file26)
        if file26["status"]!="PASS" or file26["full_restore_proven"] is not False or file26["pipe_pid_binding"] is not True:
            raise ValueError("unexpected FILE R26 status")
        report["applicable_regression"]["FILE_commission_R26"]=file26
        report["stage"]="Q04_custody_R24"
        q04=root/"dev"/".handoff/model-tools/q04-custody-r24"
        local_vendor=root/"vendor-r18.zip"
        local_vendor.write_bytes(archive)
        custody=json_line(checked(py+["run.py",str(local_vendor)],q04,env,240))
        if custody["status"]!="passed_synthetic_only" or any(
               custody[k] is not False for k in ("production_bound","accepted","nc05_run")):
            raise ValueError("unexpected Q04 custody fixture verdict")
        report["applicable_regression"]["Q04_custody_R24"]=custody
        report["stage"]="Q04_enrollment_R25"
        q04_25=root/"dev"/".handoff/model-tools/q04-enrollment-r25"
        enroll=json_line(checked(py+["run.py",str(local_vendor)],q04_25,env,240))
        require_isolated(enroll)
        if enroll["status"]!="passed_synthetic_only" or enroll["historical"]!="UNKNOWN/HOLD": raise ValueError("unexpected Q04 enrollment status")
        report["applicable_regression"]["Q04_enrollment_R25"]=enroll
        report["stage"]="Q04_native_roles_R26"
        q04_26=root/"dev"/".handoff/model-tools/q04-controller-r26"
        local_sqlite=root/"vendor-sqlite.zip"
        local_sqlite.write_bytes(sqlite_bytes)
        roles=json_line(checked(py+["run.py",str(local_sqlite),str(local_vendor),str(dev)],q04_26,env,300))
        require_isolated(roles)
        if roles["status"]!="ARCHIVES_VERIFIED_RELEASE_UNBOUND" or roles["history"]!="UNKNOWN/HOLD" or roles["eligible"] is not False:
            raise ValueError("unexpected native role verdict")
        for name,count in (("controller",6),("executor",5)):
            role=roles["roles"][name]
            if (role["release_image_linked"] is not False or
                    role["link"]["negative_link_confirmed"] is not True or
                    role["link"]["loaded"] is not False or len(role["link"]["expected_unbound"])!=count):
                raise ValueError("native role exclusion mismatch: "+name)
        observer=roles["roles"]["observer"]
        if (observer["release_image_linked"] is not False or
                observer["link"]["crt_private_link"] is not True or observer["link"]["loaded"] is not False
                or observer["link"]["exports"] is not False or observer["link"]["standalone_entry"] is not False):
            raise ValueError("unexpected observer evidence")
        report["applicable_regression"]["Q04_native_roles_R26"]=roles
        report["stage"]="Q04_prelink_R26"
        prelink=root/"dev"/".handoff/model-tools/q04-release-r26"
        gate=json_line(checked(py+["test_prelink.py",cl,"--details"],prelink,env,240))
        require_isolated(gate)
        if (gate["status"]!="passed_synthetic_only" or gate["link_verified"] is not False or
                gate["candidate_link_eligible"] is not False or gate["error"]!="NO_APPROVAL" or gate["nc05_run"] is not False):
            raise ValueError("unexpected Q04 prelink scope")
        report["applicable_regression"]["Q04_prelink_R26"]=gate
        report["stage"]="FILE_trusted_continuity_R27"
        c27=dev/".handoff/model-tools/w07-continuity-r27"
        ref=dev/"_r26_file_reference"
        ref.mkdir()
        for n in ("file_commission_r26.py","test_file_commission_r26.py"):
            shutil.copyfile(file/n,ref/n)
        row=json_line(checked(py+["test_r27.py"],c27,env,240))
        require_isolated(row)
        if (row["ok"] is not True or row["suite"]!="FILE-continuity-r27" or row["network"] is not False
                or row["total_restore"]!="UNPROVEN" or row["live_snapshot"]!="UNPROVEN"):
            raise ValueError("unexpected R27 containment")
        report["applicable_regression"]["FILE_trusted_continuity_R27"]=row
        report["stage"]="FILE_native_boundary_R27"
        native=json_line(checked(py+["test_native_file_r27.py",str(obj),dll_sha,str(qshared),str(file),str(c27)],c27,env,240))
        require_isolated(native)
        if (native.get("status")!="PASS" or native["b23_sha256"]!=dll_sha or native["real_roles"] is not False
                or native["independent_rollback_proven"] is not False or native["observations"][0]["cursor"]!=102000):
            raise ValueError("unexpected R27 native boundary result")
        report["applicable_regression"]["FILE_native_boundary_R27"]=native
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
