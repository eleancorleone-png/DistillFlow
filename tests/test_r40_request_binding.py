"""Native local receiver consumes the actual selected SDK transport body."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, LocalEntry, LocalVersion, manifest_sha256
from distillflow._ollama import digest, wire
from distillflow.cross_turn import CrossTurn, LocalTurnAuthority
from distillflow.deepseek import Budget, DeepSeek
from distillflow.r40_request_binding import reconcile_q01_context
from distillflow.turn_reuse import Scope, TurnStore
from distillflow.turn_sources import LazyTurnSources

CHILD = """
import socket, sys
with socket.create_connection(('127.0.0.1', int(sys.argv[1])), timeout=4) as s:
    body = bytearray()
    while chunk := s.recv(8192):
        body.extend(chunk)
        if len(body)>131072:
            raise ValueError('bound')
print(body.hex(), flush=True)
"""


@unittest.skipUnless(os.name == "nt", "native FILE")
class Bridge(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="w40-")
        self.addCleanup(td.cleanup)
        p = Path(td.name)
        files = FilePersonal.initialize(p/"store.p30db", principal_id="operator", project_id="r40")
        path = p/"app.py"
        raw = b"def calc(x):\n    return 2 * x\n"
        path.write_bytes(raw)
        delivered = files.deliver(files.approve_new(path, sha256=digest(raw), length=len(raw)))
        pin = files.installation
        entries = (LocalEntry("app.py", LocalVersion.from_delivery(delivered)),)
        manifest = manifest_sha256(pin, entries)
        source = LazyTurnSources(files, retained_installation=pin, entries=entries,
                                 expected_manifest_sha256=manifest)
        scope = Scope(pin.project, "one", "deepseek:deepseek-flash", "example")
        self.authority = LocalTurnAuthority()
        self.authority.set_current(scope, manifest, read=("app.py",), public_send=("app.py",))
        self.turn = CrossTurn(TurnStore(p/"reuse.sqlite3"), source, scope, self.authority).prepare(
            task="Explain calc(3) in a JSON object.", allowed=("app.py",), roots=(("app.py","calc"),))
        self.ledger = p/"inference.sqlite3"
        self.provider = DeepSeek(budget=Budget.initialize(self.ledger), installation=pin)
        self.body = None
        self.posts = 0
        self.lost = False
        self.duplicate_provider_id = False
        self.enterContext(patch("distillflow.deepseek._request",side_effect=self.transport))
        self.enterContext(patch("distillflow.deepseek._key",return_value="public-bridge-fixture-key"))

    def transport(self, path, body=None):
        if path == "/user/balance":
            return wire(dict(is_available=True,balance_infos=[dict(currency="CNY",
                            total_balance="50",granted_balance="0",topped_up_balance="50")]))
        self.assertEqual(path, "/chat/completions")
        self.posts += 1
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen()
            listener.settimeout(4)
            proc = subprocess.Popen([sys.executable,"-B","-I","-c",CHILD,
                                      str(listener.getsockname()[1])],
                                     stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(4)
                    conn.sendall(body)
                out, err = proc.communicate(timeout=6)
                self.assertEqual(proc.returncode, 0, err)
                self.body = bytes.fromhex(out.decode("ascii").strip())
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
        if self.lost:
            raise TimeoutError("fixture, no retry")
        return wire(dict(object="chat.completion",model="deepseek-flash",id=f"local-result-{1 if self.duplicate_provider_id else self.posts}",
            choices=[dict(index=0,finish_reason="stop",message=dict(role="assistant",content='{"value":6}'))],
            usage=dict(prompt_tokens=11,completion_tokens=3,total_tokens=14,
                       prompt_cache_hit_tokens=0,prompt_cache_miss_tokens=11)))

    def send_once(self, key="r40-once"):
        return self.turn.send(self.provider, attempt_key=key, public_data=True,
                              expected_request_sha256=self.turn.preview.request_sha256)["receipt"]["attempt_id"]

    def match(self, attempt, *, body=None, associated=None):
        auth, tok, fmt = [digest(x) for x in (b"fixture-authority",b"fixture-tokenizer",b"fixture-renderer")]
        row = dict(event="loopback-1",request_sha256=digest(self.body),authority_sha256=auth,
                   tokenizer_sha256=tok,renderer_sha256=fmt,spans=[[0,len(self.body),"indeterminate",0]],
                   observed_tokens=0)
        report = wire(dict(profile="Q01-OBSERVATION-INTAKE/1",events=[row]))
        assoc, i = (attempt,self.posts) if associated is None else associated
        binding = wire(dict(profile="Q01-OBSERVER-ATTEMPT-ASSOCIATION/1",event=row["event"],
                     attempt_id=assoc,provider_id_sha256=digest(f"local-result-{i}".encode()),
                     observation_sha256=digest(report),request_sha256=row["request_sha256"]))
        return reconcile_q01_context(self.turn,self.provider,attempt_id=attempt,
            event=row["event"],receipt=report,observer_pin=digest(report),
            association=binding,association_pin=digest(binding),
            observed_body=self.body if body is None else body,authority_sha256=auth,
            tokenizer_sha256=tok,renderer_sha256=fmt)

    def test_exact_r39_body_received_by_second_windows_process(self):
        attempt = self.send_once()
        ledger_before = self.ledger.read_bytes()
        result = self.match(attempt)
        self.assertEqual(result["status"], "READ_SEND_AND_PINNED_OBSERVATION_BOUND_NOT_QUALIFIED")
        self.assertEqual(result["provider_reported"]["total"],14)
        self.assertEqual(result["observation"]["observer_reported_total"],0)
        self.assertFalse(result["native_gate_accepted"])
        self.assertIsNone(result["physical_tokens"])
        self.assertEqual(self.match(attempt,body=b"X"+self.body[1:])["reason"],"OBSERVED_BODY_NOT_BOUND")
        self.authority.revoke()
        with patch.object(self.provider, "reconcile", side_effect=AssertionError("ledger touched")):
            self.assertEqual(self.match(attempt)["status"],"HOLD")
        self.assertEqual(self.posts,1)
        self.assertEqual(self.ledger.read_bytes(),ledger_before)

    def test_identical_body_does_not_reuse_another_attempts_occurrence(self):
        first = self.send_once()
        old_body = self.body
        second = self.send_once("second-same-body")
        self.assertEqual(self.body,old_body)
        self.assertNotEqual(first,second)
        self.assertEqual(self.match(second,associated=(first,1))["reason"],
                         "OBSERVATION_OCCURRENCE_MISMATCH")
        self.assertEqual(self.match(second)["status"],
                         "READ_SEND_AND_PINNED_OBSERVATION_BOUND_NOT_QUALIFIED")

    def test_duplicate_provider_id_is_quarantined_not_counted(self):
        self.duplicate_provider_id = True
        self.send_once()
        second = self.send_once("provider-id-alias")
        result = self.match(second, associated=(second, 1))
        self.assertEqual(result["reason"], "PROVIDER_ID_CONFLICT")
        self.assertEqual(result["status"], "HOLD")
        self.assertIs(result["native_gate_accepted"], False)
        self.assertIsNone(result["physical_tokens"])
        self.assertIsNone(result["provider_reported"])
        self.assertIsNone(result["observation"])
        self.assertEqual(self.posts, 2)

    def test_received_bytes_do_not_promote_unknown(self):
        self.lost = True
        attempt = self.send_once()
        self.assertEqual(self.match(attempt)["reason"],"ATTEMPT_UNCERTAIN_OR_NOT_DISPATCHED")
        self.assertEqual(self.posts,1)

