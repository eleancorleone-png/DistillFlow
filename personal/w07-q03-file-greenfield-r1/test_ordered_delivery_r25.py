"""Windows isolated FILE ordering tests. Synthetic role pins and ordinary test files."""
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import msvcrt
import os
import sqlite3
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(sys.argv[3]).resolve(strict=True)))
from test_file_delivery_r24 import Delivery, Fixture, AuthoritySnapshot, p
from file_original_custody import FileAssembly
from file_authority_order import Authority
from file_delivery_r24 import inspect_delivery, Hold
from held_acl_r20 import sample_held_windows_object
from role_rights_r21 import current_token_pin
import file_ordered_delivery_r25 as d


def committer(peer, ordinary, opts, path, cut, mode):
    # Only the harness enrolls fixture pins. No issuer or grant inside product code.
    loan = ordinary.open("rb", buffering=0)
    h = msvcrt.get_osfhandle(loan.fileno())
    order = d.Order(d.order_store_id(path), p(101), cut,
                    sample_held_windows_object(h), current_token_pin())
    peer.send(order)  # harness only, no deserialization in the product protocol
    if peer.recv_bytes() != b"fixture_ready":
        raise AssertionError
    if mode == "real_veto":
        # Missing a mandatory field must reject before ownership transfer and intent.
        malformed = dict(opts)
        del malformed["writer_sig"]
        other = ordinary.open("rb", buffering=0)
        try:
            d.deliver_ordered_once(other, order=order, order_path=path, floor=1,
                                   now=lambda:10, peer=peer, **malformed)
        except Hold as exc:
            if str(exc) != "R25_ORDER_CONFIGURATION" or not other.closed:
                raise AssertionError("malformed request not safely closed") from exc
        else:
            raise AssertionError("missing E2 signature accepted")
    calls = []
    def synthetic_veto(handle, descriptor, token):
        if handle != h or descriptor != order.descriptor or token != order.token:
            raise AssertionError
        calls.append(handle)
        if mode == "crash" and len(calls) == 4:  # native after-read callback
            os._exit(37)
        return True
    with ExitStack() as stack:
        if mode != "real_veto":
            stack.enter_context(patch.object(d, "require_protected_reader", synthetic_veto))
        try:
            outcome = d.deliver_ordered_once(
                loan, order=order, order_path=path, floor=1, peer=peer,
                now=lambda: 30 if mode == "expired" and len(calls) == 3 else 10,
                **opts)
        except Hold as exc:
            outcome = str(exc)
        peer.send((outcome, loan.closed, len(calls)))


class Ordered(unittest.TestCase):
    setUpClass = classmethod(Delivery.setUpClass.__func__)
    setUp = Delivery.setUp

    def exercise(self, mode):
        assembly = FileAssembly(self.a.enrollment, self.a.returned_pin,
                                self.a.original_binding, self.c.expected_bundle)
        with ExitStack() as stack:
            fixture = Fixture(stack, assembly)
            heads = (*fixture.scope, *(s.digest for s in fixture.sources))
            current = list(heads)
            snapshot = AuthoritySnapshot(*fixture.sources, *fixture.scope, *fixture.roles,
                                         lambda: 10, self.home, lambda: tuple(current))
            path = self.db.with_name("e2-order.sqlite")
            auth = Authority.create_new(path, p(101))
            ticket = self.a.enrollment.attempt
            initial = self.db.read_bytes()
            a, b = self.ctx.Pipe()
            stack.enter_context(a)
            stack.enter_context(b)
            proc = self.ctx.Process(target=committer, args=(b, self.c.ordinary,
                        self.opts, path, snapshot.admitted_cut, mode))
            proc.start()
            b.close()
            try:
                self.assertTrue(a.poll(10))
                order = a.recv()
                binding = order.binding(self.a)
                self.assertEqual(auth.grant(ticket, binding, 9, 20, now=lambda:10, floor=0), 1)
                if mode == "revoked":
                    self.assertEqual(auth.revoke(ticket, binding, now=lambda:10, floor=1), 2)
                a.send_bytes(b"fixture_ready")
                phases = dict(real_veto=0, revoked=0, crash=2, expired=2, split=4).get(mode,4)
                for phase in range(phases):
                    if phase == 1:
                        # The same SQLite writer order is unavailable for revoke at use.
                        with closing(sqlite3.connect(path, timeout=0)) as contender:
                            with self.assertRaises(sqlite3.OperationalError) as busy:
                                contender.execute("BEGIN IMMEDIATE")
                            self.assertEqual(busy.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
                    if phase == 3 and mode == "split":
                        current[-1] = p(127)  # changed live revocation head
                        with self.assertRaisesRegex(Hold, "FILE_CURRENT_LIVE_HEAD_CHANGED"):
                            d.serve_current_once(a, snapshot, self.a, order, phase)
                        a.send_bytes(b"denied")
                    else:
                        d.serve_current_once(a, snapshot, self.a, order, phase)
                if mode != "crash":
                    self.assertTrue(a.poll(10))
                    outcome, closed, calls = a.recv()
                    self.assertIs(closed, True)
                proc.join(10)
                self.assertEqual(proc.exitcode, 37 if mode=="crash" else 0)
            finally:
                if proc.is_alive():
                    proc.kill()
                    proc.join()
                proc.close()

            original = self.opts["ref"].original
            def recover():
                return d.inspect_ordered(path, order, 1, self.a, original, self.db)
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
                stage = db.execute("SELECT phase FROM grants").fetchone()[0]
                verified = db.execute("SELECT count(*) FROM verified_read").fetchone()[0]
            if mode == "ok":
                supplied, carrier = outcome
                self.assertEqual(supplied, assembly)
                self.assertEqual(calls,4)
                self.assertEqual((stage,verified),(3,1))
                self.assertEqual(recover(),("ORDERED_LOCAL_NO_RETRY",assembly.bundle,
                                            sha256(carrier.encode("ascii")).digest()))
                self.assertEqual(fixture.pair().verify_once(snapshot,supplied)["lane"],"Q03_FILE")
                # Replacing a locally well-shaped bundle cannot satisfy the
                # separate E2 order-store commitment on read-only recovery.
                with closing(sqlite3.connect(self.db)) as changed:
                    changed.execute("UPDATE delivery SET bundle=?", (p(220),))
                    changed.commit()
                self.assertEqual(inspect_delivery(self.db,self.a)[0], "ASSEMBLED_LOCAL")
                self.assertEqual(recover(),("UNKNOWN_NO_RETRY",None,None))
            else:
                self.assertEqual(verified,0)
                self.assertEqual(recover(),("UNKNOWN_NO_RETRY",None,None))
                if mode in ("real_veto","revoked"):
                    self.assertEqual(stage,0 if mode=="real_veto" else 4)
                    self.assertEqual(outcome,"R25_READER_VETO" if mode=="real_veto"
                                     else "R25_REFUSED_OR_SPENT_NO_RETRY")
                    self.assertEqual(initial,self.db.read_bytes())
                    return
                self.assertEqual(stage,2)
                if mode == "split":
                    self.assertEqual(inspect_delivery(self.db,self.a)[0],"ASSEMBLED_LOCAL")
                    self.assertEqual(outcome,"R25_CURRENT_MISMATCH")
                else:
                    self.assertEqual(inspect_delivery(self.db,self.a)[0],"UNKNOWN_NO_RETRY")
                if mode == "expired":
                    self.assertEqual(outcome,"E2_B23_READ_OR_CURRENT_PROOF_UNKNOWN")
            # Simulate restore of JUST the local delivery log. Never re-enter B23.
            self.db.write_bytes(initial)
            self.assertEqual(recover(),("UNKNOWN_NO_RETRY",None,None))
            self.assertIsNone(auth.step("borrow",ticket,binding,p(128),now=lambda:10,floor=1))

    def test_real_windows_writable_reader_rejected(self): self.exercise("real_veto")
    def test_ordered_e2_to_r1(self): self.exercise("ok")
    def test_prior_committed_revoke_wins(self): self.exercise("revoked")
    def test_crash_after_read_no_reentry(self): self.exercise("crash")
    def test_expiry_before_read(self): self.exercise("expired")
    def test_revocation_head_drift_after_local_commit(self): self.exercise("split")


if __name__ == "__main__":
    if sys.platform != "win32" or sys.flags.optimize or len(sys.argv) not in (4,5):
        raise SystemExit("Windows x64, DLL home, B23 SHA256, flat R25 shared dependencies")
    # Pinned sodium is loaded only in a fresh verifier. The committer has its own DLL.
    names = unittest.defaultTestLoader.getTestCaseNames(Ordered)
    if len(sys.argv) == 5 and sys.argv[4] in names:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([Ordered(sys.argv[4])]))
        raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
    if len(sys.argv) != 4 or len(names) != 6:
        raise SystemExit(1)
    for name in names:
        subprocess.run([sys.executable,"-B","-I","-S",*sys.argv,name],check=True,timeout=50)
    print(json.dumps(dict(tests=len(names), status="PASS", scope="synthetic_only",
          real_reader_veto=True, nominal_reader_veto="test_double", separate_processes=True,
          signed_heads=True, local_writer_serialization=True, full_restore_proven=False,
          authority_fixture=True, real_role=False, accepted=False, released=False),sort_keys=True))
