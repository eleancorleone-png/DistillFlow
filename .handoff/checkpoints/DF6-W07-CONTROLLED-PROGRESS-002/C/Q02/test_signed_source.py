"""Isolated public interoperability vector + synthetic signed source fixture.

Re-encode the zero-GUID RelatedActivityId item from:
https://github.com/fox-it/dissect.etl/blob/447821bb0431dcd6d637cf514ac8ee0c40741970/tests/test_event_header.py#L178-L181
Source SHA256 191b0c117393e52c0f6f3bc8f3ff60ddd88101e97dcd747bde71cccda6e937c1.
Only the numeric protocol vector, not upstream code or a third-party ETL file.
The P-256 test signature was generated separately with a disposable key.
No private signing material, source registration, or live authorization here.
"""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_etl_container import SOURCE, packet
from etl_container import join_container
from signed_source import Current, Proof, digest, join_signed

ITEM = bytes.fromhex("1800010000001000")+bytes(16)
PUB = bytes.fromhex("09567ae8bc042ba1c067b567c34ef2ec073745aa6de39532e228c28cb33376fa48a956c3d2edcd82235a6e15bb716d9b910eab169ae2a8d963a064584af7d4a3")
SIG = bytes.fromhex("86a635b6fc22f205a2e7c512f44a477099ef02db7b2ad1e70c8c108c3a09024cc7add9c796253185741f740dd642296c91b1dbe91050fe11f4c60c8f67bb61b4")
ACTIVE = Current("6136a4d13bb5c9ea4936e43aeda7a48d80e45a5cac5ce758368f996f41b498b0",9,b"C"*32,150,True)
PROOF = Proof(PUB,SIG,100,200)


def verify_signed_projection(data):
    f = packet(data,related_item=ITEM)
    port = iter((ACTIVE,ACTIVE._replace(now=151)))
    r = join_signed(port.__next__,PROOF,**f)
    if (r["reason"] != "SYNTHETIC_READ_PAIR_ONLY" or not r.get("signature_verified")
            or r["event_stream"] != "2e45824a9a89930879d8fa6754e52cc517bd47c3e415846c3cc86d09bcc259be"
            or r["gate"] != "HOLD_NOT_ARMABLE" or r["accepted"]):
        raise ValueError("signed_projection_"+r["reason"])
    return dict(r,event_source="synthetic_wire_buffers",binding_source="synthetic_sidecar",
                activity_vector_sha256=digest(ITEM),authority_source="fixture_current_port")


class Signed(unittest.TestCase):
    def setUp(self):
        self.f = packet(SOURCE[3072:],related_item=ITEM)

    def deny(self,why,port=lambda: ACTIVE,proof=PROOF,**changes):
        r = join_signed(port,proof,**(self.f|changes))
        self.assertEqual(r["reason"],why)
        self.assertNotIn("observed_bytes",r)
        self.assertEqual((r["gate"],r["stopEffect"]),("HOLD_NOT_ARMABLE","UNVERIFIED"))
        for k in ("accepted","authenticated","retry","arm","source_proven","qualified","actual_etl_read"):
            self.assertIs(r[k],False)

    def test_signature_and_public_related_item(self):
        r = verify_signed_projection(SOURCE[3072:])
        self.assertEqual(r["activity_vector_sha256"],"dd01cfffe2a8db3d11388247d5bc6c45a5942f0aff1335638db0df90219fcb15")
        self.assertEqual(r["signature_backend"],"CNG" if sys.platform=="win32" else "OpenSSL")
        self.assertFalse(r["authority_proven"] or r["source_proven"] or r["authenticated"])

    def test_no_link_chains_or_unknown_extension(self):
        for i in (0,2,4,6):
            item = bytearray(ITEM)
            item[i] ^= 1
            v = join_container(**packet(SOURCE[3072:],related_item=bytes(item)))
            self.assertEqual(v["reason"],"EVENT_HEADER")
            self.assertFalse(v["accepted"])

    def test_activity_is_bound_not_authority(self):
        other = packet(SOURCE[3072:],related_item=ITEM[:-1]+b"X")
        old,new = join_container(**self.f),join_container(**other)
        self.assertNotEqual(old["event_stream"],new["event_stream"])
        self.assertFalse(new["source_proven"])
        self.deny("SIGNATURE",**other)

    def test_wrong_proof_does_not_consume_input(self):
        seen = []
        def first():
            seen.append(True)
            yield b"X"
        self.deny("SIGNATURE",proof=PROOF._replace(signature_rs=SIG[:-1]+bytes([SIG[-1]^1])),sealed_chunks=first())
        self.deny("NO_CURRENT_SOURCE",proof=PROOF._replace(public_xy=bytes(64)),sealed_chunks=first())
        self.assertEqual(seen,[])

    def test_no_stale_or_spliced_proof(self):
        for delta in (dict(now=99),dict(now=200),dict(key_sha256="a"*64),dict(enabled=False)):
            self.deny("NO_CURRENT_SOURCE",lambda:ACTIVE._replace(**delta))
        self.deny("SIGNATURE",lambda:ACTIVE._replace(challenge=b"Q"*32))
        self.deny("SIGNATURE",lambda:ACTIVE._replace(revision=10))
        self.deny("SIGNATURE",proof=PROOF._replace(end=201))

    def test_authority_must_survive_comparison(self):
        for delta in (dict(revision=10),dict(challenge=b"X"*32),dict(now=149),dict(now=200),dict(enabled=False)):
            self.deny("CHANGED_SOURCE",iter((ACTIVE,ACTIVE._replace(**delta))).__next__)
        self.deny("SOURCE_UNAVAILABLE",iter((ACTIVE,)).__next__)

    def test_signed_inputs_cannot_be_swapped(self):
        f = self.f
        self.deny("SIGNATURE",scope=f["scope"]._replace(frequency=99))
        self.deny("SIGNATURE",plan=f["plan"]._replace(logger=9))
        self.deny("SIGNATURE",read=f["read"]._replace(returned_data=b"other"))
        self.deny("SIGNATURE",read_witness=f["read_witness"]._replace(delivery=(224,72)))
        self.deny("SIGNATURE",manifest=f["manifest"]+b" ")

    def test_valid_signature_does_not_replace_raw_comparison(self):
        self.deny("FILE_DIGEST",sealed_chunks=(b"x",))
        self.deny("FILE_MISMATCH",readback_chunks=(b"x",))


if __name__=="__main__":
    result=unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun,synthetic=True,status="HOLD_NOT_ARMABLE",accepted=False)))
