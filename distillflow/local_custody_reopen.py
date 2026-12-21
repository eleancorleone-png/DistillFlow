"""Controller-only exact-version evidence check; no I/O provider or write API."""
import json
import re
from unicodedata import category

from .personal_draft_workspace import _project_id
from .state import canonical, digest

_MAX = 32768
_HEX = re.compile(r"[0-9a-f]{64}")
_OCCURRENCE = re.compile(r"[0-9a-f]{32}")
_PROGRESS_TOKEN = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
_VERSION = re.compile(r"[A-Za-z0-9._~+/=-]{1,1024}")
_CAUGHT = (ValueError, TypeError, KeyError, OverflowError, RecursionError, OSError)
_PIN_FIELDS = {"key", "version", "version_sha256", "size", "sha256",
               "occurrence", "binding", "project_id", "current"}
_RESERVE_FIELDS = {"occurrence", "binding", "project_id", "current", "expected_body_sha256"}
_DUAL_UNSENT_PROFILE = "DF-W09-DUAL-UNSENT/1"


def _need(value):
    if not value:
        raise ValueError("CUSTODY_REOPEN_HOLD")


def _map(pairs):
    row = dict(pairs)
    _need(len(row) == len(pairs))
    return row


def _encode(value):
    # Existing S3 probe's canonical JSON-lines envelope.
    return canonical(value) + b"\n"


def _json(data):
    return json.loads(data, object_pairs_hook=_map)


def _hex(value, pattern=_HEX):
    return type(value) is str and pattern.fullmatch(value) is not None


def _text(value, cap):
    return type(value) is str and 0 < len(value.encode("utf-8")) <= cap and not any(
        ord(char) < 32 or ord(char) == 127 for char in value
    )


def _wire_profile(reserve):
    _need(type(reserve) is dict)
    if reserve.keys() == _RESERVE_FIELDS:
        return None
    _need(reserve.keys() == _RESERVE_FIELDS | {"wire_profile"}
          and type(reserve["wire_profile"]) is str and reserve["wire_profile"] == _DUAL_UNSENT_PROFILE
          and type(reserve["current"]) is str and reserve["current"] == "REVISION")
    return _DUAL_UNSENT_PROFILE


def _pair(request, response, reserve):
    profile = _wire_profile(reserve)
    _need(0 < len(request) <= 16385 and 0 < len(response) <= 16384
          and all(frame.endswith(b"\n") and frame.count(b"\n") == 1
                  for frame in (request, response)))
    call, reply = _json(request.decode("utf-8")), _json(response.decode("utf-8"))
    _need(type(call) is dict and call.keys() == {"jsonrpc", "id", "method", "params"}
          and call["jsonrpc"] == "2.0" and call["method"] == "tools/call")
    ident = call["id"]
    _need(type(ident) in (str, int))
    params = call["params"]
    _need(type(params) is dict and params.keys() <= {"name", "arguments", "_meta"}
          and params["name"] == "local_confirmed_intent_preview"
          and params.get("arguments") in (None, {}))
    # The fixed VS Code host sends _meta even when it has no fields. The
    # progress token is transport correlation only; do not give it authority
    # or remove it from the sealed raw request.
    if "_meta" in params:
        meta = params["_meta"]
        _need(type(meta) is dict and meta.keys() <= {"progressToken"})
        if "progressToken" in meta:
            _need(_hex(meta["progressToken"], _PROGRESS_TOKEN))
    _need(type(reply) is dict and reply.keys() == {"jsonrpc", "id", "result"}
          and reply["jsonrpc"] == "2.0" and type(reply["id"]) is type(ident) and reply["id"] == ident)
    result = reply["result"]
    _need(type(result) is dict and result.keys() == {"isError", "content"} and result["isError"] is False)
    content = result["content"]
    _need(type(content) is list and len(content) == 1 and type(content[0]) is dict
          and content[0].keys() == {"type", "text"} and content[0]["type"] == "text"
          and type(content[0]["text"]) is str)
    body = _json(content[0]["text"])
    fields = {"status", "current", "intent"}
    if profile == _DUAL_UNSENT_PROFILE:
        fields.add("draft_status")
    _need(type(body) is dict and body.keys() == fields
          and body["status"] == "LOCAL_PREVIEW_ONLY" and body["current"] == reserve["current"]
          and type(body["intent"]) is list and 2 <= len(body["intent"]) <= 8)
    if profile == _DUAL_UNSENT_PROFILE:
        _need(body["draft_status"] == "UNSENT")
    seen, total = set(), 0
    for index, row in enumerate(body["intent"]):
        _need(type(row) is dict and row.keys() == {"role", "text"}
              and row["role"] == ("confirmed" if index else "goal") and _text(row["text"], 1024))
        value = row["text"]
        total += len(value.encode("utf-8"))
        _need(value.strip() and value not in seen and total <= 4096
              and not any(category(char) in ("Cc", "Cf", "Zl", "Zp") for char in value))
        seen.add(value)
    _need(digest(_encode(body)) == reserve["expected_body_sha256"])


def _verify(raw, reserve, expected):
    _need(type(raw) is bytes and 0 < len(raw) <= _MAX and digest(raw) == expected)
    parts = _json(raw.decode("utf-8"))
    _need(type(parts) is list and len(parts) == 4 and all(type(x) is str for x in parts)
          and _encode(parts) == raw)
    before, request, response, end = (x.encode("utf-8") for x in parts)
    _need(before == _encode(reserve) and end == _encode(dict(
        occurrence=reserve["occurrence"], terminal="CLEAN", reserve_sha256=digest(before),
        request_sha256=digest(request), response_sha256=digest(response),
        sender_exit=0, responder_exit=0)))
    _pair(request, response, reserve)


def _validated_pins(pin, reserve):
    _need(type(pin) is dict and type(reserve) is dict)
    pin, reserve = dict(pin), dict(reserve)
    profile = _wire_profile(reserve)
    if profile is None:
        _need(pin.keys() == _PIN_FIELDS)
    else:
        _need(pin.keys() == _PIN_FIELDS | {"wire_profile"}
              and type(pin["wire_profile"]) is str and pin["wire_profile"] == profile)
    _need(_hex(pin["version"], _VERSION) and _text(pin["key"], 1024)
          and pin["version"] != "null" and type(pin["size"]) is int and 0 < pin["size"] <= _MAX
          and all(_hex(pin[x]) for x in ("version_sha256", "sha256", "binding"))
          and _hex(reserve["expected_body_sha256"])
          and _hex(pin["occurrence"], _OCCURRENCE)
          and digest(pin["version"].encode("utf-8")) == pin["version_sha256"]
          and pin["current"] in ("ORIGINAL", "REVISION"))
    _project_id(pin["project_id"])
    _need(all(pin[x] == reserve[x] for x in ("project_id", "current", "binding", "occurrence")))
    return pin, reserve


def _retained_version(pin, reserve, version, raw):
    _need(type(version) is str and version == pin["version"]
          and type(raw) is bytes and len(raw) == pin["size"])
    _verify(raw, reserve, pin["sha256"])


def verify_retained_version(*, pin, reserve, version, raw):
    """Validate one already-obtained exact version, without I/O or authority.

    The caller must obtain its expected pin and raw bytes separately. This
    result provides no proof of live project state or custodian identity.
    """
    try:
        pin, reserve = _validated_pins(pin, reserve)
        _retained_version(pin, reserve, version, raw)
    except _CAUGHT:
        return "UNKNOWN"
    return "LOCAL_RETAINED_VERSION_MATCH"


def verify_reopened_evidence(*, pin, reserve, open_current, get_exact_version):
    """Return controller metadata, never authorize or retry a handoff.

    Callers supply an independently obtained pin and a private guarded reopen callback.
    The exact-version callback may return (version, bytes) or raise OSError/TimeoutError;
    it must not discover the latest version, upload, or resend a task.
    """
    try:
        pin, reserve = _validated_pins(pin, reserve)
        # The existing guarded selection callback predates the dual layout.
        # Do not let its legacy proof stand in for dual installed admission.
        _need(_wire_profile(reserve) is None)
        def current_matches(row):
            return (type(row) is dict
                    and row.keys() == {"status", "project_id", "current", "binding_sha256", "nonce"}
                    and row["status"] == "LOCAL_FOLDER_SELECTION_V1"
                    and _hex(row["nonce"], _OCCURRENCE)
                    and row["project_id"] == pin["project_id"] and row["current"] == pin["current"]
                    and row["binding_sha256"] == pin["binding"])
        _need(current_matches(open_current()))
        item = get_exact_version(pin["key"], pin["version"])
        _need(type(item) is tuple and len(item) == 2)
        version, raw = item
        _retained_version(pin, reserve, version, raw)
        # Guarded read again rather than reporting success for a draft replaced during retrieval.
        _need(current_matches(open_current()))
    except _CAUGHT:
        return "UNKNOWN"
    # Only a local consistency match at two observations, not attestation of source,
    # process exit or continuous project immutability.
    return "LOCAL_EXACT_VERSION_MATCH"
