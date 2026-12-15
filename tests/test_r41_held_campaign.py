"""Real Windows FILE handle and SQLite transactions on a public test project."""
from contextlib import closing
import os
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

from distillflow._ollama import digest
from distillflow.file_personal import _boundary
from distillflow.r40_request_binding import reconcile_q01_context
from distillflow.r41_held_campaign import held_campaign_reconcile
import test_r40_request_binding as baseline


@unittest.skipUnless(os.name == "nt", "actual Windows object identity")
class HeldCampaign(unittest.TestCase):
    setUp = baseline.Bridge.setUp
    transport = baseline.Bridge.transport
    send_once = baseline.Bridge.send_once

    def pin(self, path):
        with _boundary() as engine, engine.held(path, database=True) as (_, info):
            return digest(info[0].encode("ascii"))

    def match(self, attempt, *, pin=None, path=None):
        def join(turn, provider, **kwargs):
            return held_campaign_reconcile(turn, provider, **kwargs,
                campaign_path=self.ledger if path is None else path,
                campaign_file_id_sha256=self.pin(self.ledger) if pin is None else pin)
        with patch.object(baseline, "reconcile_q01_context", side_effect=join):
            return baseline.Bridge.match(self, attempt)

    def test_reconciliation_opens_real_database_no_new_call_or_write(self):
        attempt = self.send_once()
        before = self.ledger.read_bytes()
        first = self.match(attempt)
        second = self.match(attempt)
        self.assertEqual(first["status"], "READ_SEND_AND_PINNED_OBSERVATION_BOUND_NOT_QUALIFIED", first)
        self.assertFalse(first["personal_gate_accepted"])
        self.assertIsNone(first["physical_tokens"])
        self.assertNotEqual(first["local_campaign"]["read_generation"],
                            second["local_campaign"]["read_generation"])
        self.assertEqual(first["local_campaign"]["attempt_record_sha256"],
                         second["local_campaign"]["attempt_record_sha256"])
        self.assertEqual(self.ledger.read_bytes(), before)
        self.assertEqual(self.posts, 1)

    def test_same_bytes_replacement_file_refused(self):
        attempt = self.send_once()
        prior = self.pin(self.ledger)
        moved = self.ledger.with_suffix(".saved")
        self.ledger.rename(moved)
        self.ledger.write_bytes(moved.read_bytes())
        self.assertNotEqual(prior, self.pin(self.ledger))
        self.assertEqual(self.match(attempt, pin=prior)["reason"], "Q01_CAMPAIGN_OBJECT")

    def test_live_read_window_rejects_exclusive_write(self):
        attempt = self.send_once()
        def inspect(*args, **kwargs):
            child = """import sqlite3, sys
try:
    db = sqlite3.connect(sys.argv[1], timeout=0, isolation_level=None)
    db.execute("BEGIN EXCLUSIVE")
    db.execute("UPDATE campaign SET version='unapproved-concurrent-write'")
    db.execute("COMMIT")
except sqlite3.OperationalError:
    raise SystemExit(42)
"""
            completed = subprocess.run([sys.executable, "-B", "-I", "-c", child, str(self.ledger)],
                                       capture_output=True, timeout=6, check=False)
            self.assertEqual(completed.returncode, 42, completed.stderr)
            return reconcile_q01_context(*args, **kwargs)
        with patch("distillflow.r41_held_campaign.reconcile_q01_context", side_effect=inspect):
            result = self.match(attempt)
        self.assertIn("local_campaign", result, result)

    def test_revoked_precedes_main_database_observation(self):
        attempt = self.send_once()
        pin = self.pin(self.ledger)
        self.authority.revoke()
        with patch("distillflow.r41_held_campaign._boundary", side_effect=AssertionError):
            self.assertEqual(self.match(attempt, pin=pin)["reason"],
                             "CURRENT_EVIDENCE_READ_NOT_AUTHORIZED")

    def test_sidecar_is_refused_before_sqlite_open(self):
        attempt = self.send_once()
        pin = self.pin(self.ledger)
        self.ledger.with_name(self.ledger.name + "-wal").write_bytes(b"not a qualified sidecar")
        with patch("distillflow.r41_held_campaign.sqlite3.connect", side_effect=AssertionError):
            self.assertEqual(self.match(attempt, pin=pin)["reason"], "Q01_CAMPAIGN_UNCONFIRMED")

    def test_wal_is_out_of_scope(self):
        attempt = self.send_once()
        with closing(sqlite3.connect(self.ledger)) as writer:
            self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        result = self.match(attempt)
        self.assertEqual(result["reason"], "Q01_CAMPAIGN_MODE")