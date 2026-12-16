"""Strict single-shot Ollama HTTP adapter. No URL, credentials or proxy inputs."""
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json
import re
import socket
from threading import Timer
from time import monotonic


class InferenceError(ValueError):
    """A refusal or hold. Never infer permission to send again."""


def require(ok, reason):
    if not ok:
        raise InferenceError(reason)


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(data):
    return sha256(data).hexdigest()


def is_digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def count(value, upper=2**31 - 1):
    require(type(value) is int and 0 <= value <= upper, "INVALID_COUNT")
    return value


def settings(model, artifact, port, num_ctx, num_predict, timeout, fixture, *, json_output=False):
    require(type(model) is str and len(model) <= 128 and "cloud" not in model.lower()
            and re.fullmatch(r"[a-z0-9][a-z0-9_.-]*:[a-z0-9][a-z0-9_.-]*", model)
            and is_digest(artifact), "LOCAL_TAG_AND_DIGEST_REQUIRED")
    require(type(port) is int and 1 <= port <= 65535 and type(fixture) is bool
            and type(timeout) in (int, float) and 0.05 <= timeout <= 300, "ENDPOINT")
    require(256 <= count(num_ctx, 32768) and 1 <= count(num_predict, 4096) < num_ctx,
            "OPTIONS")
    require(type(json_output) is bool, "JSON_OUTPUT")
    config = dict(model=model, raw=False, stream=False, think=False, keep_alive=0,
                  truncate=False, shift=False,
                  options=dict(temperature=0, top_k=1, seed=42, num_ctx=num_ctx,
                               num_predict=num_predict))
    if json_output:
        config["format"] = "json"
    return config


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "DUPLICATE_FIELD")
    return result


def _invalid(_):
    raise InferenceError("INVALID_NUMBER")


def _shutdown(sock):
    # Interrupt slow trickles too, even when HTTPResponse owns the socket.
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def _http(port, deadline, path, body=None, *, before_post=None):
    remaining = deadline - monotonic()
    require(remaining > 0, "TIMEOUT")
    limit = 262144 if path == "/api/generate" else 2097152
    with closing(HTTPConnection("127.0.0.1", port, timeout=remaining)) as conn:
        conn.connect()
        with conn.sock.dup() as interrupt:
            alarm = Timer(deadline - monotonic(), _shutdown, (interrupt,))
            alarm.start()
            try:
                require(monotonic() < deadline, "TIMEOUT")
                if before_post is not None:
                    require(path == "/api/generate" and body is not None, "POST_BOUNDARY")
                    before_post()
                    require(monotonic() < deadline, "TIMEOUT")
                conn.request("GET" if body is None else "POST", path, body,
                             {"Content-Type": "application/json", "Connection": "close"})
                with conn.getresponse() as response:
                    require(response.status == 200 and
                            response.headers.get_content_type() == "application/json", "HTTP")
                    length = response.getheader("Content-Length")
                    require(length is None or (length.isdecimal() and int(length) <= limit
                                               and not response.chunked), "LENGTH")
                    raw = response.read(limit + 1)
                    require(len(raw) <= limit and (length is None or len(raw) == int(length))
                            and monotonic() < deadline, "BODY")
            finally:
                alarm.cancel()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    require(type(data) is dict and "error" not in data, "PROVIDER")
    return data, digest(raw)


def _local(data):
    require(type(data) is dict and not any(k.lower().startswith(("remote", "cloud"))
                                           for k in data), "REMOTE_METADATA")


def qualify(row, deadline):
    model, port = row["model"], row["port"]
    tags, _ = _http(port, deadline, "/api/tags")
    _local(tags)
    models = tags.get("models")
    require(type(models) is list and all(type(item) is dict for item in models), "TAGS")
    matches = [item for item in models if model in (item.get("name"), item.get("model"))]
    require(len(matches) == 1, "LOCAL_TAG")
    tag = matches[0]
    _local(tag)
    require(tag.get("name") == tag.get("model", model) == model
            and tag.get("digest") == row["artifact_sha256"], "ARTIFACT")
    show, _ = _http(port, deadline, "/api/show", wire(dict(model=model)))
    _local(show)
    for entry in (tag, show):
        details = entry.get("details")
        _local(details)
        require(details.get("format") == "gguf", "LOCAL_GGUF")
    capabilities = show.get("capabilities")
    require(type(capabilities) is list and all(type(c) is str for c in capabilities)
            and "completion" in capabilities, "SHOW_CAPABILITIES")
    require(show.get("model", model) == model and show.get("name", model) == model
            and show.get("digest", row["artifact_sha256"]) == row["artifact_sha256"]
            and type(show.get("model_info")) is dict and show["model_info"], "SHOW")
    _local(show["model_info"])


def generate(row, deadline, payload, *, before_post=None):
    if before_post is None:
        data, result_hash = _http(row["port"], deadline, "/api/generate", payload)
    else:
        data, result_hash = _http(row["port"], deadline, "/api/generate", payload, before_post=before_post)
    return _generated(row, data, result_hash)


def parse_protected_reply(row, raw):
    """Parse the exact bytes returned by the protected receiver, without I/O."""
    require(type(raw) is bytes and 0 < len(raw) <= 262144, "BODY")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    require(type(data) is dict and "error" not in data, "PROVIDER")
    return _generated(row, data, digest(raw))


def _generated(row, data, result_hash):
    _local(data)
    answer = data.get("response")
    require(data.get("model") == row["model"] and data.get("done") is True
            and data.get("done_reason") in ("stop", "length") and type(answer) is str,
            "INCOMPLETE_RESPONSE")
    supported = {"prompt_eval_count", "eval_count", "prompt_eval_cached_count"}
    require(all(k in supported for k in data if k.endswith("_count")), "UNKNOWN_COUNTER")
    inp = count(data.get("prompt_eval_count"))
    out = count(data.get("eval_count"))
    cached = data.get("prompt_eval_cached_count")
    if cached is not None:
        count(cached, inp)
    usage = dict(input=inp, output=out, total=inp + out, cached_input=cached, reasoning=None)
    durations = {}
    for key in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration"):
        value = data.get(key)
        durations[key] = None if value is None else count(value, 2**63 - 1)
    return answer, dict(response_sha256=digest(answer.encode("utf-8")), usage=usage,
                        result_sha256=result_hash, finish=data["done_reason"],
                        provider_ns=durations)


TRANSPORT_ERRORS = (OSError, HTTPException, ValueError, RecursionError, OverflowError)