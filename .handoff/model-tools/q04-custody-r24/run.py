"""Windows x64 MSVC. python -B -I -S run.py PINNED_SODIUM_ZIP [dev_checkout]
No download, process admission, registrar deployment or NC05 execution.
"""
import hashlib, io, json, os, pathlib, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
PIN = "0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b"
LIB = "c7bdcb0a9185ad5108e13ab6bd2801a5baad3e1c5a4a868e5bfbb37d009ec195"
DLL = "cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9"
CP = "checkpoints/DF6-W07-CONTROLLED-PROGRESS-00"
M = "model-tools/q04-"
PINS = {
    CP+"4/B/nc05_lease_continuity_r1.h":"2ff7586f4e0bf905fa9e7045c587a907dc4f5ef902f3d478d0f3b68508e85e64",
    CP+"4/B/nc05_registration_cut_r1.c":"bcd8e63c238f710ee28010d16bbf1ed5f0bf73053a9722df0851c1c6f68183a8",
    CP+"2/B/registration_wire_view.h":"980c2fd1a0ed3a16b3483a74ecb5e91ad0d68a485a109c3d84cb551ef72d3e0a",
    M+"nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h":"dff6d4c0fbd5b8810ba20e7d608a5d5ab9a04d641c8afebf576bac91867b89e0",
    M+"nc05-native-registration-provider-r1/nc05_trusted_registration_read_lease_r1.h":"0aa61e653cd795a9b73ec11ba0520e8d2aa4ca6221dbc15fa455f285e1e352ff",
    M+"nc05-held-registration-review-r1/nc05_held_registration_review_r1.h":"a5d11db3847c2e194a1e56411b0d23544b9c90ab6664d8af899f8b40a0b1ba9c",
    M+"registrar-cursor-r21/nc05_held_registration_review_r2_c5287_cursor_r21.c":"78a5c0ed66224d491cd3eeb0289f8613ca125bd94b7372e41c2383ca8f4360cc",
}
CASES = ["exact_read_only","absent","revoked_after","bad_signature","wrong_nonce",
         "wrong_phase","signed_generation_drift","wire_drift","release_drift",
         "replayed_signature","wrong_executor","wrong_file_id","bad_registrar_signature",
         "writable","wrong_signer","inheritable"]
def require(ok,why):
    if not ok:
        raise ValueError(why)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def run(w,*args):
    p = subprocess.run(args,cwd=w,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    if p.returncode:
        raise RuntimeError((args,p.returncode,p.stdout.decode(errors="replace")[-2500:]))
    return p.stdout
def main():
    require(os.name=="nt" and len(sys.argv) in (2,3),"windows x64; pinned zip and optional checkout")
    require(not any(os.environ.get(n) for n in ("CL","_CL_","LINK","_LINK_","LIBPATH_OVERRIDE")),"build overrides")
    dev = Path(sys.argv[2]).resolve() if len(sys.argv)==3 else HERE.parents[2]
    data=Path(sys.argv[1]).read_bytes()
    require(sha(data)==PIN,"vendor archive")
    with tempfile.TemporaryDirectory(prefix="q24-") as t:
        w=Path(t).resolve(strict=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for name in z.namelist():
                if name.startswith("libsodium/include/") and name.endswith(".h"):
                    f=w/Path(name).relative_to("libsodium/include")
                    require(f.resolve().is_relative_to(w),"include path")
                    f.parent.mkdir(parents=True,exist_ok=True)
                    f.write_bytes(z.read(name))
            for file,pin in (("libsodium.lib",LIB),("libsodium.dll",DLL)):
                b=z.read("libsodium/x64/Release/v143/dynamic/"+file)
                require(sha(b)==pin,file)
                (w/file).write_bytes(b)
        for name,pin in PINS.items():
            b=(dev/".handoff"/name).read_bytes().replace(b"\r\n",b"\n")
            require(sha(b)==pin,name)
            dst=w/Path(name).name
            if name.startswith(M) and name.endswith(".h"):
                dst=w/Path(name).parent.name/dst.name
                dst.parent.mkdir(exist_ok=True)
            dst.write_bytes(b)
        pins={}
        for file in ("custody_r24.c","custody_r24.h","test_custody_r24.c"):
            b=(HERE/file).read_bytes().replace(b"\r\n",b"\n")
            pins[file]=sha(b)
            (w/file).write_bytes(b)
        cl=["cl.exe","/nologo","/MD","/std:c11","/TC","/utf-8","/c","/W4","/WX","/I.",
            "/D_WIN32_WINNT=0x0A00","/Iq04-nc05-native-registration-provider-r1",
            "/Iq04-nc05-held-registration-review-r1"]
        run(w,*cl,"custody_r24.c")
        component="custody_r24.obj"
        run(w,"lib.exe","/nologo","/OUT:q04-custody-r24.lib",component)
        syms=run(w,"dumpbin.exe","/nologo","/symbols",component).decode(errors="replace")
        for name in ("df_nc05_custody_acquire_authenticated_registration_read_lease_r1",
                     "df_nc05_custody_confirm_current_registration_read_lease_r1"):
            require(any(x.endswith("| "+name) and "SECT" in x and "External" in x for x in syms.splitlines()),name)
        pending=["df_q04_broker_current_custody_r24","df_q04_release_policy_r24",
                 "df_nc05_qualified_registrar_ed25519_root_r1"]
        for name in pending:
            require(any(x.endswith("| "+name) and "UNDEF" in x for x in syms.splitlines()),name)
        frame="nc05_held_registration_review_r2_c5287_cursor_r21"
        run(w,*cl,"nc05_registration_cut_r1.c",frame+".c")
        run(w,*cl,"/DQ04_ISOLATED_TEST_ONLY","test_custody_r24.c")
        run(w,"link.exe","/nologo","/incremental:no","/subsystem:console","/OUT:isolated.exe",
            "test_custody_r24.obj","nc05_registration_cut_r1.obj",frame+".obj",
            "q04-custody-r24.lib","libsodium.lib","bcrypt.lib")
        for i,name in enumerate(CASES):
            d=w/name
            d.mkdir()
            require(run(d,str(w/"isolated.exe"),str(i)).splitlines()==[b"Q04_R24_ISOLATED_ONLY"],name)
            require(not list(d.iterdir()),"residue:"+name)
        print(json.dumps(dict(status="passed_synthetic_only",production_bound=False,accepted=False,
            nc05_run=False,cases=CASES,component_sha256=sha((w/"q04-custody-r24.lib").read_bytes()),
            test_image_sha256=sha((w/"isolated.exe").read_bytes()),source=pins,archive=PIN,
            remaining_binding_inputs=pending,historical="UNKNOWN/HOLD")))
if __name__=="__main__":
    main()
