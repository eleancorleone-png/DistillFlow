"""Q02 synthetic fixture preparation only. No Windows dispatch, no ETW."""
from pathlib import Path
import argparse, hashlib, json, zipfile

SOURCE_SHA = "610597d91f6558b35754020cd07e0f2e62c9624802f0aaec882b5542705ec19d"
DATA_SHA = "ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7"
def sha(b): return hashlib.sha256(b).hexdigest()

def build(out):
    source=Path(__file__).with_name("q02-read-only.py").read_bytes()
    fixture=bytes(4096)
    if sha(source)!=SOURCE_SHA or sha(fixture)!=DATA_SHA:
        raise ValueError("fixture or native source drift")
    compile(source,"q02-read-only.py","exec")
    manifest={
      "task":"DF-Q02-CLOUD-PERSONAL-PREP-R1","scope":"synthetic_file_no_etw",
      "fixture_size":4096,"fixture_sha256":DATA_SHA,"source_sha256":SOURCE_SHA,
      "range_offset":3072,"request_bytes":8192,"expected_short_read_bytes":1024,
      "host_file_id":None,"before_run":"register freshly staged file identity on the Windows host; value is not transferable",
      "windows":"not_run","etw":"not_run","personal_acceptance":False,"formal_acceptance":False,
      "dispatcher":None}
    contents={"q02-read-only.py":source,"fixture.bin":fixture,
              "manifest.json":(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()}
    with zipfile.ZipFile(out,"x") as z:
        for name,body in sorted(contents.items()):
            entry=zipfile.ZipInfo(name,(2026,12,14,0,0,0))
            z.writestr(entry,body,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None or set(z.namelist())!=set(contents):
            raise ValueError("zip mismatch")
        if any(z.read(name)!=body for name,body in contents.items()):
            raise ValueError("byte readback mismatch")
    return {**manifest,"exact_input_readback":True,"bundle_sha256":sha(out.read_bytes())}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    print(json.dumps(build(p.parse_args().output),indent=2,sort_keys=True))
