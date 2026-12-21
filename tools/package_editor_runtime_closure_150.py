"""Assemble a private, non-executing candidate of the eight editor helpers."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo

SOURCE = "d593e218ec8836d32682c7004eefa92789f760b3"
PINS = {
    "async_local_lifecycle.py": "f74a800f08bb22f7f9ca469ca8f02043b465e25756a77166e20859ec5ed9e693",
    "async_native_register_v2.py": "c0e0e56cab61c141a2a35888a7a7005f8252bc758e5b8c9fd1b34a313b7f0c45",
    "local_lifecycle.py": "7d799e0d7291e5a73350e7110e22e54ee6bf58aca9311d237f6922587c47003c",
    "native_register_v2.py": "84b7abaa68c36165d3a759719ed18c0f7a6856ee1923eb32557a8caf37031470",
    "production_owned_stdio.py": "b654085d94528611d33c4e5fb4b5c69a5f2e4f649bd18a8bad89492ef82daf22",
    "production_read_session.py": "9415f9472831fe213ff12a7ad779d5e5bd7c9bd1326e16c0a89804484a9e4870",
    "windows_inherited_byte_pipe.py": "8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043",
    "windows_pipe_writer.py": "9d63cb4109904ac6ae2559130fa2432170d3406e4a5b16a2147d55c70fbe8712"
}


def main():
    if (os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
        raise RuntimeError("HOSTED_SYNTHETIC_ONLY")
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    from distillflow.editor_runtime_closure import verify_editor_runtime_closure
    members={}
    for leaf in PINS:
        # Location and ref fixed in reviewed source, not ambient windir or cwd.
        body=subprocess.run(["git","show",SOURCE+":tools/"+leaf],cwd=root,
                            stdin=subprocess.DEVNULL,capture_output=True,timeout=15,check=True).stdout
        if not 0 < len(body) <= 131072 or sha256(body).hexdigest() != PINS[leaf]:
            raise RuntimeError("EXACT_SOURCE_CLOSURE")
        members[leaf]=body
    manifest=(json.dumps(dict(schema="DF-EDITOR-RUNTIME-CLOSURE/1",source_commit=SOURCE,files=PINS),
                         sort_keys=True,separators=(",",":"))+"\n").encode()
    # Derive the expected manifest from fixed source pins, never from loaded members.
    pin=sha256(manifest).hexdigest()
    for case,expected in ((members,"EDITOR_RUNTIME_CLOSURE_MATCH"),
        (members|{"installed_read_launcher.py":b"test-only"},"HOLD"),
        ({key:part for key,part in members.items() if key!="windows_pipe_writer.py"},"HOLD"),
        (members|{"windows_pipe_writer.py":b"substituted"},"HOLD")):
        if verify_editor_runtime_closure(manifest=manifest,expected_manifest_sha256=pin,
                                         source_commit=SOURCE,members=case)!=expected:
            raise RuntimeError("WRONG_CLOSURE_VERDICT")
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as scratch:
        path=Path(scratch)/"editor-runtime-closure.zip"
        with ZipFile(path,"x",compression=ZIP_STORED) as z:
            for leaf, raw in sorted((members|{"RUNTIME-MANIFEST.json":manifest}).items()):
                entry=ZipInfo(leaf,(1980,1,1,0,0,0))
                entry.create_system=3
                entry.external_attr=0o100444<<16
                z.writestr(entry,raw)
        content=path.read_bytes()
        with ZipFile(io.BytesIO(content),"r") as z:
            names=z.namelist()
            if set(names)!=(PINS.keys()|{"RUNTIME-MANIFEST.json"}) or len(names)!=len(set(names)):
                raise RuntimeError("WRONG_ARCHIVE_INVENTORY")
            result=verify_editor_runtime_closure(manifest=z.read("RUNTIME-MANIFEST.json"),
                expected_manifest_sha256=pin,source_commit=SOURCE,
                members={leaf:z.read(leaf) for leaf in PINS})
            if result!="EDITOR_RUNTIME_CLOSURE_MATCH":
                raise RuntimeError("ARCHIVE_BYTES_HELD")
        print("DF150_PACKAGED_RUNTIME_BYTES_ONLY",sha256(content).hexdigest())


if __name__=="__main__":
    main()
