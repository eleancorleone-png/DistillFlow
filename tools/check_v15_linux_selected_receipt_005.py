"""Physical synthetic fixture tests. No credentials, API, protected or real data."""
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v15_linux_selected_receipt as w

P, R = "a"*64, "b"*64
PREVIEW = dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", draft_status="UNSENT",
               intent=[dict(role="goal", text="Count synthetic lantern tags."),
                       dict(role="confirmed", text="Keep the north stack first."),
                       dict(role="confirmed", text="Keep the west stack last.")])

def put(path, raw):
    with path.open("xb") as f:
        f.write(raw)
    path.chmod(0o600)

class Tests(unittest.TestCase):
    def setUp(self):
        self.assertNotEqual(os.getuid(), 0)
        self.assertTrue(any(row.split()[4] == "/dev/shm" and " - tmpfs " in row
                            for row in Path("/proc/self/mountinfo").read_text().splitlines()))
        self.tmp=tempfile.TemporaryDirectory(prefix="df-v15-005-", dir="/dev/shm")
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.fd=os.open(self.root, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        self.addCleanup(os.close, self.fd)
        self.leaf=self.root/w.LEAF
        self.raw=w.canonical(dict(schema=w.SCHEMA,project=P,revision=R,preview=PREVIEW))
        put(self.leaf,self.raw)
        self.sel=w.Selection(P,R,hashlib.sha256(self.raw).hexdigest(),
                             w.object_id(os.fstat(self.fd)),w.signature(self.leaf.stat()),1)
        self.current=lambda s: s == self.sel

    def deny(self, s=None, callback=None):
        with self.assertRaises(w.Hold):
            w.read_selected(self.fd, self.sel if s is None else s,
                            still_selected=self.current if callback is None else callback)

    def test_exact(self):
        root,leaf=w.signature(os.fstat(self.fd)), w.signature(self.leaf.stat())
        self.assertEqual(w.read_selected(self.fd,self.sel,still_selected=self.current),w.canonical(PREVIEW))
        self.assertEqual((root,leaf),(w.signature(os.fstat(self.fd)),w.signature(self.leaf.stat())))
        self.assertEqual(self.leaf.read_bytes(),self.raw)

    def test_wrong_project_same_bytes(self):
        self.deny(replace(self.sel,project="c"*64),lambda _:True)

    def test_wrong_revision_same_bytes(self):
        self.deny(replace(self.sel,revision="c"*64),lambda _:True)

    def test_wrong_digest(self):
        self.deny(replace(self.sel,receipt_sha256="c"*64),lambda _:True)

    def test_wrong_directory_identity(self):
        self.deny(replace(self.sel,project_object=(0,0)),lambda _:True)

    def test_revoked_before(self):
        with mock.patch.object(w.os,"read",side_effect=AssertionError("must not read")):
            self.deny(callback=lambda _:False)

    def test_revoked_before_return(self):
        count=0
        def current(_):
            nonlocal count
            count+=1
            return count<3
        self.deny(callback=current)
        self.assertEqual(count,3)

    def test_public_directory(self):
        self.root.chmod(0o755)
        self.deny()

    def test_public_leaf(self):
        self.leaf.chmod(0o644)
        self.deny()

    def test_symlink(self):
        target=self.root/"target"
        self.leaf.rename(target)
        self.leaf.symlink_to(target.name)
        self.deny()

    def test_hardlink(self):
        os.link(self.leaf,self.root/"alias")
        self.deny()

    def test_same_content_replacement(self):
        self.leaf.rename(self.root/"old")
        put(self.leaf,self.raw)
        self.deny()

    def test_midread_replacement(self):
        real_read=os.read
        hit=False
        def read(fd,count):
            nonlocal hit
            if not hit:
                hit=True
                self.leaf.rename(self.root/"old")
                put(self.leaf,self.raw)
            return real_read(fd,count)
        with mock.patch.object(w.os,"read",side_effect=read):
            self.deny()
        self.assertTrue(hit)

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful() or result.testsRun!=13:
        sys.exit(2)
    print("DF_V15_P005_PASS 13 PHYSICAL_SYNTHETIC_TESTS NO_NATIVE_DOT NO_PROVIDER G0_NOT_RUN")
