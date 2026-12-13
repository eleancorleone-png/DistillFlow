"""Actual SQLite/CLI and same-held-object tests over temporary private data."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from q04_authority import Authority, HOLD, REFS, ROLES
from q04_fileid import held

RAW = b"W07-Q04 original proof fixture!\r\n"

def rnd():
    return secrets.token_hex(32)

class Q04(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name).resolve()
        self.path = self.root / "original.raw"
        self.path.write_bytes(RAW)
        with held(self.path) as (_, identity):
            self.identity = identity
        t = int(time.time())
        self.config = {"credentials": {r: rnd() for r in ROLES}, "key": rnd(),
                       "scope": {**{k: rnd() for k in REFS}, "start": t-5, "expiry": t+300,
                                 "source_size": len(RAW),
                                 "source_sha256": hashlib.sha256(RAW).hexdigest()},
                       "store_id": None, "source_id": self.identity}
        self._write_config()
        boot = self.cli("bootstrap")
        self.assertEqual(boot["status"], "BOOTSTRAPPED_LOCAL_ONLY", boot)
        self.config["store_id"] = boot["store_id"]
        self._write_config()
        self.head = boot["head"]

    def _write_config(self):
        (self.root / "trust.json").write_text(json.dumps(self.config), encoding="utf-8")

    def cli(self, cmd, data=None):
        out = subprocess.run([sys.executable, "-IB", str(ROOT/"q04_authority.py"), cmd, str(self.root)],
                             input=(json.dumps(data).encode() if data is not None else b""),
                             capture_output=True, timeout=25, check=False)
        self.assertEqual(out.stderr, b"", out.stderr)
        answer = json.loads(out.stdout)
        self.assertEqual(out.returncode, 79 if answer["status"] == HOLD else 0)
        return answer

    def req(self, op, role, h=None, **extra):
        return dict(op=op, role=role, credential=self.config["credentials"][role],
                    head=h if h is not None else self.head, **extra)

    def call(self, op, role, h=None, **extra):
        r = self.cli("request", self.req(op, role, h, **extra))
        self.assertFalse(r["dispatch_authorized"])
        if "head" in r:
            self.head = r["head"]
        return r

    def issue(self):
        issued = self.call("issue", "issuer")
        self.assertEqual(issued["status"], "ISSUED")
        return issued["grant"]

    def claim(self):
        r = self.call("claim", "E", grant=self.issue())
        self.assertEqual(r["status"], "CLAIMED_UNKNOWN_NO_REPLAY")
        return r

    def test_lifecycle_persists_after_every_process_exit(self):
        self.claim()
        self.assertEqual(self.call("status", "W")["status"], "CLAIMED_UNKNOWN_NO_REPLAY")
        r = self.call("seal", "K")
        self.assertEqual(r["status"], "SEALED_AWAITING_READBACK_NO_REPLAY")
        before = (self.root/"authority.sqlite3").read_bytes()
        observed = self.call("observe", "W")
        self.assertEqual(observed["status"], "OBSERVED_NO_MUTATION")
        self.assertEqual((self.root/"authority.sqlite3").read_bytes(), before)
        self.assertEqual(observed["identity"], self.identity)
        self.assertEqual(observed["size"], len(RAW))
        r = self.call("finish", "K", observation=observed["observation"])
        self.assertEqual(r["status"], "TERMINAL_EVIDENCE_READBACK")
        self.assertEqual(self.call("status", "W")["status"], r["status"])
        self.assertEqual(self.call("seal", "K")["status"], HOLD)
        self.assertEqual(self.call("finish", "K", observation=observed["observation"])["status"], HOLD)
        with closing(sqlite3.connect((self.root/"authority.sqlite3").as_uri()+"?mode=ro", uri=True)) as d:
            self.assertEqual(d.execute("SELECT raw FROM events WHERE kind='SEAL'").fetchone(), (RAW,))

    def test_role_binding_and_grant_tamper(self):
        issue = self.issue()
        self.assertEqual(self.call("claim", "K", grant=issue)["status"], HOLD)
        bad = self.req("claim", "E", grant=issue)
        bad["credential"] = self.config["credentials"]["K"]
        self.assertEqual(self.cli("request", bad)["status"], HOLD)
        self.assertEqual(self.call("claim", "E", grant=rnd())["status"], HOLD)
        bad = self.req("claim", "E", grant=issue)
        bad["sid"] = "caller supplied"
        self.assertEqual(self.cli("request", bad)["status"], HOLD)

    def test_revoke_first_refuses_claim(self):
        grant = self.issue()
        self.assertEqual(self.call("revoke", "issuer")["status"], "REVOKED_NO_REARM")
        self.assertEqual(self.call("claim", "E", grant=grant)["status"], HOLD)
        self.assertEqual(self.call("issue", "issuer")["status"], HOLD)

    def test_one_of_two_concurrent_exact_claims(self):
        grant = self.issue()
        cmd = self.req("claim", "E", grant=grant)
        with ThreadPoolExecutor(max_workers=2) as e:
            res = list(e.map(lambda _: self.cli("request", cmd), range(2)))
        self.assertCountEqual([x["status"] for x in res], [HOLD, "CLAIMED_UNKNOWN_NO_REPLAY"])
        self.head = next(x["head"] for x in res if x["status"] != HOLD)
        self.assertEqual(self.call("claim", "E", grant=grant)["status"], HOLD)

    def test_revoke_and_claim_serialize(self):
        grant = self.issue()
        requests = [self.req("claim", "E", grant=grant), self.req("revoke", "issuer")]
        with ThreadPoolExecutor(max_workers=2) as e:
            res = list(e.map(lambda r: self.cli("request", r), requests))
        applied = [x for x in res if x["status"] != HOLD]
        self.assertEqual(len(applied), 1)
        self.head = applied[0]["head"]
        if res[0]["status"] != HOLD:
            self.assertEqual(self.call("revoke", "issuer")["status"], "REVOKED_NO_REARM")
        self.assertEqual(self.call("claim", "E", grant=grant)["status"], HOLD)

    def test_durable_claim_no_ack_does_not_rearm(self):
        grant = self.issue()
        old = self.head
        out = subprocess.run([sys.executable, "-IB", str(ROOT/"q04_authority.py"),
                              "request", str(self.root)],
                             input=json.dumps(self.req("claim", "E", grant=grant)).encode(),
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=25)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(self.call("status", "W", old)["status"], HOLD)
        self.assertEqual(self.call("claim", "E", old, grant=grant)["status"], HOLD)

    def test_crash_before_commit_does_not_duplicate_or_invent_terminal(self):
        grant = self.issue()
        child = (
            "import os,sqlite3,sys; d=sqlite3.connect(sys.argv[1]); d.execute('BEGIN IMMEDIATE');"
            "d.execute('PRAGMA user_version=91'); os._exit(71)"
        )
        db = self.root/"authority.sqlite3"
        p = subprocess.run([sys.executable, "-IB", "-c", child, str(db)],
                           capture_output=True, timeout=25)
        self.assertEqual(p.returncode, 71, p.stderr)
        self.assertEqual(self.call("claim", "E", grant=grant)["status"], "CLAIMED_UNKNOWN_NO_REPLAY")
        with closing(sqlite3.connect(db)) as recovered:
            self.assertEqual(recovered.execute("PRAGMA user_version").fetchone(), (0,))

    def test_expiry_and_clock_regression_use_transactional_clock(self):
        grant = self.issue()
        a = Authority(self.root, self.config)
        cmd = self.req("claim", "E", grant=grant)
        with patch("q04_authority.time.time", return_value=self.config["scope"]["expiry"]):
            self.assertEqual(a.request(cmd)["status"], HOLD)
        with patch("q04_authority.time.time", return_value=self.config["scope"]["start"]):
            self.assertEqual(a.request(cmd)["status"], HOLD)

    def test_db_same_bytes_different_object_rejected(self):
        self.issue()
        db = self.root/"authority.sqlite3"
        replacement = self.root/"replacement"
        replacement.write_bytes(db.read_bytes())
        db.unlink()
        replacement.rename(db)
        self.assertEqual(self.call("status", "W")["status"], HOLD)

    def test_evidence_same_bytes_different_object_rejected(self):
        self.claim()
        self.call("seal", "K")
        replacement = self.root/"replacement"
        replacement.write_bytes(RAW)
        self.path.unlink()
        replacement.rename(self.path)
        self.assertEqual(self.call("observe", "W")["status"], HOLD)

    def test_raw_substitution_and_forged_observation_rejected(self):
        self.claim()
        self.path.write_bytes(b"wrong" * 8)
        self.assertEqual(self.call("seal", "K")["status"], HOLD)
        self.path.write_bytes(RAW)
        self.assertEqual(self.call("seal", "K")["status"], "SEALED_AWAITING_READBACK_NO_REPLAY")
        self.assertEqual(self.call("finish", "K", observation=rnd())["status"], HOLD)

    def test_old_contents_in_same_file_reject_with_retained_latest(self):
        self.issue()
        db = self.root/"authority.sqlite3"
        old = db.read_bytes()
        applied = self.call("revoke", "issuer")
        db.write_bytes(old)
        self.assertEqual(self.call("status", "W", applied["head"])["status"], HOLD)
        # If the external latest head is also recovered to the old value,
        # this candidate cannot independently distinguish common rollback.

    @unittest.skipUnless(os.name == "nt", "native Windows sharing and FILE_ID_INFO")
    def test_native_held_object_denies_writes_while_identity_is_pinned(self):
        with held(self.path) as (stream, identity):
            self.assertRegex(identity, r"^win:[0-9a-f]{16}:[0-9a-f]{32}$")
            self.assertEqual(stream.read(), RAW)
            with self.assertRaises(OSError):
                with self.path.open("r+b"):
                    pass
            with held(self.path) as (_, second):
                self.assertEqual(second, identity)

if __name__ == "__main__":
    unittest.main()
