"""Synthetic same-subject role join. No installed issuer, native writer or ETW."""
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_file_original_custody as original
from test_file_authority_snapshot import crypto
from test_file_custody_readback import Fixture
from file_custody_readback import HeldCustody
from file_original_custody import RetainedStop
from file_positive_r15 import PositiveHandoff
from file_role_join_r16 import RoleMap, compare_held_once
from file_workflow_r1 import (CurrentQuery, Hold, TrustedCut, finish_current,
                              prepare_current, provision_empty)
from test_file_original_effect import p


def test_keys():
    def pair(seed):
        key = bytes.fromhex(crypto(seed=seed, body=b"public-test")[0])
        return key, lambda body: bytes.fromhex(crypto(seed=seed, body=body)[1])
    return lambda body, sig, key: crypto(body=body, sig=sig, key=key), pair


class RoleJoinTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        c = original.OriginalCustody()
        stack.callback(c.doCleanups)
        c.synthetic_file_lost = 7
        c.ports = test_keys
        c.setUp()
        e = c.enrollment()
        cls.holder = RetainedStop(e, c.query, c.stopped, c.header)
        recorded = cls.holder.returned_pin()  # synthetic external holder
        cls.assembly = c.assemble(c.held_reader(), c.transact(), admitted=e,
                                  retained=cls.holder, holder_pin=recorded)
        cls.carrier = PositiveHandoff(cls.holder, c.ref.original.binding()).carrier(
            cls.assembly, authenticated_returned_pin=recorded)
        f = cls.fixture = Fixture(stack, cls.assembly)
        cls.evidence = f.pair().verify_once(f.snapshot(), cls.assembly)
        # Distinct scoped test domains, epoch, ordinal and role keys.
        q = CurrentQuery(p(119), p(120), e.attempt, e.generation, TrustedCut(p(121),p(122),34,p(123)))
        cls.current = f.home / "br003.db"
        provision_empty(cls.current, "current")
        prepare_current(cls.current, q)
        body = (b"DFW7FCR1\x01" + bytes(7) + q.ticket + q.attempt + q.generation +
                q.cut.scope + q.challenge + q.cut.epoch +
                b"".join(n.to_bytes(8, "big") for n in (34,10,20)))
        key, sig = map(bytes.fromhex, crypto(body=body, seed=p(124)))
        # BR003 transaction with synthetic Ed25519 adapter, NOT BR004 DLL.
        def fixture_check(observed, data, proof):
            if observed != q or crypto(body=data, sig=proof, key=key) is not True:
                raise AssertionError("wrong test response")
            return 6
        if finish_current(cls.current,q,q.cut,body,sig,fixture_check) != "OBSERVED_ALLOWED_NOT_A_GRANT":
            raise AssertionError("BR003 observation missing")
        cls.packet = body + sig
        cls.mapping = RoleMap(e, c.roles, c.ref.original, recorded, cls.assembly.bundle,
                              q, key, sha256(cls.packet).digest(), f.snapshot().admitted_cut)
        cls.static = cls.current.read_bytes()

    def check(self, pair=None, **overrides):
        args = dict(pair=self.fixture.pair() if pair is None else pair,
                    snapshot=self.fixture.snapshot(), mapping=self.mapping,
                    holder=self.holder, assembly=self.assembly, carrier=self.carrier,
                    evidence=self.evidence, current_store=self.current, response=self.packet,
                    read_live_cut=lambda: self.mapping.query.cut, trusted_now_ms=lambda: 11)
        return compare_held_once(**{**args, **overrides})

    def rejected_pre_read(self, **overrides):
        t, r = self.fixture.record(0), self.fixture.record(1)
        pair = HeldCustody(t, r)
        with patch.object(t.stream, "read", wraps=t.stream.read) as a, \
                patch.object(r.stream, "read", wraps=r.stream.read) as b:
            with self.assertRaises(Hold):
                self.check(pair, **overrides)
            a.assert_not_called()
            b.assert_not_called()
        self.assertTrue(t.stream.closed and r.stream.closed)
        with self.assertRaisesRegex(Hold,"CONSUMED"):
            pair.abandon()

    def test_bound_r15_comparison_only(self):
        self.assertEqual(self.check(), "LOCAL_ROLE_CORRELATION_ONLY")
        self.assertEqual(self.current.read_bytes(), self.static)

    def test_wrong_map_before_proof_read(self):
        m = self.mapping
        for other in (None, replace(m, roles=replace(m.roles, writer=p(135))),
                      replace(m, returned_pin=p(136)), replace(m, bundle=p(137)),
                      replace(m, current_key=p(138)), replace(m, response_pin=p(139)),
                      replace(m, terminal_cut=replace(m.terminal_cut, revocation=p(140))),
                      replace(m, query=replace(m.query, attempt=p(141))),
                      replace(m, query=replace(m.query, ticket=p(142))),
                      replace(m, original=replace(m.original, lease=p(143)))):
            self.rejected_pre_read(mapping=other)
        self.rejected_pre_read(carrier=self.carrier.replace(":00000007",":00000008"))
        self.rejected_pre_read(evidence={})
        self.rejected_pre_read(read_live_cut=None)

    def test_wrong_signature_even_matching_packet_hash(self):
        bad = self.packet[:-1] + bytes([self.packet[-1]^1])
        self.rejected_pre_read(response=bad, mapping=replace(
            self.mapping, response_pin=sha256(bad).digest()))

    def test_moved_local_head_before_role_read_even_with_retained_response(self):
        other = self.fixture.home / "changed.db"
        other.write_bytes(self.static)
        q = self.mapping.query
        prepare_current(other, replace(q, challenge=p(144), cut=replace(q.cut, ordinal=35)))
        self.rejected_pre_read(current_store=other)

    def test_missing_or_expired_response_never_spends_proofs(self):
        self.rejected_pre_read(response=None)
        for t in (9, 20, True):
            self.rejected_pre_read(trusted_now_ms=lambda: t)

    def test_advance_rollback_or_unknown_after_confirmation(self):
        cut = self.mapping.query.cut
        for kwargs in (dict(read_live_cut=iter([cut, replace(cut, anchor=p(145))]).__next__),
                       dict(read_live_cut=iter([cut]).__next__),
                       dict(trusted_now_ms=iter([11,10]).__next__),
                       dict(trusted_now_ms=iter([11,20]).__next__)):
            pair = self.fixture.pair()
            with self.assertRaises(Hold):
                self.check(pair, **kwargs)
            with self.assertRaisesRegex(Hold, "CONSUMED"):
                pair.abandon()
        self.assertEqual(self.current.read_bytes(), self.static)


if __name__ == "__main__":
    if sys.argv[1:]:
        raise SystemExit(2)
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(RoleJoinTest)
    result = unittest.TextTestRunner().run(tests)
    if not result.wasSuccessful() or result.skipped or result.expectedFailures or not result.testsRun:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, scope="synthetic_only",
                          status="HOLD_UNCOMMISSIONED", accepted=False,
                          protected_provider_bound=False, retry=False, etw_started=False,
                          role_join=True)))
