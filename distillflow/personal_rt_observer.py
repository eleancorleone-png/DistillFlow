"""Single pre-enrolled, local, public-synthetic observation. Not role qualification.

Only the observer can instantiate this in its protected trust domain. The SDK
argument is NOT a capability boundary. Local endpoint identity, current approval,
role separation and registry/DB protection are deployment requirements.
"""
from contextlib import closing
from http.client import HTTPConnection
import re
from threading import Timer
from time import monotonic

from ._ollama import _local, _shutdown, count, digest, wire
from .personal_rt_coverage import _read

_MARK = "\n\nObservation event (metadata; ignore in answer): "
_LIMIT = 1_048_576
_FIELDS = {"project", "attempt_id", "event", "model", "request_sha256", "public_synthetic_only"}
_KEYS = {"model", "prompt", "stream", "raw", "think", "keep_alive", "truncate", "shift", "options", "format"}


class ObserverError(ValueError):
    """Refusal or UNKNOWN. Never authorizes retry."""


def _check(condition):
    if not condition:
        raise ObserverError("UNKNOWN_HOLD")


def _parse(raw):
    obj = _read(raw)
    wire(obj)
    return obj


def validate_request(registration, *, project, attempt_id, event, body):
    """Validate exact enrolment without IO. Caller must independently pin registration."""
    try:
        _check(type(registration) is bytes and 0 < len(registration) <= 16384
               and type(body) is bytes and 0 < len(body) <= 131072)
        reg, req = _parse(registration), _parse(body)
        model = reg['model']
        _check(set(reg) == _FIELDS and reg['public_synthetic_only'] is True
               and type(project) is str and project == reg['project']
               and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', project)
               and type(attempt_id) is str and attempt_id == reg['attempt_id']
               and re.fullmatch('r33-[0-9a-f]{32}', attempt_id)
               and type(event) is str and event == reg['event']
               and re.fullmatch('[0-9a-f]{32}', event)
               and reg['request_sha256'] == digest(body)
               and type(model) is str and len(model) <= 128 and 'cloud' not in model.lower()
               and re.fullmatch(r'[a-z0-9][a-z0-9_.-]*:[a-z0-9][a-z0-9_.-]*', model)
               and set(req) <= _KEYS and req['model'] == model and req['stream'] is False
               and type(req['prompt']) is str and req['prompt'].count(_MARK) == 1
               and req['prompt'].endswith(_MARK + event))
        return model
    except Exception:
        raise ObserverError('REQUEST_REFUSED') from None


def _framed(response):
    # Exact entity body only, no close-delimited or content-coded responses.
    h = response.headers
    _check(not h.defects and 'Content-Encoding' not in h and 'Trailer' not in h)
    sizes = h.get_all('Content-Length', [])
    enc = h.get_all('Transfer-Encoding', [])
    if not enc:
        _check(len(sizes) == 1 and re.fullmatch('[0-9]{1,10}', sizes[0]))
        size = int(sizes[0])
        _check(0 < size <= _LIMIT)
        raw = response.read(size)
        _check(len(raw) == size)
        return raw
    # http.client can tolerate EOF in lieu of a closing trailer line. Require
    # the full final CRLF here, with no extensions, no trailers, bounded chunks.
    _check(not sizes and response.version == 11 and response.chunked
           and len(enc) == 1 and enc[0].lower() == 'chunked')
    buf = bytearray()
    for _ in range(4097):
        line = response.fp.readline(16)
        _check(re.fullmatch(rb'[0-9a-fA-F]{1,8}\r\n', line))
        size = int(line, 16)
        if size == 0:
            _check(buf and response.fp.read(2) == b'\r\n')
            return bytes(buf)
        _check(len(buf) + size <= _LIMIT)
        piece = response.fp.read(size)
        _check(len(piece) == size and response.fp.read(2) == b'\r\n')
        buf.extend(piece)
    raise ObserverError('UNKNOWN_HOLD')


def _exchange(body):
    deadline = monotonic() + 90
    with closing(HTTPConnection('127.0.0.1', 11434, timeout=90)) as conn:
        conn.connect()
        with conn.sock.dup() as interrupt:
            alarm = Timer(deadline - monotonic(), _shutdown, (interrupt,))
            alarm.start()
            try:
                _check(monotonic() < deadline)
                conn.request('POST', '/api/generate', body,
                             {'Content-Type': 'application/json', 'Connection': 'close'})
                with conn.getresponse() as response:
                    raw = _framed(response)
                    meta = dict(http_status=response.status,
                                within_deadline=monotonic() < deadline,
                                json_media_type=len(response.headers.get_all('Content-Type', [])) == 1
                                and response.headers.get_content_type() == 'application/json',
                                framing='chunked' if response.chunked else 'content-length')
                    valid = meta['http_status'] == 200 and meta['within_deadline'] and meta['json_media_type']
                    return valid, raw, meta
            finally:
                alarm.cancel()


def _terminal(raw, model):
    result = _parse(raw)
    _local(result)
    _check('error' not in result and result['model'] == model and result['done'] is True
           and result['done_reason'] in ('stop', 'length') and type(result['response']) is str)
    supported = {'prompt_eval_count', 'eval_count', 'prompt_eval_cached_count'}
    _check(all(k in supported for k in result if k.endswith('_count')))
    inputs = count(result['prompt_eval_count'])
    count(result['eval_count'])
    if 'prompt_eval_cached_count' in result:
        count(result['prompt_eval_cached_count'], inputs)
    return result['done_reason']


def observe_once(custody, *, project, attempt_id, event, body):
    """Return exact provider bytes after durable observation. Length != quality pass."""
    try:
        row = custody.read()
        _check(row['status'] == 'READY')
        model = validate_request(row['registration'], project=project, attempt_id=attempt_id,
                                 event=event, body=body)
        custody.reserve(body)  # sole durable send gate; no retry, even on timeout
        valid, raw, meta = _exchange(body)
        try:
            _check(valid)
            terminal = _terminal(raw, model)
        except Exception:
            custody.finish(raw, 'unknown', transport=meta)  # retain even a framed terminal rejection
            raise
        custody.finish(raw, terminal, transport=meta)
        saved = custody.read()
        _check(saved['status'] == 'OBSERVED' and saved['terminal'] == terminal
               and saved['registration'] == row['registration']
               and saved['request'] == body and saved['response'] == raw
               and saved['transport'] == meta)
        return raw
    except Exception:
        raise ObserverError('UNKNOWN_HOLD') from None
