"""Q01 Personal external-role intake. No signer, enrollment, or authority issuer.

OpenSSH SSHSIG verifies two separately supplied, pinned public role keys.
Successful cryptography does not establish roles, OS isolation, or acceptance.
"""
from dataclasses import asdict, astuple, dataclass
from pathlib import Path
from secrets import token_hex
import json
import os
import re
import subprocess
import tempfile
from time import monotonic, time_ns

from ._ollama import InferenceError, _unique, digest, is_digest, require, wire
from .cross_turn import LocalTurnAuthority
from . import r42_local_q01 as local

_AUTH_NS = "distillflow-q01-authority-v1"
_OBS_NS = "distillflow-q01-observer-v1"
_PUB = re.compile(r"ssh-ed25519 [A-Za-z0-9+/]{68}")
_MAX_LEASE_MS = 30000


def _now():
    return time_ns() // 1000000


def _parse(raw, max_bytes=16384):
    require(type(raw) is bytes and 1 <= len(raw) <= max_bytes, "Q01_EXTERNAL_RECORD_SIZE")
    row = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    require(type(row) is dict and wire(row) == raw, "Q01_EXTERNAL_CANONICAL")
    return row


@dataclass(frozen=True)
class Signed:
    raw: bytes
    signature: bytes


@dataclass(frozen=True)
class PreparedExternal:
    local_prepared: local.Prepared
    prepare_decision: Signed
    prepared_at_ms: int

    @property
    def binding(self):
        return self.local_prepared.binding


@dataclass(frozen=True)
class SendProof:
    decision: Signed
    ready: Signed
    prepare_decision: Signed
    prepared_at_ms: int


class RoleVerifier:
    """Trusted provisioning inputs: two public keys, Win32 verifier hash and pins.

    Only the trusted operator should construct a deployment profile. Supplying
    two different test keys does not create independent roles.
    """

    def __init__(self, *, authority_key, observer_key, verifier_sha256, deployment_sha256):
        require(os.name == "nt" and type(authority_key) is str and type(observer_key) is str
                and _PUB.fullmatch(authority_key) and _PUB.fullmatch(observer_key)
                and authority_key != observer_key and is_digest(verifier_sha256)
                and is_digest(deployment_sha256), "Q01_EXTERNAL_ROOTS")
        self._roots = (_AUTH_NS, authority_key), (_OBS_NS, observer_key)
        self.verifier_sha256 = verifier_sha256
        self.deployment_sha256 = deployment_sha256

    def verify(self, envelope, *, observer=False):
        require(type(envelope) is Signed and type(envelope.signature) is bytes
                and 1 <= len(envelope.signature) <= 4096, "Q01_EXTERNAL_SIGNATURE")
        row = _parse(envelope.raw)
        command = Path(os.environ["SystemRoot"]) / "System32" / "OpenSSH" / "ssh-keygen.exe"
        require(command.is_absolute() and digest(command.read_bytes()) == self.verifier_sha256,
                "Q01_EXTERNAL_VERIFIER")
        namespace, key = self._roots[1 if observer else 0]
        with tempfile.TemporaryDirectory(prefix="dfq01-role-") as directory:
            cwd = Path(directory)
            allowed = cwd / "allowed_signers"
            signature = cwd / "proof.sig"
            allowed.write_bytes(("q01-role namespaces=\"" + namespace + "\" " + key + "\n").encode("ascii"))
            signature.write_bytes(envelope.signature)
            completed = subprocess.run([str(command), "-Y", "verify", "-f", str(allowed),
                "-I", "q01-role", "-n", namespace, "-s", str(signature)],
                cwd=cwd, input=envelope.raw, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=3, check=False,
                creationflags=subprocess.CREATE_NO_WINDOW)
            require(completed.returncode == 0, "Q01_EXTERNAL_BAD_SIGNATURE")
        return row


def _attempt(b):
    return dict(event=b.event, attempt_id=b.attempt_id,
                request_sha256=b.request_sha256, request_bytes=b.request_bytes,
                binding_sha256=local.binding_sha256(b))


def _check_window(row, at):
    require(type(at) is int and type(row["issued_ms"]) is int and type(row["expires_ms"]) is int
            and row["issued_ms"] <= at < row["expires_ms"]
            and 0 < row["expires_ms"]-row["issued_ms"] <= _MAX_LEASE_MS,
            "Q01_EXTERNAL_EXPIRED")


def _decision_row(verifier, envelope, expected=None, at=None):
    row = verifier.verify(envelope)
    require(set(row) == {"profile","challenge","decision","issued_ms","expires_ms"}
            and row["profile"] == "Q01-EXTERNAL-DECISION/1"
            and (expected is None or wire(row["challenge"]) == expected), "Q01_EXTERNAL_CHALLENGE")
    _check_window(row, _now() if at is None else at)
    require(row["decision"] == "ALLOW", "Q01_EXTERNAL_DENIED")
    return row


def _confirm(verifier, exchange, operation, facts):
    require(type(verifier) is RoleVerifier and callable(exchange), "Q01_EXTERNAL_PROFILE")
    challenge = wire(dict(profile="Q01-EXTERNAL-CHALLENGE/1", nonce=token_hex(32),
                          operation=operation, deployment=verifier.deployment_sha256, facts=facts))
    # The authorized external transport is supplied by the deployment; this
    # SDK never searches credentials, provisions a server, or signs challenges.
    # The supplied exchange must enforce its own deadline; no worker is detached.
    try:
        decision = exchange(challenge)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        raise InferenceError("Q01_EXTERNAL_AUTHORITY_UNAVAILABLE") from None
    _decision_row(verifier, decision, expected=challenge)
    return decision


def _event_facts(b, verifier):
    return dict(_attempt(b), profile="Q01-EXTERNAL-RECEIVER-READY/1",
                deployment=verifier.deployment_sha256)


def _ready(verifier, binding, envelope, *, at=None):
    row = verifier.verify(envelope, observer=True)
    expected = _event_facts(binding, verifier)
    require(set(row) == set(expected) | {"issued_ms","expires_ms"}
            and wire({k:row[k] for k in expected}) == wire(expected),"Q01_EXTERNAL_READY")
    _check_window(row, _now() if at is None else at)
    return row


def prepare_external(provider, *, verifier, exchange, **scope_args):
    """Obtain challenge-bound external read approval before opening FILE content."""
    scope, selection = scope_args["scope"], scope_args["selection"]
    authority, entries = scope_args["authority"], scope_args["entries"]
    local._scope(provider, authority, scope, scope_args["model"])
    require(type(entries) is tuple and 1 <= len(entries) <= 8
            and all(type(x) is local.LocalEntry and x.previous is None for x in entries)
            and type(selection) is tuple and 1 <= len(selection) <= 16
            and all(type(x) is tuple and len(x) == 3 and type(x[0]) is str for x in selection),
            "Q01_EXTERNAL_SCOPE")
    labels = tuple(row.label for row in entries)
    require(len(set(labels)) == len(labels) and set(labels) == {x[0] for x in selection},
            "Q01_EXTERNAL_SCOPE")
    with authority("read", scope, scope_args["manifest"], labels) as allowed:
        require(allowed is True, "Q01_READ_NOT_AUTHORIZED")
        decision = _confirm(verifier, exchange, "PREPARE", dict(
            scope_sha256=digest(wire(astuple(scope))), manifest=scope_args["manifest"],
            event=scope_args["event"], campaign=scope_args["campaign_file_id_sha256"],
            endpoint=dict(model=scope_args["model"], artifact=scope_args["artifact_sha256"], port=scope_args["port"]),
            plan_sha256=digest(wire([scope_args["task"], selection,
                scope_args.get("timeout",45),scope_args.get("num_predict",128),
                scope_args.get("json_output",True)]))))
        # Both edges of the local prepare must be inside the grant window.
        _check_window(_parse(decision.raw), _now())
        prepared = local.prepare(provider, **scope_args)
        at = _now()
        _check_window(_parse(decision.raw), at)
        return PreparedExternal(prepared, decision, at)


def _prepare_proof(verifier, b, envelope, at):
    signed = _decision_row(verifier, envelope, at=at)["challenge"]
    require(set(signed) == {"profile","nonce","operation","deployment","facts"}
            and signed["profile"] == "Q01-EXTERNAL-CHALLENGE/1" and is_digest(signed["nonce"])
            and signed["operation"] == "PREPARE" and signed["deployment"] == verifier.deployment_sha256,
            "Q01_EXTERNAL_PREPARE_PROOF")
    facts = signed["facts"]
    expected = dict(scope_sha256=b.scope_sha256, manifest=b.manifest, event=b.event,
                    campaign=b.campaign_file_id_sha256,
                    endpoint=dict(model=b.model, artifact=b.artifact_sha256, port=b.port))
    require(set(facts) == set(expected) | {"plan_sha256"}
            and wire({k:facts[k] for k in expected}) == wire(expected)
            and is_digest(facts["plan_sha256"]), "Q01_EXTERNAL_PREPARE_PROOF")


def _send_facts(b, ready, prep, prepared_at):
    return dict(_attempt(b), ready_sha256=digest(ready.raw),
                prepare_sha256=digest(prep.raw), prepared_at_ms=prepared_at)


def dispatch_external(provider, prepared, *, verifier, exchange, ready, **scope_args):
    """Legacy R43 direct HTTP. Not protected transport or role qualification."""
    return _dispatch(provider, prepared, verifier=verifier, exchange=exchange,
                     ready=ready, transport=None, **scope_args)


def dispatch_external_protected(provider, prepared, *, verifier, exchange,
                                ready, transport=None, **scope_args):
    """Explicitly use the trusted receiver transport; never use direct HTTP.

    Transport must be independently controlled, synchronous, bounded by the
    supplied monotonic deadline, and pinned to exactly this deployment/model.
    It receives (binding, SendProof, exact bytes, deadline) and returns the
    exact provider response bytes. This SDK cannot establish the IPC/ACL
    trust boundary, model eligibility or independent original retention.
    """
    require(callable(transport), "Q01_PROTECTED_BACKEND_REQUIRED")
    return _dispatch(provider, prepared, verifier=verifier, exchange=exchange,
                     ready=ready, transport=transport, **scope_args)


def _dispatch(provider, prepared, *, verifier, exchange, ready, transport, **scope_args):
    require(type(prepared) is PreparedExternal and type(prepared.local_prepared) is local.Prepared
            and type(verifier) is RoleVerifier, "Q01_EXTERNAL_PROFILE")
    b = prepared.binding
    sent = None
    def attest_post():
        nonlocal sent
        _prepare_proof(verifier,b,prepared.prepare_decision,prepared.prepared_at_ms)
        _ready(verifier, b, ready)
        decision = _confirm(verifier, exchange, "SEND",
                            _send_facts(b,ready,prepared.prepare_decision,prepared.prepared_at_ms))
        now = _now()
        _check_window(_parse(ready.raw), now)
        _check_window(_parse(decision.raw), now)
        sent = decision
    def before_post():
        try:
            attest_post()
        except InferenceError:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError,
                RecursionError, OverflowError, subprocess.SubprocessError):
            raise InferenceError("Q01_EXTERNAL_POST_UNCONFIRMED") from None
    def mediated(payload, deadline):
        try:
            require(monotonic() < deadline, "Q01_PROTECTED_TIMEOUT")
            before_post()
            require(monotonic() < deadline, "Q01_PROTECTED_TIMEOUT")
            require(type(payload) is bytes and len(payload) == b.request_bytes
                    and digest(payload) == b.request_sha256, "Q01_PROTECTED_PAYLOAD")
            current = SendProof(sent, ready, prepared.prepare_decision, prepared.prepared_at_ms)
            return transport(b, current, payload, deadline)
        except InferenceError:
            raise
        except Exception:
            raise InferenceError("Q01_PROTECTED_EFFECT_UNCONFIRMED") from None

    if transport is None:
        result = local.dispatch(provider, prepared.local_prepared, _before_post=before_post, **scope_args)
    else:
        result = local.dispatch(provider, prepared.local_prepared, _protected_send=mediated, **scope_args)
    proof = None if sent is None else SendProof(sent, ready, prepared.prepare_decision,
                                                prepared.prepared_at_ms)
    return result, proof


def reconcile_external(provider, b, *, verifier, exchange, send_proof, custody,
                       expected_custody_sha256, **scope_args):
    """Read-only same-occurrence verification; no evidence is promoted to PASS."""
    hold = dict(status="HOLD", personal_gate_accepted=False, native_gate_accepted=False,
                physical_tokens=None, actual_bill=None)
    try:
        authority, scope = scope_args["authority"], scope_args["scope"]
        local._guarded_scope(provider, authority, scope, b)
        with authority("read", scope, b.manifest, b.catalog_labels) as allowed:
            require(allowed is True, "Q01_READ_NOT_AUTHORIZED")
            require(type(verifier) is RoleVerifier and type(send_proof) is SendProof
                    and type(custody) is Signed and is_digest(expected_custody_sha256)
                    and digest(custody.raw) == expected_custody_sha256, "Q01_EXTERNAL_PIN")
            observed = verifier.verify(custody, observer=True)
            expected = dict(_attempt(b), profile="Q01-EXTERNAL-CUSTODY/1",
                            deployment=verifier.deployment_sha256,
                            capture_sha256=digest(scope_args["capture"]),
                            response_sha256=digest(scope_args["observed_result"]),
                            grant_sha256=digest(send_proof.decision.raw),
                            ready_sha256=digest(send_proof.ready.raw))
            require(set(observed) == set(expected) | {"received_ms"}
                    and wire({k:observed[k] for k in expected}) == wire(expected)
                    and type(observed["received_ms"]) is int and observed["received_ms"] <= _now(),
                    "Q01_EXTERNAL_CUSTODY")
            _ready(verifier, b, send_proof.ready, at=observed["received_ms"])
            row = _decision_row(verifier, send_proof.decision, at=observed["received_ms"])
            require(type(send_proof.prepared_at_ms) is int
                    and send_proof.prepared_at_ms <= row["issued_ms"], "Q01_EXTERNAL_PREPARE_ORDER")
            _prepare_proof(verifier,b,send_proof.prepare_decision,send_proof.prepared_at_ms)
            expected_challenge = dict(profile="Q01-EXTERNAL-CHALLENGE/1",
                nonce=row["challenge"]["nonce"], operation="SEND", deployment=verifier.deployment_sha256,
                facts=_send_facts(b,send_proof.ready,send_proof.prepare_decision,
                                  send_proof.prepared_at_ms))
            require(wire(row["challenge"]) == wire(expected_challenge)
                    and is_digest(expected_challenge["nonce"]), "Q01_EXTERNAL_HISTORY_BINDING")
            current = _confirm(verifier, exchange, "READBACK", dict(_attempt(b),
                               custody_sha256=expected_custody_sha256))
            _check_window(_parse(current.raw), _now())
            result = local.reconcile(provider,b,**scope_args)
            if result["status"] != "SAME_ATTEMPT_BOUND_NOT_QUALIFIED":
                return result
            return dict(result, status="DETACHED_ROLE_PROOFS_BOUND_NOT_QUALIFIED",
                        custody_sha256=expected_custody_sha256)
    except (InferenceError,OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,
            RecursionError,OverflowError,subprocess.SubprocessError) as error:
        return dict(hold, reason=str(error) if type(error) is InferenceError else "Q01_EXTERNAL_UNCONFIRMED")