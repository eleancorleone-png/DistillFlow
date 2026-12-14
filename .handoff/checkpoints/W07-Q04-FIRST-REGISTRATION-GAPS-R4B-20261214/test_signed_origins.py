"""Public known-answer tests; no private keys, real issuer, signing or deployment."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_persistent_readback as previous
import signed_origins as api
from nc05_release import canonical
from storage import Store

RAW = (HERE / "public_origin_vectors.json").read_bytes().replace(b"\r\n", b"\n")
if sha256(RAW).hexdigest() != "848b6484910db98fbf8f47b8c7f3c3e36c8f595ac04ec59b07881e47ecac9eb0":
    raise RuntimeError("unexpected public fixture")
KAT = json.loads(RAW)
KEYS = tuple(bytes.fromhex(KAT["keys"][r]) for r in api.ROLES)
CONFIRM = sha256(b"synthetic confirmation challenge").hexdigest()
MATCH = "HOLD_SYNTHETIC_SIGNED_INPUTS_ONLY"


def fixture_node():
    # Test-host runtime only. Deployment must supply its own admission pin.
    exe = "node.exe" if sys.platform == "win32" else "node"
    for directory in os.get_exec_path():
        path = Path(directory) / exe
        if path.is_absolute() and path.is_file() and os.access(path,os.X_OK):
            return path.resolve(strict=True)
    raise RuntimeError("Node required")


NODE = fixture_node()
TRUST = api.Trust(*KEYS, CONFIRM, NODE, sha256(NODE.read_bytes()).hexdigest())


class Clock:
    def __init__(self, ref):
        self.ref = ref
        self.samples = []

    def sample(self):
        self.samples.append(5)
        return self.ref, self.samples[-1]


def pair(data, head, role, clock_id, last="confirm"):
    cut = data["current"]
    pub = bytes.fromhex(KAT["keys"][role])
    proofs = []
    for case in ("before",last):
        first = case == "before"
        payload = {
            "history": json.loads(head),
            "authority": dict(registration="REGISTERED_REFERENCE_ONLY",
                              authorization="UNREVOKED_REFERENCE_ONLY"),
            "revocation": dict(issuer=data["pins"].issuer.hex(), revoked=case=="revoked",
                               generation=data["pins"].generation+int(case=="wrong_generation")),
        }[role]
        body = canonical(["DF6/W07/Q04/synthetic-origin/v1",role,"before" if first else "confirm",
                          sha256(pub).hexdigest(),cut.challenge if first else CONFIRM,
                          None if first else sha256(proofs[0]).hexdigest(),
                          [cut.context,cut.challenge,cut.authority_head,cut.revocation_head],
                          clock_id,4 if first else 5,payload])
        proofs.append(bytes.fromhex(KAT["signatures"][role][case]) + body)
    return proofs


def persist(root, role, proofs):
    store = Store.create(root / role)
    digests = tuple(sha256(raw).hexdigest() for raw in proofs)
    for digest, raw in zip(digests,proofs):
        store.put(raw,digest,len(raw))
    st = store.file.stat()
    cp = store.checkpoint()
    pin = api.r8.Archive(Store(root / role),st.st_dev,st.st_ino,cp["store"],cp["generation"],cp["head"])
    return api.Origin(pin,*digests)


def fixture(*, last="confirm", damage=None):
    scratch = tempfile.TemporaryDirectory()
    try:
        root = Path(scratch.name).resolve()
        data = previous.reopen(root, previous.provision(root))
        head = data.pop("history").start
        data.pop("authority")
        data.pop("revocation")
        clock_id = dict(zip(api.r8.join.ready.FIELDS,data["readiness"]))["clock"]
        rows = []
        for role in api.ROLES:
            proofs = pair(data,head,role,clock_id,last if role=="revocation" else "confirm")
            if damage == role:
                raw = proofs[1]
                proofs[1] = bytes([raw[0]^1])+raw[1:]
            rows.append(persist(root,role,proofs))
        return scratch, dict(data, trust=TRUST, origins=tuple(rows), clock=Clock(clock_id))
    except BaseException:
        scratch.cleanup()
        raise


class Signed(unittest.TestCase):
    def sample(self, **kwargs):
        scratch, data = fixture(**kwargs)
        self.addCleanup(scratch.cleanup)
        return data

    def check(self, data, reason):
        with patch.object(Store,"put") as put,patch.object(api.r8.join.issuer,"consume") as consume:
            result = api.compare(**data)
            self.assertEqual(result,api.r8.prior._hold(reason))
            put.assert_not_called()
            consume.assert_not_called()

    def test_six_distinct_detached_signatures_cross_all_eight_archives(self):
        data = self.sample()
        with patch.object(api,"_verify",wraps=api._verify) as verify:
            self.check(data,MATCH)
        self.assertEqual(verify.call_count,6)
        self.assertEqual(len(data["clock"].samples),6)

    def test_damaged_confirm_signature_even_with_local_cas_repinned(self):
        for role in api.ROLES:
            with self.subTest(role=role):
                data = self.sample(damage=role)
                self.check(data,"HOLD_ARCHIVE_OR_SOURCE" if role=="history" else "HOLD_READ_PORT")

    def test_independent_keys_and_node_runtime_are_not_archive_inputs(self):
        data = self.sample()
        for changed, reason in ((dict(history=TRUST.authority),"HOLD_SIGNED_ORIGIN"),
                                (dict(authority=TRUST.revocation,revocation=TRUST.authority),"HOLD_READ_PORT"),
                                (dict(node_sha256="f"*64),"HOLD_ARCHIVE_OR_SOURCE")):
            self.check(dict(data,trust=replace(TRUST,**changed)),reason)

    def test_validly_signed_revocation_or_other_generation_remains_held(self):
        for case in ("revoked","wrong_generation"):
            with self.subTest(case=case):
                data = self.sample(last=case)
                self.check(data,"HOLD_READ_PORT")
                self.assertEqual(len(data["clock"].samples),5)

    def test_swapped_phase_or_new_challenge_does_not_match(self):
        data = self.sample()
        first, *other = data["origins"]
        swapped = replace(first,before=first.confirm,confirm=first.before)
        self.check(dict(data,origins=(swapped,*other)),"HOLD_ARCHIVE_OR_SOURCE")
        self.check(dict(data,trust=replace(TRUST,confirm_challenge="e"*64)),"HOLD_READ_PORT")
        self.check(dict(data,trust=replace(TRUST,confirm_challenge=data["current"].challenge)),
                   "HOLD_SIGNED_ORIGIN")

    def test_unrelated_clock_expiry_or_rollback_fails_closed(self):
        for clock_id,ticks,reason in (("x",[5],"HOLD_ARCHIVE_OR_SOURCE"),
                                      (None,[8],"HOLD_ARCHIVE_OR_SOURCE"),
                                      (None,[6,5],"HOLD_READ_PORT")):
            data = self.sample()
            clock = data["clock"]
            clock.sample = lambda:(clock_id or clock.ref,ticks.pop(0))
            self.check(data,reason)
            self.assertEqual(ticks,[])

    def test_superseded_authority_between_reads_is_not_locked_or_hidden(self):
        data = self.sample()
        store = data["origins"][1].archive.store
        clock = data["clock"]
        read = clock.sample
        changed = []
        def sample():
            answer = read()
            if len(clock.samples) == 3:
                raw = b"synthetic-next-generation"
                changed.append(store.put(raw,sha256(raw).hexdigest(),len(raw))["inserted"])
            return answer
        clock.sample = sample
        self.assertEqual(api.compare(**data),api.r8.prior._hold("HOLD_READ_PORT"))
        self.assertEqual(changed,[True])
        self.assertEqual(len(clock.samples),3)

    def test_single_record_then_independently_pinned_append(self):
        data = self.sample()
        root = data["archive"].store.root.parent
        observations = []
        class Later:
            def __init__(self, key):
                self.key = key

            def read(self):
                observations.append(self.key)
                return self.pin

        delayed = []
        for role in api.ROLES:
            # These are public pre-signed vectors. The simulated external
            # producer appends only after all three first reads have finished.
            proofs = pair(data, previous.r7.fixture()["projections"]["latest_head"],
                          role, data["clock"].ref)
            first = persist(root, "channel-"+role, proofs[:1])
            delayed.append(replace(first,later=Later(role)))
        data["origins"] = tuple(delayed)
        class LateChallenge:
            def read(self):
                observations.append(len(data["clock"].samples))
                for role, origin in zip(api.ROLES, delayed):
                    second = pair(data, previous.r7.fixture()["projections"]["latest_head"],
                                  role, data["clock"].ref)[1]
                    digest = sha256(second).hexdigest()
                    channel = origin.archive.store
                    channel.put(second,digest,len(second))
                    cp = channel.checkpoint()
                    origin.later.pin = (replace(origin.archive,generation=cp["generation"],head=cp["head"]),digest)
                return CONFIRM

        data["trust"] = replace(TRUST, confirm_challenge=LateChallenge())
        self.assertEqual(api.compare(**data),api.r8.prior._hold(MATCH))
        self.assertEqual(observations,[3,"authority","revocation","history"])

    def test_unknown_does_not_read_or_run_verifier(self):
        data = self.sample()
        data["expected"] = replace(data["expected"],history_state="UNKNOWN")
        with patch.object(api,"_runtime") as runtime, patch.object(Store,"_db") as db:
            self.check(data,"HOLD_ORIGINAL_READBACK_ONLY")
            db.assert_not_called()
            runtime.assert_not_called()


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or not result.testsRun or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, scope="synthetic_only", history="UNKNOWN",
                          decision="HOLD", registered=False, accepted=False, retry=False,
                          ed25519_verified=True)))
