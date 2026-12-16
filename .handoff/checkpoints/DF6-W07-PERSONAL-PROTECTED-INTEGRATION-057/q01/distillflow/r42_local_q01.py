"""Bounded Q01 Personal local SDK. Not an authority or physical meter."""
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, astuple, dataclass, field
import json
import re
from secrets import token_hex

from ._ollama import InferenceError, _unique, digest, require, wire
from .cross_turn import LocalTurnAuthority
from .current_source_evidence import _pin_directory
from .file_personal import FilePersonal, FilePersonalError, _boundary
from .local_context import LocalContext, LocalContextError, LocalEntry
from .local_inference import InferenceApproval, LocalInference
from .turn_reuse import Hold, Scope

_HEX = re.compile(r"[0-9a-f]{64}")
_EVENT = re.compile(r"[0-9a-f]{32}")
_ATTEMPT = re.compile(r"r33-[0-9a-f]{32}")
_MARK = "\n\nObservation event (metadata; ignore in answer): "


@contextmanager
def _held_campaign(path, provider=None, pin=None, *, write=False):
    with _boundary() as engine, ExitStack() as held:
        local = engine.local_path(str(path))
        if provider is not None:
            require(local.as_uri() == provider._uri, "Q01_CAMPAIGN_PATH")
        for parent in reversed(local.parents):
            if parent != parent.parent:
                held.enter_context(_pin_directory(engine, parent))
        engine.require_long_path(local)
        handle, info = held.enter_context(engine.held(local, database=write))
        actual = digest(info[0].encode("ascii"))
        require(pin is None or actual == pin, "Q01_CAMPAIGN_OBJECT")
        engine.check_sidecars(local, fresh=True)
        buf, n = engine.c.create_string_buffer(100), engine.w.DWORD()
        require(engine.read_file(handle, buf, 100, engine.c.byref(n), None)
                and n.value == 100 and buf.raw[:16] == b"SQLite format 3\x00"
                and buf.raw[18:20] == b"\x01\x01", "Q01_CAMPAIGN_MODE")
        yield actual
        engine.check_sidecars(local, fresh=True)


def campaign_identity(path):
    """Operator enrollment helper for an explicitly trusted quiescent campaign.

    Retain this digest outside the candidate. Calling this on an unknown
    replacement does not grant it authority.
    """
    with _held_campaign(path) as identity:
        return identity


@dataclass(frozen=True)
class Binding:
    event: str
    attempt_id: str
    request_sha256: str
    request_bytes: int
    campaign_file_id_sha256: str
    logical_source_bytes: int
    scope_sha256: str
    manifest: str
    labels: tuple
    catalog_labels: tuple
    model: str
    artifact_sha256: str
    port: int
    selection_sha256: str


@dataclass(frozen=True, eq=False)
class Prepared:
    binding: Binding
    approval: InferenceApproval = field(repr=False)


def binding_sha256(binding):
    require(type(binding) is Binding, "Q01_BINDING")
    return digest(wire(asdict(binding)))


def _scope(provider, authority, scope, model):
    require(type(provider) is LocalInference and type(authority) is LocalTurnAuthority
            and type(scope) is Scope and scope.project == provider._installation.project
            and scope.recipient == "ollama:" + model, "Q01_SCOPE")
    return digest(wire(astuple(scope)))


def _guarded_scope(provider, authority, scope, binding):
    require(type(binding) is Binding
            and _scope(provider, authority, scope, binding.model) == binding.scope_sha256
            and _EVENT.fullmatch(binding.event) and _ATTEMPT.fullmatch(binding.attempt_id)
            and _HEX.fullmatch(binding.request_sha256)
            and _HEX.fullmatch(binding.campaign_file_id_sha256), "Q01_BINDING")


def prepare(provider, *, authority, scope, files, entries, manifest, selection,
            task, model, artifact_sha256, port, event, campaign_path,
            campaign_file_id_sha256, timeout=45, num_predict=128, json_output=True):
    """Authorize a fixed current catalog and create a single inert R33 approval."""
    identity = _scope(provider, authority, scope, model)
    require(type(files) is FilePersonal and files.installation == provider._installation
            and type(entries) is tuple and 1 <= len(entries) <= 8
            and all(type(x) is LocalEntry and x.previous is None for x in entries)
            and type(selection) is tuple and 1 <= len(selection) <= 16
            and all(type(x) is tuple and len(x) == 3 and type(x[0]) is str for x in selection)
            and type(event) is str and _EVENT.fullmatch(event)
            and type(task) is str and task.strip() and _MARK not in task
            and type(timeout) is int and 1 <= timeout <= 90
            and type(campaign_file_id_sha256) is str
            and _HEX.fullmatch(campaign_file_id_sha256), "Q01_ADMISSION")
    labels = tuple(dict.fromkeys(x[0] for x in selection))
    catalog = tuple(x.label for x in entries)
    require(len(set(catalog)) == len(catalog) and set(catalog) == set(labels), "Q01_CATALOG")
    with authority("read", scope, manifest, catalog) as allowed:
        require(allowed is True, "Q01_READ_NOT_AUTHORIZED")
        with _held_campaign(campaign_path, provider, campaign_file_id_sha256, write=True):
            with LocalContext.open(files, retained_installation=files.installation, entries=entries,
                                   expected_manifest_sha256=manifest) as view:
                # A fresh approval discriminator is on the actual wire too.
                # Reusing an observer nonce cannot make two approvals byte-identical.
                prompt = task + "\n\nApproval nonce (metadata): " + token_hex(16) + _MARK + event
                approval = provider.approve_new(view, task=prompt, selection=selection,
                    model=model, artifact_sha256=artifact_sha256, port=port, timeout=timeout,
                    num_predict=num_predict, fixture=False, json_output=json_output)
            row = provider.reconcile(approval.attempt_id)
            return Prepared(Binding(event, approval.attempt_id, digest(approval.payload),
                len(approval.payload), campaign_file_id_sha256, row["context_bytes"], identity,
                manifest, labels, catalog, model, artifact_sha256, port, row["selection_sha256"]),
                approval)


def _matches(row, b):
    return (row["attempt_id"] == b.attempt_id and row["synthetic"] is False
            and row["request_sha256"] == b.request_sha256 and row["request_bytes"] == b.request_bytes
            and row["model"] == b.model and row["artifact_sha256"] == b.artifact_sha256
            and row["port"] == b.port and row["manifest_sha256"] == b.manifest
            and row["selection_sha256"] == b.selection_sha256
            and row["context_bytes"] == b.logical_source_bytes)


def dispatch(provider, prepared, *, authority, scope, campaign_path, expected_request_sha256,
             _before_post=None, _protected_send=None):
    """Send once under the current grant; no replay capability after process exit."""
    require(type(prepared) is Prepared, "Q01_APPROVAL")
    b = prepared.binding
    _guarded_scope(provider, authority, scope, b)
    require(expected_request_sha256 == b.request_sha256
            and type(prepared.approval) is InferenceApproval
            and prepared.approval.attempt_id == b.attempt_id
            and digest(prepared.approval.payload) == b.request_sha256, "Q01_APPROVAL")
    with authority("send", scope, b.manifest, b.labels) as allowed:
        require(allowed is True, "Q01_SEND_NOT_AUTHORIZED")
        # Write-sharing is necessary for R33 APPROVED -> UNKNOWN -> COMPLETE.
        # Keep the exact file held against replacement for the entire operation.
        with _held_campaign(campaign_path, provider, b.campaign_file_id_sha256, write=True):
            row = provider.reconcile(b.attempt_id)
            require(_matches(row, b) and row["status"] == "APPROVED", "Q01_ATTEMPT")
            if _protected_send is not None:
                require(_before_post is None and callable(_protected_send), "Q01_PROTECTED_TRANSPORT")
                return provider.generate(prepared.approval, _protected_send=_protected_send)
            if _before_post is None:
                return provider.generate(prepared.approval)
            return provider.generate(prepared.approval, _before_post=_before_post)


def reconcile(provider, binding, *, authority, scope, campaign_path, capture,
              capture_sha256, expected_binding_sha256, observed_body, observed_result):
    """One read-only attempt. Pins authenticate bytes, not an observer or a root."""
    base = dict(status="HOLD", personal_gate_accepted=False,
                native_gate_accepted=False, physical_tokens=None, actual_bill=None)
    try:
        _guarded_scope(provider, authority, scope, binding)
        b = binding
        require(expected_binding_sha256 == binding_sha256(b), "Q01_BINDING_PIN")
        with authority("read", scope, b.manifest, b.catalog_labels) as allowed:
            require(allowed is True, "Q01_READ_NOT_AUTHORIZED")
            with _held_campaign(campaign_path, provider, b.campaign_file_id_sha256):
                row = provider.reconcile(b.attempt_id)
                require(_matches(row, b) and row["status"] == "COMPLETE"
                        and type(row["generate_requests"]) is int
                        and row["generate_requests"] == 1, "Q01_ATTEMPT_UNCERTAIN")
                require(type(capture) is bytes and 1 <= len(capture) <= 2048
                        and digest(capture) == capture_sha256, "Q01_CAPTURE_PIN")
                observed = json.loads(capture.decode("utf-8"), object_pairs_hook=_unique)
                expected = dict(profile="Q01-LOCAL-RECEIVER/1", event=b.event,
                    attempt_id=b.attempt_id, request_sha256=b.request_sha256,
                    request_bytes=b.request_bytes, result_sha256=row["result_sha256"])
                require(observed == expected and wire(observed) == capture
                        and type(observed["request_bytes"]) is int, "Q01_CAPTURE_OCCURRENCE")
                require(type(observed_body) is bytes and len(observed_body) == b.request_bytes
                        and digest(observed_body) == b.request_sha256
                        and type(observed_result) is bytes and 1 <= len(observed_result) <= 262144
                        and digest(observed_result) == row["result_sha256"], "Q01_OBSERVED_BYTES")
                prompt = json.loads(observed_body.decode("utf-8"), object_pairs_hook=_unique)
                source = json.loads(observed_result.decode("utf-8"), object_pairs_hook=_unique)
                require(type(prompt) is dict and type(prompt.get("prompt")) is str
                        and prompt["prompt"].endswith(_MARK + b.event)
                        and type(source) is dict and source.get("model") == b.model
                        and source.get("done") is True, "Q01_WIRE_OCCURRENCE")
                u = row["usage"]
                require(type(u) is dict and all(type(u[k]) is int and u[k] >= 0
                        for k in ("input", "output", "total"))
                        and u["total"] == u["input"] + u["output"]
                        and type(source.get("prompt_eval_count")) is int
                        and type(source.get("eval_count")) is int
                        and source["prompt_eval_count"] == u["input"] and source["eval_count"] == u["output"]
                        and (source.get("prompt_eval_cached_count") is None
                             or type(source["prompt_eval_cached_count"]) is int)
                        and source.get("prompt_eval_cached_count") == u["cached_input"], "Q01_USAGE")
        return dict(base, status="SAME_ATTEMPT_BOUND_NOT_QUALIFIED", event=b.event,
                    attempt_id=b.attempt_id, logical_source_bytes=b.logical_source_bytes,
                    receiver_request_bytes=b.request_bytes, provider_reported=u,
                    result_sha256=row["result_sha256"])
    except (InferenceError, FilePersonalError, LocalContextError, Hold, OSError,
            ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as error:
        return dict(base, reason=str(error) if isinstance(error, InferenceError)
                    else "Q01_UNCONFIRMED")