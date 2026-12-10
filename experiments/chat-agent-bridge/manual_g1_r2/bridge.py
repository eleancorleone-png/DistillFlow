"""Offline, operator-relayed G1 candidate. Python 3.10+. No third-party packages."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import uuid

DB = "bridge.sqlite3"
MAX_IN = 4096
MAX_REQUESTS = 32
ACTOR = "manual-coordinator"
FIXTURES = {"sample.json": b'{"checks":[2,3,5],"total":10}\n',
            "broken.json": b'{"checks":[2,3,5],"total":9}\n'}
KEYS = set("schema_version request_id run_id task_id actor_id action arguments expected_state_version idempotency_key".split())
ID = re.compile(r"[a-zA-Z0-9_-]{1,64}\Z")

class Denied(Exception):
    pass

def require(ok, reason):
    if not ok:
        raise Denied(reason)

def canon(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True)

def stamp():
    return datetime.now(timezone.utc).isoformat()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def parse(raw):
    require(len(raw) <= MAX_IN, "input_too_large")
    def unique(items):
        obj = dict(items)
        require(len(items) == len(obj), "duplicate_json_key")
        return obj
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                         parse_constant=lambda _: (_ for _ in ()).throw(Denied("invalid_number")))
    except (ValueError, UnicodeError, RecursionError):
        raise Denied("invalid_json") from None
    require(type(obj) is dict and set(obj) == KEYS, "invalid_fields")
    require(type(obj["schema_version"]) is int and obj["schema_version"] == 1, "schema_version")
    require(type(obj["expected_state_version"]) is int and 0 <= obj["expected_state_version"] <= 10000,
            "invalid_state_version")
    for k in ("request_id", "run_id", "task_id", "actor_id", "idempotency_key"):
        require(type(obj[k]) is str and ID.fullmatch(obj[k]), "invalid_id")
    require(type(obj["action"]) is str and obj["action"] in ("fixture.sha256", "test.run"), "action_denied")
    args = obj["arguments"]
    require(type(args) is dict and set(args) == {"fixture"} and type(args["fixture"]) is str
            and args["fixture"] in FIXTURES, "fixture_denied")
    return obj

@contextmanager
def tx(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise

def connect(init=False):
    # The operator, not request text, selects a private current directory.
    path = Path.cwd() / DB
    for suffix in ("", "-wal", "-shm", "-journal"):
        p = Path(str(path) + suffix)
        if os.path.lexists(p):
            s = p.lstat()
            require(p.is_file() and not p.is_symlink()
                    and not (getattr(s, "st_file_attributes", 0) & 1024)
                    and s.st_nlink == 1, "unsafe_database_file")
    if init:
        require(not any(os.path.lexists(str(path)+s) for s in ("","-wal","-shm","-journal")), "already_exists")
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    else:
        require(path.is_file(), "not_initialized")
    db = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, isolation_level=None, timeout=2)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA trusted_schema=OFF")
    if init:
        require(db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal", "wal_unavailable")
        with tx(db):
            db.execute("CREATE TABLE config(slot INTEGER PRIMARY KEY CHECK(slot=1),run TEXT,task TEXT,actor TEXT,v INTEGER,phase TEXT)")
            db.execute("INSERT INTO config VALUES(1,?,?,?,0,'awaiting_user_relay')",
                       ("r_"+uuid.uuid4().hex, "t_"+uuid.uuid4().hex, ACTOR))
            db.execute("CREATE TABLE fixtures(name TEXT PRIMARY KEY,body BLOB NOT NULL)")
            db.executemany("INSERT INTO fixtures VALUES(?,?)", FIXTURES.items())
            db.execute("CREATE TABLE jobs(id TEXT PRIMARY KEY,idem TEXT UNIQUE NOT NULL,proposal TEXT NOT NULL,phase TEXT NOT NULL,created TEXT NOT NULL,answer TEXT)")
            db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY,id TEXT,phase TEXT,at TEXT,v INTEGER)")
    return db

def cfg(db):
    row = db.execute("SELECT * FROM config WHERE slot=1").fetchone()
    require(row is not None, "not_initialized")
    return row

def status(db):
    c = cfg(db)
    return {"run_id":c["run"], "task_id":c["task"], "session_actor":c["actor"],
            "state_version":c["v"], "state":c["phase"], "adapter":"manual_copy_paste",
            "model_started":False, "external_api_budget":0}

def transition(db, jid, phase, state):
    db.execute("UPDATE config SET v=v+1,phase=? WHERE slot=1", (state,))
    v = cfg(db)["v"]
    db.execute("INSERT INTO events(id,phase,at,v) VALUES(?,?,?,?)", (jid,phase,stamp(),v))
    return v

def view(db, jid):
    j = db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    require(j is not None, "unknown_request")
    if j["answer"]:
        return json.loads(j["answer"])
    return {"request_id":jid,"execution_status":j["phase"],"state_version":cfg(db)["v"],
            "model_started":False}

def admit_tx(db,obj):
    """Must run inside a caller-owned write transaction."""
    c = cfg(db)
    require((obj["run_id"],obj["task_id"],obj["actor_id"]) == (c["run"],c["task"],c["actor"]), "binding_denied")
    jid = obj["request_id"]
    rows = db.execute("SELECT id,proposal FROM jobs WHERE id=? OR idem=?",
                      (jid,obj["idempotency_key"])).fetchall()
    if rows:
        require(len(rows) == 1 and rows[0]["proposal"] == canon(obj), "idempotency_conflict")
        return False, view(db,jid)
    require(obj["expected_state_version"] == c["v"], "stale_state")
    require(c["phase"] == "awaiting_user_relay", "task_not_ready")
    require(db.execute("SELECT count(*) FROM jobs").fetchone()[0] < MAX_REQUESTS, "budget_exhausted")
    db.execute("INSERT INTO jobs VALUES(?,?,?,'queued',?,NULL)",
               (jid,obj["idempotency_key"],canon(obj),stamp()))
    transition(db,jid,"queued","queued")
    return True, view(db,jid)

def submit(db,raw):
    obj = parse(raw)
    with tx(db):
        return admit_tx(db,obj)[1]

def claim_tx(db,jid):
    cur = db.execute("UPDATE jobs SET phase='dispatched' WHERE id=? AND phase='queued'",(jid,))
    require(cur.rowcount==1,"never_redispatch")
    transition(db,jid,"dispatched","dispatched")

def relay(db, raw):
    """Only freshly admitted exact proposals can cross this entry point."""
    obj = parse(raw)
    jid = obj["request_id"]
    with tx(db):
        fresh,ack = admit_tx(db,obj)
        require(ack.get("request_id")==jid,"admission_id_mismatch")
        if not fresh:
            # Replay is observability only; never use an old queued row as authority.
            return {"relay_status":"replay_not_executed","request_id":jid,"stored":ack}
        j = db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        require(ack.get("execution_status")=="queued" and j is not None and
                j["id"]==jid and j["idem"]==obj["idempotency_key"] and
                j["phase"]=="queued" and j["answer"] is None and j["proposal"]==canon(obj),
                "admission_body_or_phase_mismatch")
        claim_tx(db,jid)
    receipt = complete_claim(db,j)
    return {"relay_status":"executed_new","request_id":jid,"receipt":receipt}

def execute_action(db,obj):
    name = obj["arguments"]["fixture"]
    row = db.execute("SELECT body FROM fixtures WHERE name=?",(name,)).fetchone()
    require(row is not None and row[0] == FIXTURES[name], "fixture_integrity_error")
    body = row[0]
    ref = "sha256:"+digest(body)
    if obj["action"] == "fixture.sha256":
        return {"size":len(body),"sha256":ref[7:]}, None, [ref]
    spec = json.loads(body)
    total = sum(spec["checks"])
    if total != spec["total"]:
        return {"actual":total,"expected":spec["total"]}, "sum_mismatch", [ref]
    return {"actual":total,"expected":spec["total"]}, None, [ref]

def finish(db,j,phase,result,error,refs):
    obj = json.loads(j["proposal"])
    state = {"cancelled":"cancelled","uncertain":"blocked_uncertain"}.get(phase,"awaiting_user_relay")
    v = transition(db,j["id"],phase,state)
    receipt = {"schema_version":1, "request_id":j["id"],"run_id":obj["run_id"],"task_id":obj["task_id"],
               "action":obj["action"],"proposal_sha256":digest(j["proposal"].encode()),
               "outcome":phase,"execution_status":{"succeeded":"tool_executed","failed":"tool_failed",
               "cancelled":"cancelled_before_dispatch","uncertain":"execution_unknown"}[phase],
               "result":result,"error":error,"evidence_refs":refs,"state_version":v,
               "timestamps":{"submitted":j["created"],"recorded":stamp()},
               "model_backend_requested":None,"model_backend_verified":None,"model_started":False,
               "cost_status":{"external_model_api_budget":0,"external_model_api_calls":0,"subscription_usage":"unverified"}}
    db.execute("UPDATE jobs SET phase=?,answer=? WHERE id=?", (phase,canon(receipt),j["id"]))
    return receipt

def operate(db, op, jid):
    with tx(db):
        j = db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        require(j is not None,"unknown_request")
        if j["answer"]:
            return view(db,jid)
        if op == "cancel":
            require(j["phase"]=="queued","too_late_to_cancel")
            return finish(db,j,"cancelled",None,None,[])
        if op == "recover":
            require(j["phase"]=="dispatched","nothing_to_reconcile")
            return finish(db,j,"uncertain",None,"manual_reconciliation_required",[])
        require(op == "run" and j["phase"]=="queued","never_redispatch")
        claim_tx(db,jid)
    return complete_claim(db,j)

def complete_claim(db,j):
    jid = j["id"]
    # Claim is durable BEFORE action. Unexpected interruption leaves it claimed.
    result,error,refs = execute_action(db,json.loads(j["proposal"]))
    with tx(db):
        require(db.execute("SELECT phase FROM jobs WHERE id=?",(jid,)).fetchone()[0]=="dispatched","claim_closed")
        return finish(db,j,"failed" if error else "succeeded",result,error,refs)

def cli(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="op",required=True)
    for c in ("init","status","submit","relay","audit"):
        sub.add_parser(c)
    for c in ("run","show","cancel","recover"):
        sub.add_parser(c).add_argument("request_id")
    a = p.parse_args(argv)
    db = None
    try:
        db = connect(a.op=="init")
        if a.op in ("init","status"):
            obj = status(db)
        elif a.op == "audit":
            for r in db.execute("SELECT * FROM events ORDER BY seq"):
                print(canon(dict(r)))
            return 0
        elif a.op == "relay":
            obj = relay(db,sys.stdin.buffer.read(MAX_IN+1))
        elif a.op == "submit":
            obj = submit(db,sys.stdin.buffer.read(MAX_IN+1))
        elif a.op == "show":
            obj = view(db,a.request_id)
        else:
            obj = operate(db,a.op,a.request_id)
        print(canon(obj))
        return 3 if obj.get("relay_status")=="replay_not_executed" else 0
    except (Denied,sqlite3.Error,OSError) as e:
        print(canon({"outcome":"rejected","error":str(e) if isinstance(e,Denied) else type(e).__name__}))
        return 2
    finally:
        if db is not None:
            db.close()

if __name__ == "__main__":
    sys.exit(cli())
