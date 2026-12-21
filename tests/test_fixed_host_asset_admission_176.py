"""Offline tests of the same fixed bytes/typed gates used by host staging."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

TOOLS=Path(__file__).resolve().parents[1]/"tools"
sys.path.insert(0,str(TOOLS))
from host_asset_admission import (StageHold, admit_archive_object, admit_editor_members, sdk_lock,
                                  verify_archive_bytes, verify_editor_exe, verify_staged_exe, gate)


class HostAssetContract(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="df176-")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.stage=self.root/"uncreated-stage"

    def pin(self,value):
        return sha256(value).hexdigest()

    def git(self,*args):
        return subprocess.check_output(["git",*args],cwd=self.root,stdin=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL,timeout=10)

    def hold(self, phase, thunk):
        with self.assertRaises(StageHold) as trapped:
            thunk()
        self.assertEqual(trapped.exception.receipt,f"DF176_HOST_ASSET_{phase}_HOLD")
        self.assertNotIn(str(self.root),trapped.exception.receipt)
        self.assertFalse(self.stage.exists())

    def git_lock(self):
        self.git("init","-q")
        self.git("config","core.autocrlf","false")
        tools=self.root/"tools"
        tools.mkdir()
        path=tools/"local_mcp_preview_126_windows.lock"
        fixed=b"# synthetic fixture records\nsample==1\n"
        path.write_bytes(fixed)
        self.git("add","tools/local_mcp_preview_126_windows.lock")
        self.git("-c","user.email=fixture@example.invalid","-c","user.name=DF176 fixture",
                 "commit","-q","-m","Pin synthetic fixture")
        head=self.git("rev-parse","HEAD").decode().strip()
        oid=self.git("rev-parse","HEAD:tools/local_mcp_preview_126_windows.lock").decode().strip()
        checkout=fixed.replace(b"\n",b"\r\n")
        path.write_bytes(checkout)
        return head,oid,fixed,path,checkout

    def test_exact_binary_ignores_crlf_worktree(self):
        commit,oid,fixed,path,checkout=self.git_lock()
        got=sdk_lock(self.root,commit,sha256=self.pin(fixed),expected_object=oid)
        self.assertEqual(got,fixed)
        self.assertEqual(path.read_bytes(),checkout)
        self.assertFalse(self.stage.exists())

    def test_wrong_pin_or_object_never_falls_back(self):
        commit,oid,fixed,path,checkout=self.git_lock()
        self.hold("SDK_LOCK_BLOB",lambda:sdk_lock(self.root,commit,sha256=self.pin(checkout),expected_object=oid))
        self.hold("SDK_LOCK_BLOB",lambda:sdk_lock(self.root,commit,sha256=self.pin(fixed),expected_object="0"*40))
        self.assertEqual(path.read_bytes(),checkout)

    def archive(self,names):
        out=BytesIO()
        with ZipFile(out,"w") as z:
            for name,value in names:
                z.writestr(name,value)
        return out.getvalue()

    def test_archive_type_digest_members_and_code_have_distinct_gates(self):
        self.hold("ARCHIVE_OBJECT",lambda:admit_archive_object(self.root,1))
        target=self.root/"synthetic.zip"
        good=self.archive([("Code.exe",b"non-executable synthetic bytes")])
        target.write_bytes(good)
        facts=admit_archive_object(target,len(good))
        with target.open("rb") as stream:
            self.hold("ARCHIVE_SHA",lambda:verify_archive_bytes(stream,facts,"0"*64))
        with target.open("rb") as stream:
            verify_archive_bytes(stream,facts,self.pin(good))
            with ZipFile(stream) as z:
                self.assertEqual([item.filename for item in admit_editor_members(z)],["Code.exe"])
                self.hold("HOST_EXE_SHA",lambda:verify_editor_exe(z,"0"*64))
                verify_editor_exe(z,self.pin(b"non-executable synthetic bytes"))
        bad=self.archive([("Code.exe",b"fixture"),("bad:leaf",b"fixture")])
        with ZipFile(BytesIO(bad)) as z:
            self.hold("ARCHIVE_LAYOUT",lambda:admit_editor_members(z))
        self.assertFalse(self.stage.exists())
        output=self.root/"mock-Code.exe"
        output.write_bytes(b"native executable stand-in only")
        verify_staged_exe(output,self.pin(output.read_bytes()))
        self.hold("HOST_EXE_SHA",lambda:verify_staged_exe(output,"0"*64))

    def test_sdk_failure_is_typed_without_any_install_or_exception_content(self):
        secret="fixture-only hidden message "+str(self.root)
        def fail():
            with gate("SDK_INSTALL"):
                raise RuntimeError(secret)
        self.hold("SDK_INSTALL",fail)

    def test_unapproved_entry_aborts_before_any_host_action(self):
        proc=subprocess.run([sys.executable,"-I","-B","-S",str(TOOLS/"stage_host174.py")],
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,check=False)
        self.assertEqual(proc.returncode,74)
        self.assertEqual(proc.stdout,b"")
        self.assertEqual(proc.stderr.rstrip(b"\r\n"),b"DF176_HOST_ASSET_INPUT_HOLD")

