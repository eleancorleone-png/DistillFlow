"""W07 Q04 personal durable authority/custody candidate; no dispatch of any kind."""
import argparse
from contextlib import ExitStack, closing, contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q04_fileid import held

DDL = "CREATE TABLE events(n INTEGER PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL, raw BLOB NOT NULL, head TEXT NOT NULL UNIQUE) STRICT"
ROLES = ("issuer", "E", "K", "W")
REFS = ("owner_scope_ref", "frozen_release_ref", "host_ref", "boot_ref", "attempt_ref", "registry_ref")
HOLD = "HOLD_READ_ONLY_RECONCILE"
HEX = re.compile(r"[0-9a-f]{64}")
MAX_RAW = 65536
NO_BYTES = b""

class Denial(Exception):
    pass

def require(condition):
    if not condition:
        raise Denial()

def hex64(value):
    return type(value) is str and HEX.fullmatch(value) is not None and value != "0"*64

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def sha(value):
    return hashlib.sha256(value).hexdigest()

def keyed(key, domain, value):
    return hmac.new(bytes.fromhex(key), canonical([domain, value]), hashlib.sha256).hexdigest()

def exact(value, names):
    return type(value) is dict and set(value) == set(names)

def _unique(pairs):
    answer = {}
    for k, v in pairs:
        require(k not in answer)
        answer[k] = v
    return answer

def _read_json(data):
    return json.loads(data, object_pairs_hook=_unique)

def fixed_root(path):
    p = Path(path)
    require(p.is_absolute() and p == Path(os.path.abspath(p)) and p.is_dir())
    for parent in (p, *p.parents):
        s = parent.lstat()
        require(not parent.is_symlink() and not getattr(s, "st_file_attributes", 0) & 0x400)
    return p

class Authority:
    def __init__(self, root, config):
        self.root = fixed_root(root)
        self.db = self.root / "authority.sqlite3"
        self.source = self.root / "original.raw"
        require(exact(config, ("credentials", "key", "scope", "store_id", "source_id")))
        creds, key, scope = config["credentials"], config["key"], config["scope"]
        require(exact(creds, ROLES) and hex64(key))
        require(all(hex64(x) for x in creds.values()) and len(set(creds.values()) | {key}) == 5)
        require(exact(scope, (*REFS, "source_sha256", "source_size", "start", "expiry")))
        require(all(hex64(scope[k]) for k in (*REFS, "source_sha256")))
        require(type(scope["source_size"]) is int and 0 < scope["source_size"] <= MAX_RAW)
        start, end = scope["start"], scope["expiry"]
        require(type(start) is int and type(end) is int and 0 < start < end < 2**62 and end-start <= 3600)
        self.creds, self.key, self.scope = dict(creds), key, dict(scope)
        self.store_id, self.source_id = config["store_id"], config["source_id"]
        require((self.store_id is None or type(self.store_id) is str)
                and type(self.source_id) is str and 0 < len(self.source_id) <= 80)

    def _identity(self, role, credential):
        require(role in self.creds and hex64(credential) and hmac.compare_digest(self.creds[role], credential))
        return sha(bytes.fromhex(credential))

    def _profile(self):
        return {"scope": self.scope, "source": self.source_id, "store": self.store_id,
                "roles": {r: sha(bytes.fromhex(k)) for r, k in self.creds.items()}}

    def _append(self, conn, n, prev, kind, body, raw=NO_BYTES):
        head = keyed(self.key, "W07/Q04/private-journal/R1",
                     [n, prev, kind, body, sha(raw)])
        conn.execute("INSERT INTO events VALUES (?,?,?,?,?)",
                     (n, kind, canonical(body).decode(), raw, head))
        return head

    @contextmanager
    def _connect(self, write):
        require(self.store_id is not None)
        with held(self.db, freeze=False) as (_, ident):
            require(ident == self.store_id)
            uri = self.db.as_uri() + ("?mode=rw" if write else "?mode=ro")
            with closing(sqlite3.connect(uri, uri=True, timeout=5, isolation_level=None)) as conn:
                conn.execute("PRAGMA trusted_schema=OFF")
                conn.execute("PRAGMA cell_size_check=ON")
                if not write:
                    conn.execute("PRAGMA query_only=ON")
                require(conn.execute("PRAGMA journal_mode").fetchone() == ("delete",))
                if write:
                    conn.execute("PRAGMA synchronous=EXTRA")
                    require(conn.execute("PRAGMA synchronous").fetchone() == (3,))
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                try:
                    yield conn
                    conn.execute("COMMIT")
                finally:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")

    @contextmanager
    def _source(self):
        with held(self.source) as (stream, identity):
            require(identity == self.source_id and identity != self.store_id)
            expected = self.scope["source_size"]
            raw = stream.read(expected + 1)
            require(len(raw) == expected and sha(raw) == self.scope["source_sha256"])
            yield raw, identity

    def bootstrap(self):
        # Offline commissioning only; never dispatched from an request.
        # The source object must already be registered and held. Partial DB
        # creation is a HOLD, never delete/recreate automatically.
        require(self.store_id is None)
        with self._source():
            fd = os.open(self.db, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
            with held(self.db, freeze=False) as (_, ident):
                self.store_id = ident
                uri = self.db.as_uri() + "?mode=rw"
                with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as conn:
                    conn.execute("PRAGMA trusted_schema=OFF")
                    require(conn.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",))
                    conn.execute("PRAGMA synchronous=EXTRA")
                    conn.execute("BEGIN IMMEDIATE")
                    conn.execute(DDL)
                    genesis = self._append(conn, 0, "0"*64, "GENESIS", self._profile())
                    conn.execute("COMMIT")
        return {"store_id": self.store_id, "head": genesis, "status": "BOOTSTRAPPED_LOCAL_ONLY", "dispatch_authorized": False}

    def _state(self, conn):
        require(conn.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY name").fetchall()
                == [("table", "events", DDL), ("index", "sqlite_autoindex_events_1", None)])
        rows = conn.execute("SELECT n,kind,body,raw,head FROM events ORDER BY n LIMIT 7").fetchall()
        require(1 <= len(rows) <= 6)
        prev, last = "0"*64, 0
        issue = claim = seal = terminal = None
        revoked = False
        for i, (n, kind, body, raw, head) in enumerate(rows):
            require(i == n and type(body) is str and len(body) <= 4096
                    and type(raw) is bytes and len(raw) <= MAX_RAW and hex64(head))
            doc = _read_json(body)
            require(canonical(doc).decode() == body)
            require(hmac.compare_digest(head, keyed(self.key, "W07/Q04/private-journal/R1",
                    [n, prev, kind, doc, sha(raw)])))
            if n == 0:
                require(kind == "GENESIS" and doc == self._profile() and not raw)
            else:
                require(type(doc.get("at")) is int and doc["at"] >= last)
                last = doc["at"]
                if kind == "ISSUE":
                    require(issue is None and not revoked and not raw)
                    issue = doc
                elif kind == "REVOKE":
                    require(issue is not None and not revoked and not raw)
                    revoked = True
                elif kind == "CLAIM":
                    require(issue is not None and claim is None and not revoked and not raw)
                    claim = doc
                elif kind == "SEAL":
                    require(claim is not None and seal is None and doc["claim_head"] == claim["claim_ref"])
                    require(doc["identity"] == self.source_id and doc["sha256"] == self.scope["source_sha256"]
                            and sha(raw) == doc["sha256"] and len(raw) == self.scope["source_size"])
                    seal = (doc, raw)
                elif kind == "TERMINAL":
                    require(seal is not None and terminal is None and not raw
                            and doc["observation_head"] == prev)
                    terminal = doc
                else:
                    raise Denial()
            prev = head
        return len(rows), prev, last, issue, revoked, claim, seal, terminal

    def _grant(self, body):
        return keyed(self.key, "W07/Q04/grant/R1",
                     [self._profile(), body])

    def _checked_head(self, expected, actual):
        require(hex64(expected) and hmac.compare_digest(expected, actual))

    @contextmanager
    def _read_observation(self, head, seal):
        doc, archived = seal
        with self._source() as (raw, identity):
            require(identity == doc["identity"] and hmac.compare_digest(raw, archived))
            fields = {"head": head, "identity": identity, "sha256": doc["sha256"],
                      "size": len(raw), "claim": doc["claim_head"]}
            proof = keyed(self.key, "W07/Q04/observer/R1", [self._profile(), fields])
            yield fields, proof

    def request(self, request):
        try:
            return self._request(request)
        except (Denial, ValueError, OSError, OverflowError, sqlite3.Error, TypeError,
                AttributeError, KeyError, UnicodeError, RecursionError):
            return {"status": HOLD, "dispatch_authorized": False}

    def _request(self, r):
        require(type(r) is dict and type(r.get("op")) is str)
        op = r["op"]
        role = {"issue": "issuer", "revoke": "issuer", "claim": "E", "seal": "K",
                "observe": "W", "finish": "K"}.get(op)
        base = ("op", "role", "credential", "head")
        extras = {"claim": ("grant",), "finish": ("observation",)}
        require(exact(r, (*base, *extras.get(op, ()))))
        require(type(r["role"]) is str and (op == "status" or r["role"] == role))
        actor = self._identity(r["role"], r["credential"])
        result = {"dispatch_authorized": False}
        with ExitStack() as guards, self._connect(op not in ("status", "observe")) as conn:
            n, head, last, issue, revoked, claim, seal, terminal = self._state(conn)
            self._checked_head(r["head"], head)
            result["head"] = head
            if op == "status":
                phase = ("TERMINAL_EVIDENCE_READBACK" if terminal else
                         "SEALED_AWAITING_READBACK_NO_REPLAY" if seal else
                         "CLAIMED_UNKNOWN_NO_REPLAY" if claim else
                         "REVOKED" if revoked else "ISSUED" if issue else "REGISTERED")
                result.update(status=phase, revoked=revoked)
            elif op == "observe":
                require(seal is not None and terminal is None)
                fields, proof = guards.enter_context(self._read_observation(head, seal))
                result.update(status="OBSERVED_NO_MUTATION", observation=proof, **fields)
            else:
                now = int(time.time())
                require(now >= last)
                doc = {"actor": actor, "at": now}
                active = self.scope["start"] <= now < self.scope["expiry"]
                if op == "issue":
                    require(active and issue is None and not revoked)
                    nexthead = self._append(conn, n, head, "ISSUE", doc)
                    result.update(status="ISSUED", grant=self._grant(doc), head=nexthead)
                elif op == "revoke":
                    require(issue is not None and not revoked)
                    nexthead = self._append(conn, n, head, "REVOKE", doc)
                    result.update(status="REVOKED_NO_REARM", head=nexthead)
                elif op == "claim":
                    require(active and issue is not None and not revoked and claim is None
                            and hex64(r["grant"]) and hmac.compare_digest(r["grant"], self._grant(issue)))
                    doc["claim_ref"] = keyed(self.key, "W07/Q04/claim/R1", [head, self._profile()])
                    nexthead = self._append(conn, n, head, "CLAIM", doc)
                    result.update(status="CLAIMED_UNKNOWN_NO_REPLAY", head=nexthead, claim=doc["claim_ref"])
                elif op == "seal":
                    require(claim is not None and seal is None)
                    raw, identity = guards.enter_context(self._source())
                    doc.update(identity=identity, sha256=sha(raw), claim_head=claim["claim_ref"])
                    nexthead = self._append(conn, n, head, "SEAL", doc, raw)
                    result.update(status="SEALED_AWAITING_READBACK_NO_REPLAY", head=nexthead)
                elif op == "finish":
                    require(seal is not None and terminal is None and hex64(r["observation"]))
                    fields, proof = guards.enter_context(self._read_observation(head, seal))
                    require(hmac.compare_digest(proof, r["observation"]))
                    doc.update(observation_head=head, observation=proof, evidence=fields)
                    nexthead = self._append(conn, n, head, "TERMINAL", doc)
                    result.update(status="TERMINAL_EVIDENCE_READBACK", head=nexthead)
        return result

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("op", choices=("bootstrap", "request"))
    cli.add_argument("private_root")
    args = cli.parse_args()
    try:
        root = fixed_root(args.private_root)
        with held(root / "trust.json") as (stream, _):
            data = stream.read(16385)
            require(len(data) <= 16384)
            config = _read_json(data)
        auth = Authority(root, config)
        if args.op == "bootstrap":
            answer = auth.bootstrap()
        else:
            data = sys.stdin.buffer.read(16385)
            require(len(data) <= 16384)
            request = _read_json(data)
            answer = auth.request(request)
    except (Denial, ValueError, OSError, OverflowError, sqlite3.Error, TypeError,
            AttributeError, KeyError, UnicodeError, RecursionError):
        answer = {"status": HOLD, "dispatch_authorized": False}
    print(canonical(answer).decode())
    return 79 if answer["status"] == HOLD else 0

if __name__ == "__main__":
    raise SystemExit(main())
