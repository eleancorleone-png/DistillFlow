"""Hosted 099 witness: privileged test relay + ordinary pinned candidate over stdio."""
import base64
import csv
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import subprocess
import sys
from zipfile import ZipFile

PROJECT = "synthetic-project"
OPS = {"create", "open", "cas", "close"}
_LIMIT = 12288


class Hold(RuntimeError):
    pass


def need(ok, tag):
    if not ok:
        raise Hold(tag)


def line():
    b = sys.stdin.buffer.readline(_LIMIT + 1)
    if not b:
        return None
    need(len(b) <= _LIMIT and b.endswith(b"\n"), "LINE_BOUND")
    def unique(pairs):
        obj = dict(pairs)
        need(len(obj) == len(pairs), "DUPLICATE_FIELD")
        return obj
    return json.loads(b.decode("ascii"), object_pairs_hook=unique)


def send(obj):
    wire = json.dumps(obj, separators=(",", ":"), ensure_ascii=True)
    need(len(wire) < _LIMIT, "RESULT_BOUND")
    print(wire, flush=True)


def elevated():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.argtypes = ()
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    adv.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    adv.OpenProcessToken.restype = wintypes.BOOL
    adv.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    adv.GetTokenInformation.restype = wintypes.BOOL
    token = wintypes.HANDLE()
    need(adv.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)), "TOKEN_OPEN")
    try:
        field, size = wintypes.DWORD(), wintypes.DWORD()
        need(adv.GetTokenInformation(token, 20, ctypes.byref(field), ctypes.sizeof(field),
                                     ctypes.byref(size)), "TOKEN_ELEVATION")
        return bool(field.value)
    finally:
        kernel.CloseHandle(token)


def token_sids(flag):
    executable = Path(os.environ["SYSTEMROOT"]) / "System32" / "whoami.exe"
    result = subprocess.run([str(executable), flag, "/fo", "csv", "/nh"],
                            env={"SYSTEMROOT": os.environ["SYSTEMROOT"]}, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15)
    need(result.returncode == 0 and not result.stderr, "WHOAMI")
    return {val for row in csv.reader(result.stdout.decode("ascii", errors="replace").splitlines())
            for val in row if re.fullmatch(r"S-[0-9-]+", val)}


def file_denied(path, mode):
    try:
        fd = os.open(path, mode | os.O_BINARY)
    except PermissionError as exc:
        return getattr(exc, "winerror", None) in (None, 5)
    except FileNotFoundError:
        # Protected fixtures must actually exist on this probe.
        return False
    else:
        os.close(fd)
        return False


def dir_add_file_denied(path):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    # FILE_ADD_FILE access, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS; no write is attempted.
    handle = kernel.CreateFileW(str(path), 2, 7, None, 3, 0x02000000, None)
    if handle == ctypes.c_void_p(-1).value:
        return ctypes.get_last_error() == 5
    kernel.CloseHandle(handle)
    return False


MATCH_TASK = b"Goal: Check synthetic station water levels.\nRequirement: Keep the station A reading first.\n"
FIXTURES = {
    "task.txt": MATCH_TASK,
    "baseline.txt": b"def level(n):\n    return n - 7\n",
    "proposal.json": b'{"after":"n + 6","before":"n - 7"}',
    "policy.json": b'{"cases":[{"expected":9,"inputs":[3]},{"expected":4,"inputs":[-2]}],"schema":"DF-INTEGER-REVIEW/1","signature":["n"],"target":"level"}',
}
LABEL = "distillflow-personal-cloud@0.80.0"


def wire(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def pin(raw):
    return sha256(raw).hexdigest()


def regular(path):
    s = path.lstat()
    return path.is_file() and not s.st_file_attributes & 0x400 and s.st_nlink == 1


def ordinary_token(cfg):
    user, groups = token_sids("/user"), token_sids("/groups")
    need(user == {cfg["candidate_sid"]} and cfg["candidate_sid"] != cfg["broker_sid"]
         and "S-1-5-32-545" in groups and "S-1-5-32-544" not in groups
         and not elevated(), "ORDINARY_TOKEN")


def launch_path(cfg):
    return Path(cfg["scratch"]) / "workspace" / LABEL / "preview" / "launch.py"


def install(cfg):
    base = Path(cfg["scratch"])
    source_probe = Path(cfg["checkout_probe"])
    need(file_denied(source_probe, os.O_RDONLY), "SOURCE_ACCESS")
    stage = Path(cfg["inputs"])
    installer, bundle = stage / "bundle_installer.py", stage / "candidate.zip"
    need(regular(installer) and regular(bundle)
         and pin(bundle.read_bytes()) == cfg["bundle_sha256"], "STAGED_INPUT")
    workspace, inputs = base / "workspace", base / "selection"
    workspace.mkdir()
    inputs.mkdir()

    def invoke(script, *words):
        r = subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *map(str, words)],
                           cwd=base, stdin=subprocess.DEVNULL, capture_output=True, timeout=35)
        need(r.returncode == 0 and not r.stderr and len(r.stdout) <= 65536, "INSTALL_OPERATION")
        return json.loads(r.stdout)

    verified = invoke(installer, "verify", bundle, "--sha256", cfg["bundle_sha256"])
    need(verified["status"] == "VERIFIED_NOT_INSTALLED" and
         verified["package"]["id"] + "@" + verified["package"]["version"] == LABEL, "VERIFY")
    need(invoke(installer, "init-workspace", workspace) == {"status":"WORKSPACE_READY"}, "WORKSPACE")
    received = invoke(installer, "install", bundle, "--sha256", cfg["bundle_sha256"], "--workspace", workspace)
    need(received["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
         received["workspace_relative_path"] == LABEL and received["sha256"] == cfg["bundle_sha256"],
         "INSTALL_RECEIPT")
    expected_doctor = {"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"}
    need(invoke(launch_path(cfg), "doctor") == expected_doctor, "DOCTOR")
    for name, content in FIXTURES.items():
        with (inputs / name).open("xb") as fp:
            need(fp.write(content) == len(content), "SELECTION")
    send({"kind":"installed","source_free":True})


def candidate(cfg):
    ordinary_token(cfg)
    send({"kind":"hello","pid":os.getpid(),"ordinary":True,"elevated":False})
    while (req := line()) is not None:
        if req == {"kind":"stop"}:
            return
        if req == {"kind":"install"}:
            install(cfg)
            continue
        if req == {"kind":"probe"}:
            root = Path(cfg["protected"])
            db, head = root / "project.sqlite3", root / "protected-head.json"
            flags = {"root_add_denied":dir_add_file_denied(root),
                     "db_read_denied":file_denied(db,os.O_RDONLY), "db_write_denied":file_denied(db,os.O_WRONLY),
                     "head_read_denied":file_denied(head,os.O_RDONLY), "head_write_denied":file_denied(head,os.O_WRONLY)}
            need(all(flags.values()) and file_denied(Path(cfg["checkout_probe"]), os.O_RDONLY), "ACL_DIRECT_ACCESS")
            send({"kind":"acl",**flags})
            continue
        need(set(req) == {"kind","request"} and req["kind"] == "offer"
             and type(req["request"]) is dict and req["request"].get("op") in {"create","open","close"},
             "CLIENT_OFFER")
        send({"kind":"request","request":req["request"]})


def product(cfg):
    ordinary_token(cfg)
    need(file_denied(Path(cfg["checkout_probe"]), os.O_RDONLY), "PRODUCT_SOURCE_ACCESS")
    argv = cfg["product_argv"]
    need(type(argv) is list and 1 <= len(argv) <= 24 and all(type(x) is str and 1 <= len(x) <= 256 for x in argv)
         and argv[0] in {"integer-data-review","synthetic-project-verdict-readback"}, "PRODUCT_ARGV")
    installed = launch_path(cfg)
    need(regular(installed), "PRODUCT_LAUNCH")
    os.chdir(Path(cfg["scratch"]))
    sys.argv = [str(installed), *argv]
    # Actual product front door in this authenticated ordinary process.
    runpy.run_path(str(installed), run_name="__main__")


def installed_inputs(cfg):
    bundle = Path(cfg["inputs"]) / "candidate.zip"
    base = launch_path(cfg).parents[1]
    need(regular(bundle) and pin(bundle.read_bytes()) == cfg["bundle_sha256"], "TRUSTED_BUNDLE")
    with ZipFile(bundle) as z:
        manifest = json.loads(z.read("bundle-manifest.json"))
        need(manifest["id"]+"@"+manifest["version"] == LABEL, "TRUSTED_PKG")
        fg = {}
        for name, digest in manifest["files"].items():
            p = base / name
            need(regular(p) and pin(p.read_bytes()) == digest, "TRUSTED_INSTALLED_PIN")
            fg[name] = digest
        source = json.loads((base/"SOURCE-PROVENANCE.json").read_bytes())
        need(source["candidate_commit"] == cfg["source_commit"], "TRUSTED_SOURCE")
    return fg


def broker_worker(cfg, mode):
    root, repo, selection = Path(cfg["protected"]), Path(cfg["repository"]), Path(cfg["scratch"]) / "selection"
    need(token_sids("/user") == {cfg["broker_sid"]} and cfg["broker_sid"] != cfg["candidate_sid"]
         and elevated(), "BROKER_TOKEN")
    sys.path.insert(0, str(repo))
    from distillflow.protected_project_reopen import InstalledVerdictProjectBroker, VerifiedPeer
    from distillflow.selected_task_intent import _prepare_raw
    files = installed_inputs(cfg)
    task_sha = pin(MATCH_TASK)
    identity = _prepare_raw(MATCH_TASK, task_sha)
    roles = {"baseline":"baseline.txt", "policy":"policy.json", "proposal":"proposal.json"}
    args = ["integer-data-review", "--bound-evaluate", "--task-file", str(selection/"task.txt"), "--task-sha256", task_sha]
    # Role array order follows the fixed 078 domain, not mapping iteration.
    bindings = []
    for role in ("baseline","proposal","policy"):
        digest = pin(FIXTURES[roles[role]])
        args.extend(["--"+role, str(selection/roles[role]), "--"+role+"-sha256", digest])
        bindings.append([role, digest])
    bound = dict(domain="DF-TASK-BOUND-INTEGER-REVIEW/1",task_source_sha256=task_sha,
                 task_request_sha256=identity["instruction_request"]["sha256"], verification_roles=bindings)
    expected_bind = pin(wire(bound))
    args.extend(["--expected-binding-sha256", expected_bind])
    bad_fixture, observation = False, {}

    def observe(occurrence, expectation):
        need(expectation==expected_bind and re.fullmatch("[0-9a-f]{64}", occurrence), "OBSERVATION_SCOPE")
        if bad_fixture:
            return subprocess.CompletedProcess([], 0, b"{}\n", b"")
        need(not observation and installed_inputs(cfg) == files, "ONE_CURRENT_OBSERVATION")
        for name, body in FIXTURES.items():
            f = selection / name
            need(regular(f) and f.read_bytes() == body, "TRUSTED_SELECTION")
        send({"kind":"evaluate","argv":args})
        cap = line()
        need(type(cap) is dict and set(cap) == {"kind","stdout_b64","exit"} and cap["kind"]=="observed"
             and type(cap["exit"]) is int and cap["exit"] == 0, "OBSERVED_RESULT")
        raw = base64.b64decode(cap["stdout_b64"], validate=True)
        result = json.loads(raw)
        need(result["binding"]==bound and result["binding_sha256"]==expectation and
             result["status"]=="CANDIDATE_MATCHED" and installed_inputs(cfg)==files, "REAL_VERDICT_MATCH")
        observation.update(occurrence=occurrence, verdict_sha256=pin(raw))
        return subprocess.CompletedProcess(args, cap["exit"], raw, b"")

    broker = InstalledVerdictProjectBroker(root,broker_sid=cfg["broker_sid"],candidate_sid=cfg["candidate_sid"],
                                           source_commit=cfg["source_commit"],
                                           observe_installed=observe if mode=="broker-a" else None)
    peers, offers, leases, active = {}, {}, {}, {}
    early_denied, stale_denied, repeated_denied, read_count = False, False, False, 0
    valid_associations = 0

    def peer(req):
        channel,pid=req["channel"],req["pid"]
        need(type(pid) is int and pid>0 and type(channel) is str and re.fullmatch("[0-9a-f]{32}",channel), "PEER")
        if channel not in peers:
            need(pid not in peers.values(), "FRESH_PID")
            peers[channel]=pid
        need(peers[channel]==pid,"PEER_BOUND")
        return VerifiedPeer(cfg["candidate_sid"],channel)

    def pins():
        return tuple(pin((root/leaf).read_bytes()) for leaf in ("project.sqlite3","protected-head.json"))

    def writable_request(p, action):
        return {"op":action,"project_id":PROJECT,
                "ticket":broker.approve(p,operation=action, project_id=PROJECT, selection=broker.database)}

    def exact_lease(req):
        p=peer(req)
        need(p.channel_id in leases,"LEASE_MISSING")
        return p,leases[p.channel_id]

    def associated(p, lease):
        result=broker.read_verdict(p,project_id=PROJECT,lease=lease)
        need(result["status"]=="VERDICT_ASSOCIATED" and result["revision"]==1, "ASSOCIATED")
        return result, wire(result)+b"\n"

    send({"kind":"broker-ready","pid":os.getpid()})
    while (req:=line()) is not None:
        kind=req["kind"]
        if kind=="offer":
            p=peer(req)
            case=req["case"]
            need((mode,case) in {("broker-a","create"),("broker-a","close"),("broker-b","reopen")}, "OFFER_CASE")
            q=({"op":"close","project_id":PROJECT,"lease":leases[p.channel_id]} if case=="close" else
               writable_request(p, "create" if case=="create" else "open"))
            offers[p.channel_id]=(case,q)
            send({"kind":"offer","request":q})
        elif kind=="dispatch":
            p=peer(req)
            case,q=offers.pop(p.channel_id)
            need(req["request"]==q,"OFFER_CHANGED")
            result=broker.handle(p,q)
            expected="CLOSED" if case=="close" else "OPEN"
            need(result["status"]==expected,"OPEN_CLOSE")
            if expected=="OPEN":
                leases[p.channel_id]=result["lease"]
                need(result["revision"] == (0 if case=="create" else 1),"REVISION")
            else:
                del leases[p.channel_id]
            send({"kind":"step","case":case,"status":expected})
        elif kind=="rejected-observation" and mode=="broker-a":
            p,lease=exact_lease(req)
            previous=pins()
            approval=broker.approve_verdict(p,project_id=PROJECT,lease=lease,expected_binding_sha256=expected_bind)
            bad_fixture = True
            denied=broker.associate_verdict(p,project_id=PROJECT,lease=lease,approval=approval)
            bad_fixture = False
            need(denied=={"status":"HOLD","reason":"VERDICT_UNAVAILABLE"} and pins()==previous
                 and not observation,"CORRUPT_RESULT_NO_EFFECT")
            early_denied=True
            send({"kind":"step","status":"OK"})
        elif kind=="associate" and mode=="broker-a":
            p,lease=exact_lease(req)
            need(early_denied and valid_associations==0,"ONE_ASSOCIATION")
            approval=broker.approve_verdict(p,project_id=PROJECT,lease=lease,expected_binding_sha256=expected_bind)
            status=broker.associate_verdict(p,project_id=PROJECT,lease=lease,approval=approval)
            need(status=={"status":"VERDICT_RECORDED","revision":1},"ASSOCIATE")
            valid_associations+=1
            original,envelope=associated(p,lease)
            detail=original["association"]
            need(detail["occurrence"]==observation["occurrence"] and
                 detail["verdict_sha256"]==observation["verdict_sha256"],"OBSERVATION_ASSOCIATION")
            before=pins()
            repeated=broker.associate_verdict(p,project_id=PROJECT,lease=lease,approval=approval)
            need(repeated=={"status":"HOLD","reason":"APPROVAL_DENIED"} and pins()==before,"DUPLICATE_DENIED")
            send({"kind":"associated","revision":1,"occurrence":detail["occurrence"],
                  "envelope_sha256":pin(envelope),"verdict_sha256":detail["verdict_sha256"]})
        elif kind=="park" and mode=="broker-a":
            p=peer(req)
            announce=writable_request(p,"open")
            send({"kind":"parked","ticket":announce["ticket"]})
        elif kind=="shutdown" and mode=="broker-a":
            result=broker.shutdown_clean()
            need(valid_associations==1 and result=={"status":"CLEAN_SHUTDOWN","revision":1}, "CLEAN_SHUTDOWN")
            send({"kind":"shutdown","revision":1})
            return
        elif kind=="check-negative" and mode=="broker-b":
            p,lease=exact_lease(req)
            previous=pins()
            denied=broker.handle(p,{"op":"open","project_id":PROJECT,"ticket":req["old_ticket"]})
            other=broker.read_verdict(p,project_id="other-project",lease=lease)
            need(denied=={"status":"HOLD","reason":"APPROVAL_DENIED"} and other["status"]=="HOLD" and
                 pins()==previous,"STALE_AND_WRONG_PROJECT")
            stale_denied=True
            send({"kind":"step","status":"OK"})
        elif kind=="read" and mode=="broker-b":
            p,lease=exact_lease(req)
            need(stale_denied and read_count<2 and type(req["reader_pid"]) is int and
                 req["reader_pid"] not in peers.values(),"ACTUAL_READER")
            current,envelope=associated(p,lease)
            expectation={"occurrence":current["association"]["occurrence"],"project_id":PROJECT,
                         "schema":"SYNTHETIC-PROJECT-VERDICT-READ/1"}
            need(req["request"]==expectation and type(req["tamper"]) is bool and
                 req["tamper"]==(read_count==0),"BOUND_READ")
            read_count+=1
            if req["tamper"]:
                current["association"]["verdict_sha256"]="0"*64
                envelope=wire(current)+b"\n"
            send({"kind":"envelope","wire_b64":base64.b64encode(envelope).decode("ascii")})
        elif kind=="finish" and mode=="broker-b":
            p,lease=exact_lease(req)
            current,envelope=associated(p,lease)
            need(read_count==2 and installed_inputs(cfg)==files and pin(envelope)==req["expected_envelope_sha256"] and
                 current["association"]["verdict_sha256"]==req["expected_verdict_sha256"],"COLD_CURRENT_ASSOCIATION")
            database=(root/"project.sqlite3").read_bytes()
            need(broker.mark_unknown(p)=={"status":"HOLD","reason":"UNKNOWN"},"MARK_UNKNOWN")
            retained=pins()
            need(json.loads((root/"protected-head.json").read_bytes())["phase"]=="PENDING"
                 and broker.read_verdict(p,project_id=PROJECT,lease=lease)["status"]=="HOLD" and
                 broker.shutdown_clean()["status"]=="HOLD" and pins()==retained and
                 (root/"project.sqlite3").read_bytes()==database,"UNKNOWN_NO_REPLAY")
            send({"kind":"report","status":"PASS_INSTALLED_SYNTHETIC_PROJECT_VERDICT",
                  "version":"0.80.0","bundle_sha256":cfg["bundle_sha256"],
                  "verdict_sha256":current["association"]["verdict_sha256"],
                  "envelope_sha256":pin(envelope),"same_project_revision":1,
                  "stale_and_wrong_project_denied":True,"unknown_no_replay":True,"formal_acceptance":False})
            return
        else:
            raise Hold("BROKER_REQUEST")


def main():
    mode, = sys.argv[1:]
    cfg = json.loads(os.environ.pop("DF100_TEST_BOOT"))
    need(os.name == "nt", "WINDOWS_ONLY")
    if mode=="candidate":
        candidate(cfg)
    elif mode=="product":
        product(cfg)
    else:
        need(mode in {"broker-a","broker-b"},"MODE")
        broker_worker(cfg,mode)


if __name__=="__main__":
    try:
        main()
    except Hold as exc:
        print("DF100_WITNESS_HOLD:"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
    except Exception as exc:
        allowed={"TypeError","KeyError","ValueError","OSError","PermissionError","StateError",
                 "AttributeError","FileNotFoundError","TimeoutExpired","ModuleNotFoundError"}
        name=type(exc).__name__
        print("DF100_WITNESS_HOLD:"+(name if name in allowed else "UNCLASSIFIED"),file=sys.stderr,flush=True)
        sys.exit(2)
