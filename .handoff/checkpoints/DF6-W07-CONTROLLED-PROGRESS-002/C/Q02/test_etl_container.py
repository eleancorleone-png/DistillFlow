"""Constructed wire layouts only. No ETL paths, capture, or actual roles."""
import json
from pathlib import Path
from struct import pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_buffer_stream import TICK, SOURCE, sample
from etl_container import Scope, join_container
from q02_intake import digest
from stream_r1 import commitment
from buffer_stream import Witness

STRIDE = 4096
START = 133000000000000000
NAME = "Q02Synthetic".encode("utf-16-le")


def _compress_windows(payload):
    """Use the SDK block API, never substitute a mock on other platforms."""
    import ctypes as c
    dll = c.WinDLL("cabinet.dll", winmode=0x800)
    create, run, close = dll.CreateCompressor, dll.Compress, dll.CloseCompressor
    create.argtypes = [c.c_uint32,c.c_void_p,c.POINTER(c.c_void_p)]
    run.argtypes = [c.c_void_p,c.c_void_p,c.c_size_t,c.c_void_p,c.c_size_t,c.POINTER(c.c_size_t)]
    close.argtypes = [c.c_void_p]
    handle, count = c.c_void_p(), c.c_size_t()
    out = c.create_string_buffer(STRIDE-72)
    if not create(0x20000003,None,c.byref(handle)):
        raise ValueError("compressor")
    try:
        if not run(handle,payload,len(payload),out,len(out),c.byref(count)) or not 0 < count.value <= len(out):
            raise ValueError("compress")
        return out.raw[:count.value]
    finally:
        if not close(handle):
            raise ValueError("close_compressor")


def packet(data, compress=False, *, related_item=b"", process_items=None):
    f = sample(data)
    block = bytearray(STRIDE)
    block[:512] = f["sealed_chunks"][0]
    pack_into("<I",block,0,STRIDE)
    if process_items is None:
        if len(related_item) not in (0,24):
            raise ValueError("related_item_length")
        items = (related_item,b"")
    else:
        items = process_items
        if related_item or len(items) != 2 or any(len(x) not in (0,16,40) for x in items):
            raise ValueError("process_item_length")
    extra, tail = map(len,items)
    # Retain the historical payloads; insert wire items before UserData.
    for pos,item in ((200,items[1]), (72,items[0])):
        if item:
            end = 304 + (tail if pos == 72 else 0)
            block[pos+80+len(item):end+len(item)] = block[pos+80:end]
            block[pos+80:pos+80+len(item)] = item
            pack_into("<H",block,pos,(128 if pos == 72 else 100)+len(item))
            pack_into("<H",block,pos+4,0x41)
    filled = 304 + extra + tail
    pack_into("<I",block,48,filled)
    projected = bytes(block)
    refs = json.loads(f["pin"])
    refs["payload"] = digest(projected)
    pin = json.dumps(refs,sort_keys=True,separators=(",",":")).encode()
    ctx = dict(attempt=refs["attempt"], generation=refs["generation"],
               original_sha256=refs["payload"], intent_sha256=digest(pin))
    b = commitment(ctx,[("buffer",0,TICK-1,72,filled,projected)])
    e = commitment(ctx,[("event",0,TICK,80+extra,128+extra,projected[72:200+extra]),
                        ("event",1,TICK+2,80+tail,100+tail,projected[200+extra:300+extra+tail])])
    head = bytearray(STRIDE)
    names = NAME + b"\0\0" + "sample.etl\0".encode("utf-16-le")
    size = 32+280+len(names)
    pack_into("<I",head,0,STRIDE)
    pack_into("<H",head,42,3)
    pack_into("<IHH",head,48,72+((size+7)&~7),0,4)
    pack_into("<HHHH",head,72,2,0xC002,size,0)
    pack_into("<Q",head,88,TICK-100)
    pack_into("<IIIIQ",head,104,STRIDE,10,26100,4,START+10000)
    pack_into("<IIII",head,136,0x4000001 if compress else 1,2,1,8)
    pack_into("<QQII",head,360,10_000_000,START,1,0)
    head[384:384+len(names)] = names
    spec = None
    if compress:
        encoded = _compress_windows(projected[72:filled])
        block[72:] = bytes(STRIDE-72)
        pack_into("<IH",block,48,72+len(encoded),64)
        block[72:72+len(encoded)] = encoded
        spec = (filled-72,digest(projected[72:filled]))
    raw = bytes(head+block)
    scope = Scope(digest(raw),digest(pin),f["read"].binding,digest(NAME),TICK-100,START,10_000_000,(spec,))
    return dict(plan=f["plan"]._replace(refs_sha256=digest(pin)),read=f["read"],scope=scope,
                manifest=pin,pin=pin,sealed_chunks=(raw,),readback_chunks=(bytes(bytearray(raw)),),
                seal_witness=Witness((72,200+extra),b,e),read_witness=Witness((72,200+extra),b,e))


def verify_container_projection(data, compress):
    f = packet(data,compress)
    left, right = f["sealed_chunks"][0], f["readback_chunks"][0]
    f.update(sealed_chunks=(left[:7],left[7:4097],left[4097:]),
             readback_chunks=(right[:71],right[71:380],right[380:]))
    r = join_container(**f)
    if (r["reason"] != "SYNTHETIC_READ_PAIR_ONLY" or r["compressed_blocks"] != int(compress)
            or r["accepted"] or r["gate"] != "HOLD_NOT_ARMABLE"):
        raise ValueError("container_"+r["reason"])
    if compress:
        bad = f["scope"]._replace(expanded=((232,"0"*64),))
        if join_container(**(f | dict(scope=bad)))["reason"] != "XPRESS_DIGEST":
            raise ValueError("unbound_expansion")
    return dict(r, transport="windows_raw_xpress" if compress else "plain",
                event_source="synthetic_wire_buffers", binding_source="synthetic_sidecar")


class Container(unittest.TestCase):
    def setUp(self):
        self.f = packet(SOURCE[3072:])
        self.raw = self.f["sealed_chunks"][0]
        self.scope = self.f["scope"]

    def deny(self, reason, **changes):
        r = join_container(**(self.f | changes))
        self.assertEqual(r["reason"],reason)
        self.assertEqual((r["gate"],r["stopEffect"]),("HOLD_NOT_ARMABLE","UNVERIFIED"))
        self.assertIsNone(r["qualified_bytes"])
        self.assertNotIn("observed_bytes",r)
        for k in ("actual_etl_read","source_proven","qualified","accepted","authenticated","retry","arm"):
            self.assertIs(r[k],False)

    def changed(self, why, fields, **scope):
        # Re-pin the whole input to exercise structural validation, not just SHA checks.
        raw = bytearray(self.raw)
        for fmt, offset, value in fields:
            pack_into("<"+fmt,raw,offset,value)
        raw = bytes(raw)
        self.deny(why,scope=self.scope._replace(file_sha256=digest(raw),**scope),
                  sealed_chunks=(raw,),readback_chunks=(raw,))

    def test_whole_to_r7(self):
        r = verify_container_projection(SOURCE[3072:],False)
        self.assertEqual((r["file_bytes"],r["stream_bytes"],r["observed_bytes"]),(8192,4096,1024))
        self.assertEqual((r["event_count"],r["compressed_blocks"]),(2,0))
        self.assertFalse(r["source_proven"] or r["container_binding_authenticated"])

    def test_system_header(self):
        for offset, val, why in [(54,0,"HEADER_TYPE"),(52,64,"HEADER_TYPE"),(74,0xC001,"UNSUPPORTED_SYSTEM"),
                                 (78,1,"UNSUPPORTED_SYSTEM"),(76,1000,"SYSTEM_EXTENT"),(48,88,"HEADER_EXTENT")]:
            self.changed(why,[("H",offset,val)])

    def test_trace_extent_and_loss(self):
        for offset,val,why in [(104,2048,"BUFFER_COUNT"),(140,3,"BUFFER_COUNT"),(148,4,"FILE_MODE"),
                               (136,2,"FILE_MODE"),(152,1,"HEADER_LOSS"),(380,1,"HEADER_LOSS")]:
            self.changed(why,[("I",offset,val)])
        for raw in (self.raw[:-1],self.raw+b"X",self.raw[:4096]):
            self.deny("FILE_EXTENT",scope=self.scope._replace(file_sha256=digest(raw)),
                      sealed_chunks=(raw,),readback_chunks=(raw,))

    def test_session_and_clock(self):
        self.deny("BINDING",scope=self.scope._replace(binding=self.scope.binding._replace(generation=6)))
        self.deny("BINDING",scope=self.scope._replace(projected_refs_sha256="0"*64))
        self.deny("LOGGER_SCOPE",scope=self.scope._replace(logger_name_sha256="0"*64))
        for name in ("frequency","origin_tick","start_filetime"):
            self.deny("CLOCK_SCOPE",scope=self.scope._replace(**{name:getattr(self.scope,name)+1}))
        self.changed("CLOCK_SCOPE",[("I",376,2)])
        self.changed("CLOCK_SCOPE",[("Q",120,START+1)])

    def test_generic_and_decoder(self):
        for offset,val in [(42,4),(52,2),(54,4)]:
            self.changed("DATA_TYPE",[("H",STRIDE+offset,val)])
        self.changed("UNSUPPORTED_EVENT",[("H",STRIDE+112,99)])
        self.changed("DATA_EXTENT",[("I",STRIDE,4095)])

    def test_raw_and_projected_pins_are_not_interchangeable(self):
        self.deny("FILE_MISMATCH",readback_chunks=(self.raw[:-1]+b"X",))
        self.deny("FILE_DIGEST",scope=self.scope._replace(file_sha256=json.loads(self.f["pin"])["payload"]))
        self.changed("BYTE_MISMATCH",[("B",STRIDE+4095,1)])
        self.deny("STREAM",read_witness=self.f["read_witness"]._replace(buffer_sha256="0"*64))

    def test_compressed_requires_size_and_mode(self):
        mode = ("I",136,0x4000001)
        flags = ("H",STRIDE+52,64)
        self.changed("XPRESS_SCOPE",[flags])
        self.changed("XPRESS_SCOPE",[mode,flags])
        for n in (0,True,231,4096,2**63):
            self.changed("XPRESS_BOUNDS",[mode,flags],expanded=((n,"0"*64),))
        self.deny("UNEXPECTED_EXPANSION",scope=self.scope._replace(expanded=((232,"0"*64),)))

    def test_no_result_if_late_input_fails(self):
        def fail():
            yield self.raw
            raise OSError("no raw diagnostic output")
        self.deny("INPUT_FAILURE",readback_chunks=fail())
        self.deny("CHUNK",sealed_chunks=(self.raw,b""))


if __name__=="__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun,synthetic=True,status="HOLD_NOT_ARMABLE",accepted=False)))
