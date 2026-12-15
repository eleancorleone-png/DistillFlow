"""Defensive Windows checks, scripted loopback only; live proof is separate."""
import json
import os
from pathlib import Path
import tempfile
from threading import Thread
from http.server import ThreadingHTTPServer
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, LocalEntry, LocalVersion, LocalContext, LocalInference, manifest_sha256
from distillflow._ollama import InferenceError, digest, wire
from distillflow.cross_turn import LocalTurnAuthority
from distillflow.r42_local_q01 import binding_sha256, campaign_identity, dispatch, prepare, reconcile
from distillflow.turn_reuse import Scope
from test_local_inference import ART, MODEL, SOURCE, Script, reply


@unittest.skipUnless(os.name == "nt", "Windows real held SQLite and FILE")
class Q01Product(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="r42-")
        self.addCleanup(td.cleanup)
        scratch = Path(td.name)
        self.f = FilePersonal.initialize(scratch/"source.p30db", principal_id="op", project_id="q01")
        source = scratch/"source.py"
        source.write_bytes(SOURCE)
        delivered = self.f.deliver(self.f.approve_new(source, sha256=digest(SOURCE), length=len(SOURCE)))
        self.entries = (LocalEntry("main.py", LocalVersion.from_delivery(delivered)),)
        self.m = manifest_sha256(self.f.installation, self.entries)
        self.s = Scope(self.f.installation.project, "reviews", "ollama:"+MODEL, "epoch")
        self.auth = LocalTurnAuthority()
        self.auth.set_current(self.s, self.m, read=("main.py",), public_send=("main.py",))
        self.path = scratch/"campaign.sqlite3"
        self.provider = LocalInference.initialize(self.path, installation=self.f.installation)
        self.pin = campaign_identity(self.path)
        h = self.stub = ThreadingHTTPServer(("127.0.0.1", 0), Script)
        self.addCleanup(h.server_close)
        self.addCleanup(h.shutdown)
        h.calls, h.sent, h.status, h.observe, h.delay, h.disconnect = [], [], 200, None, 0, False
        h.responses = {"/api/tags":dict(models=[dict(name=MODEL, model=MODEL, digest=ART,
                                        details=dict(format="gguf"))]),
                       "/api/show":dict(model_info={"general.architecture":"test"},
                                        details=dict(format="gguf"), capabilities=["completion"]),
                       "/api/generate":reply()}
        Thread(target=h.serve_forever, args=(0.02,), daemon=True).start()

    def prepare(self, event="1"*32):
        return prepare(self.provider, authority=self.auth, scope=self.s, files=self.f,
            entries=self.entries, manifest=self.m, selection=(("main.py",0,len(SOURCE)),),
            task="What function is defined?", model=MODEL, artifact_sha256=ART,
            port=self.stub.server_port, event=event, campaign_path=self.path,
            campaign_file_id_sha256=self.pin, timeout=5)

    def dispatch(self, p):
        return dispatch(self.provider,p,authority=self.auth,scope=self.s,
            campaign_path=self.path,expected_request_sha256=p.binding.request_sha256)

    def capture(self,p, **overrides):
        b=p.binding
        return wire(dict(dict(profile="Q01-LOCAL-RECEIVER/1", event=b.event,
             attempt_id=b.attempt_id, request_sha256=digest(self.stub.sent[-1]),
             request_bytes=len(self.stub.sent[-1]), result_sha256=digest(wire(reply()))), **overrides))

    def reconcile(self,p,capture, *, pin=None, body=None):
        return reconcile(self.provider,p.binding,authority=self.auth,scope=self.s,
            campaign_path=self.path,capture=capture,capture_sha256=digest(capture),
            expected_binding_sha256=pin or binding_sha256(p.binding),
            observed_body=(self.stub.sent[-1] if self.stub.sent else b'') if body is None else body,
            observed_result=wire(reply()))

    def test_same_attempt_and_renewed_read_only_process_object(self):
        p=self.prepare()
        self.assertFalse(self.stub.calls)
        actual=self.dispatch(p)
        self.assertEqual(actual["receipt"]["status"],"COMPLETE")
        self.assertTrue(json.loads(self.stub.sent[0])["prompt"].endswith(p.binding.event))
        capture=self.capture(p)
        self.provider=LocalInference.open(self.path,installation=self.f.installation)
        self.auth=LocalTurnAuthority()
        self.auth.set_current(self.s,self.m,read=("main.py",))
        proof=self.reconcile(p,capture)
        self.assertEqual(proof["status"],"SAME_ATTEMPT_BOUND_NOT_QUALIFIED",proof)
        self.assertFalse(proof["personal_gate_accepted"])
        self.assertEqual(proof["logical_source_bytes"],len(SOURCE))
        self.assertEqual(proof["provider_reported"]["total"],13)
        self.assertEqual(self.reconcile(p,capture),proof)
        self.assertEqual(len(self.stub.sent),1)
        self.assertEqual(self.reconcile(p,capture,pin="f"*64)["reason"],"Q01_BINDING_PIN")
        self.assertEqual(self.reconcile(p,capture,body=b"fake")["reason"],"Q01_OBSERVED_BYTES")

    def test_revocations_deny_before_read_send_and_readback(self):
        p=self.prepare()
        self.auth.revoke()
        with patch.object(LocalContext,"open",side_effect=AssertionError("content opened")):
            with self.assertRaisesRegex(InferenceError,"Q01_READ_NOT_AUTHORIZED"):
                self.prepare()
        with self.assertRaisesRegex(InferenceError,"Q01_SEND_NOT_AUTHORIZED"):
            self.dispatch(p)
        with patch.object(LocalInference,"reconcile",side_effect=AssertionError("ledger opened")):
            self.assertEqual(self.reconcile(p,b"")["reason"],"Q01_READ_NOT_AUTHORIZED")
        self.assertFalse(self.stub.calls)

    def test_only_current_retained_database_and_exact_approved_request(self):
        p=self.prepare()
        with self.assertRaisesRegex(InferenceError,"Q01_APPROVAL"):
            dispatch(self.provider,p,authority=self.auth,scope=self.s,
                campaign_path=self.path,expected_request_sha256="0"*64)
        before=self.path.read_bytes()
        self.path.rename(self.path.with_suffix(".saved"))
        self.path.write_bytes(before)
        with self.assertRaisesRegex(InferenceError,"Q01_CAMPAIGN_OBJECT"):
            self.dispatch(p)
        self.assertFalse(self.stub.calls)

    def test_distinct_actual_event_cannot_reuse_capture_or_send_twice(self):
        first=self.prepare()
        self.dispatch(first)
        capture=self.capture(first)
        with self.assertRaises(InferenceError):
            self.dispatch(first)
        second=self.prepare()  # even a reused observer event has a fresh approval nonce
        self.dispatch(second)
        self.assertNotEqual(self.stub.sent[0],self.stub.sent[1])
        self.assertEqual(self.reconcile(second,capture)["reason"],"Q01_CAPTURE_OCCURRENCE")
        self.assertEqual(self.reconcile(second,self.capture(second,result_sha256="a"*64))["reason"],
                         "Q01_CAPTURE_OCCURRENCE")
        self.assertEqual(len(self.stub.sent),2)

    def test_dispatched_without_reply_stays_unknown(self):
        p=self.prepare()
        self.stub.disconnect=True
        actual=self.dispatch(p)
        self.assertEqual(actual["receipt"]["status"],"UNKNOWN")
        self.assertEqual(self.reconcile(p,self.capture(p))["reason"],"Q01_ATTEMPT_UNCERTAIN")
        with self.assertRaises(InferenceError):
            self.dispatch(p)
        self.assertEqual(len(self.stub.sent),1)