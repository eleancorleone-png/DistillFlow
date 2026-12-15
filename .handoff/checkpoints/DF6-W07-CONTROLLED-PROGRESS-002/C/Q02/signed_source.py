"""Detached P-256/SHA-256 source proof ahead of the R8 read-only join.

The public point and signature are untrusted. A separate current-state port
must supply an active key hash, revision, challenge and monotonic clock before
and after consumption. A match does NOT establish that port's provenance,
one-shot consumption, independent identities, rights to collect, or STOP.
There is no enrollment, signing, retry or capture here. The signed scope is
only the exact offline comparison, never an authorization for execution.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import NamedTuple

import kernel_decoder_r1 as kernel
from buffer_stream import Witness
from etl_container import Scope, join_container
from q02_intake import MAX_BYTES, digest
from source_join import Expectation, Observation, ProcessLifetime


class Current(NamedTuple):
    key_sha256: str  # SHA256 of the two concatenated 32-byte public coordinates
    revision: int
    challenge: bytes
    now: int
    enabled: bool


class Proof(NamedTuple):
    public_xy: bytes
    signature_rs: bytes
    start: int  # inclusive, in the current-state port's own clock
    end: int    # exclusive


def _cng(key, sig, body):
    # https://learn.microsoft.com/windows/win32/api/bcrypt/ns-bcrypt-bcrypt_ecckey_blob
    # https://learn.microsoft.com/windows/win32/api/bcrypt/nf-bcrypt-bcryptverifysignature
    import ctypes as c
    lib = c.WinDLL("bcrypt.dll", winmode=0x800)
    ptr, wide, word = c.c_void_p, c.c_wchar_p, c.c_uint32
    alg, pub = ptr(), ptr()
    open_alg, close_alg = lib.BCryptOpenAlgorithmProvider, lib.BCryptCloseAlgorithmProvider
    load_key, destroy_key = lib.BCryptImportKeyPair, lib.BCryptDestroyKey
    verify = lib.BCryptVerifySignature
    open_alg.argtypes = [c.POINTER(ptr), wide, wide, word]
    close_alg.argtypes = [ptr, word]
    load_key.argtypes = [ptr,ptr,wide,c.POINTER(ptr),ptr,word,word]
    destroy_key.argtypes = [ptr]
    verify.argtypes = [ptr,ptr,ptr,word,ptr,word,word]
    blob = b"ECS1" + (32).to_bytes(4,"little") + key
    if open_alg(c.byref(alg),"ECDSA_P256",None,0):
        return False
    try:
        if load_key(alg,None,"ECCPUBLICBLOB",c.byref(pub),blob,len(blob),0):
            return False
        try:
            ok = verify(pub,None,hashlib.sha256(body).digest(),32,sig,64,0) == 0
        finally:
            freed = destroy_key(pub) == 0
    finally:
        closed = close_alg(alg,0) == 0
    return ok and freed and closed


def _openssl(key, sig, body):
    # Linux offline replay. Only public point and signature use scratch files.
    # https://docs.openssl.org/3.0/man1/openssl-dgst/
    def integer(x):
        b = x.lstrip(b"\0") or b"\0"
        if b[0] & 128:
            b = b"\0" + b
        return bytes([2,len(b)]) + b
    pair = integer(sig[:32]) + integer(sig[32:])
    spki = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d03010703420004") + key
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/"key.der").write_bytes(spki)
        (Path(d)/"sig.der").write_bytes(bytes([48,len(pair)]) + pair)
        p = subprocess.run(["/usr/bin/openssl","dgst","-sha256","-keyform","DER",
                            "-verify","key.der","-signature","sig.der"],
                           input=body,cwd=d,env={"LC_ALL":"C","OPENSSL_CONF":"/dev/null"},
                           capture_output=True,timeout=5)
        return p.returncode == 0 and p.stdout.strip() == b"Verified OK"


def _valid(authority, proof):
    return (type(authority) is Current and authority.enabled is True
            and kernel.uint(authority.revision,64) and kernel.uint(authority.now,64,0)
            and type(authority.challenge) is bytes and len(authority.challenge)==32 and any(authority.challenge)
            and type(proof) is Proof and kernel.uint(proof.start,64,0) and kernel.uint(proof.end,64)
            and proof.start <= authority.now < proof.end
            and type(proof.public_xy) is bytes and len(proof.public_xy)==64
            and type(proof.signature_rs) is bytes and len(proof.signature_rs)==64
            and type(authority.key_sha256) is str and authority.key_sha256 == digest(proof.public_xy))


def _claim(authority, proof, plan, read, scope, manifest, pin, seal_witness, read_witness,
           lifetime=None, *, circular=False):
    """Domain separation binds the transport profile; byte fields commit by SHA256."""
    remaining = 1024
    def encode(x, depth=0):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 6:
            raise ValueError("claim_limit")
        if type(x) is bytes and len(x) <= MAX_BYTES:
            return {"sha256":digest(x)}
        if kernel.uint(x,64,0) or (type(x) is str and len(x) <= 128) or x is None:
            return x
        if type(x) in (tuple, Scope, kernel.Binding, kernel.Pin, Expectation, Observation, Witness) and len(x)<=256:
            return [encode(item,depth+1) for item in x]
        raise ValueError("claim_type")
    fields = (authority.key_sha256, authority.revision, authority.challenge, proof.start, proof.end,
              plan,read,scope,manifest,pin,seal_witness,read_witness)
    domain = b"DistillFlow/Q02/offline-source/v1\0"
    if lifetime is not None:
        if type(lifetime) is not ProcessLifetime:
            raise ValueError("process_scope")
        domain = b"DistillFlow/Q02/offline-source/process/v2\0"
        fields += (tuple(lifetime),)
    if circular:
        if lifetime is None:
            raise ValueError("process_scope")
        domain = b"DistillFlow/Q02/offline-source/circular-process/v3\0"
    return domain+json.dumps(encode(fields),separators=(",",":")).encode("ascii")


def join_signed(current, proof, plan, read, *, scope, manifest, pin, sealed_chunks,
                readback_chunks, seal_witness, read_witness, lifetime=None):
    return _verify(current,proof,plan,read,scope,manifest,pin,sealed_chunks,readback_chunks,
                   seal_witness,read_witness,lifetime,circular=False)


def join_signed_manifest(current, proof, plan, read, *, scope, manifest, pin, sealed_chunks,
                         readback_chunks, seal_witness, read_witness, lifetime=None):
    """R13: circular manifest projection with mandatory process scope.

    No fallback to a sequential transport or v1/v2 proof. A matched claim
    says nothing about the history before wrap or the authority of a source.
    """
    return _verify(current,proof,plan,read,scope,manifest,pin,sealed_chunks,readback_chunks,
                   seal_witness,read_witness,lifetime,circular=True)


def _verify(current, proof, plan, read, scope, manifest, pin, sealed_chunks,
            readback_chunks, seal_witness, read_witness, lifetime, *, circular):
    def hold(reason):
        return dict(reason=reason,gate="HOLD_NOT_ARMABLE",accepted=False,source_proven=False,
                    qualified=False,qualified_bytes=None,arm=False,retry=False,authenticated=False,
                    signature_verified=False,actual_etl_read=False,kernel_capture=False,
                    stopEffect="UNVERIFIED")
    try:
        before = current()
        if not _valid(before,proof):
            return hold("NO_CURRENT_SOURCE")
        if circular and type(lifetime) is not ProcessLifetime:
            return hold("PROCESS_SCOPE")
        claim = _claim(before,proof,plan,read,scope,manifest,pin,seal_witness,read_witness,
                       lifetime,circular=circular)
        if sys.platform not in ("win32","linux"):
            return hold("NO_BACKEND")
        verify = _cng if sys.platform=="win32" else _openssl
        if not verify(proof.public_xy,proof.signature_rs,claim):
            return hold("SIGNATURE")
        compare = join_container
        if circular:
            from manifest_etl import join_manifest_projection
            compare = join_manifest_projection
        result = compare(plan,read,scope=scope,manifest=manifest,pin=pin,
                         sealed_chunks=sealed_chunks,readback_chunks=readback_chunks,
                         seal_witness=seal_witness,read_witness=read_witness,lifetime=lifetime)
        if result["reason"] != "SYNTHETIC_READ_PAIR_ONLY":
            return result
        after = current()
        if (not _valid(after,proof) or before[:3] != after[:3] or after.now < before.now):
            return hold("CHANGED_SOURCE")
    except Exception:
        # Do not serialize port diagnostics, paths, or partial measurements.
        return hold("SOURCE_UNAVAILABLE")
    return dict(result,signature_verified=True,authority_proven=False,
                source_profile="circular_process_v3" if circular else ("process_v2" if lifetime is not None else "v1"),
                signature_backend="CNG" if sys.platform=="win32" else "OpenSSL")
