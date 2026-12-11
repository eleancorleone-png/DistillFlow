"""CAR first local slice: offline only. Trusted caller identity must be supplied by a future adapter."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager

VERSION = "car-synthetic-local-v2"
SCHEMA = 2
NS = 1_000_000_000
MAX_TTL = 300

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

def digest(value):
    return hashlib.sha256(value).hexdigest()

class Halt(Exception):
    pass

class Store:
    def __init__(self, path, owner, clock=None):
        if not isinstance(owner, str) or not 1 <= len(owner) <= 96:
            raise ValueError("owner required")
        self.path, self.owner = path, owner
        self.clock_ns = time.time_ns if clock is None else lambda: int(clock()*NS)
        with self.tx() as db:
            ver = db.execute("PRAGMA user_version").fetchone()[0]
            existing = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name IN ('tasks','receipts','authority')").fetchone()
            if ver != SCHEMA and (ver != 0 or existing):
                raise Halt("unsupported_ledger_schema")
            db.execute(f"PRAGMA user_version={SCHEMA}")
            db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                task TEXT PRIMARY KEY, caller TEXT NOT NULL, phase TEXT NOT NULL,
                lease TEXT, deadline INTEGER, result INTEGER, proof TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS receipts (
                task TEXT PRIMARY KEY REFERENCES tasks(task), body BLOB NOT NULL,
                sha256 TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS authority (
                slot INTEGER PRIMARY KEY CHECK(slot=1), owner TEXT NOT NULL)""")
            db.execute("INSERT OR IGNORE INTO authority VALUES (1, ?)", (owner,))
            if db.execute("SELECT owner FROM authority WHERE slot=1").fetchone()[0] != owner:
                raise Halt("owner_mismatch")

    @contextmanager
    def tx(self):
        with closing(sqlite3.connect(self.path, isolation_level=None, timeout=3)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                if db.in_transaction:
                    db.rollback()
                raise

    def owner_only(self, caller):
        if caller != self.owner:
            raise Halt("not_authorized")

    def put(self, caller):
        self.owner_only(caller)
        task = secrets.token_hex(16)
        with self.tx() as db:
            db.execute("INSERT INTO tasks(task, caller, phase) VALUES (?,?, 'queued')", (task, caller))
        return task

    def claim(self, caller, task, ttl=60):
        self.owner_only(caller)
        if type(ttl) is not int or not 1 <= ttl <= MAX_TTL:
            raise Halt("invalid_ttl")
        token = secrets.token_hex(32)
        with self.tx() as db:
            n = db.execute("""UPDATE tasks SET phase='claimed', lease=?, deadline=?
                WHERE task=? AND caller=? AND phase='queued'""",
                (digest(token.encode()), self.clock_ns()+ttl*NS, task, caller))
            if n.rowcount != 1:
                raise Halt("not_queued")
        return token

    def checked(self, db, caller, task, token):
        self.owner_only(caller)
        if not isinstance(token, str) or len(token) != 64:
            raise Halt("invalid_lease")
        row = db.execute("SELECT phase, lease, deadline, result, proof FROM tasks WHERE task=? AND caller=?",
                         (task,caller)).fetchone()
        if not row or not row[1] or not hmac.compare_digest(row[1], digest(token.encode())):
            raise Halt("invalid_lease")
        return row

    def run(self, caller, task, token, action):
        if action != "fixed_sum_v1":
            raise Halt("action_not_allowed")
        with self.tx() as db:
            phase, _, deadline, _, _ = self.checked(db, caller,task,token)
            if phase != "claimed" or self.clock_ns() >= deadline:
                raise Halt("run_refused")
            # The only execution path is a pure synthetic fixture; no arbitrary command or egress.
            result, proof = sum((2, 3, 5)), secrets.token_hex(32)
            db.execute("UPDATE tasks SET phase='ran', result=?, proof=? WHERE task=?", (result,digest(proof.encode()),task))
        return result, proof

    def observe_phase(self, caller, task):
        """Report phase only. Missing response is never authorization to repeat an action."""
        from pathlib import Path
        self.owner_only(caller)
        with closing(sqlite3.connect(Path(self.path).resolve().as_uri()+"?mode=ro", uri=True)) as db:
            row = db.execute("SELECT phase, deadline FROM tasks WHERE task=? AND caller=?", (task,caller)).fetchone()
        if not row:
            return "unknown"
        phase, deadline = row
        if phase in ("claimed","ran") and self.clock_ns() >= deadline:
            return "expired_hold"
        return phase

    def submit(self, caller, task, token, result, proof):
        with self.tx() as db:
            phase, _, deadline, expected, expected_proof = self.checked(db,caller,task,token)
            if (type(result) is not int or result != expected or not isinstance(proof,str)
                or len(proof)!=64 or not expected_proof
                or not hmac.compare_digest(expected_proof,digest(proof.encode()))):
                raise Halt("result_mismatch")
            if phase == "done":
                old = db.execute("SELECT body,sha256 FROM receipts WHERE task=?", (task,)).fetchone()
                if not old:
                    raise Halt("receipt_missing")
                check_receipt(task, old[0], old[1], old[1])
                return old[1]
            if phase != "ran" or self.clock_ns() >= deadline:
                raise Halt("receipt_refused")
            body = canonical({"task":task,"action":"fixed_sum_v1","result":result,"version":VERSION})
            sha = digest(body)
            db.execute("INSERT INTO receipts VALUES (?,?,?)", (task,body,sha))
            db.execute("UPDATE tasks SET phase='done' WHERE task=?", (task,))
        return sha

def check_receipt(task, body, stored, expected_sha):
    if not isinstance(body, bytes) or not isinstance(stored, str) or not isinstance(expected_sha, str):
        raise Halt("receipt_mismatch")
    exact = canonical({"task":task,"action":"fixed_sum_v1","result":10,"version":VERSION})
    if (body != exact or stored != digest(body) or expected_sha != stored):
        raise Halt("receipt_mismatch")
    return json.loads(body)

def verify_readback(path, task, expected_sha):
    """Open the ledger in SQLite read-only mode; never treat output as identity attestation."""
    from pathlib import Path
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("SELECT body,sha256 FROM receipts WHERE task=?", (task,)).fetchall()
    if len(rows)!=1:
        raise Halt("missing_or_ambiguous")
    return check_receipt(task, rows[0][0], rows[0][1], expected_sha)
