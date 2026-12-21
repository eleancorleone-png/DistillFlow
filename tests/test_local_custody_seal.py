from pathlib import Path
import subprocess
import sys
import unittest

from distillflow.local_custody_seal import seal_observed_exchange
from distillflow.state import digest
import test_local_custody_reopen as reopen


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.f = reopen.CustodyReopenTests()
        self.f.setUp()
        self.terminal = dict(occurrence=self.f.reserve["occurrence"],count=len(self.f.response),
                             drained_to_eof=True,natural_exit=True,job_active_after_exit=0,
                             sender_exit=0,responder_exit=0)

    def seal(self, **fields):
        return seal_observed_exchange(reserve=self.f.reserve,request=self.f.request,
            response=self.f.response,observed_terminal=self.terminal | fields)

    def test_existing_reader_consumes_same_format(self):
        status,raw = self.seal()
        self.assertEqual(status,"LOCAL_SEALED_CLEAN")
        self.assertEqual(raw,self.f.raw)
        self.f.raw = raw
        self.f.pin.update(size=len(raw),sha256=digest(raw))
        self.assertEqual(self.f.verify(),"LOCAL_EXACT_VERSION_MATCH")

    def test_unobserved_or_partial_terminal_never_synthesizes_clean(self):
        for change in (dict(drained_to_eof=False),dict(natural_exit=False),dict(job_active_after_exit=1),
                       dict(count=len(self.f.response)-1),dict(sender_exit=False),dict(occurrence="f"*32)):
            with self.subTest(change=change):
                self.assertEqual(self.seal(**change),("UNKNOWN",None))

    def test_complete_stdout_with_actual_nonzero_process_stays_unknown(self):
        p = subprocess.run([sys.executable,"-I","-B","-S","-c",
                            "import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]));sys.exit(23)",
                            self.f.response.hex()],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                           stdin=subprocess.DEVNULL,cwd=Path(__file__).parent,timeout=5)
        self.assertEqual(p.stdout,self.f.response)
        self.assertEqual(p.returncode,23)
        self.assertEqual(self.seal(count=len(p.stdout),responder_exit=p.returncode),("UNKNOWN",None))


if __name__ == "__main__":
    unittest.main()
