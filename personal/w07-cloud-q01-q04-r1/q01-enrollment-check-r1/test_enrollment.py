"""Run python -B test_enrollment.py. Fresh ephemeral test keys only; no key export."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import cryptography
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
import enrollment as gate


def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.X962,
                                      serialization.PublicFormat.UncompressedPoint)


def h(raw):
    return sha256(raw).digest()


def run():
    private = [ec.generate_private_key(ec.SECP256R1()) for _ in range(4)]
    issuer, ledger, observer, alternate = map(pub, private)
    warrant, enrollment = b"fixture-only:warrant", b"fixture-only:enrollment"
    basis = {k:h(k.encode())[:n] for k,n in gate.WIDTH.items()}
    basis.update(observer_point=observer, warrant_record=h(warrant),
                 enrollment_record=h(enrollment), generation=3, fence=7,
                 until_tick=101, until_qpc=201, open_generation=9,
                 frequency=10_000_000, mode=2, until=110, uses=1)
    prior, before, after = (95,192), (97,196), (100,200)
    challenge = h(b"fixture-only:challenge")
    base = dict(pinned=basis.copy(), observed=basis.copy(), issuer_key=issuer,
                ledger_key=ledger, prior=prior, before=before, after=after,
                warrant=warrant, enrollment=enrollment, status="consumed_here",
                challenge=challenge)

    def sign(inputs):
        # Separate serializer (not the verifier), fixture keys live in this process only.
        order = ("installation lease_id ledger observer db_file custodian reservation "
                 "warrant_record enrollment_record db_path vfs_object slot endpoint "
                 "keyset_id observer_image plan policy observer_sid observer_point "
                 "attempt boot nonce generation fence until_tick until_qpc "
                 "open_generation frequency mode until uses").split()
        def encode(x):
            return x.to_bytes(8, "big") if type(x) is int else x
        fields = b"".join(encode(inputs["observed"][k]) for k in order)
        bind = gate.DOMAIN + issuer + ledger + fields
        window = b"".join(map(encode, inputs["prior"]+inputs["before"]+inputs["after"]))
        algo = ec.ECDSA(hashes.SHA256())
        return dict(inputs,
            registration_sig=private[0].sign(b"registration\0"+bind, algo),
            current_sig=private[1].sign(b"consumed_here\0"+bind+inputs["challenge"]+window, algo))

    tests = {}
    def check(label, args, want=False):
        result = gate.verify(**args)
        ok = result["binding"] == "FIXTURE_SIGNATURES_AND_BINDING_MATCH"
        if ok != want or result["decision"] != "HOLD_NO_LINK" or any(
            result[k] is not False for k in ("authorized","freshness_proven","dispatch","retry")
        ) or label in tests:
            raise RuntimeError((label, result))
        tests[label] = result["binding"]

    ref = sign(base)
    check("positive", ref, True)
    check("equal_samples", sign(dict(base,before=prior)), True)
    for key,value in basis.items():
        changed = (alternate if key == "observer_point" else value+1 if type(value) is int
                   else bytes([value[0]^1])+value[1:])
        check("changed_"+key, dict(ref, observed={**basis,key:changed}))
    for key in ("registration_sig", "current_sig"):
        sig = ref[key]
        check("bitflip_"+key, dict(ref, **{key:sig[:-1]+bytes([sig[-1]^1])}))
    for label, delta in {
        "alias_roles":{"ledger_key":issuer}, "issuer_changed":{"issuer_key":alternate},
        "ledger_changed":{"ledger_key":alternate}, "swap":{"current_sig":ref["registration_sig"]},
        "challenge_changed":{"challenge":h(b"other")}, "wrong_enrollment":{"enrollment":warrant},
        "missing_warrant":{"warrant":None}, "size_cap":{"warrant":b"x"*65537},
        "missing_field":{"observed":{k:v for k,v in basis.items() if k!="slot"}},
        "unknown_field":{"observed":dict(basis,override=True)},
        "same_object":{"observed":ref["pinned"]},
        "wrong_generation_both_inputs":{"observed":dict(basis,generation=4),
                                        "pinned":dict(basis,generation=4)},
        "unsigned_clock_change":{"before":(98,196)} }.items():
        check(label, dict(ref, **delta))
    for state in ("revoked","reserved","unknown","ambiguous"):
        check("status_"+state, dict(ref,status=state))
    for label, pair in (("tick_deadline",(101,200)), ("qpc_deadline",(100,201)),
                        ("tick_rollback",(96,199)), ("qpc_rollback",(100,195))):
        check(label, sign(dict(base,after=pair)))
    for label, delta in (("mode",{"mode":1}),("double_use",{"uses":2}),
                         ("role",{"observer":basis["custodian"]}),
                         ("observer_point",{"observer_point":b"\x04"+bytes(64)}),
                         ("zero_nonce",{"nonce":bytes(16)})):
        check("resigned_invalid_"+label,sign(dict(base,observed={**basis,**delta},pinned={**basis,**delta})))
    return dict(scope="Q01_OFFLINE_REGISTRATION_R1_FIXTURE_ONLY",
                platform=sys.platform, python=sys.version.split()[0], cryptography=cryptography.__version__,
                source_commit="44d42bdb4715061fc2e6781b1be38fd371aca6a0",
                contract_sha256={"commissioned_d1.inc":gate.D1,"read_window.inc":gate.D2,
                                 "independent-evidence-field-map.json":gate.MAP},
                code_sha256={p.name:h(p.read_bytes()).hex() for p in
                             (Path(gate.__file__), Path(__file__))},
                tests_passed=len(tests), positive=2, negative=len(tests)-2, cases=tests,
                decision="HOLD_NO_LINK", native="not_run", independently_enrolled=False,
                authorized=False, dispatch=False, retry=False, acceptance=False)


if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))

