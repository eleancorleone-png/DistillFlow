"""Q01 D1/D2 offline projection. No native ABI decoding, key discovery or authority."""
from hashlib import sha256
from hmac import compare_digest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

# Fixed fixture-only labels and order. NOT a W07 enrollment / transport format.
D1 = "7cdeeb0bd368e37b4f0245666af09744c921eb5a7239dfe99a3d46dc5e91f7a5"
D2 = "1ba650fc8d85a5f850e8e1dfeda72bc74a5627146d6f737e4243d4ebb8985bb4"
MAP = "2ab041865768abf5d5e827b77c99c132169521ad75a33d53c9e2955b2b361295"
DOMAIN = b"DF-Q01/FIXTURE-ONLY/REGISTRATION-R1\0" + bytes.fromhex(D1+D2+MAP)
DIGESTS = ("installation lease_id ledger observer db_file custodian "
           "reservation warrant_record enrollment_record db_path vfs_object slot endpoint "
           "keyset_id observer_image plan policy").split()
WIDTH = {**dict.fromkeys(DIGESTS, 32), "observer_sid": 28,
         "observer_point": 65, "attempt": 16, "boot": 16, "nonce": 16}
NUMBERS = ("generation fence until_tick until_qpc open_generation "
           "frequency mode until uses").split()
MAX_I64 = (1 << 63) - 1


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def point(raw):
    require(type(raw) is bytes and len(raw) == 65 and raw[0] == 4, "key_shape")
    return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)


def projection(data):
    require(type(data) is dict and data.keys() == set(WIDTH).union(NUMBERS), "fields")
    for k, n in WIDTH.items():
        v = data[k]
        require(type(v) is bytes and len(v) == n and any(v), "field_bytes")
    for k in NUMBERS:
        v = data[k]
        require(type(v) is int and 0 < v < 1 << 64, "field_number")
    point(data["observer_point"])
    require(data["observer"] != data["custodian"], "role_alias")
    require(data["warrant_record"] != data["enrollment_record"], "original_alias")
    require(data["mode"] == 2 and data["uses"] == 1, "wrong_scope")
    require(data["frequency"] <= MAX_I64 and data["until_qpc"] <= MAX_I64
            and data["until_tick"] <= data["until"], "clock_bounds")
    return b"".join(data[k] for k in WIDTH) + b"".join(
        data[k].to_bytes(8, "big") for k in NUMBERS)


def verify(*, pinned, observed, issuer_key, ledger_key, registration_sig, current_sig,
           challenge, prior, before, after, status, warrant, enrollment):
    """Caller supplies separate reference + observed values; no records trusted internally."""
    def result(reason):
        return {"binding": reason, "decision": "HOLD_NO_LINK", "authorized": False,
                "freshness_proven": False, "dispatch": False, "retry": False}

    try:
        require(type(pinned) is dict and type(observed) is dict and pinned is not observed,
                "same_input")
        pin, obs = pinned.copy(), observed.copy()
        expected, actual = projection(pin), projection(obs)
        require(compare_digest(expected, actual), "projection_changed")
        issuer, ledger = point(issuer_key), point(ledger_key)
        require(len({key[1:33] for key in (issuer_key, ledger_key, obs["observer_point"])}) == 3,
                "key_alias")
        require(type(challenge) is bytes and len(challenge) == 32 and any(challenge),
                "challenge")
        require(type(status) is str and status == "consumed_here", "ledger_status")
        for raw, label in ((warrant, "warrant_record"), (enrollment, "enrollment_record")):
            require(type(raw) is bytes and 0 < len(raw) <= 65536, "raw_bounds")
            require(compare_digest(sha256(raw).digest(), obs[label]), "raw_changed")
        for pair in (prior, before, after):
            require(type(pair) is tuple and len(pair) == 2 and all(type(t) is int for t in pair)
                    and 0 < pair[0] < obs["until_tick"] and 0 < pair[1] < obs["until_qpc"],
                    "clock_cut")
        require(all(p <= b <= a for p, b, a in zip(prior, before, after)), "clock_regression")
        for sig in (registration_sig, current_sig):
            require(type(sig) is bytes and 8 <= len(sig) <= 72, "signature_shape")
        binding = DOMAIN + issuer_key + ledger_key + actual
        issuer.verify(registration_sig, b"registration\0"+binding, ec.ECDSA(hashes.SHA256()))
        bracket = b"".join(t.to_bytes(8, "big") for t in prior+before+after)
        ledger.verify(current_sig, b"consumed_here\0"+binding+challenge+bracket,
                      ec.ECDSA(hashes.SHA256()))
        return result("FIXTURE_SIGNATURES_AND_BINDING_MATCH")
    except InvalidSignature:
        return result("bad_signature")
    except (ValueError, TypeError, OverflowError):
        return result("invalid_input_or_binding")

