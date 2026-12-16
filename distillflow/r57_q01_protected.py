"""Trusted-receiver side of the opt-in Q01 SDK route, no listener or network I/O.

Call only in the authorized independently controlled receiver/authority
deployment. The transport MUST be bounded and authenticated. The configured
R56 writer exclusively owns synchronous egress and independently protects
original request/response custody; this module doesn't create that boundary.
"""
from math import isfinite
from time import monotonic

from ._ollama import digest, is_digest, require, wire
from .r42_local_q01 import Binding
from .r43_external_q01 import (RoleVerifier, SendProof, _decision_row, _prepare_proof,
                               _ready, _send_facts)
from .r43_protected_authority import ProtectedAuthority


def receive_protected(binding, proof, payload, deadline, *, verifier, gate):
    """Validate one exact attempt before invoking the fixed R56 effect seam."""
    require(type(binding) is Binding and type(proof) is SendProof
            and type(verifier) is RoleVerifier and type(gate) is ProtectedAuthority,
            "Q01_PROTECTED_RECEIVER")
    require(type(deadline) in (int, float) and isfinite(deadline)
            and 0 < deadline - monotonic() <= 90, "Q01_PROTECTED_TIMEOUT")
    require(type(payload) is bytes and 0 < len(payload) == binding.request_bytes <= 262144
            and digest(payload) == binding.request_sha256, "Q01_PROTECTED_PAYLOAD")
    _prepare_proof(verifier, binding, proof.prepare_decision, proof.prepared_at_ms)
    _ready(verifier, binding, proof.ready)
    decision = _decision_row(verifier, proof.decision)
    require(type(decision["challenge"]) is dict
            and is_digest(decision["challenge"].get("nonce"))
            and type(proof.prepared_at_ms) is int
            and proof.prepared_at_ms <= decision["issued_ms"], "Q01_PROTECTED_SEND")
    expected = dict(profile="Q01-EXTERNAL-CHALLENGE/1",
                    nonce=decision["challenge"]["nonce"], operation="SEND",
                    deployment=verifier.deployment_sha256,
                    facts=_send_facts(binding, proof.ready, proof.prepare_decision, proof.prepared_at_ms))
    require(wire(decision["challenge"]) == wire(expected), "Q01_PROTECTED_SEND")
    require(monotonic() < deadline, "Q01_PROTECTED_TIMEOUT")
    return gate.emit_once(decision=proof.decision, ready=proof.ready, body=payload, deadline=deadline)
