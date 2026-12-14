"""Same-process Read/OpEnd candidate; no capture, observation role, or trust.

Public test reference: fox-it/dissect.etl (AGPL-3.0) test_event_header.py,
commit 447821bb0431dcd6d637cf514ac8ee0c40741970, original file SHA256
191b0c117393e52c0f6f3bc8f3ff60ddd88101e97dcd747bde71cccda6e937c1.
https://github.com/fox-it/dissect.etl/blob/447821bb0431dcd6d637cf514ac8ee0c40741970/tests/test_event_header.py
Re-encode only the documented numeric type and public zero-value diagnostic
as a rejection case. No third-party code, ETL file, identity or pointer used.
The nonzero keys and process times are synthetic; the ECDSA test key was
generated separately and discarded after signing the fixed plain case.
"""
import json
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_etl_container import packet, SOURCE, TICK
from test_signed_source import verify_signed_projection
from etl_container import join_container
from signed_source import Current, Proof, ProcessLifetime, digest, join_signed

KEY = 2**63+19
ITEM = pack("<HHHHQ",16,13,0,8,KEY)
ZERO = pack("<HHHHQ",16,13,0,8,0)
PUB = bytes.fromhex("f4043d49628c3651c36f444e5d19b9cc6423f42c05ae3e39f740d104199796d7ecee63a24cc38e992aef29cb57cfcac14033ea4dd53bd9c486addbf1b4bfc531")
SIG = bytes.fromhex("a520743c639e00ad15caa5f6b95d03ad4d6f09827620b085fe757ec9f89eb4a00fe5aba5735aed30698c7da70f126df96864f0ceb935724bc3de43c60875f270")
ACTIVE = Current("2445b75ab6e4d43b3686b41b80fa3fbd0fbe30d2917126dad3fdfc995b0819e0",10,b"P"*32,150,True)
PROOF = Proof(PUB,SIG,100,200)


def specimen(data, compress=False, items=(ITEM,ITEM)):
    f = packet(data,compress,process_items=items)
    life = ProcessLifetime(json.loads(f["pin"])["boot"],42,KEY,TICK,TICK+3)
    return dict(f,lifetime=life)


def verify_process_projection(data, *, check_xpress):
    f = specimen(data)
    a, b = f["sealed_chunks"][0],f["readback_chunks"][0]
    f.update(sealed_chunks=(a[:4097],a[4097:4253],a[4253:]),
             readback_chunks=(b[:4259],b[4259:4402],b[4402:]))
    port = iter((ACTIVE,ACTIVE._replace(now=151)))
    v = join_signed(port.__next__,PROOF,**f)
    if (v["reason"] != "SYNTHETIC_READ_PAIR_ONLY" or not v.get("process_window_matched")
            or v["source_profile"] != "process_v2" or not v["signature_verified"]
            or v["gate"] != "HOLD_NOT_ARMABLE" or v["accepted"] or v["authority_proven"]):
        raise ValueError("process_projection")
    if check_xpress:
        # Distinct compressed bytes require their own signature. Compare the
        # decoded stream only; never copy (or report) the plain signature.
        compressed = join_container(**specimen(data,True))
        if (not compressed.get("process_window_matched") or compressed["compressed_blocks"] != 1
                or compressed.get("signature_verified")
                or any(compressed[k]!=v[k] for k in ("stream","event_stream","returned_sha256"))):
            raise ValueError("process_xpress")
    return dict(v,event_source="synthetic_wire_buffers",process_source="synthetic_window",
                authority_source="fixture_current_port",xpress_projection_compared=check_xpress,
                signature_scope="plain_fixture_only")


class Lifetime(unittest.TestCase):
    def setUp(self):
        self.data = SOURCE[3072:]
        self.f = specimen(self.data)
        self.life = self.f["lifetime"]

    def denied(self,r,why):
        self.assertEqual(r["reason"],why)
        self.assertEqual((r["gate"],r["stopEffect"]),("HOLD_NOT_ARMABLE","UNVERIFIED"))
        self.assertNotIn("observed_bytes",r)
        self.assertFalse(r.get("process_window_matched"))
        self.assertFalse(r.get("signature_verified"))
        for k in ("authenticated","accepted","source_proven","arm","retry","qualified","actual_etl_read"):
            self.assertIs(r[k],False)

    def test_v2_and_original_v1(self):
        v = verify_process_projection(self.data,check_xpress=False)
        self.assertEqual(v["returned_interval"],[3072,4096])
        self.assertEqual(v["event_stream"],"8a31777a7c98cfaae9809a33e742b8b6afc7627c882f26117b0f51a8d20ec121")
        prior = verify_signed_projection(self.data)
        self.assertEqual(prior["source_profile"],"v1")
        self.assertIs(prior["process_window_matched"],False)

    def test_same_pid_not_same_lifetime(self):
        other = pack("<HHHHQ",16,13,0,8,KEY+1)
        for items in ((ITEM,other),(other,ITEM),(b"",ITEM),(ITEM,b""),(b"",b"")):
            self.denied(join_container(**specimen(self.data,items=items)),"PROCESS_IDENTITY")

    def test_public_zero_rejected_as_local_identity(self):
        self.assertEqual(digest(ZERO),"064cf985b7cde88a4d0ff00b03c78bdf01e4aa80591651cdd8807f33a7546d13")
        for items in ((ZERO,ITEM),(ITEM,ZERO)):
            self.denied(join_container(**specimen(self.data,items=items)),"EMPTY_PROCESS_KEY")

    def test_exactly_one_item_no_chains_or_reserved_bits(self):
        for i in range(8):
            bad = bytearray(ITEM)
            bad[i] ^= 1
            self.denied(join_container(**specimen(self.data,items=(ITEM,bytes(bad)))),"EVENT_HEADER")

    def test_half_open_qpc(self):
        for x in (self.life._replace(first_tick=TICK+1),self.life._replace(until_tick=TICK+2)):
            self.denied(join_container(**(self.f | dict(lifetime=x))),"PROCESS_WINDOW")

    def test_boot_and_range_are_required(self):
        for change in (dict(pid=43),dict(boot_sha256="a"*64),dict(start_key=True),
                       dict(start_key=2**64),dict(first_tick=TICK+3),dict(until_tick=TICK)):
            self.denied(join_container(**(self.f | dict(lifetime=self.life._replace(**change)))),"PROCESS_SCOPE")
        self.denied(join_container(**(self.f | dict(lifetime=None))),"UNBOUND_PROCESS")

    def test_signature_no_profile_downgrade_or_lifetime_substitution(self):
        for life in (None,self.life._replace(first_tick=1),self.life._replace(start_key=KEY+1)):
            r = join_signed(lambda:ACTIVE,PROOF,**(self.f | dict(lifetime=life)))
            self.denied(r,"SIGNATURE")

    def test_same_signed_claim_requires_exact_read_and_ledger(self):
        for delta in (dict(read=self.f["read"]._replace(returned_data=b"X"*1024)),
                      dict(plan=self.f["plan"]._replace(logger=17)),
                      dict(scope=self.f["scope"]._replace(origin_tick=1))):
            self.denied(join_signed(lambda:ACTIVE,PROOF,**(self.f|delta)),"SIGNATURE")
        self.denied(join_signed(lambda:ACTIVE,PROOF,**(self.f|dict(readback_chunks=(b"x",)))),"FILE_MISMATCH")
        self.denied(join_signed(iter((ACTIVE,ACTIVE._replace(enabled=False))).__next__,PROOF,**self.f),
                    "CHANGED_SOURCE")


if __name__=="__main__":
    result=unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun,synthetic=True,status="HOLD_NOT_ARMABLE",accepted=False)))
