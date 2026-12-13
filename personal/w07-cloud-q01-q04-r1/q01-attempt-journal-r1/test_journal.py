"""Run via python3 -B -S test_journal.py. New temporary files; no network."""
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import journal as j

CTX = mp.get_context('spawn')
CASES = []


def ack_for(packet):
    return ('DFQ01R2-ACK:' + sha256(packet).hexdigest()).encode('ascii')


def worker(path, nonce, packet, mode, barrier=None):
    if barrier:
        barrier.wait(timeout=15)
    try:
        grant = j.claim(path, nonce, packet)
    except j.Hold as exc:
        if str(exc) not in ('transition_denied:CLAIMED', 'transition_denied:ACKED'):
            raise
        raise SystemExit(17)
    if grant != 'ONE_FIXTURE_WRITE':
        raise RuntimeError('not granted')
    if mode == 'claimed':
        os._exit(21)
    # Each fixture effect is a distinct file, so a second grant cannot be hidden.
    with (path.parent / ('fixture-' + str(os.getpid()))).open('xb') as f:
        f.write(packet)
        f.flush()
        os.fsync(f.fileno())
    if mode == 'unknown':
        os._exit(22)
    ack = ack_for(packet)
    with (path.parent / 'observed').open('xb') as f:
        f.write(ack)
        f.flush()
        os.fsync(f.fileno())
    if mode == 'observed':
        os._exit(23)
    j.record_observation(path, nonce, packet, ack, clean_eof=True)
    if mode == 'terminal':
        os._exit(24)


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'attempt.db'
        self.nonce, self.packet = j.initialize(self.path)
        self.args = self.path, self.nonce, self.packet

    def run_workers(self, mode, n=1):
        barrier = CTX.Barrier(n) if n > 1 else None
        ps = [CTX.Process(target=worker, args=(*self.args, mode, barrier)) for _ in range(n)]
        try:
            for p in ps:
                p.start()
            for p in ps:
                p.join(20)
                self.assertFalse(p.is_alive())
            return sorted(p.exitcode for p in ps)
        finally:
            for p in ps:
                if p.is_alive():
                    p.terminate()
                    p.join(5)

    def check(self, effects, state):
        files = list(self.path.parent.glob('fixture-*'))
        self.assertEqual([f.read_bytes() for f in files], [self.packet] * effects)
        raw = ack_for(self.packet) if state == 'ACKED' else None
        self.assertEqual(j.readback(*self.args), (state, raw))
        if raw:
            self.assertEqual(raw, (self.path.parent / 'observed').read_bytes())
        CASES.append(dict(case=self._testMethodName, state=state, file_effects=effects,
                          frame_sha256=sha256(self.packet).hexdigest(),
                          raw_ack_hex=raw.hex() if raw else None, attempt=self.nonce))

    def test_concurrent_claims(self):
        self.assertEqual(self.run_workers('normal', 4), [0, 17, 17, 17])
        self.check(1, 'ACKED')

    def test_crash_after_claim(self):
        self.assertEqual(self.run_workers('claimed'), [21])
        self.assertEqual(self.run_workers('normal'), [17])
        self.check(0, 'CLAIMED')

    def test_unknown_after_effect(self):
        self.assertEqual(self.run_workers('unknown'), [22])
        self.assertEqual(self.run_workers('normal'), [17])
        self.check(1, 'CLAIMED')

    def test_exact_reconciliation(self):
        self.assertEqual(self.run_workers('observed'), [23])
        self.assertEqual(j.readback(*self.args), ('CLAIMED', None))
        raw = (self.path.parent / 'observed').read_bytes()
        for bad in (raw[:-1], raw + b'\n', raw.upper(), b'OK', bytearray(raw),
                    ack_for(j.r2_frame('0' * 32))):
            with self.assertRaises(j.Hold):
                j.record_observation(*self.args, bad, clean_eof=True)
        for absent in (1, None, False):
            with self.assertRaises(j.Hold):
                j.record_observation(*self.args, raw, clean_eof=absent)
        j.record_observation(*self.args, raw, clean_eof=True)
        with self.assertRaises(j.Hold):
            j.record_observation(*self.args, raw, clean_eof=True)
        self.assertEqual(self.run_workers('normal'), [17])
        self.check(1, 'ACKED')

    def test_lost_terminal_return(self):
        self.assertEqual(self.run_workers('terminal'), [24])
        self.assertEqual(self.run_workers('normal'), [17])
        self.check(1, 'ACKED')

    def test_ambiguous_claim_readback(self):
        with patch.object(j, 'readback', side_effect=OSError('injected readback loss')):
            with self.assertRaises(OSError):
                j.claim(*self.args)
        self.assertEqual(self.run_workers('normal'), [17])
        self.check(0, 'CLAIMED')

    def test_conflicts_no_claim(self):
        with self.assertRaises(FileExistsError):
            j.initialize(self.path)
        with self.assertRaises(j.Hold):
            j.record_observation(*self.args, ack_for(self.packet), clean_eof=True)
        for packet in (self.packet[:-1], self.packet + b'x', bytearray(self.packet)):
            with self.assertRaises(j.Hold):
                j.claim(self.path, self.nonce, packet)
        with self.assertRaises(j.Hold):
            j.claim(self.path, '0'*32, j.r2_frame('0'*32))
        ghost = self.path.parent / 'missing'
        with self.assertRaises(sqlite3.OperationalError):
            j.claim(ghost, self.nonce, self.packet)
        self.assertFalse(ghost.exists())
        self.check(0, 'PREPARED')

    def test_success_and_duplicate(self):
        self.assertEqual(self.run_workers('normal'), [0])
        self.assertEqual(self.run_workers('normal'), [17])
        self.check(1, 'ACKED')


if __name__ == '__main__':
    result = unittest.main(exit=False).result
    ok = result.wasSuccessful() and result.testsRun == len(CASES) == 8
    print(json.dumps(dict(task='DF-Q01-ATTEMPT-JOURNAL-R1', platform=platform.system(),
        python=platform.python_version(), sqlite=sqlite3.sqlite_version, passed=ok,
        tests=result.testsRun, case_results=CASES, protocol='DFQ01R2',
        body_sha256=j.BODY_SHA, synthetic_effect='isolated_temporary_file_only',
        workflow_dispatch=False, network_sends=0, Windows_execution=False,
        replayed_historical_attempts=0, protected_custody=False, provider=False,
        actual_independence=False, personal_acceptance=False, formal_acceptance=False),
        indent=2, sort_keys=True))
    raise SystemExit(0 if ok else 1)
