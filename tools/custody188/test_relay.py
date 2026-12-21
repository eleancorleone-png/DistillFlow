"""Synthetic interoperability smoke test, no real storage or keys."""
import base64
from pathlib import Path
import subprocess
import sys
import unittest

import relay
import reader_ready

AGE, KEYGEN = map(Path, sys.argv[1:3])
sys.argv[1:3] = []


def identity():
    p = subprocess.run([str(KEYGEN), "-pq=true"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=10, check=True)
    key, = [line for line in p.stdout.decode("ascii").splitlines()
            if line.startswith("AGE-SECRET-KEY-")]
    q = subprocess.run([str(KEYGEN), "-y"], input=(key + "\n").encode("ascii"),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=True)
    return key, q.stdout.decode("ascii").strip()


class RelayInterop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.identity, cls.recipient = identity()
        cls.other, _ = identity()
        version = "Synthetic-version.+0123="
        cls.context = dict(source="a"*40, run="1234", occurrence="b"*32,
                           key="synthetic/1234.json", size=123, sha256="f"*64,
                           version_sha256=relay.digest(version.encode("ascii")))
        cls.record = dict(cls.context, schema="DF188-EXACT-1", version=version)

    def test_round_trip_and_no_plaintext(self):
        packet = relay.wrap(AGE, self.recipient, self.record, **self.context)
        raw = base64.urlsafe_b64decode(packet)
        self.assertNotIn(self.record["version"].encode(), raw)
        self.assertNotIn(self.record["key"].encode(), raw)
        self.assertEqual(relay.unwrap(AGE, self.identity, packet, **self.context), self.record)

    def test_unrelated_key_is_refused(self):
        packet = relay.wrap(AGE, self.recipient, self.record, **self.context)
        with self.assertRaises(relay.Hold):
            relay.unwrap(AGE, self.other, packet, **self.context)

    def test_valid_receipt_cannot_cross_occurrences(self):
        packet = relay.wrap(AGE, self.recipient, self.record, **self.context)
        for key, value in dict(source="0"*40, run="1235", occurrence="a"*32,
                               version_sha256="a"*64, sha256="e"*64, size=124).items():
            context = dict(self.context, **{key: value})
            with self.subTest(field=key), self.assertRaises(relay.Hold):
                relay.unwrap(AGE, self.identity, packet, **context)

    def test_placeholder_version_is_refused(self):
        version_hash = relay.digest(b"null")
        with self.assertRaises(relay.Hold):
            relay.wrap(AGE, self.recipient, dict(self.record, version="null",
                       version_sha256=version_hash), **dict(self.context, version_sha256=version_hash))

    def test_corrupt_ciphertext_is_refused(self):
        packet = relay.wrap(AGE, self.recipient, self.record, **self.context)
        raw = base64.urlsafe_b64decode(packet)
        broken = base64.urlsafe_b64encode(raw[:-1] + bytes([raw[-1] ^ 1])).decode()
        with self.assertRaises(relay.Hold):
            relay.unwrap(AGE, self.identity, broken, **self.context)

    def test_ready_matches_actual_key_and_run(self):
        options = dict(repo="synthetic", ref="synthetic", source=self.context["source"])
        def check(key, run):
            return reader_ready.self_check(AGE, KEYGEN, self.recipient, key, run=run, **options)
        a = check(self.identity, "1234")
        self.assertEqual(a, check(self.identity, "1234"))
        self.assertNotEqual(a, check(self.identity, "1235"))
        with self.assertRaises(relay.Hold):
            check(self.other, "1234")


if __name__ == "__main__":
    unittest.main(verbosity=1)
