"""0.92.0 personal release candidate. Verify, explicitly install, or guarded start check."""
from argparse import ArgumentParser
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from types import ModuleType

PRODUCT="ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11"
INSTALLER="6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"
LABEL="distillflow-personal-cloud@0.92.0"
ARCHIVE="distillflow-personal-cloud-0.92.0.zip"

# User Windows enablement is a fixed release decision, not an argv/env switch.
_WINDOWS_START_WITNESSED=False
LAUNCHER="6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"


def need(ok):
    if not ok:
        raise ValueError("CANDIDATE_INTEGRITY_HOLD")


def plain(path, limit):
    need(path.is_absolute() and path.resolve(strict=True)==path)
    for parent in path.parents:
        info=parent.lstat()
        need(stat.S_ISDIR(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400)
    info=path.lstat()
    need(stat.S_ISREG(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400
         and info.st_nlink==1 and 0<info.st_size<=limit)
    with path.open("rb") as inp:
        raw=inp.read(limit+1)
    last=path.lstat()
    need(len(raw)==info.st_size==last.st_size and os.path.samestat(info,last)
          and info.st_mtime_ns==last.st_mtime_ns)
    return raw


def load_installer(folder):
    path=folder/"bundle_installer.py"
    raw=plain(path,262144)
    need(sha256(raw).hexdigest()==INSTALLER)
    # Never load a nearby module by name: execute the already measured bytes.
    module=ModuleType("_df_release_fixed_installer")
    module.__file__=str(path)
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module


@contextmanager
def held_windows_source(installer, root, members):
    """Pin no-delete parent dirs and no-write/no-delete leaves until child return.

    Does not grant protection from the same user's hostile processes or trust
    the interpreter, DLLs, OS, or directories outside this package.
    """
    fs=installer._ReadOnlyTree()
    need(fs.windows)
    dirs={root / parent for name in members for parent in Path(name).parents}
    facts=[]
    with ExitStack() as held:
        _,parent=held.enter_context(fs.absolute_parent(root))
        views={root:held.enter_context(fs.directory(root,parent))[0]}
        for node in sorted(dirs-{root},key=lambda p:(len(p.parts),str(p))):
            views[node]=held.enter_context(fs.directory(node,views[node.parent]))[0]
        for name in sorted(members):
            leaf=root/name
            before=leaf.lstat()
            handle=fs._win_open(leaf,False)
            held.callback(fs.close,handle)
            ident=fs._win_id(handle,False)
            need(ident==before.st_ino and os.path.samestat(before,leaf.lstat()))
            facts.append((leaf,handle,before))
        yield
        need(all(fs._win_id(h,False)==f.st_ino and os.path.samestat(f,p.lstat()) for p,h,f in facts))


def verified_doctor(installer, workspace, archive, members):
    fs=installer._ReadOnlyTree()
    report=installer.verify_installed(workspace,archive,PRODUCT)
    need(report["status"]=="INSTALLED_TREE_MATCH" and report["workspace_relative_path"]==LABEL)
    root=workspace/LABEL
    launcher=root/"preview"/"launch.py"
    env={}
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        system=ctypes.WinDLL("kernel32",winmode=0x800).GetSystemWindowsDirectoryW
        system.argtypes=(wintypes.LPWSTR,wintypes.UINT)
        system.restype=wintypes.UINT
        buffer=ctypes.create_unicode_buffer(260)
        size=system(buffer,len(buffer))
        need(0<size<len(buffer) and Path(buffer.value).is_absolute())
        env["SYSTEMROOT"]=buffer.value
    def launch():
        with fs.absolute_parent(launcher) as (source,parent):
            body,_=fs.read(source,parent,262144)
        need(sha256(body).hexdigest()==LAUNCHER)
        proc=subprocess.run([sys.executable,"-I","-B","-S",str(launcher),"doctor"],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            cwd=root,env=env,check=False,timeout=20)
        need(proc.returncode==0 and not proc.stderr and 0<len(proc.stdout)<=4096)
        row=json.loads(proc.stdout)
        need(row==dict(status="INSTALLED_SOURCE_CONSISTENT",scope="INSTALLED_SOURCE_RECORD_ONLY"))
    if os.name=="nt":
        # Native held-path seam. Exact check while holds are live (including
        # installed receipt), and again at exit. It is not a proof about
        # untrusted DLLs/interpreter or hostile code in the same account.
        need(_WINDOWS_START_WITNESSED)
        with held_windows_source(installer,root,set(members)|{installer.MANIFEST}):
            need(installer.verify_installed(workspace,archive,PRODUCT)==report)
            launch()
            need(installer.verify_installed(workspace,archive,PRODUCT)==report)
        return "GUARDED_WINDOWS_OFFLINE_DOCTOR_REACHED"
    # Linux proves only the offline point-in-time flow and tamper refusals,
    # not resistance to a concurrently hostile process of the same account.
    launch()
    return "OFFLINE_DOCTOR_REACHED_POINT_IN_TIME_ONLY"


def main():
    p=ArgumentParser(allow_abbrev=False)
    p.add_argument("verb",choices=("verify-package","install","verify-start"))
    p.add_argument("--expected-product-sha256",required=True)
    p.add_argument("--workspace",type=Path)
    args=p.parse_args()
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        print("CANDIDATE_ISOLATED_PYTHON_REQUIRED",file=sys.stderr)
        return 73
    # The caller supplies the separately checked expectation. Knowing the
    # strings in this review folder is not an independent trust anchor.
    try:
        need(args.expected_product_sha256==PRODUCT)
        folder=Path(__file__).resolve(strict=True).parent
        archive=folder/ARCHIVE
        installer=load_installer(folder)
        raw=plain(archive,2_000_000)
        manifest,members=installer.verify(raw,PRODUCT)
        need(manifest["id"]=="distillflow-personal-cloud" and manifest["version"]=="0.92.0")
        if args.verb=="verify-package":
            need(args.workspace is None)
            outcome="FIXED_CANDIDATE_BYTES_MATCH_SUPPLIED_PIN_ONLY"
        else:
            workspace=args.workspace
            need(workspace is not None and workspace.is_absolute() and workspace.resolve(strict=True)==workspace)
            if args.verb=="install":
                # Explicit command is the consent boundary for this dedicated local
                # directory. Reuse the existing normal-user/no-overwrite installer.
                contents=set(workspace.iterdir())
                need(not contents or (workspace/installer.MARKER) in contents)
                installer.consent_workspace(workspace,initialize=True)
                installed=installer.install(workspace,raw,PRODUCT)
                need(installed["status"]=="FILES_INSTALLED_NOT_EXECUTED")
                report=installer.verify_installed(workspace,archive,PRODUCT)
                need(report["status"]=="INSTALLED_TREE_MATCH" and report["workspace_relative_path"]==LABEL)
                outcome="INSTALLED_TREE_MATCH_NOT_EXECUTED"
            else:
                outcome=verified_doctor(installer,workspace,archive,members)
    except (ValueError,OSError,RuntimeError,KeyError,subprocess.SubprocessError):
        print("CANDIDATE_INTEGRITY_OR_PLATFORM_HOLD",file=sys.stderr)
        return 73
    print(outcome)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
