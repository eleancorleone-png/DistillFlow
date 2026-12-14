"""Offline fixtures by default. --perfview accepts exactly one pinned public ZIP.

Microsoft PerfView, MIT (.NET Foundation and Contributors). No external file
redistributed here. Public TraceEvent.Tests interoperability sample only.
https://github.com/microsoft/perfview/blob/60db56b23ebf8995fcd202012c5ff070f1fb52ef/LICENSE.TXT
https://github.com/microsoft/perfview/blob/60db56b23ebf8995fcd202012c5ff070f1fb52ef/src/TraceEvent/TraceEvent.Tests/inputs/primitive-types.baseline.txt
"""
from io import BytesIO
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "model-tools" /
                 "w07-offline-parallel-20261212-r1" / "q02")]
from public_etl import inspect_tracelogging, digest

URL = "https://raw.githubusercontent.com/microsoft/perfview/60db56b23ebf8995fcd202012c5ff070f1fb52ef/src/TraceEvent/TraceEvent.Tests/inputs/primitive-types.etl.zip"
ZIP_HASH = "7e1f6e04e23ba0fefa555cffa4142777b9f8c160c3ccd62cd8287b99c87838b7"
ETL_HASH = "66df3cefc602cf91718faecb290a6dd38e7a6e494fac37f4a9176f8e581af50b"


def verify_public(archive):
    if type(archive) is not bytes or len(archive) != 1016 or digest(archive) != ZIP_HASH:
        raise ValueError("archive_pin")
    with ZipFile(BytesIO(archive)) as z:
        items = z.infolist()
        if len(items)!=1 or items[0].file_size!=16384 or not items[0].filename.endswith(".etl"):
            raise ValueError("archive_shape")
        raw = z.read(items[0])  # memory only; no archive path extraction
    r = inspect_tracelogging(raw,ETL_HASH)
    if (not r["matched"] or r["accepted"] or r["gate"]!="HOLD_NOT_ARMABLE"
            or (r["buffers"],r["system_records"],r["event_count"],r["field_count"],
                r["field_extents"],r["extension_count"])!=(2,2,5,12,60,10)):
        raise ValueError("public_projection")
    return dict(r,origin="public_perfview",synthetic=False,actual_etl_read=True,
                archive_sha256=ZIP_HASH,etl_sha256=ETL_HASH,trace_bytes=len(raw),
                payload_values_exported=False,fixture_url=URL)


def synthetic():
    from test_etl_container import packet,SOURCE,TICK
    raw = bytearray(packet(SOURCE[3072:])["sealed_chunks"][0])
    tail, = unpack_from("<I",raw,48)
    pack_into("<I",raw,136,0)
    pack_into("<IH",raw,48,tail+80,33)
    pack_into("<HHHH",raw,tail,2,0xc002,80,0x50)
    raw[4096+72:] = bytes(4096-72)
    def item(kind,data):
        n = len(data)+2
        width = (8+n+7)&~7
        return pack("<HHHHH",width,kind,int(kind==12),n,n)+data+bytes(width-8-n)
    ext = item(12,b"P\0")+item(11,b"\0ABC\0a\0\x02b\0\x08")
    payload = b"xy\0"+pack("<I",5)
    size = 80+len(ext)+len(payload)
    pack_into("<IH",raw,4096+48,72+((size+7)&~7),33)
    p = 4096+72
    pack_into("<HHHHIIQ16sHBBBBHQ",raw,p,size,0xc013,1,0,1,2,TICK,
              b"X"*16,0,0,11,5,0,0,0)
    raw[p+80:p+size] = ext+payload
    return bytes(raw)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.raw = synthetic()
        self.start = 4096+72

    def check(self, reason, changes=()):
        b = bytearray(self.raw)
        for fmt, offset, v in changes:
            pack_into("<"+fmt,b,offset,v)
        raw = bytes(b)
        r = inspect_tracelogging(raw,digest(raw))
        self.assertEqual(r["reason"],reason)
        self.assertEqual(r["matched"],reason=="STRUCTURE_ONLY")
        self.assertFalse(r["accepted"] or r["source_proven"] or r["kernel_file"])
        if not r["matched"]:
            self.assertNotIn("field_extents",r)
        return r

    def test_variable_shape(self):
        r = self.check("STRUCTURE_ONLY")
        self.assertEqual((r["event_count"],r["field_extents"]),(1,2))

    def test_hash_precedes_decode(self):
        self.assertEqual(inspect_tracelogging(self.raw,ETL_HASH)["reason"],"FILE_PIN")
        with self.assertRaises(ValueError):
            verify_public(bytes(1016))

    def test_header(self):
        self.check("CONTAINER",[("H",52,0x61)])
        self.check("TRACE_HEADER",[("I",140,3)])
        self.check("TRACE_HEADER",[("I",152,1)])
        self.check("SYSTEM_TAIL",[("H",unpack_from("<I",self.raw,48)[0]-74,0)])

    def test_data_header(self):
        self.check("GENERIC",[("H",4096+42,7)])
        self.check("GENERIC",[("I",4096+48,4097)])
        self.check("RECORD_HEADER",[("H",self.start+2,0xc012)])
        self.check("CLOCK",[("Q",self.start+16,1)])

    def test_extensions(self):
        for pos in (0,2,4,6,8):
            self.check("ITEM_LENGTH" if pos==8 else "ITEM",[("H",self.start+80+pos,0)])

    def test_schema(self):
        self.check("SCHEMA",[("B",self.start+106,1)])
        self.check("FIELD_TYPE",[("B",self.start+113,0x7f)])
        self.check("OUTTYPE",[("B",self.start+113,0x84)])

    def test_payload_extent(self):
        n, = unpack_from("<H",self.raw,self.start)
        self.check("PAYLOAD_SHORT",[("H",self.start,n-1)])
        self.check("PAYLOAD_SUFFIX",[("H",self.start,n+1)])

    def test_truncation(self):
        for n in (0,71,72,4096,4168,len(self.raw)-1):
            raw=self.raw[:n]
            self.assertFalse(inspect_tracelogging(raw,digest(raw))["matched"])


if __name__=="__main__":
    if sys.argv[1:]:
        if len(sys.argv)!=3 or sys.argv[1]!="--perfview":
            raise SystemExit(2)
        try:
            path=Path(sys.argv[2])
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=1016:
                raise ValueError("archive_shape")
            with path.open("rb") as inp:
                result=verify_public(inp.read(1017))
        except (OSError,ValueError):
            raise SystemExit("Q02 public input unavailable or mismatch") from None
        print(json.dumps(result))
    else:
        run=unittest.main(exit=False).result
        if not run.wasSuccessful() or run.skipped:
            raise SystemExit(1)
        print(json.dumps(dict(passed=run.testsRun,synthetic=True,status="HOLD_NOT_ARMABLE",accepted=False)))
