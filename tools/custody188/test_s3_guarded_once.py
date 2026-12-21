"""Synthetic injected storage. No AWS credentials, SDK or network."""
import io
import unittest

import relay
from s3_guarded_once import Hold, Trial, checksum

DATA = b"synthetic proof body"
CONTEXT = dict(source="a"*40, run="1234", occurrence="b"*32,
               key="synthetic/1234.json", size=len(DATA), sha256=relay.digest(DATA))
VERSION = "Specific-synthetic-version"
VHASH = relay.digest(VERSION.encode())
BUCKET = "synthetic-bucket"
ACCOUNT = "000000000000"
TARGET = relay.digest(relay.canonical(dict(region="ap-southeast-2",bucket=BUCKET,account=ACCOUNT)))
CONFIG = dict(bucket=BUCKET,account=ACCOUNT,target_pin=TARGET)
META = dict(HTTPStatusCode=200,RetryAttempts=0)
RECORD = dict(CONTEXT,version_sha256=VHASH,schema="DF188-EXACT-1",version=VERSION)


def valid(data, scope):
    return data == DATA and scope == CONTEXT


class FakeCloud:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []
        self.stream = io.BytesIO(DATA)

    def put_object(self, **request):
        self.calls.append(("put", request))
        if self.fail:
            raise TimeoutError("synthetic raw diagnostic must not escape")
        return dict(VersionId=VERSION, ResponseMetadata=META,
                    ServerSideEncryption="AES256", ChecksumSHA256=checksum(DATA))

    def get_object(self, **request):
        self.calls.append(("get", request))
        return dict(VersionId=VERSION, ResponseMetadata=META, ContentLength=len(DATA),
                    ServerSideEncryption="AES256", ChecksumSHA256=checksum(DATA), Body=self.stream)


class Scoped(unittest.TestCase):
    def setUp(self):
        self.cloud = FakeCloud()
        self.gates = []

    def claim(self, scope, verb):
        self.gates.append((scope, verb))
        return True

    def writer(self, *args):
        self.assertEqual(args, (BUCKET, ACCOUNT, CONTEXT["key"]))
        return self.cloud

    def reader(self, *args):
        self.assertEqual(args, (BUCKET, ACCOUNT, CONTEXT["key"], VERSION))
        return self.cloud

    def write(self, trial, *, ready=True, native=valid, target_config=CONFIG):
        return trial.write(self.writer, scope=CONTEXT, **target_config, sealed=DATA,
            reader_proof="synthetic", verify_ready=lambda proof, scope: ready,
            verify_native=native, make_packet=lambda record, **pins: "Zml4dHVyZQ==")

    def read(self, trial, record=RECORD):
        return trial.read(self.reader, scope=CONTEXT, **CONFIG,
            version_digest=VHASH, ciphertext="Zml4dHVyZQ==",
            decrypt=lambda wire, **pins: record, verify_native=valid)

    def test_two_roles_one_write_and_one_exact_read(self):
        self.assertEqual(self.write(Trial(self.claim)), ("Zml4dHVyZQ==", VHASH))
        self.assertTrue(self.read(Trial(self.claim)))
        self.assertEqual([x[0] for x in self.cloud.calls], ["put","get"])
        sent, read = [x[1] for x in self.cloud.calls]
        self.assertEqual(sent["IfNoneMatch"], "*")
        self.assertEqual(read["VersionId"], VERSION)
        self.assertTrue(self.cloud.stream.closed)
        self.assertEqual(self.gates, [(CONTEXT,"WRITE"),(CONTEXT,"READ")])

    def test_ready_and_native_guard_run_before_claim_or_client(self):
        trial = Trial(self.claim)
        with self.assertRaisesRegex(Hold, "^HOLD_READER_READY$"):
            self.write(trial, ready=False)
        with self.assertRaisesRegex(Hold, "^HOLD_NATIVE_EVIDENCE$"):
            self.write(trial, native=lambda *a: False)
        self.assertEqual((self.gates,self.cloud.calls), ([],[]))

    def test_other_bucket_refused_before_claim_or_client(self):
        with self.assertRaisesRegex(Hold, "^HOLD_TARGET$"):
            self.write(Trial(self.claim), target_config=dict(CONFIG,bucket="different-bucket"))
        self.assertEqual((self.gates,self.cloud.calls), ([],[]))

    def test_wrong_version_refused_before_factory_and_reader(self):
        with self.assertRaisesRegex(Hold,"^HOLD_PACKET_NO_GET$"):
            self.read(Trial(self.claim), dict(RECORD,version="different"))
        self.assertEqual((self.gates,self.cloud.calls), ([],[]))

    def test_uncertain_put_is_redacted_and_burns_attempt(self):
        self.cloud.fail = True
        trial = Trial(self.claim)
        with self.assertRaisesRegex(Hold, "^UNKNOWN_AFTER_PUT_NO_RETRY$"):
            self.write(trial)
        with self.assertRaisesRegex(Hold, "^HOLD_USED$"):
            self.write(trial)
        self.assertEqual(len(self.cloud.calls),1)


if __name__ == "__main__":
    unittest.main()
