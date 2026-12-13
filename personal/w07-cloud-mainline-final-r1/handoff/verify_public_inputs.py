"""Hosted CI: pack/reopen a public, pinned subset, never read Library/private inputs."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from build_workpack import pack, verify

here = Path(__file__).resolve().parent
repo = here.parents[2]
spec = json.loads((here/"windows-public-pins.json").read_bytes(),
                  object_pairs_hook=verify["strict_object"])
with tempfile.TemporaryDirectory(prefix="w07-public-package-") as folder:
    top=Path(folder).resolve()
    stage=top/"inputs"
    stage.mkdir()
    shutil.copyfile(here/"Verify-Workpack.py",stage/"Verify-Workpack.py")
    pins={"Verify-Workpack.py": hashlib.sha256((here/"Verify-Workpack.py").read_bytes()).hexdigest()}
    for source, pin in spec.items():
        verify["path_key"](source)
        candidate=repo/source
        info=verify["plain"](candidate,True)
        if info.st_size > verify["MAX_FILE"]:
            raise ValueError("oversize public source")
        data=candidate.read_bytes()
        if len(data)!=info.st_size or hashlib.sha256(data).hexdigest()!=pin:
            raise ValueError("public source pin drift")
        relative="public/"+source
        dst=stage/relative
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(data)
        pins[relative]=pin
    a,b=top/"package-a.zip",top/"package-b.zip"
    assert pack(stage,a,pins)==pack(stage,b,pins)==len(pins)
    assert a.read_bytes()==b.read_bytes()
    output=top/"unpacked"
    with zipfile.ZipFile(a) as z:
        assert z.testzip() is None
        z.extractall(output)
    assert verify["verify"](output)==len(pins)
    chosen=output/"public"/next(iter(spec))
    chosen.write_bytes(chosen.read_bytes()+b"x")
    try:
        verify["verify"](output)
    except (ValueError, OSError):
        pass
    else:
        raise SystemExit("corruption not rejected")
print(json.dumps({"public_inputs":len(spec),"byte_reproducible":True,"reopened":True,
                  "drift_rejected":True,"dispatch_authorized":False}, sort_keys=True))
