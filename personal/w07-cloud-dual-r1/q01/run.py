"""Offline lab runner from trusted exact LF Git bytes, existing compiler environment only."""
import hashlib,json,os,platform,re,subprocess,sys,tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PIN={
    "Q01-Commissioned-D1-20261212/commissioned_d1.inc":"7cdeeb0bd368e37b4f0245666af09744c921eb5a7239dfe99a3d46dc5e91f7a5",
    "Q01-Commissioned-D2-20261212/read_window.inc":"1ba650fc8d85a5f850e8e1dfeda72bc74a5627146d6f737e4243d4ebb8985bb4"}
def require(ok,reason):
    if not ok: raise RuntimeError(reason)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def run():
    require(len(sys.argv)==1,"no arguments")
    sources={k:(ROOT/".handoff/checkpoints"/k).read_bytes() for k in PIN}
    require(all(digest(b)==PIN[k] for k,b in sources.items()),"baseline drift")
    d1=next(iter(sources.values())).decode("ascii")
    impl=(HERE/"sealed_d1.inc").read_text("ascii")
    declarations=d1.split("namespace sealed {",1)[1].split("}",1)[0].strip().splitlines()
    for decl in declarations:
        prefix,params=decl.strip().split("(")
        parts=params.split(")")[0].split(",")
        pattern=re.escape(prefix)+r"\("+",".join(re.escape(t)+r" [A-Za-z_]+" for t in parts)+r"\) noexcept \{"
        require(len(re.findall("^"+pattern,impl,re.M))==1,"D1 signature "+prefix)
    require(len(declarations)==5,"D1 count")
    result={}
    windows=sys.platform=="win32"
    with tempfile.TemporaryDirectory(prefix="df-q01-build-") as td:
        folder=Path(td)
        exe=folder/("q01_fixture.exe" if windows else "q01_fixture")
        cc=(["cl","/nologo","/std:c++17","/EHsc","/W4","/D_WIN32_WINNT=0x0A00",
             "/DUNICODE","/D_UNICODE","/Fe:q01_fixture.exe",str(HERE/"fixture.cpp"),
             "/link","winsqlite3.lib","bcrypt.lib"] if windows else
            ["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",str(HERE/"fixture.cpp"),
             "-l:libsqlite3.so.0","-lcrypto","-o",str(exe)])
        subprocess.run(cc,cwd=folder,timeout=55,check=True)
        binary=digest(exe.read_bytes())
        def lab():
            return tempfile.TemporaryDirectory(prefix="df-q01-lab-",dir=td)
        def call(folder,action,code=0):
            pr=subprocess.run([str(exe),action],cwd=folder,timeout=8,capture_output=True)
            require(pr.returncode==code,action+":"+str(pr.returncode))
            if action=="init":result["engine"]=pr.stdout.decode("ascii").strip()
            return pr.returncode
        with lab() as session:
            call(session,"init");call(session,"acquire");call(session,"denials")
            result["guard_denials_and_pin_drift"]=True
            backup=Path(session,"fixture.db").read_bytes()
            children=[subprocess.Popen([str(exe),"race"],cwd=session) for _ in range(2)]
            codes=sorted(p.wait(timeout=8) for p in children)
            require(codes==[0,79],"single winner: "+str(codes))
            result["two_contenders"]=codes
            call(session,"spent");call(session,"terminal");call(session,"finish");call(session,"closed")
            result["terminal_ack_restart_and_finish"]=True
            with lab() as older:
                Path(older,"fixture.db").write_bytes(backup)
                call(older,"prior")
                result["stale_copy_rejected_against_separate_fixture_head"]=True
        for label,ops in {"partial":[("interrupted",70),("uncommitted",0)],
                   "commit_lost":[("lost_return",71),("spent",0)],
                   "takeover":[("takeover",0)],
                   "ack_change":[("race",0),("terminal",0),("invalid_ack",0)]}.items():
            with lab() as session:
                call(session,"init");call(session,"acquire")
                result[label]=[call(session,k,v) for k,v in ops]
        if "DF_Q01_BUILD_OUT" in os.environ:
            dest=Path(os.environ["DF_Q01_BUILD_OUT"])
            require(windows and dest.is_absolute() and dest.resolve(strict=True)==dest
                    and dest.is_dir() and not any(dest.iterdir()),"fresh build output")
            with (dest/exe.name).open("xb") as f:
                f.write(exe.read_bytes())
            require(digest((dest/exe.name).read_bytes())==binary,"output drift")
    require(not folder.exists(),"workdir cleanup")
    return dict(scope="Q01_DURABLE_CORE_ONLY",platform=platform.system(),architecture=platform.machine(),
        executable_sha256=binary,source_sha256={k:digest((HERE/k).read_bytes()) for k in
              ("sealed_store.hpp","sealed_d1.inc","fixture.cpp","run.py")},
        D1_text_signatures=5,baseline=PIN,cases=result,cleanup="temp_absent",
        authority="fixture_only",witness="fixture_only",independent_custody=False,legacy_claim_sql=False,
        live_anti_rollback=False,private_adapter_linked=False,original_host=False,dispatch=False,
        retry=False,acceptance=False,decision="HOLD_NO_LINK")
if __name__=="__main__":
    print("DF_Q01_SEALED_RESULT "+json.dumps(run(),sort_keys=True,separators=(",",":")))
