"""Isolated TerminalVerifier port tests. Fixture signatures are not authority."""
from dataclasses import replace
from hashlib import sha512
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_file_original_custody import fixture_ports
from file_original_custody import FileAssembly, FileEnrollment
from file_terminal_r1 import Cut, Proof, Role, TerminalVerifier, statement
from file_workflow_r1 import Hold


def p(n):
    return bytes([n])*32


class Ports:
    def __init__(self, assembly, cut):
        self.log = []
        self.first = self.last = cut
        _, sign = fixture_ports()
        a = statement(assembly, cut, False)
        b = statement(assembly, cut, True)
        self.t = Proof(a, sign(cut.terminal.key)[1](a))
        self.r = Proof(b, sign(cut.readback.key)[1](b))

    def current(self):
        first = not self.log
        self.log.append("current")
        return self.first if first else self.last

    def terminal(self):
        self.log.append("terminal")
        return self.t

    def readback(self):
        self.log.append("readback")
        return self.r


class TerminalTest(unittest.TestCase):
    def setUp(self):
        broker = tuple(str(i)*(32 if i<=3 else 64) for i in range(1,9))
        e = FileEnrollment(broker,p(1),p(2),p(3),p(4),p(5),b"9"*16,10,20,21,b"7"*16)
        self.assembly = FileAssembly(e,p(6),p(7),p(8))
        self.cut = Cut(p(9),p(10),Role(p(11),p(12),p(13),p(14)),Role(p(21),p(22),p(23),p(24)))
        self.ports = Ports(self.assembly,self.cut)

    def make(self, cut=None):
        result = object.__new__(TerminalVerifier)
        result._bind(self.cut if cut is None else cut,self.ports,fixture_ports()[0])
        return result

    def test_candidate_frame_and_same_run_confirm(self):
        candidate = self.make().verify_once(self.assembly)
        self.assertEqual(self.ports.log,["current","terminal","readback","current"])
        self.assertTrue(candidate["r3_e2"].endswith(candidate["terminal_proof"]+candidate["protected_original_readback"]))
        self.ports.log.clear()
        self.assertTrue(self.make().confirm_once(self.assembly,candidate))

    def test_changed_cut_on_second_read_no_retry(self):
        self.ports.last = replace(self.cut,revocation=p(41))
        tx = self.make()
        with self.assertRaisesRegex(Hold,"CUT_CHANGED"):
            tx.verify_once(self.assembly)
        with self.assertRaisesRegex(Hold,"CONSUMED"):
            tx.verify_once(self.assembly)
        self.assertEqual(self.ports.log,["current","terminal","readback","current"])

    def test_changed_cut_before_no_terminal_access(self):
        self.ports.first = replace(self.cut,authority=p(41))
        with self.assertRaisesRegex(Hold,"CUT_CHANGED"):
            self.make().verify_once(self.assembly)
        self.assertEqual(self.ports.log,["current"])

    def test_swapped_role_blocks_before_readback(self):
        self.ports.t = self.ports.r
        with self.assertRaisesRegex(Hold,"PROOF_UNVERIFIED"):
            self.make().verify_once(self.assembly)
        self.assertEqual(self.ports.log,["current","terminal"])

    def test_different_assembly_denies_same_signature(self):
        other = replace(self.assembly,bundle=p(42))
        with self.assertRaisesRegex(Hold,"PROOF_UNVERIFIED"):
            self.make().verify_once(other)
        self.assertEqual(self.ports.log,["current","terminal"])

    def test_replayed_pins_wrong_native_identity_before_readback(self):
        for fld,val in (("session",b"A"*16),("volume",30),("file_id",b"B"*16),
                        ("begin",11),("end",19)):
            self.ports.log.clear()
            other = replace(self.assembly,enrollment=replace(self.assembly.enrollment,**{fld:val}))
            with self.assertRaisesRegex(Hold,"PROOF_UNVERIFIED"):
                self.make().verify_once(other)
            self.assertEqual(self.ports.log,["current","terminal"])

    def test_independence_alias_closed_prior_to_reads(self):
        alias = replace(self.cut,readback=replace(self.cut.readback,key=self.cut.terminal.key))
        with self.assertRaisesRegex(Hold,"INDEPENDENCE_UNPROVEN"):
            self.make(alias).verify_once(self.assembly)
        self.assertEqual(self.ports.log,[])

    def test_same_bytes_wrong_signature_closed(self):
        self.ports.r = replace(self.ports.r,signature=sha512(b"not canonical").digest())
        with self.assertRaisesRegex(Hold,"PROOF_UNVERIFIED"):
            self.make().verify_once(self.assembly)
        self.assertEqual(self.ports.log,["current","terminal","readback"])

    def test_conflicting_candidate_does_not_confirm(self):
        candidate = self.make().verify_once(self.assembly)
        self.ports.log.clear()
        candidate["terminal_proof"]="a"*64
        tx = self.make()
        self.assertFalse(tx.confirm_once(self.assembly,candidate))
        self.assertEqual(self.ports.log,[])
        with self.assertRaisesRegex(Hold,"CONSUMED"):
            tx.confirm_once(self.assembly,candidate)


if __name__ == "__main__":
    outcome=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(TerminalTest))
    if not outcome.wasSuccessful() or outcome.skipped or outcome.expectedFailures:
        raise SystemExit(1)
    print(json.dumps({"passed":outcome.testsRun,"scope":"synthetic_only","status":"HOLD_UNCOMMISSIONED",
                      "accepted":False,"protected_provider_bound":False,"retry":False}))
