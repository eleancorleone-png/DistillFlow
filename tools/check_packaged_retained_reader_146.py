"""Bounded hosted synthetic probe for the packaged custody reader."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bundle_installer as installer


def require(ok):
    if not ok:
        raise RuntimeError("DF146_PACKAGED_READER_HOLD")


def check_cli(*args):
    wrapper = ("import runpy,sys; from pathlib import Path; "
               "sys.argv=sys.argv[1:]; sys.path.insert(0,str(Path(sys.argv[0]).parent)); "
               "runpy.run_path(sys.argv[0],run_name='__main__')")
    result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", wrapper, *map(str,args)],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    require(result.returncode == 0 and not result.stderr and len(result.stdout) <= 32768)
    return json.loads(result.stdout)


def probe():
    source = Path(__file__).resolve().parents[1]
    product = "84546b409bb62dfeacf6783c691311d07be33762"
    runner_commit = os.environ["GITHUB_SHA"]
    unchanged = subprocess.run(["git","diff","--quiet",product,runner_commit,"--",
                                "distillflow","preview","tools/build_personal_cloud_bundle.py",
                                "tools/bundle_installer.py"], cwd=source,
                               stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
    require(unchanged.returncode==0 and not unchanged.stderr)
    require(os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_RUN_ATTEMPT") == "1")
    enc = lambda value: json.dumps(value,sort_keys=True,separators=(",",":"),
                                   ensure_ascii=False,allow_nan=False).encode("utf-8")+b"\n"
    digest = lambda raw: sha256(raw).hexdigest()
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as location:
        stage=Path(location)
        bundle=stage/"synthetic-candidate.zip"
        meta=check_cli(source/"tools/build_personal_cloud_bundle.py","--registration-candidate",
                       "--candidate-commit",product,"--output",bundle)
        require(meta["candidate_commit"] == product and meta["status"] == "PACKED_FILE_ONLY")
        raw=bundle.read_bytes()
        manifest,members=installer.verify(raw,meta["sha256"])
        module="distillflow/local_custody_reopen.py"
        provenance=json.loads(members["SOURCE-PROVENANCE.json"])
        require(provenance["candidate_commit"]==product and
                provenance["candidate_tree"]==meta["candidate_tree"] and
                module in members and "verify_retained_version" in members[module].decode("utf-8"))
        if os.name=="nt":
            # Use only the independently verified zip for Windows. This is not
            # an installation claim or a relaxation of installer account guards.
            import_root=bundle
        else:
            space=stage/"offline-install"
            space.mkdir()
            entry=source/"tools/bundle_installer.py"
            require(check_cli(entry,"init-workspace",space)["status"]=="WORKSPACE_READY")
            args=(bundle,"--sha256",meta["sha256"],"--workspace",space)
            require(check_cli(entry,"install",*args)["status"]=="FILES_INSTALLED_NOT_EXECUTED")
            actual=check_cli(entry,"verify-installed",*args)
            require(actual["status"]=="INSTALLED_TREE_MATCH" and actual["sha256"]==meta["sha256"])
            import_root=space/actual["workspace_relative_path"]
        case=dict(project_id="f39dcb53-4032-4422-b401-06f55027142a",
                  binding="b"*64,occurrence="a"*32,current="REVISION")
        body=dict(status="LOCAL_PREVIEW_ONLY",current="REVISION",
                  intent=[{"role":"goal","text":"Read blue demonstration cards."},
                          {"role":"confirmed","text":"Keep their order."}])
        reserve=case|dict(expected_body_sha256=digest(enc(body)))
        req=enc(dict(jsonrpc="2.0",id=5,method="tools/call",params={"name":"local_confirmed_intent_preview"}))
        res=enc(dict(jsonrpc="2.0",id=5,result=dict(isError=False,content=[
            dict(type="text",text=enc(body).decode().strip())])))
        a=enc(reserve)
        last=enc(dict(occurrence=case["occurrence"],terminal="CLEAN",reserve_sha256=digest(a),
                      request_sha256=digest(req),response_sha256=digest(res),sender_exit=0,responder_exit=0))
        envelope=enc([x.decode("utf-8") for x in (a,req,res,last)])
        pin=case|dict(key="synthetic/package",version="package-fixture",
                      version_sha256=digest(b"package-fixture"),size=len(envelope),sha256=digest(envelope))
        reader="""import hashlib,json,os,sys
root=os.path.normcase(os.path.realpath(sys.argv[1]))
sys.path.insert(0,root)
import distillflow.local_custody_reopen as reader
mod=os.path.normcase(os.path.realpath(reader.__file__))
if os.path.commonpath([root,mod])!=root: raise RuntimeError("WRONG_MODULE_ROOT")
data=json.loads(sys.stdin.buffer.read(65536))
data['raw']=bytes.fromhex(data['raw'])
print(reader.verify_retained_version(**data))
"""
        fixed=dict(pin=pin,reserve=reserve,version=pin["version"],raw=envelope.hex())
        for data,expected in ((fixed,b"LOCAL_RETAINED_VERSION_MATCH"),
                              (fixed|{"version":"different-version"},b"UNKNOWN"),
                              (fixed|{"raw":(b"?"+envelope[1:]).hex()},b"UNKNOWN")):
            ans=subprocess.run([sys.executable,"-I","-B","-S","-c",reader,str(import_root)],
                               cwd=stage,input=enc(data),capture_output=True,timeout=10)
            require(ans.returncode==0 and not ans.stderr and ans.stdout.strip()==expected)
        require(digest(bundle.read_bytes())==meta["sha256"])
        if os.name!="nt":
            require(check_cli(entry,"verify-installed",*args)["status"]=="INSTALLED_TREE_MATCH")
    print("DF146_VERIFIED_WINDOWS_ZIP_READER" if os.name=="nt"
          else "DF146_VERIFIED_LINUX_INSTALLED_READER")


if __name__=="__main__":
    probe()
