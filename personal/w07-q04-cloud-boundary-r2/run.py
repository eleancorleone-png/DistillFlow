"""Linux synthetic tests or Windows compile-only undefined-provider check."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
SRC=HERE/"read33_held_effect_r2.c"
TEST=HERE/"test_read33_held_effect_r2.c"
EXPECTED={"df_q04_read33_acquire_verified_lease_r1","df_q04_read33_confirm_verified_lease_r1",
          "df_q04_read33_consume_and_read_r2"}
EXPORTS={"df_q04_read33_once_r2","df_q04_read33_wipe_r2"}

def require(ok):
    if not ok: raise RuntimeError("HOLD: source or object mismatch")
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    require(len(sys.argv)==1)
    c=SRC.read_text("ascii")
    require(not any(s in c for s in ("ReadFile","CreateFile","ReOpenFile","read33_read(")))
    out=dict(schema="df.q04.held-effect.consumer.r2",baseline="e63eac10bff775d8dc34de01ae3db1388613ce76",
             original_blob="a44144defc0fc859a1910a742fd4a71aaf1278bd",
             test_original_blob="2e22672c65c87c0686b69764a674e05166a75361",
             source={p.name:digest(p) for p in (SRC,TEST,Path(__file__))},
             authority=False,production_provider_linked=False,real_read=False,
             private_custody=False,original_host=False,dispatch=False,acceptance=False,
             decision="HOLD_CONSUME_AND_READ_SOURCE_REQUIRED")
    with tempfile.TemporaryDirectory(prefix="df-read33-r2-") as folder:
        d=Path(folder)
        def run(*args):
            return subprocess.run(args,cwd=d,check=True,timeout=30,stdout=subprocess.PIPE).stdout
        if sys.platform=="win32":
            os.environ["VSLANG"]="1033"
            run("cl","/nologo","/c","/TC","/W4","/WX","/D_WIN32_WINNT=0x0A00",str(SRC),"/Fow.obj")
            lines=run("dumpbin","/nologo","/symbols","w.obj").decode("ascii","replace")
            require(not re.search(r"(?:ReadFile|CreateFile|ReOpenFile|NtReadFile|ZwReadFile)",lines))
            undef=set();defined=set()
            for m in re.finditer(r"^\s*[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+(\S+).*\bExternal\s+\|\s+(df_q04_\w+)(?:\s|$)",lines,re.M):
                section,sym=m.groups()
                if section=="UNDEF":undef.add(sym)
                elif section.startswith("SECT"):defined.add(sym)
            require(undef==EXPECTED and defined==EXPORTS)
            out.update(kind="windows_compile_only",executions=0,undefined=sorted(undef),
                       defined=sorted(defined),direct_read_import=False,object_sha256=digest(d/"w.obj"))
        else:
            require(sys.platform=="linux")
            run("gcc","-std=c11","-Wall","-Wextra","-Werror","-pedantic",str(TEST),"-o","lab")
            for mode in range(24): run(str(d/"lab"),str(mode))
            out.update(kind="linux_fixture_only",cases=24,fixture_digest_only=True,
                       fixture_calls_not_authority=True)
    require(not d.exists())
    return out
if __name__=="__main__":
    print("DF_Q04_HELD_EFFECT "+json.dumps(main(),sort_keys=True,separators=(",",":")))
