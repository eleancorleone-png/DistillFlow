"""Stage only immutable prior host assets and new CI-only harness files."""
import os
from pathlib import Path
import subprocess
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from host_asset_admission import (StageHold, admit_archive_object, admit_editor_members, gate,
                                  pinned_blob, sdk_lock, verify_archive_bytes, verify_editor_exe,
                                  verify_staged_exe)

WITNESS = "d593e218ec8836d32682c7004eefa92789f760b3"
BRANCH = "refs/heads/work/w09-one-shot-synthetic-vscode-dual-read-174"
EDITOR_ZIP = "4e6ab3d7468ea9c0aeb743c81a38af44031605be9e410f62d6f830ed5e46d75a"
EDITOR_EXE = "687df4b5cb1ba3858099dbeabe15e1b2b564ceae2b9533c59fcc709aa5b6806f"
TOOLS = {
 "production_owned_stdio.py":"b654085d94528611d33c4e5fb4b5c69a5f2e4f649bd18a8bad89492ef82daf22",
 "production_read_session.py":"9415f9472831fe213ff12a7ad779d5e5bd7c9bd1326e16c0a89804484a9e4870",
 "windows_inherited_byte_pipe.py":"8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043",
 "windows_pipe_writer.py":"9d63cb4109904ac6ae2559130fa2432170d3406e4a5b16a2147d55c70fbe8712",
}


def need(condition):
    if not condition:
        raise ValueError("DF174_STAGE_HOLD")


def write(path,data):
    with path.open("xb") as f:
        need(f.write(data)==len(data))


def main():
    with gate("INPUT"):
        need(len(sys.argv)==3 and os.name=="nt" and sys.flags.isolated and sys.flags.no_site and
             sys.dont_write_bytecode and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and
             os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow" and
             os.environ.get("GITHUB_REF")==BRANCH and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
        root=Path(__file__).resolve().parents[1]
        stage, archive=map(Path,sys.argv[1:])
        base=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        need(stage==base/stage.name and archive==base/archive.name and stage!=archive and
             not os.path.lexists(stage))
    info=admit_archive_object(archive,364487471)
    trusted_lock=sdk_lock(root,WITNESS)
    trusted_sources={leaf:pinned_blob(root,WITNESS,leaf,sha256=pin,stage="WITNESS_BLOB")
                     for leaf,pin in TOOLS.items()}
    with gate("ARCHIVE_SHA"):
        blob=archive.open("rb")
    with blob:
        verify_archive_bytes(blob,info,EDITOR_ZIP)
        with gate("ARCHIVE_LAYOUT"):
            full=zipfile.ZipFile(blob)
        with full as z:
            admit_editor_members(z)
            verify_editor_exe(z,EDITOR_EXE)
            with gate("STAGING"):
                stage.mkdir()
                out=stage/"editor"
                out.mkdir()
                z.extractall(out)
    verify_staged_exe(out/"Code.exe",EDITOR_EXE)
    with gate("STAGING"):
        wrapper=stage/"editor-extension"
        wrapper.mkdir()
        for leaf in ("package.json","extension.cjs","test.cjs"):
            write(wrapper/leaf,(root/"tools"/"host174-editor"/leaf).read_bytes())
        for leaf,raw in trusted_sources.items():
            write(stage/leaf,raw)
        lock=stage/"verified-sdk.lock"
        write(lock,trusted_lock)
        need(lock.read_bytes()==trusted_lock)
    with gate("SDK_INSTALL"):
        sdk=stage/"sdk"
        proc=subprocess.run([sys.executable,"-I","-B","-m","pip","--isolated","--disable-pip-version-check",
                             "--no-input","install","--no-index","--no-deps","--require-hashes","--only-binary=:all:",
                             "--no-compile","--no-cache-dir","--target",str(sdk),"-r",str(lock)],
                            cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            check=False,timeout=220)
        need(proc.returncode==0 and (sdk/"mcp"/"__init__.py").is_file())
    # The outer ordinary fixture stages a closed set of assets only.
    with gate("STAGING"):
        lock.unlink()
    print("DF174_FIXED_HOST_149_ASSETS")


if __name__=="__main__":
    try:
        main()
    except StageHold as exc:
        print(exc.receipt,file=sys.stderr)
        sys.exit(74)
    except (Exception, KeyboardInterrupt):
        print("DF176_HOST_ASSET_INPUT_HOLD",file=sys.stderr)
        sys.exit(74)

