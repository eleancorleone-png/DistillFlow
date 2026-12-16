"""Independent installed synthetic restart check. No product writes outside the fixture."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROUTES = ("ref", "cache", "index", "restore")
PAYLOAD = b"public synthetic memory"
PURPOSE = "fixture-review"

def wire(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def pin(v):
    return hashlib.sha256(v).hexdigest()

def need(x, label):
    if not x:
        raise RuntimeError(label)

def read(p):
    return json.loads(p.read_bytes())

def write(p, v):
    tmp = p.with_suffix(".new")
    tmp.write_bytes(wire(v))
    tmp.replace(p)

def load_installed(installed, candidate, package_pin):
    record = read(installed/"bundle-manifest.json")
    need(record["sha256"] == package_pin and read(installed/"SOURCE-PROVENANCE.json")["candidate_commit"] == candidate, "INVALID_INSTALL_PINS")
    files = record["package"]["files"]
    for name in ("__init__", "contracts", "state", "recovery", "fixture_shared_memory", "fixture_shared_memory_restart"):
        f = installed/"distillflow"/(name+".py")
        need(pin(f.read_bytes()) == files["distillflow/"+name+".py"], "INSTALLED_SOURCE_MISMATCH")
    f = installed/"distillflow"/"__init__.py"
    spec = importlib.util.spec_from_file_location("distillflow", f, submodule_search_locations=[str(f.parent)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["distillflow"] = module
    spec.loader.exec_module(module)
    from distillflow import fixture_shared_memory_restart as rt
    from distillflow import fixture_shared_memory as pub
    from distillflow import state, contracts
    for mod in (rt, pub, state, contracts):
        need(Path(mod.__file__).resolve().parent == f.parent.resolve(), "CHECKOUT_MODULE_IMPORTED")
    return rt, pub, state, contracts

def authority(state, mode):
    p = state.Session("fixture-alice", "fixture-p1")
    q = state.Session("fixture-bob", "fixture-p2")
    a = state.FixtureAuthority()
    a.set_grant(p, read=True, write=True, export=True, backup=True)
    a.set_grant(q, read=mode != "wrong-authority")
    if mode == "epoch-drift":
        a.set_grant(q, read=True)
    return a,p,q

def worker(api, archive, current, mode, refs):
    rt,pub,state,_ = api
    a,p,q = authority(state, mode)
    actor = state.Session("fixture-other","fixture-p2") if mode == "wrong-actor" else q
    purpose = "fixture-unused" if mode == "wrong-purpose" else PURPOSE
    calls = 0
    def externally_current():
        nonlocal calls
        calls += 1
        if mode == "missing":
            return None
        if mode == "unreadable":
            raise OSError("fixture transport missing")
        return read(current)
    before = pin(archive.read_bytes())
    review = rt.RestartReview(a, read(archive), current=externally_current)
    output = {}
    def deny(fn):
        try:
            fn()
        except pub.PublicationDenied as e:
            need(str(e) == "FIXTURE_PUBLICATION_UNAVAILABLE", "DENIAL_LEAK")
            return True
        return False
    for route in ROUTES:
        if mode == "active":
            ref = review.derive(actor, purpose=purpose, route=route)
            need(pin(review.consume(actor, ref, purpose=purpose, route=route)) == pin(PAYLOAD), "WRONG_SYNTHETIC_BYTES")
            output[route] = ref
        else:
            x = deny(lambda: review.derive(actor, purpose=purpose, route=route))
            y = deny(lambda: review.consume(actor, refs[route], purpose=purpose, route=route))
            need(x and y, "DERIVATION_OR_PRIOR_REFERENCE_ACCEPTED")
            output[route] = {"new_derivation_denied": x, "old_reference_denied": y}
    need(calls >= 4 and pin(archive.read_bytes()) == before, "NO_INDEPENDENT_READ_OR_ARCHIVE_EDIT")
    return {"routes": output, "archive_sha256": before, "reads_of_external_current": calls, "worker_pid": os.getpid()}

def parent(api, installed, scratch, candidate, package_pin):
    rt,pub,state,contracts = api
    cases = {}
    archives = {}
    with tempfile.TemporaryDirectory(prefix="restart006-", dir=scratch) as td:
        base = Path(td)
        ar = base/"candidate"
        ex = base/"external-keeper"
        ar.mkdir()
        ex.mkdir()
        empty = ex/"references.json"
        write(empty, {})
        def run(ap, cp, mode, refs):
            proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                "worker", str(installed), candidate, package_pin, str(ap), str(cp), mode, str(refs)],
                cwd=base, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=12)
            need(proc.returncode == 0 and not proc.stderr, "WORKER_FAILED_"+mode)
            result = json.loads(proc.stdout)
            need(result["worker_pid"] != os.getpid(), "NO_FRESH_WORKER")
            return result
        for ending in ("revoked", "lost_ack"):
            a,p,q = authority(state,"active")
            ap,cp,rp = ar/(ending+".json"),ex/(ending+".json"),ex/(ending+"-references.json")
            db = state.State(base/(ending+".db"), a, create=True)
            try:
                db.create_project(p)
                db.submit(p, contracts.Command("1","fixture-note",p.principal_id,p.project_id,str(db.revision(p)),
                    "put_artifact", {"id":"fixture-note","bytes_hex":PAYLOAD.hex(),"content_type":"text/plain",
                    "source":"fixture-w08","retention_class":"synthetic_exportable"}))
                memory = pub.FixtureSharedMemory(db,publisher=p)
                claim = memory.publish(p,artifact_id="fixture-note",source_sha256=pin(PAYLOAD),recipient=q,purpose=PURPOSE,expected_epoch=0)
                current = lambda: read(cp) if cp.exists() else None
                retain = lambda value: write(cp,value)
                archive = rt.seal(memory,p,claim,current=current,retain=retain)
                write(ap,archive)
                original = pin(ap.read_bytes())
                need("status" not in archive and "current_epoch" not in archive and
                     current()["status"] == "ACTIVE" and current()["binding"]["source_sha256"] == pin(PAYLOAD), "ARCHIVE_AUTHORITY_BOUNDARY")
                first = run(ap,cp,"active",empty)
                write(rp,first["routes"])
                cases[ending+"_active"] = first
                if ending == "revoked":
                    for mode in ("wrong-actor","wrong-purpose","wrong-authority","epoch-drift","missing","unreadable"):
                        cases[mode] = run(ap,cp,mode,rp)
                    mismatch = ex/"external-mismatch.json"
                    bad = read(cp)
                    bad["binding"]["lineage"] = "0"*32
                    write(mismatch,bad)
                    cases["wrong_external_binding"] = run(ap,mismatch,"external-mismatch",rp)
                    rt.revoke(memory,p,claim,current=current,retain=retain)
                    need(current()["status"] == "REVOKED", "NO_RETAINED_REVOCATION")
                else:
                    def lost_ack(value):
                        retain(value)
                        raise OSError("synthetic lost acknowledgment")
                    try:
                        rt.revoke(memory,p,claim,current=current,retain=lost_ack)
                    except pub.PublicationDenied:
                        need(current()["status"] == "UNKNOWN", "NO_RETAINED_UNCERTAINTY")
                    else:
                        raise RuntimeError("UNCERTAIN_REVOCATION_ACKNOWLEDGED")
                checkpoint_pin = pin(cp.read_bytes())
                cases[ending+"_replay"] = run(ap,cp,ending,rp)
                need(pin(cp.read_bytes()) == checkpoint_pin and pin(ap.read_bytes()) == original and
                     cases[ending+"_replay"]["archive_sha256"] == first["archive_sha256"],"REPLAY_NOT_SAME_BYTES")
                archives[ending] = {"pre_revocation_archive":original,"external_checkpoint":checkpoint_pin,"status":current()["status"]}
            finally:
                db.close()
    return {"status":"INSTALLED_SYNTHETIC_RESTART_PASS","candidate_commit":candidate,"bundle_sha256":package_pin,
            "cases":cases,"archives":archives,"synthetic_external_keeper":True,"payload_sha256":pin(PAYLOAD),
            "real_cross_project":False,"formal_w08":False,"global_rollback_proven":False}

if __name__ == "__main__":
    mode, folder, candidate, package_pin, *args = sys.argv[1:]
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and
         (os.name == "nt" or os.geteuid() != 0), "REQUIRES_ORDINARY_ISOLATED_PYTHON")
    installed = Path(folder).resolve()
    api = load_installed(installed,candidate,package_pin)
    if mode == "worker":
        ap,cp,variant,rp = args
        print(json.dumps(worker(api,Path(ap),Path(cp),variant,read(Path(rp))),sort_keys=True))
    else:
        need(mode == "check" and len(args) == 1, "UNEXPECTED_CHECKER_ARGUMENTS")
        print(json.dumps(parent(api,installed,Path(args[0]),candidate,package_pin),sort_keys=True))
