"""Build and run without any trace API, source acquisition or role grants."""
import ctypes as c
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import test_bounded_producer as r15
import output_r16 as out
import bounded_producer as bp
from stop_recovery_r16 import reconcile_after_exit, Reply

WIN = sys.platform == "win32"
IMAGE = "output.dll" if WIN else "output.so"
BUDGET = 9631 + out.SCRATCH


def inputs():
    f = r15.fixture()
    f.pop("limit")
    return f


def apply(root, *, total=BUDGET, recovery=True, callback=r15.observed, **differences):
    return out.produce(root, lib, total=total, recovery=recovery, observe_read=callback,
                       **(inputs() | differences))


def worker(root):
    seen = []

    def observe():
        info = (bp._evidence(root)/"capture.bin").stat()
        seen.extend((info.st_dev, info.st_ino))
        return r15.observed()

    raw, = inputs()["sealed_chunks"]
    report = apply(root, callback=observe, sealed_chunks=(raw[:7],raw[7:4078],raw[4078:]))
    print(json.dumps([report, seen]))


class Output(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory(prefix="q02 write ")
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)

    def check(self, r, reason):
        self.assertEqual(r["reason"], reason)
        self.assertEqual(r["status"], "HOLD_NOT_ARMABLE")
        for field in ("retry", "arm", "native_bound_proven", "accepted", "qualified"):
            self.assertIs(r[field], False)

    def test_native_profiles_do_not_arm(self):
        # Includes v3's circular independent-session layout. No masks are
        # normalized into a permission and the mode never falls back to disk.
        for mode, size, bits in [(0,0,4),(1,2,8),(0x08000002,2,16),(8,2,32),
                                 (0x21,2,72),(0x100,0,68),(0x400,0,20),(0x2001,2,8)]:
            r = apply(self.root, live_properties=(mode,size,256))
            self.check(r, "UNCONTROLLED_NATIVE_ROUTE")
            self.assertEqual(r["deficit"], 1|2|bits)
        for values in [(True,1,1),(-1,1,1),(1,2**32,1),()]:
            self.check(apply(self.root, live_properties=values), "OUTPUT_PREFLIGHT_REFUSED")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_global_limit_before_any_writer_or_verifier(self):
        with patch.object(bp, "produce", side_effect=RuntimeError) as entry:
            for n in (None, -1, 0, True, 2**64, 8365, BUDGET-1):
                self.check(apply(self.root, total=n), "OUTPUT_PREFLIGHT_REFUSED")
            entry.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_native_fragmented_join_and_after_exit(self):
        cmd = [sys.executable, "-I", "-B", "-S", str(HERE), "worker", str(self.root)]
        r, seen = json.loads(subprocess.check_output(cmd, timeout=35))
        self.check(r, "CONTROLLED_OUTPUT_ONLY")
        self.assertEqual((r["controlled_bytes"], r["reserved_bytes"]), (9631, BUDGET))
        self.assertEqual(sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file()), 9631)
        side = (self.root/out.SIDE).read_bytes()
        self.assertEqual(sha256(side).hexdigest(), r["peer_sha256"])
        self.assertTrue(side.endswith(r15.observed().returned_data))
        self.assertEqual(len(side), 1266)
        t = r15.expectation()
        reply = Reply(t.refs_sha256, t.generation, t.stop_ref, 1, 0, *seen)
        self.check(reconcile_after_exit(self.root, terminal=t, reply=reply,
                                        limit=8365, **inputs()), "MATCHED_SYNTHETIC_ONLY")
        self.check(apply(self.root, total=2**64-1), "OUTPUT_PREFLIGHT_REFUSED")

    def test_existing_four_controlled_outputs(self):
        r = apply(self.root, total=9557 + out.SCRATCH, recovery=False)
        self.check(r, "CONTROLLED_OUTPUT_ONLY")
        self.assertEqual(r["controlled_bytes"], 9557)
        self.check(bp.inspect_closed(self.root, terminal=r15.expectation(), **r15.fixture()),
                   "MATCHED_SYNTHETIC_ONLY")

    def test_peer_mismatch_forbids_data_and_projection(self):
        self.check(apply(self.root, callback=lambda: None), "PEER_FAILED_RETAIN")
        self.assertFalse((self.root/out.SIDE).exists())
        self.assertEqual((bp._evidence(self.root)/"capture.bin").stat().st_size, 0)

    def test_native_poison_no_refund_after_io_error(self):
        # Real synchronous OS rejection: a read-only ordinary empty file.
        p = self.root/"intent"
        p.touch()
        token = out.NativeWriter(lib, BUDGET, 8192, 1266, True)
        try:
            for mode in ("rb", "r+b"):
                with p.open(mode, buffering=0) as fp, self.assertRaises(ValueError):
                    token.write(fp, b"R"*33)
            self.assertEqual(p.read_bytes(), b"")
        finally:
            self.assertFalse(token.finish())

    def test_no_overrun_no_rewind_no_skip(self):
        for i, (name, existing, n) in enumerate(
                [("intent",b"",34),("intent",b"x",33),("opened",b"",33)]):
            d = self.root/str(i)
            d.mkdir()
            p = d/name
            p.write_bytes(existing)
            token = out.NativeWriter(lib, 2**64-1, 8192, 1266, True)
            try:
                with p.open("r+b", buffering=0) as fp, self.assertRaises(ValueError):
                    token.write(fp, b"R"*n)
                self.assertEqual(p.read_bytes(), existing)
            finally:
                self.assertFalse(token.finish())

    def test_late_clock_drift_omits_peer_export(self):
        active = inputs()["current"]()
        states = iter([active]*4 + [active._replace(now=active.now-1)])
        self.check(apply(self.root, current=states.__next__), "OUTPUT_INCOMPLETE_RETAIN")
        self.assertTrue((bp._evidence(self.root)/"terminal").exists())
        self.assertFalse((self.root/out.SIDE).exists())
        self.check(apply(self.root), "OUTPUT_PREFLIGHT_REFUSED")

    def test_malformed_or_competing_context(self):
        f = inputs()
        for changes in ({"index":f["index"][::-1]}, {"proof": f["proof"]._replace(
                signature_rs=b"x"*64)}):
            self.check(apply(self.root, **changes), "PREFLIGHT_REFUSED")
        self.assertEqual(list(self.root.iterdir()), [])


def build():
    with TemporaryDirectory(prefix="q02-output-build-") as wd:
        src = "q02_output_r16.cpp"
        shutil.copyfile(HERE.with_name(src), Path(wd)/src)
        steps = [
            ["cl.exe","/nologo","/std:c++17","/EHsc","/W4","/WX","/MD","/c",
             "/D_WIN32_WINNT=0x0A00",src],
            ["link.exe","/nologo","/DLL","/incremental:no","/MACHINE:X64",
             "/OUT:"+IMAGE,"q02_output_r16.obj","kernel32.lib"]
        ] if WIN else [["g++","-std=c++17","-Wall","-Wextra","-Werror",
                        "-shared","-fPIC",src,"-o",IMAGE]]
        for cmd in steps:
            subprocess.run(cmd, check=True, cwd=wd, timeout=60, stdout=sys.stderr)
        subprocess.run([sys.executable,"-I","-B","-S",str(HERE),"test"], cwd=wd,
                       check=True, timeout=90)


if __name__ == "__main__":
    if len(sys.argv)==1:
        build()
    else:
        lib = out.configure(c.PyDLL(str(Path.cwd()/IMAGE)))
        if sys.argv[1:] == ["test"]:
            suite = unittest.main(argv=[str(HERE)], exit=False).result
            if not suite.wasSuccessful() or suite.skipped:
                raise SystemExit(1)
            print(json.dumps(dict(passed=suite.testsRun, synthetic=True, accepted=False,
                                  status="HOLD_NOT_ARMABLE", native_bound_proven=False,
                                  etw_started=False, native_sink="Win32" if WIN else "POSIX",
                                  controlled_bytes=9631, scratch_ceiling=out.SCRATCH,
                                  image_sha256=sha256(Path(IMAGE).read_bytes()).hexdigest())))
        elif len(sys.argv) == 3 and sys.argv[1] == "worker":
            worker(Path(sys.argv[2]))
        else:
            raise SystemExit(2)
