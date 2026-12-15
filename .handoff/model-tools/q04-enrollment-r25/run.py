"""Windows x64 MSVC: python -B -I -S run.py PINNED_SODIUM_ZIP [dev_checkout].
Actual native executor graph is linked ONLY negatively. Only the synthetic
standalone enrollment component test runs. No registration or NC05.
"""
import hashlib, io, json, os, runpy, sys, tempfile, zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
CASES=["signed_two_phase","provider_absent","revoked_at_use","different_release",
       "signed_attempt_changed","signed_controller_changed","signed_scope_changed",
       "signed_original_changed","signed_loan_changed","alias","extended_loan",
       "same_principal","wrong_nonce","wrong_phase","wrong_request_deadline",
       "custody_key_instead","replayed_signature","inheritable","over_budget",
       "caller_registration_drift","caller_deadline_drift"]
FRAME="nc05_held_registration_review_r2_c5287_cursor_r21"
EN="enrollment_r25.obj"
CU="custody_r24.obj"
PENDING={"df_nc05_qualified_registrar_ed25519_root_r1": sorted([CU,EN,FRAME+".obj"]),
         "df_q04_broker_current_custody_r24":[CU],
         "df_q04_release_policy_r24":[CU,EN],
         "df_q04_broker_current_enrollment_r25":[EN],
         "df_q04_controller_enrollment_public_key_r25":[EN]}
def require(ok,reason):
    if not ok:
        raise ValueError(reason)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def checked(path,digest):
    data=path.read_bytes().replace(b"\r\n",b"\n")
    require(sha(data)==digest,path.name)
    return data

def main():
    require(os.name=="nt" and len(sys.argv) in (2,3),"MSVC x64, pinned vendor ZIP [dev checkout]")
    require(not any(os.getenv(k) for k in ("CL","_CL_","LINK","_LINK_","LIBPATH_OVERRIDE")),"build overrides")
    dev=Path(sys.argv[2]).resolve() if len(sys.argv)==3 else HERE.parents[2]
    tools=dev/".handoff/model-tools"
    r15=tools/"q04-controller-r15"
    r24=tools/"q04-custody-r24"
    checked(r15/"run.py","d217aae32467faef50660e91a4ea12ddc30f0b4e2e50770085ac84949ace6221")
    checked(r15/"closure_r16.py","32386ddc68f628f94def005bc98c91973d2b5a428ce1f2e9d0e58d6b72b6d6f0")
    checked(r24/"run.py","13ae5477973eb521f3fa4d97d8a00c192fd5969efb932fd1058456331c6c6b3f")
    inputs=json.loads(checked(r15/"inputs.json","bff9d62a6f35c685ebe3a06b97f0eb8c0591c26b1d82d1d2f8c1bd39ea408565"))
    prev=runpy.run_path(str(r15/"run.py"))
    base=runpy.run_path(str(r24/"run.py"))
    run=base["run"]
    data=Path(sys.argv[1]).read_bytes()
    require(sha(data)==base["PIN"],"vendor archive")
    with tempfile.TemporaryDirectory(prefix="q25-") as t:
        w=Path(t).resolve(strict=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for name in z.namelist():
                if name.startswith("libsodium/include/") and name.endswith(".h"):
                    f=w/Path(name).relative_to("libsodium/include")
                    require(f.resolve().is_relative_to(w),"include path")
                    f.parent.mkdir(parents=True,exist_ok=True)
                    f.write_bytes(z.read(name))
            for file,pin in (("libsodium.lib",base["LIB"]),("libsodium.dll",base["DLL"])):
                b=z.read("libsodium/x64/Release/v143/dynamic/"+file)
                require(sha(b)==pin,file)
                (w/file).write_bytes(b)
        for name,pin in base["PINS"].items():
            dst=w/Path(name).name
            if name.startswith(base["M"]) and name.endswith(".h"):
                dst=w/Path(name).parent.name/dst.name
                dst.parent.mkdir(exist_ok=True)
            dst.write_bytes(checked(dev/".handoff"/name,pin))
        for name,pin in inputs.items():
            if Path(name).name in {"nc05_controller_rx_r1.c","nc05_server_channel_r1.c",
               "executor_entry_r2.c","nc05_ipc_lender_byte_r2.c","nc05_ipc_client_byte_r2.c",
               "nc05_ipc_client_byte_r2.h","nc05_controller_enrollment_byte_r2.h","nc05_ipc_wire_r1.h"}:
                (w/Path(name).name).write_bytes(checked(dev/name,pin))
        for file,pin in [("custody_r24.c","37924cf15add7629db14f1fc0b80d5fa8135c930b5a37d690ff10bcd561a3490"),
                         ("custody_r24.h","e9c5c7fbb1f0e45c412fce9d5806ba691655f783ce90cd5ce31d50fcdfb3e0db")]:
            (w/file).write_bytes(checked(r24/file,pin))
        peer="peer_hold_r15.inc"
        (w/peer).write_bytes(checked(r15/peer,"20a53c80ef6948f029b5ea8c5b3de6f7904c1707c4a63484831471503633b413"))
        derived=prev["project"](w)
        pins={}
        for file in ("enrollment_r25.c","enrollment_r25.h","test_enrollment_r25.c"):
            b=(HERE/file).read_bytes().replace(b"\r\n",b"\n")
            pins[file]=sha(b)
            (w/file).write_bytes(b)
        cl=prev["CL"]+["/c","/Iq04-nc05-native-fixed-entry-r1","/Iq04-nc05-native-registration-provider-r1","/Iq04-nc05-held-registration-review-r1"]
        src=["executor_r15","nc05_ipc_client_byte_r2","lender_r15","nc05_registration_cut_r1",FRAME]
        run(w,*cl,*[s+".c" for s in src])
        run(w,*cl,"/W4","/WX","custody_r24.c","enrollment_r25.c")
        objs=[s+".obj" for s in src]+[CU,EN]
        inventory=prev["CHECK"]["inventory"](w,objs,"executor",PENDING)
        parsed={n:prev["CHECK"]["CP"]["externals"]((w/n).read_bytes()) for n in objs}
        for name in prev["EXEC"][:4]:
            owner,user=(EN,"lender_r15.obj") if name in prev["EXEC"][:2] else (CU,"nc05_registration_cut_r1.obj")
            require(name in parsed[owner][0] and name in parsed[user][1],name)
        # The release graph only: no drivers, synthetic keys, replacement providers or test defines.
        deps=["libsodium.lib","bcrypt.lib","advapi32.lib"]
        link=prev["negative"](w,"unbound_executor",objs,sorted(PENDING),deps)
        run(w,"lib.exe","/nologo","/OUT:q04-enrollment-r25.lib",EN)
        # Exercise exactly the previous production .obj in isolation with explicitly synthetic dependencies.
        run(w,*cl,"/W4","/WX","/DQ04_ISOLATED_TEST_ONLY","test_enrollment_r25.c")
        run(w,"link.exe","/nologo","/incremental:no","/subsystem:console","/OUT:isolated.exe",
            "test_enrollment_r25.obj","q04-enrollment-r25.lib",*deps)
        for i,name in enumerate(CASES):
            require(run(w,str(w/"isolated.exe"),str(i)).splitlines()==[b"Q04_R25_ISOLATED_ONLY"],name)
        print(json.dumps(dict(status="passed_synthetic_only",production_bound=False,accepted=False,
            nc05_run=False,cases=CASES,component_sha256=sha((w/"q04-enrollment-r25.lib").read_bytes()),
            test_image_sha256=sha((w/"isolated.exe").read_bytes()),source=pins,archive=base["PIN"],
            executor_coff=inventory,executor_negative_link=link,legacy_consumer_symbols_bound=prev["EXEC"][:4],
            derived_executor={k:v for k,v in derived.items() if k in ("lender_r15.c","executor_r15.c")},
            remaining_binding_inputs=sorted(PENDING),historical="UNKNOWN/HOLD")))
if __name__=="__main__":
    main()
