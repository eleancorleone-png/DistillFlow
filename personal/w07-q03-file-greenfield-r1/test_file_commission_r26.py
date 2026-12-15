"""Ordinary synthetic Windows transfers; public fixture keys, NO qualification."""
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
import json
import msvcrt
from multiprocessing.connection import Listener, Client
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(sys.argv[3]).resolve(strict=True)))
from test_file_delivery_r24 import Delivery, Fixture, AuthoritySnapshot, p
from file_original_custody import FileAssembly
from file_authority_order import Authority
from held_acl_r20 import sample_held_windows_object
import file_ordered_delivery_r25 as d
import file_commission_r26 as m
from test_state_continuity_r26 import Witness

# Control pipe and pickles below are harness ONLY, never used as product IPC.
def child(control, address, ordinary, options, mode, secret):
    with Client(address, family="AF_PIPE") as channel:
        loan = ordinary.open("rb", buffering=0)
        h = msvcrt.get_osfhandle(loan.fileno())
        control.send(sample_held_windows_object(h))
        site, launch = control.recv()
        calls = []
        def veto(handle, descriptor, token):
            if handle != h or token != site.order.token or descriptor != site.order.descriptor:
                raise AssertionError
            calls.append("V")
            return True

        def transport(frame):
            control.send_bytes(frame)
            return control.recv_bytes()

        with patch.object(d, "require_protected_reader", veto), patch.object(
                m, "current_token_pin", return_value=site.order.token):
            try:
                frame = m.commission_once(loan, channel, config=site,
                        launch=replace(launch, verifier_pid=1) if mode=="pid" else launch,
                        secret=p(150) if mode=="secret" else secret, exchange=transport,
                        now=lambda:10, **options)
            except d.Hold as exc:
                frame = str(exc)
            control.send((frame, loan.closed, channel.closed, len(calls)))


class Commission(unittest.TestCase):
    setUpClass = classmethod(Delivery.setUpClass.__func__)
    setUp = Delivery.setUp

    def exercise(self, mode):
        planned = FileAssembly(self.a.enrollment, self.a.returned_pin,
                               self.a.original_binding, self.c.expected_bundle)
        with ExitStack() as stack:
            f = Fixture(stack, planned)
            heads = (*f.scope, *(s.digest for s in f.sources))
            snapshot = AuthoritySnapshot(*f.sources, *f.scope, *f.roles,
                                         lambda:10, self.home, lambda:heads)
            path = self.db.with_name("order.sqlite")
            auth = Authority.create_new(path, p(101))
            ticket = self.a.enrollment.attempt
            verifier = replace(m.current_token_pin(), elevated=False, sid="S-1-5-21-101",
                               authentication_id=(101,0), token_id=(111,0))
            reader = replace(verifier, sid="S-1-5-21-102",
                             authentication_id=(102,0), token_id=(112,0))
            exe = sha256(Path(sys.executable).read_bytes()).digest()
            listener = stack.enter_context(Listener(family="AF_PIPE"))
            a, b = self.ctx.Pipe()
            stack.enter_context(a)
            stack.enter_context(b)
            secret = os.urandom(32)
            opts = dict(self.opts)
            for k in ("journal","approved","authority_path","custody_path","protected_install"):
                del opts[k]
            proc = self.ctx.Process(target=child, args=(b,listener.address,self.c.ordinary,
                                                       opts,mode,secret))
            proc.start()
            b.close()
            try:
                ch = stack.enter_context(listener.accept())
                self.assertTrue(a.poll(10))
                order = d.Order(d.order_store_id(path), p(101), snapshot.admitted_cut,
                                a.recv(), reader)
                self.assertEqual(auth.grant(ticket,order.binding(self.a),9,20,
                                            now=lambda:10,floor=0),1)
                stores = (path,self.db,self.opts["authority_path"],self.opts["custody_path"])
                witness = Witness()
                stack.callback(witness.temp.cleanup)
                cfg = m.Installation(p(103), witness.key, self.home, *stores,
                                     tuple(map(d.order_store_id, stores)),1,order,self.a,
                                     self.c.expected_bundle,p(104))
                launch = m.Launch(proc.pid,os.getpid(),verifier,exe,exe,os.urandom(32))
                if mode=="collapse":
                    launch = replace(launch, verifier_token=reader)
                if mode=="malformed":
                    launch = replace(launch,verifier_token=replace(verifier,session=float(verifier.session)))
                prior = (path.read_bytes(),self.db.read_bytes())
                a.send((cfg, launch))

                # The witness transport and private FILE pipe are independent.
                import threading
                ops, errors = [], []
                count = {"pid":0,"malformed":0,"collapse":0,"secret":0,"unavailable":1,"lost":2,
                         "signature":1}.get(mode,3)

                def answer():
                    try:
                        for i in range(count):
                            if not a.poll(12):
                                raise AssertionError("missing witness call")
                            request = a.recv_bytes()
                            ops.append(request)
                            if i == 0:
                                self.assertEqual(prior,(path.read_bytes(),self.db.read_bytes()))
                            reply = witness.exchange(request)
                            a.send_bytes(b"" if mode=="unavailable" or mode=="lost" and i==1 else reply)
                    except Exception as e:
                        errors.append(repr(e))

                worker = threading.Thread(target=answer, daemon=True)
                worker.start()
                if mode=="signature":
                    f.proofs[1] = replace(f.proofs[1], signature=b"x"*64)
                pair = f.pair()
                with patch.object(m, "current_token_pin", return_value=verifier):
                    try:
                        m.serve_once(ch,config=cfg,launch=launch,secret=secret,
                                     snapshot=snapshot,pair=pair,handoff=opts["handoff"])
                    except d.Hold:
                        self.assertNotIn(mode, ("ok","lost"))
                    else:
                        self.assertIn(mode, ("ok","lost"))
                self.assertTrue(ch.closed)
                worker.join(15)
                self.assertFalse(worker.is_alive())
                self.assertFalse(errors, errors)
                self.assertEqual(len(ops),count)
                self.assertTrue(a.poll(10))
                result, loan_closed, pipe_closed, vetoes = a.recv()
                self.assertTrue(loan_closed and pipe_closed)
                proc.join(10)
                self.assertEqual(proc.exitcode,0)
            finally:
                if proc.is_alive():
                    proc.kill()
                    proc.join()
                proc.close()

            if mode in ("pid","secret","malformed","collapse","unavailable"):
                self.assertIs(type(result), str)
                self.assertEqual(vetoes,0)
                self.assertEqual(prior,(path.read_bytes(),self.db.read_bytes()))
                if mode=="malformed":
                    self.assertEqual(result,"R26_ROLE_PINS")
                if mode=="pid":
                    self.assertEqual(result,"R26_PEER_PROCESS_CHANGED")
                if mode=="collapse":
                    self.assertEqual(result,"R26_PEER_COLLAPSED")
                return
            self.assertEqual(vetoes,4)
            self.assertEqual(d.inspect_ordered(path,order,1,self.a,opts["ref"].original,self.db)[0],
                             "ORDERED_LOCAL_NO_RETRY")
            if mode in ("signature","lost"):
                self.assertIs(type(result), str)
                return

            self.assertEqual(result["lane"],"Q03_FILE")
            self.assertIn(self.c.expected_bundle.hex(), result["r3_e2"])
            def check(frame):
                return m.reconcile(cfg,opts["ref"].original,frame,witness.exchange)
            self.assertEqual(check(result),"CORROBORATED_CANDIDATE_ONLY_NO_RETRY")
            self.assertEqual(check(dict(result,terminal_proof=p(207).hex())),"UNKNOWN_NO_RETRY")
            # Restore one, then both local stores without changing their file identities.
            # No repeat of the transfer, no retry after a lost response.
            self.db.write_bytes(prior[1])
            self.assertEqual(check(result),"UNKNOWN_NO_RETRY")
            path.write_bytes(prior[0])
            self.assertEqual(check(result),"UNKNOWN_NO_RETRY")
            # Independent isolated witness simulator retained its record.
            self.assertEqual(len(ops),3)

    def test_two_party_local_candidate(self): self.exercise("ok")
    def test_missing_witness_receipt_prevents_local_effect(self): self.exercise("unavailable")
    def test_wrong_peer_pid(self): self.exercise("pid")
    def test_malformed_role_before_reserve(self): self.exercise("malformed")
    def test_shared_subject_rejected(self): self.exercise("collapse")
    def test_channel_key_mismatch(self): self.exercise("secret")
    def test_readback_proof_rejected_after_joint(self): self.exercise("signature")
    def test_external_completion_reply_lost(self): self.exercise("lost")


if __name__ == "__main__":
    if sys.platform != "win32" or sys.flags.optimize or len(sys.argv) not in (4,5):
        raise SystemExit("Windows, DLL home, B23 SHA256, flat R26 shared dependencies")
    names = unittest.defaultTestLoader.getTestCaseNames(Commission)
    if len(sys.argv)==5 and sys.argv[4] in names:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([Commission(sys.argv[4])]))
        raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
    if len(sys.argv)!=4 or len(names)!=8:
        raise SystemExit(1)
    for name in names:
        subprocess.run([sys.executable,"-B","-I","-S",*sys.argv,name], check=True, timeout=50)
    print(json.dumps(dict(status="PASS",scope="synthetic_only",tests=len(names),
          pipe_pid_binding=True, verifier_process_separate=True, role_pins="test_doubles",
          reader_veto="test_double", authority_fixture=True, real_role=False,
          full_restore_proven=False, released=False, accepted=False),sort_keys=True))
