"""Optional Linux-only rerun with existing synthetic, deterministic Ed25519 keys."""
import sys
import unittest
from test_file_original_custody import OriginalCustody
from test_readback_handoff_r1 import signing_fixture

if __name__ == "__main__":
    if sys.platform != "linux":
        raise SystemExit("Linux libsodium fixture only")
    class SignedOrdinaryFile(OriginalCustody):
        ports = staticmethod(signing_fixture)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(SignedOrdinaryFile)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun == 0:
        raise SystemExit(1)
