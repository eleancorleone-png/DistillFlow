"""Build the fixed read-only SQLite continuity experiment. No external DB input."""
from pathlib import Path
import hashlib,json,platform,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
STORE="a270afa073e6857ba152d6808353049099aaf97e3e0bf41cf22e04fb308441b1"
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run():
    if len(sys.argv)!=1 or sha(HERE.parent/"sealed_store.hpp")!=STORE:
        raise SystemExit("input drift")
    win=sys.platform=="win32"
    with tempfile.TemporaryDirectory(prefix="df-q01-cut-") as folder:
        d=Path(folder)
        out=d/("held_test.exe" if win else "held_test")
        src=str(HERE/"held_test.cpp")
        cmd=(["cl","/nologo","/std:c++17","/EHsc","/W4","/D_WIN32_WINNT=0x0A00",
              "/DUNICODE","/D_UNICODE","/Fe:held_test.exe",src,
              "/link","winsqlite3.lib","bcrypt.lib"] if win else
             ["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-pthread",
              src,"-l:libsqlite3.so.0","-lcrypto","-o",str(out)])
        subprocess.run(cmd,cwd=d,timeout=55,check=True)
        binary=sha(out)
        with tempfile.TemporaryDirectory(prefix="df-q01-open-",dir=d) as session:
            p=subprocess.run([str(out)],cwd=session,stdout=subprocess.PIPE,timeout=15,check=True)
            marker,probes,sqlite=p.stdout.decode("ascii").split()
            if marker!="CUT" or int(probes)!=(22 if win else 18):
                raise SystemExit("unexpected probe count: "+repr(p.stdout))
    if d.exists(): raise SystemExit("temp remains")
    return dict(scope="Q01_SEALED_SAMPLE_CURRENT_HELD_OPEN_COMPONENT",
       baseline="4f3b60514305a410cb7611b74fee8e375af6739c",sealed_store_sha256=STORE,
       source_sha256={k:sha(HERE/k) for k in ("held_open.hpp","held_test.cpp","run.py")},
       os=platform.system(),binary_sha256=binary,sqlite=sqlite,checks=int(probes),
       same_open_lifetime=True,reopen_rejected=True,unrelated_commit_detected=True,
       windows_native_handle_and_file_id="lab_pass" if win else "not_run",
       unix_vfs_move="not_run" if win else "lab_pass",
       cleanup="temp_absent",dispatch=False,private_adapter_linked=False,
       authenticated_enrollment=False,actual_source_lock=False,original_host=False,
       acceptance=False,decision="HOLD_NO_LINK")
if __name__=="__main__":
    print("DF_Q01_HELD_RESULT "+json.dumps(run(),sort_keys=True,separators=(",",":")))
