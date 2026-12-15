"""Ordinary files and public fixture keys only. No role, release, grant or ETW."""
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_file_original_custody import OriginalCustody, p
from test_file_role_join_r16 import test_keys
from test_file_custody_readback import Fixture
from file_authority_snapshot import AuthoritySnapshot
from file_delivery_r24 import (Admission, Current, Hold, PositiveHandoff,
                               provision_delivery, deliver_positive_once, inspect_delivery)
from file_original_custody import RetainedStop
from native_file_ports_r1 import _SODIUM


def child(send, ordinary, options, mode):
    # Only this test harness opens a known temporary ordinary file. No
    # production role, signer or authority callback comes from a request.
    phases = []
    def fixture_phase(phase, plan, context):
        phases.append(phase)
        if mode == "interrupt" and phase == 2:
            os._exit(37)
        if mode == "deny" and phase == 2:
            return Current.HOLD
        if mode == "integer":
            return 1
        return Current.VERIFIED_CURRENT_WITH_EFFECT_ORDER
    stream = ordinary.open("rb", buffering=0)
    try:
        result = deliver_positive_once(stream, ordered_authority=(
            None if mode == "unconfigured" else fixture_phase), **options)
    except Hold as error:
        result = str(error)
    send.send((result, phases, stream.closed))
    send.close()


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = Path(sys.argv[1]).resolve(strict=True)
        cls.dll = sys.argv[2]
        if sha256((cls.home/_SODIUM[0]).read_bytes()).hexdigest() != _SODIUM[1]:
            raise AssertionError("not the pinned BR004 sodium")
        cls.ctx = mp.get_context("spawn")

    def setUp(self):
        c = self.c = OriginalCustody()
        self.addCleanup(c.doCleanups)
        c.synthetic_file_lost = 7
        c.ports = test_keys
        c.setUp()
        e = c.enrollment()
        note = RetainedStop(e, c.query, c.stopped, c.header)
        args = c.transact(separate_receiver=True)
        for name in ("verify", "roles", "scope", "stop", "header"):
            del args[name]
        binding = c.ref.original.binding()
        art = args["artifact"]
        self.a = Admission(e, c.roles, note.returned_pin(), binding,
                           art.object_pin(), art.digest, p(44), self.dll)
        for name in ("authority_path", "custody_path"):
            args[name] = args[name].resolve(strict=True)
        self.db = c.db.parent.resolve(strict=True)/"delivery.sqlite"
        provision_delivery(self.db, self.a.journal_id)
        self.opts = dict(approved=self.a, protected_install=self.home, journal=self.db,
                         handoff=PositiveHandoff(note, binding), **args)

    def invoke(self, mode="ok", **changes):
        receive, send = self.ctx.Pipe(duplex=False)
        with receive, send:
            proc = self.ctx.Process(target=child, args=(send, self.c.ordinary,
                                                        {**self.opts,**changes}, mode))
            proc.start()
            send.close()
            try:
                proc.join(25)
                self.assertEqual(proc.exitcode, 37 if mode=="interrupt" else 0)
                if mode == "interrupt":
                    return
                self.assertTrue(receive.poll(2))
                result, phases, closed = receive.recv()
                self.assertIs(closed, True)
                return result, phases
            finally:
                if proc.is_alive():
                    proc.kill()
                    proc.join()
                proc.close()

    def no_replay(self):
        self.assertEqual(self.invoke(), ("R24_ALREADY_SPENT_NO_RETRY", []))

    def test_native_signature_to_e2_to_r1(self):
        (assembly, carrier), phases = self.invoke()
        self.assertEqual(phases, [0,1,2])
        self.assertEqual(assembly.bundle, self.c.expected_bundle)
        self.assertEqual(carrier, self.opts["handoff"].carrier(
            assembly, authenticated_returned_pin=self.a.returned_pin))
        self.assertEqual(inspect_delivery(self.db,self.a),
                         ("ASSEMBLED_LOCAL",assembly.bundle,sha256(carrier.encode("ascii")).digest()))
        self.no_replay()
        # Verifier process (this parent) is NOT the native committer child.
        # Same OS subject; signatures are real, seeds/heads are test only.
        with ExitStack() as stack:
            f = Fixture(stack, assembly)
            heads = (*f.scope, *(s.digest for s in f.sources))
            snap = AuthoritySnapshot(*f.sources, *f.scope, *f.roles,
                                     lambda: 10, self.home, lambda: heads)
            frame = f.pair().verify_once(snap, assembly)
            self.assertEqual(frame["lane"], "Q03_FILE")
            self.assertNotEqual(frame["terminal_proof"], frame["protected_original_readback"])
            self.assertIn(assembly.bundle.hex(), frame["r3_e2"])

    def test_crash_after_read(self):
        self.invoke("interrupt")
        initial = self.db.read_bytes()
        self.assertEqual(inspect_delivery(self.db,self.a), ("UNKNOWN_NO_RETRY",None,None))
        self.no_replay()
        self.assertEqual(self.db.read_bytes(), initial)

    def test_phase_veto(self):
        self.assertEqual(self.invoke("deny"), ("E2_B23_READ_OR_CURRENT_PROOF_UNKNOWN",[0,1,2]))
        self.no_replay()

    def test_no_truthiness(self):
        self.assertEqual(self.invoke("integer"), ("E2_B23_READ_OR_CURRENT_PROOF_UNKNOWN",[0]))
        self.no_replay()

    def test_native_ed25519_rejection_before_borrow(self):
        self.assertEqual(self.invoke(observer_sig=b"x"*64),
                         ("E2_ORIGINAL_OBSERVATION_UNVERIFIED",[]))
        self.no_replay()

    def test_admission_and_store_refusals(self):
        initial = self.db.read_bytes()
        self.assertEqual(self.invoke("unconfigured"), ("R24_UNCONFIGURED",[]))
        for changes, error in [
                (dict(journal=self.c.db.resolve(strict=True)), "R24_STORE_ALIAS"),
                (dict(approved=replace(self.a,journal_id=p(45))), "R24_WRONG_JOURNAL"),
                (dict(approved=replace(self.a,returned_pin=p(46))), "R24_ADMISSION_MISMATCH"),
                (dict(approved=replace(self.a,b23_sha256="1"*64)), "COMPONENT_PIN_MISMATCH")]:
            self.assertEqual(self.invoke(**changes), (error, []))
        self.assertEqual(inspect_delivery(self.db,self.a), ("UNOBSERVED_NOT_AUTHORITY",None,None))
        self.assertEqual(initial,self.db.read_bytes())


if __name__ == "__main__":
    if sys.platform != "win32" or sys.flags.optimize or len(sys.argv) != 3:
        raise SystemExit("Windows x64, pinned DLL directory and B23 SHA-256 required")
    outcome = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Delivery))
    if not outcome.wasSuccessful() or outcome.testsRun != 6 or outcome.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(tests=outcome.testsRun, scope="synthetic_only", actual_ed25519=True,
          separate_processes=True, crash_after_original_read=True, authority_fixture=True,
          real_role=False, accepted=False, released=False, status="PASS"), sort_keys=True))
