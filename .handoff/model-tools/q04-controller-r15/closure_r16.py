"""Build-only role checks; no image loading or admission.

Reuse CP001's x64 COFF parser + graph (not its historical artifact inventory).
Check actual references separately per image and link them, never combine two
wmain entries or two definitions of the attempt ABI. Graph edges are object
references, not control-flow evidence; CP001 deliberately omits non-df_ edges.
"""
import hashlib, re, runpy, struct
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]/"checkpoints"/"DF6-W07-CONTROLLED-PROGRESS-001"
for name,pin in [
    ("split_inventory.py","f20720400aa771ff652b7b69a34f10506cdca2cefed4603cfdf1e38b51011e4e"),
    ("build-pins.json","c3903d80e86f6cb0505b0fed8ef1d23def0dbbb8c1dd4330ca9ca7864cabbe8a")]:
    if hashlib.sha256((BASE/name).read_bytes().replace(b"\r\n",b"\n")).hexdigest()!=pin:
        raise ValueError(name)
CP=runpy.run_path(str(BASE/"split_inventory.py"))
check=CP["require"]
ROOT_LEASE="df_nc05_authority_read_lease_r16"
OBS=["observer_r16.obj","observer_private_cut_r1.obj"]
CONTROL="controller_transport_entry_r1.obj"
ATTEMPT=CP["ATTEMPT"]

def verify(objects,kind,ports):
    graph=CP["graph"](objects,list(objects))
    check(graph["project_undef"]==ports,"wrong consumer or root: "+str(graph["project_undef"]))
    def bind(sym,owner,user=None):
        check(sym in objects[owner][0],"owner:"+sym)
        if user:
            check(sym in objects[user][1],"user:"+sym)
    if kind=="executor":
        check(graph["entries"]=={"wmain":"executor_r15.obj"},"executor entry")
        bind(ATTEMPT,"nc05_ipc_client_byte_r2.obj","executor_r15.obj")
        bind("df_nc05_peer_hold_r15","lender_r15.obj","executor_r15.obj")
        bind("df_nc05_native_read_registration_r1","nc05_registration_cut_r1.obj","executor_r15.obj")
        check("__imp_sodium_init" in objects["executor_r15.obj"][1],"sodium init")
    elif kind in ("controller","controller16"):
        check(graph["entries"]=={"wmain":CONTROL},"controller entry")
        bind("df_nc05_server_handshake_once_r1","server_r15.obj",CONTROL)
        bind("df_nc05_receive_match_r15","rx_r15.obj","server_r15.obj")
        bind("df_nc05_join_r15","slot_r15.obj","server_r15.obj")
        bind(ATTEMPT,"nc05_at_use_r1.obj","slot_r15.obj")
        bind("df_nc05_control_enter_r1","slot_r15.obj","nc05_at_use_r1.obj")
        bind("df_nc05_control_hash_r1","nc05_control_hash_r1.obj","nc05_at_use_r1.obj")
        if kind=="controller16":
            bind("df_nc05_authenticated_held_cut_r15","protected_r16.obj","slot_r15.obj")
    elif kind=="observer":
        check(not graph["entries"] and not graph["attempt_provider"],"observer is not an entry")
        bind("df_q04_observer_private_cut_r1",OBS[1],OBS[0])
        bind("df_q04_observer_bind_r16",OBS[0])
        bind("df_q04_observer_finish_r16",OBS[0])
    else:
        raise ValueError("unknown profile")
    if kind!="observer":
        check(set(graph["project_undef_from_entry"])==set(ports),"disconnected roots")
        # codec.c exports nc05_binding_fixture_bytes, outside CP001's df_ namespace.
        check(graph["not_reached_from_entry"]==([] if kind=="executor" else ["codec.obj"]),
              "disconnected graph:"+str(graph))
    return graph

def inventory(w,names,kind,ports):
    check(len(names)==len(set(names)),"duplicate object")
    raw={name:(w/name).read_bytes() for name in names}
    graph=verify({k:CP["externals"](v) for k,v in raw.items()},kind,ports)
    return dict(project_undefined=graph["project_undef"],entry=graph["entries"],
                attempt_owner=graph["attempt_provider"],
                sha256={k:hashlib.sha256(v).hexdigest() for k,v in raw.items()})

def negatives():
    # Exercise graph vetoes on both platforms with only in-memory sets.
    def refused(op):
        try:
            op()
        except ValueError:
            return
        raise AssertionError("expected closure veto")
    a,b=OBS
    f="df_q04_observer_private_cut_r1"
    roles={a:({"df_q04_observer_bind_r16","df_q04_observer_finish_r16"},{f}),b:({f},set())}
    verify(roles,"observer",{})
    refused(lambda: verify({**roles,"other.obj":({"wmain"},set())},"observer",{}))
    refused(lambda: verify({**roles,"alias.obj":({f},set())},"observer",{}))
    refused(lambda: verify({**roles,b:(set(),set())},"observer",{}))
    refused(lambda: verify({**roles,a:(roles[a][0],set())},"observer",{}))
    refused(lambda: verify({**roles,b:({f},{ROOT_LEASE})},"observer",{}))
    return ["entry_mix","multiple_owners","missing_owner","no_edge","unexpected_root"]

def observer(w,rec,invoke,cl):
    invoke(w,cl+["/c","observer_private_cut_r1.c","observer_r16.c"])
    cut=inventory(w,OBS,"observer",{})
    # Historical /NOENTRY diagnostic topology. No export, launch or loading;
    # require all API imports to survive without an optimizer removing the cut.
    dll=w/"observer-component.dll"
    invoke(w,["link.exe","/nologo","/dll","/noentry","/incremental:no","/opt:noref",
              "/include:df_q04_observer_bind_r16","/include:df_q04_observer_finish_r16",
              "/out:"+dll.name,*OBS,"kernel32.lib","msvcrt.lib","vcruntime.lib","ucrt.lib"])
    data=dll.read_bytes()
    pe=struct.unpack_from("<I",data,60)[0]
    opt=pe+24
    check(data[pe:pe+4]==b"PE\0\0" and struct.unpack_from("<H",data,pe+4)[0]==0x8664 and
          struct.unpack_from("<H",data,opt)[0]==0x20b and
          struct.unpack_from("<I",data,opt+16)[0]==0 and
          not any(data[opt+112:opt+120]),"expected x64 private no-entry/no-export component")
    raw=invoke(w,["dumpbin.exe","/nologo","/imports",dll.name]).decode(errors="replace")
    apis=["IsProcessInJob","GetProcessId","GetProcessTimes","WaitForSingleObject",
          "GetExitCodeProcess","QueryInformationJobObject","GetHandleInformation"]
    check(all(re.search(r"\b"+a+r"\b",raw) for a in apis),"read-side observer imports")
    rec["observer"]=dict(compiled_private_cut=True,standalone_entry=False,loaded=False,
                         object_sha256=cut["sha256"][OBS[1]],coff=cut,required_imports=apis,
                         noentry_component_link=True,noentry_sha256=hashlib.sha256(data).hexdigest())
    # A different executable drives those same two objects. Only test processes
    # and a temporary query loan; their outputs never become terminal evidence.
    invoke(w,cl+["/c","/DDF_R16_OBSERVER_FIXTURE","test_observer_r16.c"])
    invoke(w,["link.exe","/nologo","/subsystem:console","/out:observer-test.exe",
              "test_observer_r16.obj",*OBS,"kernel32.lib"])
    cases=["three_signaled_259","not_in_job","wrong_birth","expired","early_finish","source_drift"]
    for i,name in enumerate(cases):
        check(invoke(w,[str(w/"observer-test.exe"),str(i)]).splitlines()==[b"R16_OBSERVER_PRIVATE_ONLY"],name)
    rec["observer"]["ordinary_child_fixture_only"]=cases

def controller(w,rec,invoke,cl,negative,objs,provider):
    ctl={p:["slot_r15.obj"] if i<4 else ["server_lifecycle.obj"] for i,p in enumerate(provider)}
    rec["controller"]["coff"]=inventory(w,objs,"controller",ctl)
    invoke(w,cl+["/c","protected_r16.c"])
    full=[*objs,"protected_r16.obj"]
    del ctl[provider[0]]
    ctl[ROOT_LEASE]=["protected_r16.obj"]
    ctl[provider[1]]=["protected_r16.obj","slot_r15.obj"]
    graph=inventory(w,full,"controller16",ctl)
    rec["controller16"]=negative(w,"controller16",full,list(ctl),
                                ["sqlite3.obj","bcrypt.lib","advapi32.lib","OneCore.lib"])
    rec["controller16"]["coff"]=graph
    # Separate test objects cannot overwrite or participate in either link.
    fixture=w/"protected-test"
    fixture.mkdir()
    defs=["DF_R16_PROOF_TEST","df_nc05_authenticated_held_cut_r15=test_authenticated_cut",
          "df_nc05_authority_read_lease_r16=test_authority_read","df_nc05_protected_reject_slot_r1=test_reject"]
    invoke(w,cl+["/c","/Foprotected-test\\",*["/D"+d for d in defs],"protected_r16.c","test_protected_r16.c"])
    exe=fixture/"loan.exe"
    invoke(w,["link.exe","/nologo","/subsystem:console","/out:protected-test/loan.exe",
              "protected-test/protected_r16.obj","protected-test/test_protected_r16.obj","sqlite3.obj","OneCore.lib"])
    cases=["same_open_6","no_source","wrong_thread","wrong_process","inheritable","alias",
           "same_file_reopened","file_id","volume","statement","attachment","early_write",
           "authority_lost","rotated_handle","no_write_fence","connection_swap"]
    for i,name in enumerate(cases):
        cwd=fixture/name
        cwd.mkdir()
        check(invoke(cwd,[str(exe),str(i)]).splitlines()==[b"R16_PROTECTED_HOLD"],name)
        check(not list(cwd.iterdir()),"residue:"+name)
    rec["controller16"]["test_loan_only"]=cases

def executor(w,rec,names,required):
    owners=["lender_r15.obj"]*2+["nc05_registration_cut_r1.obj"]*2+[
        "nc05_held_registration_review_r2_c5287_candidate.obj"]
    rec["executor"]["coff"]=inventory(w,names,"executor",{s:[o] for s,o in zip(required,owners,strict=True)})
    rec["executor"]["vendor_import_sha256"]=hashlib.sha256((w/"libsodium.lib").read_bytes()).hexdigest()
