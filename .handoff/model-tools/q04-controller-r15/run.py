"""python -I -B run.py sqlite-amalgamation-3500400.zip [libsodium-1.0.21-msvc.zip]
No downloads, production runs, registration, or use of caller state. Windows:
x64 MSVC prompt; the optional pinned sodium *import lib* enables a distinct
executor negative link. Never use a synthetic executable as a native role.
"""
import hashlib, io, json, os, re, runpy, sqlite3, subprocess, sys, tempfile, zipfile
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(HERE/"closure_r16.py"))
WIN = sys.platform == "win32"
ROOT = HERE.parents[2]
SQL = "1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032"
ENV = {k:v for k,v in os.environ.items() if k.upper() not in {"CL","_CL_","LINK","_LINK_"}}
PROVIDER = ["df_nc05_authenticated_held_cut_r15", "df_nc05_protected_reject_slot_r1",
            "df_nc05_protected_nc05_only_at_use_r1", "df_nc05_protected_retire_controller_r1",
            "df_nc05_protected_server_snapshot_r1", "df_nc05_protected_server_retire_r1"]
EXEC = ["df_nc05_trusted_borrow_controller_enrollment_byte_r2",
        "df_nc05_trusted_confirm_controller_enrollment_byte_r2",
        "df_nc05_custody_acquire_authenticated_registration_read_lease_r1",
        "df_nc05_custody_confirm_current_registration_read_lease_r1",
        "df_nc05_qualified_registrar_ed25519_root_r1"]
COMMON = ["slot_r15.c","server_lifecycle.c","codec.c","nc05_at_use_r1.c"]
CL = ["cl.exe","/nologo","/std:c11","/TC","/MD","/I.","/utf-8","/Od",
      "/D_WIN32_WINNT=0x0A00","/D_CRT_SECURE_NO_WARNINGS"]

def require(ok, why):
    if not ok:
        raise RuntimeError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def replace(t, old, new):
    require(t.count(old)==1, "unexpected_source_shape:"+str(old))
    return t.replace(old, new)

def project(w):
    # Derive a separate matcher from the pinned transport. It returns a veto
    # on bad/partial I/O even when the old disposition was merely RETIRE.
    rx=(w/"nc05_controller_rx_r1.c").read_text()
    rx=replace(rx,"void df_nc05_controller_receive_once_r1(void) {",
               "BOOL df_nc05_receive_match_r15(void) {\n    BOOL matched = FALSE;")
    rx=replace(rx,"if (limit <= start) return;","if (limit <= start) return FALSE;")
    rx=replace(rx,"if (!s) return;","if (!s) return FALSE;")
    rx=replace(rx,"/* ACK is a transport hint only. Ignore even a successful write. */\n"
               "        (void)transfer(s, TRUE, limit, &end);",
               "/* I/O may veto. No authority or delivery evidence. */\n"
               "        matched = transfer(s, TRUE, limit, &end) && matches(s->request, &post);")
    rx=replace(rx,"df_nc05_rx_retire_r1(s, end);",
               "df_nc05_rx_retire_r1(s, end);\n    return matched && end == DF_RX_RETIRE;")
    server=(w/"nc05_server_channel_r1.c").read_text()
    server=replace(server,"void df_nc05_server_handshake_once_r1(void) {",
                   '#include "slot_r15.h"\n#include "channel_join_r15.inc"\n'
                   "void df_nc05_server_handshake_once_r1(void) {")
    server=replace(server,"df_nc05_controller_receive_once_r1();","receive_then_join_r15();")
    # Keep the executor alive during at-use, within its original loan only.
    lender=(w/"nc05_ipc_lender_byte_r2.c").read_text()
    lender=replace(lender,"static volatile LONG attempted;",
                   'static volatile LONG attempted;\n#include "peer_hold_r15.inc"')
    lender=replace(lender,"out->pipe = pipe;",
                   "held_controller=e.controller_process;\n    held_until=limit;\n    out->pipe = pipe;")
    executor=(w/"executor_entry_r2.c").read_text()
    executor=replace(executor,"int wmain(","void df_nc05_peer_hold_r15(void);\nint wmain(")
    executor=replace(executor,"return HOLD_PROVIDER_RETURNED;",
                     "df_nc05_peer_hold_r15();\n    return HOLD_PROVIDER_RETURNED;")
    result={}
    for name,t in [("rx_r15.c",rx),("server_r15.c",server),
                   ("lender_r15.c",lender),("executor_r15.c",executor)]:
        (w/name).write_bytes(t.encode())
        result[name]=sha(t.encode())
    return result

def stage(w):
    pins=json.loads((HERE/"inputs.json").read_text())
    for path,digest in pins.items():
        b=(ROOT/path).read_bytes().replace(b"\r\n",b"\n")
        require(sha(b)==digest,path)
        name=Path(path).name
        if name=="windows.h":
            if WIN:
                continue
            b=replace(b,b"struct {int stub;} OVERLAPPED;",b"struct {HANDLE hEvent;} OVERLAPPED;")
        if name in {"nc05_native_fixed_port_r1.h","nc05_held_registration_review_r1.h",
                    "nc05_trusted_registration_read_lease_r1.h"}:
            # Preserve relative includes in archived registration headers.
            sub=w/Path(path).parent.name
            sub.mkdir()
            (sub/name).write_bytes(b)
            if name!="nc05_native_fixed_port_r1.h":
                continue
        (w/name).write_bytes(b)
    for name in ["slot_r15.h","slot_r15.c","synthetic.c","channel_join_r15.inc","peer_hold_r15.inc","test_peer_hold.c"]:
        (w/name).write_bytes((HERE/name).read_bytes())
    if WIN:
        for name in ("observer_r16.h","observer_r16.c","test_observer_r16.c",
                     "protected_r16.h","protected_r16.c","test_protected_r16.c"):
            (w/name).write_bytes((HERE/name).read_bytes())
    data=Path(sys.argv[1]).read_bytes()
    require(sha(data)==SQL,"sqlite_pin")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in ("sqlite3.h","sqlite3.c"):
            (w/name).write_bytes(z.read("sqlite-amalgamation-3500400/"+name))
    return project(w)

def invoke(w,args,negative=False):
    r=subprocess.run(args,cwd=w,env=ENV,stdin=subprocess.DEVNULL,timeout=120,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if (r.returncode==0)==negative:
        print(r.stdout.decode(errors="replace")[-4500:],file=sys.stderr)
        raise RuntimeError("unexpected exit: "+str(r.returncode)+" cmd="+str(args))
    return r.stdout

def negative(w,role,objs,expected,libs):
    out=invoke(w,["link.exe","/nologo","/incremental:no","/opt:noref",
                  "/subsystem:console","/out:"+role+".exe",*objs,*libs],True)
    lines=out.decode(errors="replace").splitlines()
    errors=[s for s in lines if "LNK" in s]
    missing=[s for s in errors if re.search(r"LNK(?:2001|2019):",s)]
    require(not (w/(role+".exe")).exists() and
            any("LNK1120:" in s for s in errors) and len(missing)+1==len(errors) and
            all(any(re.search(r"\b"+sym+r"\b",line.split(" referenced in function")[0])
                    for line in missing) for sym in expected) and
            all(any(re.search(r"\b"+sym+r"\b",line.split(" referenced in function")[0]) for sym in expected)
                for line in missing),errors)
    return {"expected_unbound":expected,"negative_link_confirmed":True,
            "link_diagnostics":[s.replace(str(w),"<temp>") for s in errors],
            "loaded":False}

def native(w,rec):
    sources=COMMON+["controller_transport_entry_r1.c","server_r15.c","rx_r15.c","nc05_control_hash_r1.c"]
    invoke(w,CL+["/c",*sources])
    objs=[s[:-2]+".obj" for s in sources]
    rec["controller"]=negative(w,"controller",objs,PROVIDER,["sqlite3.obj","bcrypt.lib","advapi32.lib"])
    CHECK["controller"](w,rec,invoke,CL,negative,objs,PROVIDER)
    CHECK["observer"](w,rec,invoke,CL)
    if len(sys.argv)!=3:
        return
    vendor=json.loads((w/"libsodium-msvc-vendor-package-pin-r1.json").read_text())["actual"]
    b=Path(sys.argv[2]).read_bytes()
    require(sha(b)==vendor["archive_sha256"],"vendor hash")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for name in z.namelist():
            if name.startswith("libsodium/include/") and name.endswith(".h"):
                dst=w/Path(name).relative_to("libsodium/include")
                require(dst.resolve().is_relative_to(w),"header path")
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(z.read(name))
        lib=vendor["possible_vs2022_libraries"][0]
        data=z.read(lib["member"])
        require(sha(data)==lib["sha256"],"import lib")
        (w/"libsodium.lib").write_bytes(data)
    sources=["executor_r15.c","nc05_ipc_client_byte_r2.c","lender_r15.c",
             "nc05_held_registration_review_r2_c5287_candidate.c","nc05_registration_cut_r1.c"]
    invoke(w,CL+["/c","/Iq04-nc05-native-registration-provider-r1","/Iq04-nc05-held-registration-review-r1",*sources])
    rec["executor"]=negative(w,"executor",[s[:-2]+".obj" for s in sources],EXEC,
                             ["libsodium.lib","bcrypt.lib","advapi32.lib"])
    CHECK["executor"](w,rec,[s[:-2]+".obj" for s in sources],EXEC)

def fixture(w,rec):
    ref=runpy.run_path(str(w/"nc05_consume.py"))
    fields=[bytes.fromhex(ref[k]) for k in ("PROFILE","SCHEDULE")]
    pins=ref["Pins"](1,*fields,*(bytes([i])*32 for i in range(3,15)),7,10,30)
    binding=ref["_binding"](pins)
    def const(name,b):
        return "static const unsigned char "+name+"[32]={"+",".join(map(str,b))+"};\n"
    (w/"constants.h").write_text(const("profile",fields[0])+const("schedule",fields[1])+const("binding",binding))
    # The synthetic executable has NO production controller/server entry,
    # executor or observer. All protected dependencies are test-local names.
    defs=["DF_R15_SYNTHETIC_ONLY"]+[s+"=synthetic_"+s for s in PROVIDER]
    if WIN:
        exe=w/"synthetic.exe"
        sources=["synthetic.c",*COMMON,"nc05_control_hash_r1.c"]
        # /TC applies to every compiler input. Keep COFF and import libraries
        # out of the C compiler command, and link only this synthetic image.
        invoke(w,CL+["/c",*["/D"+s for s in defs],*sources])
        invoke(w,["link.exe","/nologo","/subsystem:console","/out:synthetic.exe",
                  *[name[:-2]+".obj" for name in sources],"sqlite3.obj","bcrypt.lib"])
    else:
        exe=w/"synthetic"
        invoke(w,["cc","-std=c11","-pedantic","-Wall","-Wextra","-Werror","-I.",
                  *["-D"+s for s in defs],"synthetic.c",*COMMON,"sqlite3.o",
                  "-lcrypto","-lm","-ldl","-pthread","-o",str(exe)])
    if WIN:
        invoke(w,CL+["/DDF_R15_SYNTHETIC_ONLY","/Fehold.exe","test_peer_hold.c"])
    else:
        invoke(w,["cc","-std=c11","-Wall","-Wextra","-Werror","-I.","-DDF_R15_SYNTHETIC_ONLY",
                  "test_peer_hold.c","-o","hold"])
    invoke(w,[str(w/("hold.exe" if WIN else "hold"))])
    rec["bounded_peer_hold_logic_synthetic"]=True
    rec["synthetic_image_sha256"]=sha(exe.read_bytes())
    cases=["matched","bad_request","post_drift","short_ack","peer_lost","no_cut",
           "bad_binding","wrong_process","wrong_endpoint","ticket_drift","revoked_after_pending",
           "tick_rollback","exclusive_expiry","unknown_disposition","pending","already_consumed",
           "uncertain_io","issuer_drift","retire_outcome_unknown"]
    rec["case_final_phases"]={}
    rec["case_server_retire_fixture"]={}
    for i,name in enumerate(cases):
        run=w/name
        run.mkdir()
        db=run/"fixture.db"
        initial="PENDING" if i==14 else "CONSUMED" if i==15 else "READY"
        tick=14 if i==15 else None
        receipt=ref["_receipt"](binding,14) if i==15 else None
        with closing(sqlite3.connect(db)) as c:
            c.execute(ref["DDL"])
            c.execute("INSERT INTO nc05 VALUES(1,?,7,0,?,?,?)",(binding,initial,tick,receipt))
            c.commit()
        require(invoke(run,[str(exe),str(i)]).splitlines()==[b"R15_SYNTHETIC_HOLD"],name)
        if i in (0,9,11,12,13,18):
            initial,tick,receipt="CONSUMED",14,ref["_receipt"](binding,14)
        elif i==10:
            initial="PENDING"
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
            require(c.execute("SELECT * FROM nc05").fetchall()==[(1,binding,7,0,initial,tick,receipt)],name)
        rec["case_final_phases"][name]=initial
        rec["case_server_retire_fixture"][name]="quarantine" if i>=4 else "ordinary_retire"

def main():
    require(len(sys.argv)==2 or (WIN and len(sys.argv)==3),"expected SQLite zip [sodium zip on Windows]")
    rec={"lane":"Q04","platform":sys.platform,"history":"UNKNOWN","decision":"HOLD",
         "executor":"not_compiled","controller":"not_compiled","observer":"not_compiled",
         "sqlite_sha256":SQL,"nc05_run":False,"production_bound":False,"accepted":False}
    rec["graph_vetoes"]=CHECK["negatives"]()
    rec["release_roles_linked"]=False
    with tempfile.TemporaryDirectory(prefix="q04r15-") as tmp:
        w=Path(tmp).resolve()
        rec["projected_sha256"]=stage(w)
        if WIN:
            invoke(w,CL+["/c","sqlite3.c"])
            native(w,rec)
        else:
            invoke(w,["cc","-std=c11","-I.","-O0","-c","sqlite3.c"])
        fixture(w,rec)
    require(not w.exists(),"cleanup")
    rec.update(status="passed_synthetic_only",cleanup=True)
    print(json.dumps(rec,sort_keys=True))

if __name__=="__main__":
    main()
