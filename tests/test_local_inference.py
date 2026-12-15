"""Synthetic only. Native R31 custody, disposable SQLite, scripted loopback HTTP."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict, replace
from decimal import Decimal, localcontext
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier, Thread
import time
import unittest
from unittest.mock import patch

from distillflow import (FeeEvidence, FilePersonal, InferenceError, LocalContext,
                         LocalContextError, LocalEntry, LocalInference, LocalVersion,
                         UsdRate, manifest_sha256)


MODEL = "scripted:1b"
ART = "a" * 64
SOURCE = "def café():\r\n    return 'private-fixture'\r\n".encode()
TASK = "Which function? 答"
RATE = UsdRate("test-v1", MODEL, ART, Decimal("1.25"), Decimal("4"))


def sha(raw):
    return sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


class Script(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        stub = self.server
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        stub.calls.append((self.command, self.path, body, self.headers))
        if self.path == "/api/generate":
            stub.sent.append(body)
            if stub.observe:
                stub.observe()
            if stub.delay:
                time.sleep(stub.delay)
            if stub.disconnect:
                return
        data = stub.responses[self.path]
        raw = data if type(data) is bytes else canonical(data)
        try:
            self.send_response(stub.status)
            self.send_header("Location", "/unexpected")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Test", "private-header")
            self.end_headers()
            self.wfile.write(raw)
        except OSError:
            pass

    do_POST = do_GET


def reply(**overrides):
    return {**dict(model=MODEL, done=True, done_reason="stop", response="private-answer",
                   prompt_eval_count=10, eval_count=3, total_duration=455), **overrides}


@unittest.skipUnless(os.name == "nt", "Windows native FILE")
class SyntheticInference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="r33-")
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        files = FilePersonal.initialize(cls.folder / "p.p30db", principal_id="op", project_id="p")
        cls.pin = files.installation

        def deliver(name, data):
            path = cls.folder / name
            path.write_bytes(data)
            token = files.approve_new(path, sha256=sha(data), length=len(data))
            version = LocalVersion.from_delivery(files.deliver(token))
            path.unlink()
            return version

        entries = (LocalEntry("main.py", deliver("now", SOURCE), deliver("old", b"old")),
                   LocalEntry("extra.py", deliver("hidden", b"private-unselected")))
        cls.view = LocalContext.open(files, retained_installation=cls.pin, entries=entries,
                                     expected_manifest_sha256=manifest_sha256(cls.pin, entries))
        cls.addClassCleanup(cls.view.close)
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), Script)
        cls.addClassCleanup(cls.stub.server_close)
        cls.addClassCleanup(cls.stub.shutdown)
        Thread(target=cls.stub.serve_forever, args=(0.02,), daemon=True).start()

    def setUp(self):
        stub = self.stub
        stub.calls, stub.sent, stub.status = [], [], 200
        stub.observe, stub.delay, stub.disconnect = None, 0, False
        self.tag = dict(name=MODEL, model=MODEL, digest=ART, details=dict(format="gguf"))
        self.show = dict(model_info={"general.architecture": "test"}, details=dict(format="gguf"),
                         capabilities=["completion"])
        stub.responses = {"/api/tags": dict(models=[self.tag]), "/api/show": self.show,
                          "/api/generate": reply()}
        self.path = self.folder / (self._testMethodName + " #%.sqlite3")
        self.sdk = LocalInference.initialize(self.path, installation=self.pin)
        self.args = dict(task=TASK, selection=(("main.py", 0, len(SOURCE)),), model=MODEL,
                         artifact_sha256=ART, port=stub.server_port, fixture=True, timeout=3)

    def approve(self, **overrides):
        return self.sdk.approve_new(self.view, **{**self.args, **overrides})

    def run_one(self, **overrides):
        return self.sdk.generate(self.approve(**overrides))["receipt"]

    def test_wire_scope_exact_hashes_privacy_and_usage(self):
        seen = []
        a = self.approve(estimate=(900, 999))
        self.assertFalse(self.stub.calls)
        approved = self.sdk.reconcile(a.attempt_id)
        self.assertEqual((approved["status"], approved["generate_requests"]), ("APPROVED", 0))

        def observe():
            pending = self.sdk.reconcile(a.attempt_id)
            seen.append((pending["status"], pending["generate_requests"]))

        self.stub.observe = observe
        with patch.dict(os.environ, {"HTTP_PROXY": "invalid", "OLLAMA_HOST": "invalid"}):
            result = self.sdk.generate(a)
        r = result["receipt"]
        self.assertEqual(seen, [("UNKNOWN", None)])
        self.assertEqual((r["status"], r["generate_requests"]), ("COMPLETE", 1))
        self.assertEqual(r["semantics"], "ollama.generate.native-template/v1")
        self.assertIs(r["synthetic"], True)
        self.assertEqual(r, self.sdk.reconcile(a.attempt_id, receipt=r))
        self.assertEqual(result["response"], "private-answer")
        self.assertEqual([(m, p) for m, p, *_ in self.stub.calls],
                         [("GET", "/api/tags"), ("POST", "/api/show"), ("POST", "/api/generate")])
        self.assertEqual(self.stub.calls[1][2], canonical({"model": MODEL}))
        prompt = "--- main.py (current, byte 0) ---\n" + SOURCE.decode() + "\n--- Task ---\n" + TASK
        expected = canonical(dict(model=MODEL, prompt=prompt, raw=False, stream=False,
                                  think=False, keep_alive=0, truncate=False, shift=False,
                                  options=dict(seed=42, temperature=0, top_k=1,
                                               num_ctx=4096, num_predict=128)))
        self.assertEqual(a.payload, expected)
        self.assertEqual(self.stub.sent, [expected])
        for _, _, _, headers in self.stub.calls:
            self.assertEqual(headers["Host"], "127.0.0.1:" + str(self.stub.server_port))
            self.assertIsNone(headers["Authorization"])
        self.assertEqual((r["request_sha256"], r["prompt_sha256"], r["context_bytes"]),
                         (sha(expected), sha(prompt.encode()), len(SOURCE)))
        self.assertEqual(r["result_sha256"], sha(canonical(reply())))
        self.assertEqual(r["response_sha256"], sha(b"private-answer"))
        self.assertEqual(r["usage"], dict(input=10, output=3, total=13, cached_input=None,
                                           reasoning=None))
        self.assertEqual(r["estimate"], dict(input=900, output=999))
        self.assertEqual(r["provider_ns"]["total_duration"], 455)
        self.assertTrue(all(n >= 0 for n in r["timing"].values()))
        for secret in (b"private-", b"Which function", b"main.py", b"Authorization"):
            self.assertNotIn(secret, self.path.read_bytes() + repr(a).encode())
        self.assertNotEqual(self.approve(num_ctx=8192).payload, expected)
        self.assertIn(b"old", self.approve(selection=(("main.py", 0, 3, True),)).payload)

    def test_explicit_json_output_exact_body_and_comparison(self):
        plain, explicit_plain = self.approve(), self.approve(json_output=False)
        self.assertEqual(plain.payload, explicit_plain.payload)
        plain_body = json.loads(plain.payload)
        self.assertNotIn("format", plain_body)
        configured = self.approve(json_output=True)
        expected = canonical(dict(plain_body, format="json"))
        self.assertEqual(configured.payload, expected)
        for invalid in (None, 0, 1, "json", {"type": "object"}):
            with self.assertRaisesRegex(InferenceError, "JSON_OUTPUT"):
                self.approve(json_output=invalid)
        self.assertFalse(self.stub.calls)
        unstructured = self.sdk.generate(plain)["receipt"]
        structured = self.sdk.generate(configured)["receipt"]
        self.assertEqual(self.stub.sent, [plain.payload, expected])
        self.assertEqual(structured["request_sha256"], sha(expected))
        self.assertEqual(structured["prompt_sha256"], unstructured["prompt_sha256"])
        self.assertNotEqual(structured["settings_sha256"], unstructured["settings_sha256"])
        mixed = self.sdk.compare(plain.attempt_id, configured.attempt_id,
                                 evaluator="exact-v1", quality=(True, True))
        self.assertFalse(mixed["comparable"])
        self.assertIsNone(mixed["token_delta"])


    def test_atomic_consumption_and_readonly_restart(self):
        a = self.approve()
        gate = Barrier(6)

        def worker(_):
            gate.wait()
            try:
                return self.sdk.generate(a)["receipt"]["status"]
            except InferenceError:
                return "blocked"

        with ThreadPoolExecutor(6) as pool:
            self.assertEqual(sorted(pool.map(worker, range(6))), ["COMPLETE"] + ["blocked"] * 5)
        self.check_restart(a, "COMPLETE")

    def check_restart(self, a, expected):
        before = self.path.read_bytes()
        script = """
import sys, json
sys.path.insert(0, '.')
from distillflow import FileInstallation, LocalInference
path, pin, attempt = json.load(sys.stdin)
sdk = LocalInference.open(path, installation=FileInstallation(**pin))
print(json.dumps(sdk.reconcile(attempt)))
"""
        child = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", script],
                               input=json.dumps([str(self.path), asdict(self.pin), a.attempt_id]),
                               text=True, capture_output=True, check=True, timeout=10)
        persisted = json.loads(child.stdout)
        self.assertEqual(persisted["status"], expected)
        self.assertEqual(persisted["generate_requests"], 1 if expected == "COMPLETE" else None)
        self.assertEqual(self.path.read_bytes(), before)
        for sdk in (self.sdk, LocalInference.open(self.path, installation=self.pin)):
            with self.assertRaises(InferenceError):
                sdk.generate(a)
        self.assertEqual(len(self.stub.sent), 1)

    def test_lost_ack(self):
        a = self.approve()
        self.stub.disconnect = True
        self.assertIsNone(self.sdk.generate(a)["response"])
        self.check_restart(a, "UNKNOWN")

    def test_deadline_no_retry(self):
        a = self.approve(timeout=0.5)
        self.stub.delay = 1.2
        start = time.monotonic()
        self.assertEqual(self.sdk.generate(a)["receipt"]["status"], "UNKNOWN")
        self.assertLess(time.monotonic() - start, 1.15)
        self.check_restart(a, "UNKNOWN")

    def test_result_commit_failure_after_send(self):
        a = self.approve()
        db = sqlite3.connect(self.path)
        try:
            db.execute("""CREATE TRIGGER fail BEFORE UPDATE ON attempts
                       WHEN instr(NEW.body, 'COMPLETE') > 0
                       BEGIN SELECT RAISE(ABORT, 'simulated loss'); END""")
            with self.assertRaisesRegex(InferenceError, "LEDGER_HOLD"):
                self.sdk.generate(a)
        finally:
            db.close()
        self.check_restart(a, "UNKNOWN")

    def test_project_receipt_and_no_recreate(self):
        a = self.approve()
        other_pin = replace(self.pin, project_id="different")
        with self.assertRaises(InferenceError):
            LocalInference.open(self.path, installation=other_pin)
        other = LocalInference.initialize(self.folder / "other.sqlite3", installation=other_pin)
        for op in (lambda: other.approve_new(self.view, **self.args), lambda: other.generate(a),
                   lambda: other.reconcile(a.attempt_id),
                   lambda: self.sdk.generate(replace(a, payload=b"tamper")),
                   lambda: LocalInference.initialize(self.path, installation=self.pin)):
            with self.assertRaises(InferenceError):
                op()
        self.assertFalse(self.stub.calls)
        r = self.sdk.generate(a)["receipt"]
        bad = deepcopy(r)
        bad["synthetic"] = 1
        for forged in (bad, dict(r, response_sha256=ART), self.run_one()):
            with self.assertRaisesRegex(InferenceError, "RECEIPT_MISMATCH"):
                self.sdk.reconcile(a.attempt_id, receipt=forged)
        self.path.unlink()
        with self.assertRaises(InferenceError):
            LocalInference.open(self.path, installation=self.pin)
        with self.assertRaises(InferenceError):
            self.approve()
        self.assertFalse(self.path.exists())

    def test_bounded_inputs(self):
        for bad in (dict(port=True), dict(port=65536), dict(model="x:cloud"),
                    dict(model="x-cloud:latest"), dict(model="host/x:1"),
                    dict(artifact_sha256="anything"), dict(timeout=float("nan")),
                    dict(fixture=1), dict(num_predict=-1), dict(estimate=(True, 0)),
                    dict(task="答" * 3000), dict(task="\ud800"), dict(selection=None),
                    dict(selection=(("main.py", 0, 1),) * 17),
                    dict(selection=(("main.py", SOURCE.index(b"\xc3"), 1),)),
                    dict(selection=(("other.py", 0, 1),))):
            with self.assertRaises((InferenceError, LocalContextError)):
                self.approve(**bad)
        self.assertFalse(self.stub.calls)

    def test_preflight_refuses_before_prompt(self):
        with patch.dict(self.show):
            del self.show["capabilities"]
            r = self.run_one()
            self.assertEqual((r["status"], r["generate_requests"]), ("REJECTED", 0))
        for item, patch_data in ((self.tag, dict(digest="b" * 64)),
                                 (self.tag, dict(remote_model="other")),
                                 (self.show, dict(remote_host="remote")),
                                 (self.show, dict(model_info={})),
                                 (self.show, dict(details={"format": "cloud"})),
                                 (self.show, dict(capabilities=None)),
                                 (self.show, dict(capabilities="completion")),
                                 (self.show, dict(capabilities={"completion": True})),
                                 (self.show, dict(capabilities=["completion", 1])),
                                 (self.show, dict(capabilities=[])),
                                 (self.show, dict(capabilities=["embedding"]))):
            with patch.dict(item, patch_data):
                r = self.run_one()
                self.assertEqual((r["status"], r["generate_requests"]), ("REJECTED", 0))
        self.stub.status = 307
        r = self.run_one()
        self.assertEqual((r["status"], r["generate_requests"]), ("REJECTED", 0))
        self.assertFalse(self.stub.sent)
        self.assertNotIn("/unexpected", [call[1] for call in self.stub.calls])

    def test_invalid_or_missing_usage_never_completes(self):
        for data in (reply(done=1), reply(done_reason=None), reply(model="other"),
                     reply(prompt_eval_count=True), reply(eval_count=False),
                     reply(eval_count=1.5), reply(prompt_eval_count=-1), reply(eval_count=2**40),
                     reply(eval_count=None), reply(prompt_eval_cached_count=11),
                     reply(prompt_eval_cached_count=True), reply(reasoning_count=4),
                     reply(total_duration=True), reply(remote_host="remote"),
                     reply(error="private-failure"), b'{"done":true,"done":true}',
                     b"x" * 262145, b"\xff"):
            self.stub.responses["/api/generate"] = data
            r = self.run_one()
            self.assertEqual((r["status"], r["usage"]), ("UNKNOWN", None))
        self.stub.responses["/api/generate"] = reply(prompt_eval_cached_count=5)
        self.assertEqual(self.run_one()["usage"]["cached_input"], 5)

    def test_rate_fee_and_comparison(self):
        left = self.run_one(estimate=(999, 999))
        self.stub.responses["/api/generate"] = reply(prompt_eval_count=5, eval_count=4)
        right = self.run_one(selection=())
        ids = left["attempt_id"], right["attempt_id"]
        args = dict(evaluator="exact-v1", quality=(True, True))
        with localcontext() as ctx:
            ctx.prec = 2
            report = self.sdk.compare(*ids, rate=RATE, **args)
        self.assertEqual(report["token_delta"], dict(input=5, output=-1, total=4))
        self.assertTrue(report["quality_passed"])
        self.assertFalse(report["benefit_claim"])
        self.assertEqual(report["baseline"]["computed"]["amount"], Decimal("0.0000245"))
        self.assertEqual(report["cost_delta"]["amount"], Decimal("0.00000225"))
        self.assertIsNone(report["candidate"]["actual_fee"])
        self.assertIsNone(self.sdk.compare(*ids, **args)["cost_delta"])
        for rate in (replace(RATE, artifact_sha256="f" * 64), replace(RATE, version=""),
                     replace(RATE, input_per_million=1.0), replace(RATE, output_per_million=Decimal("NaN"))):
            with self.assertRaises(InferenceError):
                self.sdk.account(ids[0], rate=rate)

        def evidence(r):
            return FeeEvidence(r["project_sha256"], r["attempt_id"], r["request_sha256"],
                               r["result_sha256"], "e" * 64, "fixture", "USD", Decimal("0.1"))

        x, y = evidence(left), evidence(right)
        for bad in (y, replace(x, project_sha256=ART), replace(x, request_sha256=ART),
                    replace(x, result_sha256=ART), replace(x, authority="provider_statement")):
            with self.assertRaises(InferenceError):
                self.sdk.account(ids[0], fee=bad)
        for pair in ((x, None), (x, replace(y, currency="EUR"))):
            self.assertIsNone(self.sdk.compare(*ids, fees=pair, rate=RATE, **args)["cost_delta"])
        report = self.sdk.compare(*ids, fees=(x, y), **args)
        self.assertEqual(report["cost_delta"]["amount"], Decimal(0))
        self.assertFalse(report["baseline"]["billing_verified"])

    def test_failed_or_incompatible_arms_retained(self):
        a = self.run_one()["attempt_id"]
        for b in (a, self.run_one(task="different")["attempt_id"],
                  self.run_one(num_ctx=8192)["attempt_id"]):
            report = self.sdk.compare(a, b, evaluator="same", quality=(True, True))
            self.assertFalse(report["comparable"])
            self.assertIsNone(report["token_delta"])
        b = self.run_one()["attempt_id"]
        for quality in ((True, False), (None, True)):
            report = self.sdk.compare(a, b, evaluator="same", quality=quality)
            self.assertFalse(report["quality_passed"])
            self.assertFalse(report["benefit_claim"])
        self.stub.disconnect = True
        failed = self.run_one()
        report = self.sdk.compare(a, failed["attempt_id"], evaluator="same", quality=(True, None))
        self.assertEqual(report["candidate"]["receipt"], failed)
        self.assertIsNone(report["token_delta"])
        self.assertIsNone(report["cost_delta"])
        self.assertFalse(report["benefit_claim"])
