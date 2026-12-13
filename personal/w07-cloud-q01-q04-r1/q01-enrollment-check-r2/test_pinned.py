"""Run python -IB test_pinned.py PATH_TO_Q01_R1. No external signing or writes."""
from pathlib import Path
from hashlib import sha256
from types import ModuleType
import sys
import json
import cryptography
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


def h(b):
    return sha256(b).digest()


def load_module(name, path, pin=None):
    data = path.read_bytes()
    if pin and h(data).hex() != pin:
        raise ValueError("unrecognized source")
    mod = ModuleType(name)
    sys.modules[name] = mod
    exec(compile(data, str(path), "exec"), mod.__dict__)
    return mod


def run(root):
    r1 = load_module("enrollment",root/"enrollment.py",
                     "d1687ef0816f10dba9a87b4119a473aed820741a6128b8e5dcb14d852d1821f3")
    r2 = load_module("pinned",Path(__file__).with_name("pinned.py"))
    def pub(sk):
        return sk.public_key().public_bytes(serialization.Encoding.X962,
                                          serialization.PublicFormat.UncompressedPoint)
    def pair():
        return tuple(ec.generate_private_key(ec.SECP256R1()) for _ in range(2))
    original, replacement = pair(), pair()
    observer = pub(ec.generate_private_key(ec.SECP256R1()))
    public = tuple(map(pub,original))
    alternate = tuple(map(pub,replacement))
    project = b"DistillFlow/W07/Q01/FIXTURE-R2"
    other = b"Other/W07/Q01/FIXTURE-R2"
    expected = h(b"fixture/keyset-r2\0"+bytes([len(project)])+project+b"issuer\0"+
                 public[0]+b"ledger\0"+public[1])
    cfg = r2.TrustedConfig(project,*public,expected)
    warrant, enrollment = b"test:warrant", b"test:enrollment"
    fields = {k:h(k.encode())[:n] for k,n in r1.WIDTH.items()}
    fields.update(observer_point=observer, keyset_id=expected, warrant_record=h(warrant),
                  enrollment_record=h(enrollment), generation=7, fence=9,
                  until_tick=60, until_qpc=120, open_generation=3,
                  frequency=10_000_000, mode=2, until=61, uses=1)
    challenge=h(b"test:challenge")
    reference = fields.copy()
    verifier = r2.Verifier(cfg, reference, challenge)
    # Changing the caller's original dictionary after registration cannot replace a pin.
    reference.clear()

    def sign(keys, obs=fields, c=challenge):
        prior, before, after = (51,92), (52,93), (53,95)
        issuer, ledger = map(pub,keys)
        msg = r1.DOMAIN+issuer+ledger+r1.projection(obs)
        window = b"".join(t.to_bytes(8,"big") for t in prior+before+after)
        algo = ec.ECDSA(hashes.SHA256())
        return dict(issuer_key=issuer, ledger_key=ledger, observed=obs.copy(),
                    registration_sig=keys[0].sign(b"registration\0"+msg,algo),
                    current_sig=keys[1].sign(b"consumed_here\0"+msg+c+window,algo),
                    status="consumed_here",prior=prior,before=before,after=after,
                    warrant=warrant,enrollment=enrollment)

    cases={}
    def check(name,resp,expected_reason):
        if (resp["binding"]!=expected_reason or resp["decision"]!="HOLD_NO_LINK" or
            any(resp[k] is not False for k in ("authorized","dispatch","retry","freshness_proven"))):
            raise RuntimeError(name,resp)
        cases[name]=resp["binding"]

    good=sign(original)
    switched=sign(replacement)
    # Same field values, two newly generated keys and two new valid signatures.
    check("r1_reproduced",r1.verify(pinned=fields.copy(),challenge=challenge,**switched),r2.MATCH)
    def inspect(name,args,why,proj=project):
        check(name,verifier.check(project=proj,**args),why)

    inspect("pinned_after_caller_dict_cleared",good,r2.MATCH)
    inspect("both_new_keys_fully_resigned",switched,"unregistered_issuer")
    inspect("new_issuer",sign((replacement[0],original[1])),"unregistered_issuer")
    inspect("new_ledger",sign((original[0],replacement[1])),"unregistered_ledger")
    inspect("role_swap",sign(original[::-1]),"unregistered_issuer")
    inspect("both_hidden_behind_original_labels",dict(switched,issuer_key=public[0],
                                                      ledger_key=public[1]),"bad_signature")
    inspect("different_project",good,"unregistered_project",other)
    inspect("different_project_keyset",sign(original,dict(fields,keyset_id=r2.keyset(other,*public))),
            "unregistered_keyset")
    inspect("replacement_keyset",sign(replacement,dict(fields,keyset_id=r2.keyset(project,*alternate))),
            "unregistered_issuer")
    inspect("changed_generation",sign(original,dict(fields,generation=9)),"invalid_input_or_binding")
    inspect("wrong_challenge",sign(original,c=h(b"other")),"bad_signature")
    inspect("bad_warrant",dict(good,warrant=b"not the original"),"invalid_input_or_binding")
    inspect("after_rejections",good,r2.MATCH)
    def rejected(name,fn):
        try: fn()
        except (ValueError,TypeError,AttributeError): cases[name]="config_or_override_rejected"
        else: raise RuntimeError(name)
    rejected("wrong_config_type",lambda:r2.Verifier(cfg._asdict(),fields,challenge))
    rejected("config_other_project",lambda:r2.Verifier(cfg._replace(project=other),fields,challenge))
    rejected("config_role_alias",lambda:r2.Verifier(cfg._replace(ledger=public[0]),fields,challenge))
    rejected("config_stale_keyset",lambda:r2.Verifier(cfg._replace(ledger=alternate[1]),fields,challenge))
    rejected("reference_stale_keyset",lambda:r2.Verifier(cfg,dict(fields,keyset_id=h(b"other")),challenge))
    rejected("mutable_config_key",lambda:r2.Verifier(cfg._replace(issuer=bytearray(public[0])),fields,challenge))
    rejected("policy_injection",lambda:verifier.check(project=project,**switched,config=cfg))
    rejected("pin_injection",lambda:verifier.check(project=project,**good,pinned=fields))
    rejected("modify_config",lambda:setattr(cfg,"issuer",alternate[0]))
    rejected("modify_verifier",lambda:setattr(verifier,"_config",cfg))
    return dict(scope="Q01_PINNED_BINDING_FIXTURE_R2", tests_passed=len(cases),cases=cases,
                code_sha256={p.name:h(p.read_bytes()).hex() for p in
                             (root/"enrollment.py",Path(__file__).with_name("pinned.py"),Path(__file__))},
                platform=sys.platform,python=sys.version.split()[0],cryptography=cryptography.__version__,
                decision="HOLD_NO_LINK",dispatch=False,authorized=False,retry=False,acceptance=False,
                freshness_proven=False,independently_enrolled=False,native="not_run")


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))

