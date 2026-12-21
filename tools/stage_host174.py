"""Stage only immutable prior host assets and new CI-only harness files."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import zipfile

WITNESS = "d593e218ec8836d32682c7004eefa92789f760b3"
BRANCH = "refs/heads/work/w09-one-shot-synthetic-vscode-dual-read-174"
EDITOR_ZIP = "4e6ab3d7468ea9c0aeb743c81a38af44031605be9e410f62d6f830ed5e46d75a"
EDITOR_EXE = "687df4b5cb1ba3858099dbeabe15e1b2b564ceae2b9533c59fcc709aa5b6806f"
LOCK = "f81a5f57f51ded6b311356d19bf23496910fcbbdfa38c90ed3b7b38992bf098d"
TOOLS = {
 "production_owned_stdio.py":"b654085d94528611d33c4e5fb4b5c69a5f2e4f649bd18a8bad89492ef82daf22",
 "production_read_session.py":"9415f9472831fe213ff12a7ad779d5e5bd7c9bd1326e16c0a89804484a9e4870",
 "windows_inherited_byte_pipe.py":"8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043",
 "windows_pipe_writer.py":"9d63cb4109904ac6ae2559130fa2432170d3406e4a5b16a2147d55c70fbe8712",
}


def need(condition):
    if not condition:
        raise ValueError("DF174_STAGE_HOLD")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path,data):
    with path.open("xb") as f:
        need(f.write(data)==len(data))


def main():
    need(len(sys.argv)==3 and os.name=="nt" and sys.flags.isolated and sys.flags.no_site and
         sys.dont_write_bytecode and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and
         os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_REF")==BRANCH and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    root=Path(__file__).resolve().parents[1]
    stage, archive=map(Path,sys.argv[1:])
    base=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(stage==base/stage.name and archive==base/archive.name and stage!=archive and
         not os.path.lexists(stage) and archive.is_file())
    info=archive.lstat()
    need(info.st_size==364487471 and info.st_nlink==1 and not info.st_file_attributes&0x400)
    with archive.open("rb") as blob:
        need(hashlib.file_digest(blob,"sha256").hexdigest()==EDITOR_ZIP)
        blob.seek(0)
        with zipfile.ZipFile(blob) as z:
            members=z.infolist()
            names=[item.filename for item in members]
            need(len(members)<=16000 and len(set(n.casefold() for n in names))==len(names)
                 and sum(item.file_size for item in members)<=1_200_000_000 and "Code.exe" in names)
            for item in members:
                parts=item.filename.rstrip("/").split("/")
                need(bool(parts) and all(x and x not in (".","..") and not x.endswith((" ",".")) and
                     not Path(x).is_reserved() and not any(c in x for c in ('\\',':','<','>','|','?','*','"'))
                     for x in parts)
                     and stat.S_IFMT(item.external_attr>>16) in (0,stat.S_IFREG,stat.S_IFDIR))
            stage.mkdir()
            out=stage/"editor"
            out.mkdir()
            z.extractall(out)
    with (out/"Code.exe").open("rb") as f:
        need(hashlib.file_digest(f,"sha256").hexdigest()==EDITOR_EXE)
    wrapper=stage/"editor-extension"
    wrapper.mkdir()
    for leaf in ("package.json","extension.cjs","test.cjs"):
        write(wrapper/leaf,(root/"tools"/"host174-editor"/leaf).read_bytes())
    for leaf,pin in TOOLS.items():
        raw=subprocess.check_output(["git","cat-file","blob",WITNESS+":tools/"+leaf],
                                    cwd=root,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=25)
        need(sha(raw)==pin)
        write(stage/leaf,raw)
    lock=root/"tools"/"local_mcp_preview_126_windows.lock"
    need(sha(lock.read_bytes())==LOCK)
    sdk=stage/"sdk"
    proc=subprocess.run([sys.executable,"-I","-B","-m","pip","--isolated","--disable-pip-version-check",
                         "--no-input","install","--no-index","--no-deps","--require-hashes","--only-binary=:all:",
                         "--no-compile","--no-cache-dir","--target",str(sdk),"-r",str(lock)],
                        cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                        check=False,timeout=220)
    need(proc.returncode==0 and (sdk/"mcp"/"__init__.py").is_file())
    print("DF174_FIXED_HOST_149_ASSETS")


if __name__=="__main__":
    try:
        main()
    except Exception:
        print("DF174_STAGE_HOLD",file=sys.stderr)
        sys.exit(74)

