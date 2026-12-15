"""Offline synthetic by default; --perfview takes only a pinned Microsoft test.

MIT (.NET Foundation and Contributors). No archive data redistributed here.
https://github.com/microsoft/perfview/blob/60db56b23ebf8995fcd202012c5ff070f1fb52ef/LICENSE.TXT
"""
from io import BytesIO
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest
from uuid import UUID
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "model-tools" /
                 "w07-offline-parallel-20261212-r1" / "q02")]
from manifest_etl import inspect_gc, digest, join_manifest_projection

URL = "https://raw.githubusercontent.com/microsoft/perfview/60db56b23ebf8995fcd202012c5ff070f1fb52ef/src/TraceEvent/TraceEvent.Tests/inputs/gcevents.etl.zip"
ZIP_HASH = "f6edadb2aebc6ed2fc7a2adae4e6fc3f322c89df7acde97c626a95d8ff4dc6a9"
ETL_HASH = "5c10150fc9a321542135625b94dace3d4c33c1b47ea0a2f9e1a517927fd08f29"


def verify_public(archive):
    if type(archive) is not bytes or len(archive)!=2928 or digest(archive)!=ZIP_HASH:
        raise ValueError("archive_pin")
    with ZipFile(BytesIO(archive)) as z:
        items = z.infolist()
        if len(items)!=1 or items[0].file_size!=327680 or not items[0].filename.endswith(".etl"):
            raise ValueError("archive_shape")
        raw = z.read(items[0])
    r = inspect_gc(raw,ETL_HASH)
    if (not r["matched"] or r["accepted"] or r["kernel_file"] or r["gate"]!="HOLD_NOT_ARMABLE"
            or (r["buffers"],r["system_records"],r["event_count"],r["gc_pairs"],
                r["opaque_auxiliary"],r["cross_buffer_tick_reversal"])!=(5,2,69,2,65,True)):
        raise ValueError("public_projection")
    return dict(r,origin="public_perfview",synthetic=False,actual_etl_read=True,
                archive_sha256=ZIP_HASH,etl_sha256=ETL_HASH,trace_bytes=len(raw),
                payload_values_exported=False,fixture_url=URL)


def target(*, items=None):
    from test_etl_container import packet, SOURCE
    f = packet(SOURCE[3072:],process_items=items)
    b = bytearray(f["sealed_chunks"][0])
    tail, = unpack_from("<I",b,48)
    pack_into("<I",b,136,0x08000002)
    pack_into("<IH",b,48,tail+80,33)
    pack_into("<HHHH",b,tail,2,0xc002,80,0x50)
    pack_into("<H",b,4096+52,33)
    f.update(scope=f["scope"]._replace(file_sha256=digest(b)),sealed_chunks=(bytes(b),),
             readback_chunks=(bytes(b[:91]),bytes(b[91:])))
    return f


def synthetic():
    from test_etl_container import TICK
    b = bytearray(target()["sealed_chunks"][0][:4096])
    pack_into("<I",b,140,3)
    # Deliberately place the earlier event in the second data buffer.
    for event in (2,1):
        data = pack("<IIH",3,2,1) if event==2 else pack("<IIIIHQ",3,2,0,0,1,19)
        block = bytearray(4096)
        pack_into("<I38xH4xIHH",block,0,4096,3,72+((80+len(data)+7)&~7),34-event,0)
        pack_into("<HHHHIIQ16sHBBBBHQ",block,72,80+len(data),0xc013,0,0,17,42,TICK+event,
                  UUID("e13c0d23-ccbc-4e12-931b-d9cc2eee27e4").bytes_le,
                  event,3-event,0,4,event,1,1)
        block[152:152+len(data)] = data
        b += block
    return bytes(b)


class Fixture(unittest.TestCase):
    end = 4096+72
    start = 8192+72

    def check(self,reason,*changes):
        b = bytearray(synthetic())
        for fmt,p,v in changes:
            pack_into("<"+fmt,b,p,v)
        r = inspect_gc(bytes(b),digest(b))
        self.assertEqual(r["reason"],reason)
        self.assertFalse(r["accepted"] or r["source_proven"] or r["kernel_file"])
        self.assertEqual(r["matched"],reason=="MANIFEST_PAIRS_ONLY")
        if not r["matched"]:
            self.assertNotIn("gc_pairs",r)
        return r

    def test_cross_buffer_pair(self):
        r = self.check("MANIFEST_PAIRS_ONLY")
        self.assertEqual((r["gc_pairs"],r["cross_buffer_tick_reversal"]),(1,True))

    def test_wrong_file(self):
        self.assertEqual(inspect_gc(synthetic(),ETL_HASH)["reason"],"FILE_PIN")
        with self.assertRaises(ValueError):
            verify_public(bytes(2928))

    def test_transport(self):
        self.check("GENERIC",("H",4096+52,33))
        self.check("GENERIC",("H",8192+52,32))
        self.check("GENERIC",("H",4096+42,8))
        self.check("TRACE_HEADER",("I",136,1))
        self.check("TRACE_HEADER",("I",152,1))

    def test_descriptor(self):
        self.check("RECORD_HEADER",("H",self.start+4,1))
        self.check("RECORD_HEADER",("16s",self.end+24,b"x"*16))
        self.check("DESCRIPTOR",("B",self.end+42,2))
        self.check("DESCRIPTOR",("H",self.start,105))
        self.check("AUXILIARY",("H",self.start+40,10))
        self.check("AUXILIARY",("H",self.end+40,77))

    def test_pair_identity(self):
        self.check("PROCESS",("I",self.end+12,12))
        self.check("PAIR_KEY",("H",self.start+96,2))
        self.check("PAIR_COVERAGE",("I",self.end+80,9))
        self.check("PAIR_MISMATCH",("I",self.start+84,1))

    def test_pair_clock(self):
        from test_etl_container import TICK
        self.check("CLOCK",("Q",self.end+16,1))
        self.check("PAIR_MISMATCH",("Q",self.end+16,TICK+1))
        self.check("PAIR_MISMATCH",("Q",self.start+16,TICK+3))

    def test_target_projection_only(self):
        from etl_container import join_container
        f = target()
        r = join_manifest_projection(**f)
        self.assertEqual((r["reason"],r["observed_bytes"]),("SYNTHETIC_READ_PAIR_ONLY",1024))
        self.assertFalse(r["accepted"] or r["wrap_history_proven"] or r["actual_etl_read"])
        self.assertEqual(join_container(**f)["reason"],"HEADER_TYPE")
        self.assertFalse(inspect_gc(f["sealed_chunks"][0],f["scope"].file_sha256)["matched"])

    def test_target_drift(self):
        f = target()
        f["readback_chunks"] = (f["sealed_chunks"][0][:-1],)
        self.assertEqual(join_manifest_projection(**f)["reason"],"FILE_MISMATCH")
        f = target()
        f["scope"] = f["scope"]._replace(origin_tick=f["scope"].origin_tick+1)
        self.assertEqual(join_manifest_projection(**f)["reason"],"CLOCK_SCOPE")
        f = target()
        f["read"] = f["read"]._replace(returned_data=b"X"*1024)
        self.assertEqual(join_manifest_projection(**f)["reason"],"RETURNED_RANGE")



# R13 disposable public vector, generated off-line on the fixture only. No
# signing material kept. Event extension headers are written by fixed offsets;
# only the 1->0 item framing is also present in the public TraceLogging test.
# No public Kernel-File sample is asserted. These remain synthetic identities.
# https://learn.microsoft.com/windows/win32/api/evntcons/ns-evntcons-event_header_extended_data_item
# https://github.com/microsoft/Tx/blob/master/Generated/Microsoft_Windows_Kernel_File.cs
def linked():
    from test_process_lifetime import ITEM
    from test_signed_source import ITEM as related
    first = pack("<HHHH",24,1,1,16)+bytes(16)+ITEM
    second = pack("<HHHH",16,13,1,8)+ITEM[8:]+related
    return first, second


def scoped_target(items):
    from test_etl_container import TICK
    from test_process_lifetime import KEY
    from source_join import ProcessLifetime
    f = target(items=items)
    f["lifetime"] = ProcessLifetime(json.loads(f["pin"])["boot"],42,KEY,TICK,TICK+3)
    return f


class SignedManifest(unittest.TestCase):
    def setUp(self):
        from signed_source import Current, Proof
        pub = bytes.fromhex("063f725db3eea70bd21da5debebcf5b066bf34242b5d987ce5bad6b37f6c8da8"
                            "ab1442ecb67a0a8501bb0864eb772093d37a77ea1d3cec0c2ae2f7b85cea8a3c")
        sig = bytes.fromhex("ce2f4e0b6cc783f7478de7252e2cbc2a480101293abece31677780e4373ecca3"
                            "5dd46ab55f32d6a6f0aae83718464620d362970e68d73e38117294c9dd9747fa")
        self.active = Current("f550f6dd2e302ecebfddc3ae2d42de0fc47737dfc1bff799cbd80bc057f38e71",
                              13,b"Y"*32,150,True)
        self.proof = Proof(pub,sig,100,200)
        self.f = scoped_target(linked())

    def verify(self, **changes):
        from signed_source import join_signed_manifest
        return join_signed_manifest(lambda:self.active,self.proof,**(self.f|changes))

    def deny(self,r,why):
        self.assertEqual(r["reason"],why)
        self.assertEqual((r["gate"],r["stopEffect"]),("HOLD_NOT_ARMABLE","UNVERIFIED"))
        self.assertNotIn("observed_bytes",r)
        self.assertFalse(r.get("signature_verified"))
        for k in ("authenticated","accepted","source_proven","arm","retry","qualified","actual_etl_read"):
            self.assertIs(r[k],False)

    def test_signed_two_items_both_orders_and_split_headers(self):
        raw = self.f["sealed_chunks"][0]
        r = self.verify(sealed_chunks=(raw[:4253],raw[4253:4273],raw[4273:]),
                        readback_chunks=(raw[:4419],raw[4419:]))
        self.assertEqual((r["reason"],r["observed_bytes"],r["source_profile"]),
                         ("SYNTHETIC_READ_PAIR_ONLY",1024,"circular_process_v3"))
        self.assertEqual(r["signature_backend"],"CNG" if sys.platform=="win32" else "OpenSSL")
        self.assertTrue(r["signature_verified"] and r["process_window_matched"])
        self.assertEqual(r["event_stream"],"1d3ca32db753f0f4a91b3b30c912e9b2dca9097892936785e549705cd7c0c399")
        self.assertFalse(r["accepted"] or r["authority_proven"] or r["source_proven"]
                         or r["wrap_history_proven"] or r["actual_etl_read"])
        self.assertEqual(r["gate"],"HOLD_NOT_ARMABLE")

    def test_original_profiles_and_no_missing_scope_fallback(self):
        from signed_source import join_signed,join_signed_manifest
        from test_process_lifetime import ACTIVE,PROOF,specimen
        from test_etl_container import SOURCE,packet
        from etl_container import join_container
        self.deny(join_signed(lambda:self.active,self.proof,**self.f),"SIGNATURE")
        self.deny(join_signed_manifest(lambda:ACTIVE,PROOF,**specimen(SOURCE[3072:])),"SIGNATURE")
        self.deny(join_container(**packet(SOURCE[3072:],process_items=linked())),"EVENT_HEADER")
        self.deny(self.verify(lifetime=None),"PROCESS_SCOPE")
        self.deny(self.verify(lifetime=self.f["lifetime"]._replace(first_tick=0)),"SIGNATURE")

    def test_all_boundaries_and_key_not_activity(self):
        a,b = linked()
        for i,at in ((0,0),(0,2),(0,4),(0,5),(0,6),(0,24),(0,26),(0,28),(0,29),(0,30),
                     (1,0),(1,2),(1,4),(1,5),(1,6),(1,16),(1,18),(1,20),(1,21),(1,22)):
            items = [bytearray(a),bytearray(b)]
            items[i][at] ^= 1
            f = scoped_target(tuple(map(bytes,items)))
            # Clearing the first linkage bit describes one valid item,
            # leaving an oversized UserData span, never a partial match.
            self.deny(join_manifest_projection(**f),"PAYLOAD_WIDTH" if at==4 else "EVENT_HEADER")
        for k,why in ((0,"EMPTY_PROCESS_KEY"),(13,"PROCESS_IDENTITY")):
            f = scoped_target((a,b[:8]+pack("<Q",k)+b[16:]))
            self.deny(join_manifest_projection(**f),why)
        self.deny(join_manifest_projection(**(self.f|dict(lifetime=None))),"UNBOUND_PROCESS")

    def test_full_bytes_and_late_current_port(self):
        from signed_source import join_signed_manifest
        a,b = linked()
        changed = scoped_target((a[:8]+b"X"+a[9:],b))
        before = join_manifest_projection(**self.f)
        after = join_manifest_projection(**changed)
        self.assertNotEqual(before["event_stream"],after["event_stream"])
        self.deny(self.verify(**changed),"SIGNATURE")
        self.deny(self.verify(readback_chunks=changed["readback_chunks"]),"FILE_MISMATCH")
        self.deny(self.verify(sealed_chunks=changed["sealed_chunks"]),"FILE_DIGEST")
        port = iter((self.active,self.active._replace(enabled=False)))
        self.deny(join_signed_manifest(port.__next__,self.proof,**self.f),"CHANGED_SOURCE")


if __name__=="__main__":
    if sys.argv[1:]:
        if len(sys.argv)!=3 or sys.argv[1]!="--perfview":
            raise SystemExit(2)
        try:
            path=Path(sys.argv[2])
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=2928:
                raise ValueError("archive_shape")
            with path.open("rb") as inp:
                result=verify_public(inp.read(2929))
        except (OSError,ValueError):
            raise SystemExit("Q02 public input unavailable or mismatch") from None
        print(json.dumps(result))
    else:
        run=unittest.main(exit=False).result
        if not run.wasSuccessful() or run.skipped:
            raise SystemExit(1)
        print(json.dumps(dict(passed=run.testsRun,synthetic=True,status="HOLD_NOT_ARMABLE",accepted=False)))
