import hashlib
from pathlib import Path
import runpy
import shutil
import tempfile
import zipfile
from build_workpack import pack, verify

def rejects(fn):
    try:
        fn()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return
    raise AssertionError("unexpected acceptance")

with tempfile.TemporaryDirectory() as d:
    root=Path(d).resolve(); inputs=root/"inputs"; inputs.mkdir()
    entry=Path(__file__).with_name("Verify-Workpack.py")
    shutil.copyfile(entry, inputs/entry.name)
    (inputs/"Pinned.md").write_bytes(b"fixture")
    pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs.iterdir()}
    a=root/"a.zip"; b=root/"b.zip"
    assert pack(inputs,a,pins)==pack(inputs,b,pins)==2
    assert a.read_bytes()==b.read_bytes()
    output=root/"output"
    with zipfile.ZipFile(a) as z:
        z.extractall(output)
    assert verify["verify"](output)==2
    for bad in ("AUX.py", "Pinned.md.", "base/../file", "Z:/file", "b\\f", "a//f",
                "folder /b", "folder/a:stream", "sha256sums.json"):
        rejects(lambda: pack(inputs,root/"invalid.zip",pins | {bad:"0"*64}))
    rejects(lambda: pack(inputs,root/"invalid.zip",pins | {"pinned.md":"0"*64}))
    (output/"Pinned.md").write_bytes(b"FIXTURE")
    rejects(lambda: verify["verify"](output))
    (output/"Pinned.md").write_bytes(b"fixture")
    (output/"extra").mkdir()
    rejects(lambda: verify["verify"](output))
    (output/"extra").rmdir()
    (output/"Pinned.md").unlink()
    rejects(lambda: verify["verify"](output))
    rejects(lambda: pack(inputs,root/"invalid.zip",pins | {"Pinned.md":"0"*64}))
    assert not (root/"invalid.zip").exists()
print("PASS: deterministic handoff, closed inventory, malicious names and byte drift rejected")
