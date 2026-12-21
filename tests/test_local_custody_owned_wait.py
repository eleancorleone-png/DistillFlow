"""Real subprocess waits; all wire data and the Job count input are synthetic."""
import subprocess
import sys
import unittest

from distillflow.local_custody_owned_wait import seal_after_owned_wait
import test_local_custody_reopen as reopen


class OwnedWait(unittest.TestCase):
    def test_wait_keeps_full_reply_with_nonzero_exit_distinct_from_clean(self):
        fixture = reopen.CustodyReopenTests()
        fixture.setUp()
        for responder_exit in (0,23):
            with self.subTest(responder_exit=responder_exit):
                children = []
                try:
                    for data,code in ((fixture.request,0),(fixture.response,responder_exit)):
                        children.append(subprocess.Popen(
                            [sys.executable,"-I","-B","-S","-c",
                             "import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]));sys.exit(int(sys.argv[2]))",
                             data.hex(),str(code)],stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL))
                    request,response = [child.stdout.read(16386) for child in children]
                    self.assertEqual((request,response),(fixture.request,fixture.response))
                    status, raw = seal_after_owned_wait(reserve=fixture.reserve,request=request,
                        response=response,counted_bytes=len(response),drained_to_eof=True,
                        sender=children[0],responder=children[1],active_job_members=lambda:0,
                        forced_cleanup_started=False,timeout=5)
                    self.assertEqual((children[0].returncode,children[1].returncode),(0,responder_exit))
                    self.assertEqual(seal_after_owned_wait(reserve=fixture.reserve,request=request,
                        response=response,counted_bytes=len(response),drained_to_eof=True,
                        sender=children[0],responder=children[1],forced_cleanup_started=True,
                        active_job_members=lambda:self.fail("must not query after forced cleanup"),
                        timeout=5), ("UNKNOWN",None))
                    if responder_exit:
                        self.assertEqual((status,raw),("UNKNOWN",None))
                    else:
                        self.assertEqual((status,raw),("LOCAL_SEALED_CLEAN",fixture.raw))
                finally:
                    for child in children:
                        if child.poll() is None:
                            child.kill()
                        child.wait(timeout=5)
                        child.stdout.close()

    def test_wait_requires_both_direct_children(self):
        self.assertEqual(seal_after_owned_wait(reserve={},request=b"",response=b"",
            counted_bytes=0,drained_to_eof=True,sender=None,responder=None,
            active_job_members=lambda:self.fail("must not query a Job without processes"),
            forced_cleanup_started=False,timeout=5),
            ("UNKNOWN",None))


if __name__ == "__main__":
    unittest.main()
