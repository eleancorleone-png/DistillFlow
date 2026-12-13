"""Offline synthetic metadata only: python -B -m unittest -v test_nc05_release"""
from hashlib import sha256
import json
import unittest
import nc05_release as gate


def encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("ascii")


def body():
    return dict(gate.FIXED, source_commit="a"*40, loader_closure_digest="b"*64,
                policy_digest="c"*64, release_artifacts=[
                    dict(role=r, size=100, arch="amd64", sha256=h*64)
                    for r, h in zip(("controller", "helper", "observer"), "def")])


def envelope(c):
    return {"candidate": c, "review": {"candidate_sha256": sha256(encode(c)).hexdigest(),
                                       "review_digest": "1"*64}}


class TestRelease(unittest.TestCase):
    def check(self, data, valid=False):
        result = gate.select(data)
        self.assertEqual((result["authority"], result["status"], result["eligible"],
                          result["verification"]), ("NONE", "HOLD_NO_EFFECT", False, "unverified"))
        self.assertEqual(result["descriptor"], "shape_only" if valid else "rejected")
        if not valid:
            self.assertIsNone(result["candidate_sha256"])
            self.assertIsNone(result["envelope_sha256"])
        return result

    def test_ordinary(self):
        c = body()
        env = envelope(c)
        ok = self.check(encode(env), True)
        self.assertEqual(ok["candidate_sha256"], sha256(encode(c)).hexdigest())
        self.assertEqual(ok["envelope_sha256"], sha256(encode(env)).hexdigest())
        self.assertEqual(ok, self.check(json.dumps(env, indent=2).encode(), True))

    def test_review_separation(self):
        env = envelope(body())
        first = self.check(encode(env), True)
        env["review"]["review_digest"] = "2"*64
        second = self.check(encode(env), True)
        self.assertNotEqual(first["envelope_sha256"], second["envelope_sha256"])
        self.assertEqual(first["candidate_sha256"], second["candidate_sha256"])
        env["candidate"]["source_commit"] = "e"*40
        self.check(encode(env))

    def test_reject(self):
        count = 0
        def reject(data):
            nonlocal count
            with self.subTest(case=count):
                self.check(data)
            count += 1

        raw = encode(envelope(body()))
        for data in (b"", b"\xff", b"{}", b"null", b"[]", raw + raw,
                     b"["*1500 + b"]"*1500, raw + b" " * gate.LIMIT, envelope(body())):
            reject(data)
        for key in ("candidate", "operation", "role", "review_digest"):
            prefix = ('"' + key + '":').encode()
            reject(raw.replace(prefix, prefix + b"null," + prefix, 1))
        reject(raw.replace(b'"role":', b'"r\\u006fle":null,"role":', 1))
        for key in body():
            c = body()
            del c[key]
            reject(encode(envelope(c)))
        for key, bad in [("profile_sha256", "f"*64), ("schedule_digest", "b"*64),
                         ("source_commit", "0"*40), ("source_commit", "A"*40),
                         ("operation", "V3"), ("compile", 0), ("compile", True),
                         ("install", True), ("retry", False), ("retry", 1),
                         ("authority", "APPROVED"), ("policy_digest", "not-a-digest"),
                         ("loader_closure_digest", None), ("schema", "v2")]:
            c = body()
            c[key] = bad
            reject(encode(envelope(c)))
        for key in ("path", "argv", "callback", "unknown", "authority_override"):
            for scope in ("candidate", "review", "root", "artifact"):
                env = envelope(body())
                target = {"candidate": env["candidate"], "review": env["review"],
                          "root": env, "artifact": env["candidate"]["release_artifacts"][1]}[scope]
                target[key] = "forbidden"
                if scope in ("candidate", "artifact"):
                    env = envelope(env["candidate"])
                reject(encode(env))
        for key, value in [("size", True), ("size", -1), ("size", 0), ("size", 2**53),
                           ("size", 1.0), ("size", float("nan")), ("arch", "arm64"),
                           ("sha256", "f"*64), ("sha256", 1), ("role", "observer")]:
            c = body()
            c["release_artifacts"][0][key] = value
            reject(encode(envelope(c)))
        for artifact_list in ([], list(reversed(body()["release_artifacts"])), None):
            reject(encode(envelope(dict(body(), release_artifacts=artifact_list))))
        print("negative_descriptors_checked", count)


if __name__ == "__main__":
    unittest.main()
