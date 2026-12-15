"""Optional R13 Linux evidence-only comparison, not a replay or package input.

Use CPython 3.12 x64. In an isolated disposable directory, fetch the public
wheels using pip download --only-binary=:all: --no-deps dissect.etl==3.14
dissect.cstruct==4.7 dissect.util==3.24 defusedxml==0.7.1 -d wheels
(the exact Linux wheels below); do not install into the product. Then run
python3 -B -I -S q02-contrast.py <pinned dev> <wheels> <primitive-types.zip> <gcevents.zip>
with the two unchanged MIT PerfView inputs from the existing CI job.
This program accesses no network; it emits no raw trace or payload values.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import types
from uuid import UUID
from zipfile import ZipFile

PINS = {
    "dissect_etl-3.14-py3-none-any.whl": ("9487d8a4bae31a48fb1311f2df6bc1d245bca532049fd7403c82992ea35058d9","AGPL-3.0-or-later"),
    "dissect_cstruct-4.7-py3-none-any.whl": ("0427621ce67baa3106df2dc63a320d0a7f5c2da88ba3faf2ef5886a1a6b458fd","Apache-2.0"),
    "dissect_util-3.24-cp310-abi3-manylinux_2_28_x86_64.whl": ("edca81239873a3bd6b5f0a702fc0fde453e9b3c2cce37f2c166cdd5e235ccd20","Apache-2.0"),
    "defusedxml-0.7.1-py2.py3-none-any.whl": ("a352e7e428770286cc899e2542b6cdaedb2b4953ff269a210103ec58f6198a61","PSFL"),
}
def digest(data):
    return sha256(data).hexdigest()

def check(ok):
    if not ok:
        raise ValueError("mismatch in evidence-only comparison")

def run(dev,wheels,tl,gc):
    # Read pinned Python sources directly from the wheels; no extraction.
    paths = []
    for file,(pin,_) in PINS.items():
        wheel = wheels/file
        check(digest(wheel.read_bytes())==pin)
        paths.append(str(wheel))
    sys.path[:0] = paths
    pkg=types.ModuleType("dissect")
    pkg.__path__=[p+"/dissect" for p in paths]
    sys.modules["dissect"]=pkg
    from dissect.etl import ETL

    q = dev/".handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02"
    check(digest((q/"test_manifest_etl.py").read_bytes().replace(b"\r\n",b"\n"))=="9fc7991877674f4249c3bdc5d25466e93dbc51b4e374c20843d2bd87ad2c5c29")
    sys.path.insert(0,str(q))
    import test_manifest_etl as m
    import test_public_etl as p
    from test_process_lifetime import KEY
    out = dict(scope="Linux optional independent offline comparison; not shipped, not qualified",
               comparator="https://pypi.org/project/dissect.etl/3.14/", wheels_sha256_and_license=PINS,
               public_inputs=[], public_target_kernel_file_found=False,
               search_scope="Bounded: Microsoft PerfView and Tx; published ETL test resources and provider manifests. No confirmed scrubbed licensed target trace with Read/OpEnd in scope. No user issue attachments.",
               capture=False, authority=False, accepted=False)
    for suite,archive in [(p,tl),(m,gc)]:
        blob=archive.read_bytes()
        r=suite.verify_public(blob)
        with ZipFile(BytesIO(blob)) as z:
            data=z.read(z.infolist()[0])
        counts=Counter(type(record.header).__name__ for record in ETL(BytesIO(data)))
        check(counts=={"SystemHeader":r["system_records"],"EventHeader":r["event_count"]})
        out["public_inputs"].append(dict(url=suite.URL,license="MIT",zip_sha256=suite.ZIP_HASH,
                                     etl_sha256=suite.ETL_HASH,counts_match=counts,kernel_file=False))
    f=m.scoped_target(m.linked())
    match=m.join_manifest_projection(**f)
    check(match["reason"]=="SYNTHETIC_READ_PAIR_ONLY" and match["process_window_matched"])
    raw=f["sealed_chunks"][0]
    check(digest(raw)=="9e5f98e570d4d4854a50b8c8a895d0a138ef91b55a7ac535a6867ff8c7877f37")
    try:
        ETL(BytesIO(raw))
    except ZeroDivisionError as e:
        tb=e.__traceback__
        while tb.tb_next:
            tb=tb.tb_next
        check(tb.tb_frame.f_code.co_name=="_calculate_timestamp_scale")
    else:
        raise ValueError("comparator behavior changed")
    derived=bytearray(raw)
    check(struct.unpack_from("<I",derived,156)==(0,))
    struct.pack_into("<I",derived,156,3000)
    check(digest(derived)=="4c2ffc460e2e9e6cfa701a06fd3f3d65982680b9e012ffe9eb14c58ffa85d90f")
    records=list(ETL(BytesIO(derived)))
    check(len(records)==4 and [type(r.header).__name__ for r in records]==["SystemHeader"]*2+["EventHeader"]*2)
    events=[]
    for record in records[2:]:
        h=record.header
        check(h.header.ProviderId==UUID("EDD08927-9CC4-4E65-B970-C2560FB5C289").bytes_le)
        desc=h.descriptor
        parts=h.header_extensions
        check([x.data.get("ProcessStartKey") for x in parts if int(x.ext_type)==13]==[KEY])
        events.append([int(desc.id),int(desc.version),int(record.size),[[int(x.ext_type),int(x.size)] for x in parts]])
    check(events==[[15,1,168,[[1,24],[13,16],[0,3072]]],[24,0,140,[[13,16],[1,24]]]])
    out["synthetic_only"]=dict(raw_sha256=digest(raw),raw_comparator="ZeroDivisionError: _calculate_timestamp_scale; CPU MHz 0, QPC profile",
               derived_sha256=digest(derived),only_change="offset 156 u32 LE CPU MHz 0->3000 in disposable copy",
               signature_transferred_to_copy=False,derived_comparator_id_version_size_ext_type_size=events,
               process_key_match_both=True,source_event_stream=match["event_stream"],
               limited_agreement="Only provider, record order, Id/version, extents and expected start keys. Comparator additionally interprets the first Read payload field (ByteOffset) as an unknown item larger than the event. Our exact two-item boundary and payload-width check do not rely on its extension count. Not a target ETL sample.")
    print(json.dumps(out,indent=2,sort_keys=True))

if __name__=="__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
