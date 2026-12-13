"""Offline crypto/vector fixture only; no Windows ABI, file or CNG calls.

Uses the available cloud libsodium Ed25519 primitive, RFC 8032 public test
seed and independent wire projection. The test root and private test seed
are not imported by the candidate release, and authorize nothing.
"""
import ctypes
import hashlib
import json
import struct

LIB = ctypes.CDLL("libsodium.so.23")
BYTE = ctypes.c_ubyte
P = ctypes.POINTER(BYTE)
LIB.sodium_init.restype = ctypes.c_int
LIB.sodium_version_string.restype = ctypes.c_char_p
LIB.crypto_sign_seed_keypair.argtypes = [P, P, P]
LIB.crypto_sign_seed_keypair.restype = ctypes.c_int
LIB.crypto_sign_detached.argtypes = [P, ctypes.POINTER(ctypes.c_ulonglong), P,
                                     ctypes.c_ulonglong, P]
LIB.crypto_sign_detached.restype = ctypes.c_int
LIB.crypto_sign_verify_detached.argtypes = [P, P, ctypes.c_ulonglong, P]
LIB.crypto_sign_verify_detached.restype = ctypes.c_int
assert LIB.sodium_init() >= 0
assert hashlib.sha256(b"abc").hexdigest() == (
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
)


def arr(b):
    return (BYTE * len(b)).from_buffer_copy(b)


def keypair(public_test_seed):
    pk, sk = (BYTE * 32)(), (BYTE * 64)()
    assert LIB.crypto_sign_seed_keypair(pk, sk, arr(public_test_seed)) == 0
    return pk, sk


def sign(bytes_, key):
    sig, length = (BYTE * 64)(), ctypes.c_ulonglong(0)
    assert LIB.crypto_sign_detached(sig, ctypes.byref(length), arr(bytes_), len(bytes_), key) == 0
    assert length.value == 64
    return bytes(sig)


def verify(bytes_, sig, key):
    return LIB.crypto_sign_verify_detached(arr(sig), arr(bytes_), len(bytes_), key) == 0


# RFC 8032 section 7.1 TEST 1. Never link this root in a real binary.
seed = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
pk, sk = keypair(seed)
assert bytes(pk).hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
kat = sign(b"", sk)
assert kat.hex() == ("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
                     "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
assert verify(b"", kat, pk)

PROFILE = bytes.fromhex("d0100cedfe806f81c4b5f3c983dc9964961f655e7258386e397a6b052ad1b978")
SCHEDULE = bytes.fromhex("7194fb951e4ff76704b9f08da48e6e389817a73bfdd61dba22bd2a5d8e88fc83")

fixed_start = b"NC05REG1" + struct.pack("<7I", 1, 1, 410, 2, 28, 41, 0)
fixed_start += struct.pack("<6I", 42, 0, 43, 0, 44, 1)
sid = b"\x01\x05\x00\x00\x00\x00\x00\x05" + struct.pack("<5I", 21, 10, 20, 30, 1001)
fixed_start += sid + b"\x00" * (68 - len(sid))
assert len(fixed_start) == 128
bound = (PROFILE, SCHEDULE, *(hashlib.sha256(("fixture-" + str(i)).encode()).digest()
                              for i in range(7)))
body = fixed_start + b"".join(bound)
sig = sign(body, sk)
wire = body + sig
expected_sha256 = hashlib.sha256(wire).digest()
assert len(body) == 416 and len(wire) == 480
assert verify(body, sig, pk)
assert not verify(body, sig[:-1] + bytes([sig[-1] ^ 1]), pk)


def context_only(projected):
    return len(projected) == 416 and projected[:128] == fixed_start and (
        tuple(projected[i:i + 32] for i in range(128, 416, 32)) == bound
    )


assert context_only(body)
assert hashlib.sha256(wire[1:]).digest() != expected_sha256
assert not context_only(body[:-1])
tests = 0
# Each signed field is correctly authenticated but cannot change the
# independently expected context merely because it carries a signature.
for offset in (0, 8, 12, 16, 20, 24, 28, 36, 44, 52, 60, 100,
               128, 160, 192, 224, 256, 288, 320, 352, 384):
    changed = body[:offset] + bytes([body[offset] ^ 1]) + body[offset + 1:]
    resent_signature = sign(changed, sk)  # Public synthetic key only.
    assert not context_only(changed)
    assert verify(changed, resent_signature, pk)
    assert not verify(changed, sig, pk)
    assert hashlib.sha256(changed + resent_signature).digest() != expected_sha256
    tests += 1

print(json.dumps({
    "libsodium_version": LIB.sodium_version_string().decode(),
    "rfc8032_known_answer": "pass",
    "fixed_signed_wire_exact_bytes": len(wire),
    "fixture_sha256": expected_sha256.hex(),
    "signed_field_context_checks": tests,
    "actual_windows_cng_or_handle_read": "not_run",
    "candidate_c_executed": False,
    "trusted_runtime_root": "not_bound",
    "acceptance": False,
}, sort_keys=True))
