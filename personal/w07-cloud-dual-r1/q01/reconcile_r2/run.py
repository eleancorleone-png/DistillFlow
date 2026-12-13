"""Fixed R1 fixture writer and independently built R2 read-only snapshot inspector."""
import hashlib,json,platform,subprocess,sys,tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASELINE="37759239aa53f779fc59505b3b9e35890ac63e58"
PIN={
    "sealed_store.hpp": "a270afa073e6857ba152d6808353049099aaf97e3e0bf41cf22e04fb308441b1",
    "sealed_d1.inc": "932fb08b49e6eaeae4496364a9d4009a7cbad5c0ddcbc9c3b78b00c04ea9cbe6",
    "fixture.cpp": "7349ab2d18b25520647050564e41dbbf4561d5c9dc709dbcf29afb5a0f1201b3",
    "run.py": "7e673700f0c8b3b2c4a4470bb931b34b2b27faa823c8d8a063e6ab94aadba3c4"
}
def require(ok,reason):
    if not ok: raise RuntimeError(reason)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def compile_lab(src,folder):
    windows=sys.platform=="win32"
    exe=folder/(src.stem+(".exe" if windows else ""))
    cc=(["cl","/nologo","/std:c++17","/EHsc","/W4","/D_WIN32_WINNT=0x0A00",
         "/DUNICODE","/D_UNICODE","/Fe:"+exe.name,str(src),
         "/link","winsqlite3.lib","bcrypt.lib"] if windows else
        ["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",str(src),
         "-l:libsqlite3.so.0","-lcrypto","-o",str(exe)])
    subprocess.run(cc,cwd=folder,timeout=55,check=True)
    return exe

def run():
    require(len(sys.argv)==1,"no arguments")
    require(all(digest(HERE.parent/k)==h for k,h in PIN.items()),"base drift")
    cases={}
    with tempfile.TemporaryDirectory(prefix="df-q01-r2-") as td:
        d=Path(td)
        producer=compile_lab(HERE.parent/"fixture.cpp",d)
        watch=compile_lab(HERE/"watch.cpp",d)
        binaries={e.stem:digest(e) for e in (producer,watch)}
        for label,actions in {
            "old":["init"],
            "acquired":["init","acquire"],
            "spent":["init","acquire","lost_return"],
            "takeover":["init","acquire","takeover"],
            "witness":["init","acquire","race","terminal"],
            "release":["init","acquire","race","terminal","finish"],
            "drift":["init","acquire","race","terminal","invalid_ack"]
        }.items():
            with tempfile.TemporaryDirectory(prefix="df-q01-lab-",dir=td) as folder:
                root=Path(folder)
                for action in actions:
                    p=subprocess.run([str(producer),action],cwd=root,capture_output=True,timeout=10)
                    require(p.returncode==(71 if action=="lost_return" else 0),
                            action+":"+str(p.returncode))
                require(sorted(p.name for p in root.iterdir())==["fixture.db"],"fixture residue")
                before=digest(root/"fixture.db")
                p=subprocess.run([str(watch),label],cwd=root,capture_output=True,timeout=10)
                require(p.returncode==0,label+":"+str(p.returncode))
                expected=1 if label=="drift" else (26 if label=="witness" else 24)
                require(p.stdout.decode("ascii").split()==["HOLD",label,str(expected)],
                        label+":"+repr(p.stdout))
                require(sorted(p.name for p in root.iterdir())==["fixture.db"] and
                        digest(root/"fixture.db")==before,"changed after read")
                cases[label]={"probes":expected,"db_sha256_before_and_after":before,
                              "readback":"HOLD","producer_last_exit":71 if label=="spent" else 0}
    require(not d.exists(),"cleanup")
    return dict(scope="READ_ONLY_R1_ESCROW_DIAGNOSTICS",platform=platform.system(),
        source_sha256={k:digest(HERE/k) for k in ("watch.hpp","watch.cpp","run.py")},
        baseline=BASELINE,pins=PIN,executables=binaries,cases=cases,db_byte_matches=len(cases),
        probes=sum(c["probes"] for c in cases.values()),cleanup="temp_absent",
        protected_origin_verified=False,unknown_effect_retried=False,actual_disposition_confirmed=False,
        private_adapter_linked=False,original_host=False,dispatch=False,acceptance=False,
        decision="HOLD_NO_LINK")
if __name__=="__main__":
    print("DF_Q01_RECONCILE_RESULT "+json.dumps(run(),sort_keys=True,separators=(",",":")))
