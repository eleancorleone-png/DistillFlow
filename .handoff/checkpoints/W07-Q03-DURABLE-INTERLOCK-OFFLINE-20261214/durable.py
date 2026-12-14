"""Offline persistence adapter for the frozen ETW interlock. Never calls ETW."""
import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "interlock.cjs"
PIN = "fcb3bd83e9b0030fba57da5902565acf2953a6bb5db4455f727607235845fbd2"
ZERO = {"phase": "EMPTY", "lease": None}

def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))

def open_slot(path):
    return sqlite3.connect(path.resolve().as_uri()+"?mode=rw", uri=True, timeout=5, isolation_level=None)

def initialize(path):
    path.touch(mode=0o600, exist_ok=False)
    with open_slot(path) as con:
        con.executescript("""BEGIN IMMEDIATE;
        CREATE TABLE slot (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL);
        CREATE TABLE events (event_id TEXT PRIMARY KEY, body TEXT NOT NULL, receipt TEXT NOT NULL);
        CREATE TABLE reservations (binding TEXT PRIMARY KEY);
        INSERT INTO slot VALUES (1,'{"lease":null,"phase":"EMPTY"}');
        COMMIT;""")

def apply_frozen(state, event):
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("INTERLOCK_SOURCE_DRIFT")
    run = subprocess.run(
        ["node", "-e", "const fs=require('fs');const j=JSON.parse(fs.readFileSync(0,'utf8'));const m={exports:{}};new Function('module','require',j.src)(m,require);console.log(JSON.stringify(m.exports.apply(j.state,j.event)));"],
        input=encoded(dict(src=raw.decode("utf-8"),state=state,event=event)),
        text=True,capture_output=True,timeout=4,check=True)
    receipt = json.loads(run.stdout)
    if receipt["etw_start"] is not False or receipt["retry"] is not False or receipt["gate"] != 79:
        raise ValueError("UNEXPECTED_GATE")
    return receipt

def submit(path, event_id, event):
    if not isinstance(event_id,str) or not 1 <= len(event_id) <= 120:
        raise ValueError("BAD_EVENT_ID")
    body = encoded(event)
    if len(body) > 8192:
        raise ValueError("EVENT_TOO_LARGE")
    con = open_slot(path)
    try:
        con.execute("BEGIN IMMEDIATE")
        seen = con.execute("SELECT body,receipt FROM events WHERE event_id=?", (event_id,)).fetchone()
        if seen:
            if seen[0] != body:
                raise ValueError("EVENT_ID_CONFLICT")
            con.rollback()
            return {"replayed_receipt": True, "receipt": json.loads(seen[1])}
        record = con.execute("SELECT state FROM slot WHERE id=1").fetchone()
        if record is None:
            raise ValueError("SLOT_STATE_MISSING")
        state = json.loads(record[0])
        receipt = apply_frozen(state,event)
        if receipt["reason"] == "RESERVATION_FIXTURE_ONLY":
            b = receipt["state"]["lease"]
            key = encoded([b[k] for k in ("host","boot","lease","generation")])
            if con.execute("SELECT 1 FROM reservations WHERE binding=?",(key,)).fetchone():
                receipt = dict(receipt, reason="RESERVATION_ALREADY_USED", state=state)
            else:
                con.execute("INSERT INTO reservations VALUES (?)",(key,))
        con.execute("UPDATE slot SET state=? WHERE id=1",(encoded(receipt["state"]),))
        con.execute("INSERT INTO events VALUES (?,?,?)",(event_id,body,encoded(receipt)))
        con.commit()
        return {"replayed_receipt": False, "receipt": receipt}
    finally:
        con.close()
