"""P150 verifier synthetic fixture; not evidence of historical P149 or paid model."""
import json, os, sqlite3, subprocess, sys, tempfile, unittest, shutil, hashlib, io, zipfile
from pathlib import Path
from phase_verifier import recover_and_verify,FIXTURE
from seal_audit import audit_zip,seal, C, h, allowed
HERE=Path(__file__).resolve().parent
TRIGGER="f"*40; RUN_ID=1500001
KEY=bytes.fromhex("00"*32)  # public synthetic-only key; never used for live material
def encode(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def change_json(path,fn):
    row=json.loads(path.read_text());fn(row);path.write_bytes(encode(row))
class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name)
        env={k:v for k,v in os.environ.items() if k not in ("DEEPSEEK_API_KEY","DF_G2_TRANSPORT_KEY")}
        env.update(GITHUB_SHA=TRIGGER,GITHUB_RUN_ID=str(RUN_ID),RUNNER_TEMP=str(cls.base))
        p=subprocess.run([sys.executable,"-I","-B","-S",str(HERE/"smoke_entry.py"),"dummy"],env=env,capture_output=True,timeout=20)
        if p.returncode or p.stdout!=b"DF_LONG_SMOKE_PASS\n":raise RuntimeError(p.stderr.decode())
        cls.source=cls.base/"df-long-output"
        # Re-sealing test copies is intentional: detect internally self-consistent but semantically wrong data.
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def run_case(self,tag,edit=None,run=RUN_ID,fixture=FIXTURE,trigger=TRIGGER,mode="dummy"):
        inp=self.base/(tag+"-input");shutil.copytree(self.source,inp)
        if edit:edit(inp)
        cipher=seal(audit_zip(inp),KEY,TRIGGER,FIXTURE)
        return recover_and_verify(cipher,self.base/(tag+"-out"),KEY,trigger,run,fixture,mode)
    def test_good(self):
        r=self.run_case("good")
        self.assertEqual(r["status"],"PASS_SAME_OCCURRENCE_SMOKE_INTERNAL_CONSISTENCY_ONLY")
        self.assertEqual(r["phase_count"],6)
        self.assertFalse(r["provider_dispatch_proven"])
    def test_wrong_run(self):
        with self.assertRaises((RuntimeError,ValueError)):self.run_case("wrongrun",run=RUN_ID+1)
    def test_wrong_fixture(self):
        with self.assertRaises((RuntimeError,ValueError)):self.run_case("wrongfixture",fixture="1"*64)
    def test_changed_final_bytes(self):
        with self.assertRaisesRegex(ValueError,"HOLD_FINAL_BYTES"):
            self.run_case("wrongnotes",lambda p:(p/"engine/private-audit/BASELINE-1-source-notes.md").write_bytes(b"fake"))
    def test_swap_tool_receipt(self):
        def swap(p):
            q=p/"engine/private-audit"
            (q/"003-tool-001.json").write_bytes((q/"001-tool-001.json").read_bytes())
        with self.assertRaisesRegex(ValueError,"HOLD_TOOL_RECEIPT"):self.run_case("swap",swap)
    def test_orphan_tool(self):
        with self.assertRaisesRegex(ValueError,"HOLD_AUDIT_SET"):
            self.run_case("orphan",lambda p:(p/"engine/private-audit/006-tool-001.json").write_bytes(b"[]"))
    def test_false_phase(self):
        with self.assertRaisesRegex(ValueError,"HOLD_SMOKE_REPORT"):
            self.run_case("falsephase",lambda p:change_json(p/"report.json",lambda r:r["smoke"]["phases"][2].update(status="HOLD")))
    def test_changed_request_with_matching_ledger_hash(self):
        def change(p):
            f=p/"engine/private-audit/003-request.json"
            change_json(f,lambda r:r["messages"][-1].update(content="fabricated"))
            db=sqlite3.connect(p/"ledger/ledger.sqlite")
            try:
                db.executescript("DROP TRIGGER attempt_immutable;")
                db.execute("UPDATE attempts SET request_sha=? WHERE id=3",(hashlib.sha256(f.read_bytes()).hexdigest(),));db.commit()
            finally:db.close()
        with self.assertRaisesRegex(ValueError,"HOLD_CONVERSATION"):self.run_case("badcontext",change)
    def test_lied_action_receipt(self):
        # Read batch accepts two alternative shapes; tool action and receipt must nevertheless match.
        def corrupt(p):
            f=p/"engine/private-audit/002-tool-001.json"
            f.write_bytes(encode([[{"sha256":"0"*64,"size":0}]]))
        with self.assertRaisesRegex(ValueError,"HOLD_TOOL_RECEIPT"):self.run_case("badread",corrupt)
    def test_dummy_not_paid(self):
        with self.assertRaisesRegex(ValueError,"HOLD_RESPONSE"):
            self.run_case("dummyrelabel",lambda p:change_json(p/"report.json",lambda r:r.update(mode="paid")),mode="paid")
    def test_caller_attestation_not_provider_proof(self):
        def change(p):
            a=p/"engine/private-audit"
            pairs=[]
            for i in range(1,7):
                f=a/f"{i:03d}-response.json"
                change_json(f,lambda r:r.update(system_fingerprint="renamed-dummy-unverified"))
                pairs.append((hashlib.sha256(f.read_bytes()).hexdigest(),i))
            db=sqlite3.connect(p/"ledger/ledger.sqlite")
            try:
                db.executescript("DROP TRIGGER receipt_immutable;")
                db.executemany("UPDATE receipts SET fingerprint='renamed-dummy-unverified',response_sha=? WHERE id=?",pairs);db.commit()
            finally:db.close()
            change_json(p/"report.json",lambda r:r.update(mode="paid"))
        r=self.run_case("renamed",change,mode="paid")
        self.assertEqual(r["caller_asserted_mode"],"paid")
        self.assertFalse(r["provider_dispatch_proven"])
        self.assertIsNone(r["actual_billed_cny"])
    def test_path_traversal_before_create(self):
        name="engine/private-audit/../../../001-request.json"
        self.assertFalse(allowed(name))
        b=b"unexpected"
        buff=io.BytesIO()
        with zipfile.ZipFile(buff,"w",compression=zipfile.ZIP_STORED) as z:
            z.writestr(name,b)
            z.writestr("manifest.json",C(dict(schema="DF-LONG-AUDIT-MANIFEST/1",files={name:dict(size=len(b),sha256=h(b))})))
        dst=self.base/"path-out"
        with self.assertRaises((RuntimeError,ValueError)):
            recover_and_verify(seal(buff.getvalue(),KEY,TRIGGER,FIXTURE),dst,KEY,TRIGGER,RUN_ID,FIXTURE,"dummy")
        self.assertFalse(dst.exists());self.assertFalse((self.base/"001-request.json").exists())
    def test_missing_response(self):
        with self.assertRaisesRegex(ValueError,"HOLD_AUDIT_SET"):
            self.run_case("missing",lambda p:(p/"engine/private-audit/006-response.json").unlink())
if __name__=="__main__":unittest.main(verbosity=2)
