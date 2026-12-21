"""A caller-armed, no-retry adapter for one independently verified envelope.

The fixed workflow, not this module, attests jobs, authorizes the attempt,
supplies AWS identities, and verifies the held native evidence.
"""
import base64
import hashlib

import relay


class Hold(RuntimeError):
    """A sanitized reason. Network failure does not imply no side effect."""


def need(ok, reason):
    if not ok:
        raise Hold(reason)


def checksum(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")


def target_for(scope, bucket, account, expected_target):
    need(relay.fmt("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket)
         and relay.fmt("[0-9]{12}", account), "HOLD_TARGET")
    need(expected_target == relay.digest(relay.canonical(
         dict(region="ap-southeast-2", bucket=bucket, account=account))), "HOLD_TARGET")
    need(type(scope) is dict and set(scope) == {"source","run","occurrence","key","size","sha256"}
         and relay.fmt("[a-f0-9]{40}", scope["source"])
         and relay.fmt("[1-9][0-9]{0,19}", scope["run"])
         and relay.fmt("[a-f0-9]{32,64}", scope["occurrence"])
         and scope["key"] == f"synthetic/{scope['run']}.json"
         and type(scope["size"]) is int and 0 < scope["size"] <= 65536
         and relay.fmt("[0-9a-f]{64}", scope["sha256"]), "HOLD_SCOPE")
    return dict(Bucket=bucket, ExpectedBucketOwner=account, Key=scope["key"])


def observed_ok(response):
    return (response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 200
            and response.get("ResponseMetadata", {}).get("RetryAttempts") == 0
            and response.get("ServerSideEncryption") == "AES256")


class Trial:
    def __init__(self, claim):
        self._claim = claim
        self._used = False

    def _consume(self, scope, operation):
        need(not self._used, "HOLD_USED")
        self._used = True
        # Owner's caller must implement a durable exclusive claim before any
        # operation. An in-process guard is deliberately not sufficient alone.
        need(self._claim(scope, operation) is True, "HOLD_CLAIM")

    def write(self, make_writer, *, scope, bucket, account, target_pin, reader_proof,
              verify_ready, sealed, verify_native, make_packet):
        target = target_for(scope, bucket, account, target_pin)
        need(verify_ready(reader_proof, scope) is True, "HOLD_READER_READY")
        need(type(sealed) is bytes and len(sealed) == scope["size"]
             and relay.digest(sealed) == scope["sha256"], "HOLD_SEALED")
        need(verify_native(sealed, scope) is True, "HOLD_NATIVE_EVIDENCE")
        self._consume(scope, "WRITE")
        writer = make_writer(bucket, account, scope["key"])
        md = checksum(sealed)
        try:
            result = writer.put_object(**target, Body=sealed, IfNoneMatch="*",
                                       ServerSideEncryption="AES256", ChecksumSHA256=md)
            version = result["VersionId"]
            need(observed_ok(result) and result["ChecksumSHA256"] == md
                 and relay.fmt("[A-Za-z0-9._~+/=-]{1,1024}", version)
                 and version != "null", "UNKNOWN_REPLY")
            pins = dict(scope, version_sha256=relay.digest(version.encode("ascii")))
            record = dict(pins, schema="DF188-EXACT-1", version=version)
            relay.validate(record, **pins)
            cipher = make_packet(record, **pins)
            need(relay.fmt("[A-Za-z0-9_=-]{1,10924}", cipher), "UNKNOWN_PACKET")
            return cipher, pins["version_sha256"]
        except Exception:
            raise Hold("UNKNOWN_AFTER_PUT_NO_RETRY") from None

    def read(self, make_reader, *, scope, bucket, account, target_pin, version_digest,
             ciphertext, decrypt, verify_native):
        target = target_for(scope, bucket, account, target_pin)
        pins = dict(scope, version_sha256=version_digest)
        try:
            version = relay.validate(decrypt(ciphertext, **pins), **pins)
        except Exception:
            raise Hold("HOLD_PACKET_NO_GET") from None
        self._consume(scope, "READ")
        # Factory is Reader-only and must downscope to this exact key AND version.
        reader = make_reader(bucket, account, scope["key"], version)
        try:
            result = reader.get_object(**target, VersionId=version, ChecksumMode="ENABLED")
            stream = result["Body"]
            try:
                need(observed_ok(result) and result["VersionId"] == version
                     and result["ContentLength"] == scope["size"], "UNKNOWN_REPLY")
                data = stream.read(scope["size"] + 1)
                need(type(data) is bytes and len(data) == scope["size"]
                     and relay.digest(data) == scope["sha256"]
                     and result["ChecksumSHA256"] == checksum(data), "UNKNOWN_CONTENT")
                need(verify_native(data, scope) is True, "UNKNOWN_EVIDENCE")
            finally:
                stream.close()
        except Exception:
            raise Hold("UNKNOWN_AFTER_GET_NO_RETRY") from None
        return True
