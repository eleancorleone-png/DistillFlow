"""One approved request at a time, under a trusted local operator and current DB."""
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass, field
import json
from pathlib import Path
import re
import secrets
import sqlite3
from time import monotonic, perf_counter_ns
from weakref import WeakSet

from . import _ollama
from ._ollama import InferenceError, count, digest, require, wire
from .file_personal import FileInstallation
from .local_context import LocalContext
from ._inference_cost import account, compare_arms


@dataclass(frozen=True, eq=False)
class InferenceApproval:
    attempt_id: str
    payload: bytes = field(repr=False)


def _prepare(view, task, selection, config):
    require(type(task) is str and 0 < len(task) <= 8192 and task.strip()
            and type(selection) is tuple and len(selection) <= 16, "TASK_OR_SELECTION")
    blocks, sources = [], []
    used = 0
    try:
        require(len(task.encode("utf-8")) <= 8192, "TASK_LIMIT")
        for item in selection:
            require(type(item) is tuple and len(item) in (3, 4), "SLICE")
            label, offset, length = item[:3]
            previous = item[3] if len(item) == 4 else False
            piece = view.read(label, offset=offset, length=length, previous=previous)
            used += length
            require(length and used <= 65536, "CONTEXT_LIMIT")
            version = "previous" if previous else "current"
            blocks.append(f"--- {label} ({version}, byte {offset}) ---\n"
                          + piece["data"].decode("utf-8") + "\n")
            sources.append([label, offset, length, previous, piece["snapshot"], piece["sha256"]])
        prompt = "".join(blocks) + ("--- Task ---\n" if blocks else "") + task
        raw = prompt.encode("utf-8")
        payload = wire(dict(config, prompt=prompt))
    except UnicodeError:
        raise InferenceError("STRICT_UTF8_REQUIRED") from None
    require(len(payload) <= 131072, "REQUEST_LIMIT")
    facts = dict(task_sha256=digest(task.encode("utf-8")), manifest_sha256=view._manifest,
                 selection_sha256=digest(wire(sources)), context_bytes=used,
                 prompt_sha256=digest(raw), prompt_bytes=len(raw),
                 request_sha256=digest(payload), request_bytes=len(payload),
                 settings_sha256=digest(wire(config)))
    return payload, facts


def _load(db, scope, attempt):
    require(type(attempt) is str and re.fullmatch("r33-[0-9a-f]{32}", attempt), "ATTEMPT")
    record = db.execute("SELECT body, checksum FROM attempts WHERE id=?", (attempt,)).fetchone()
    require(record is not None, "UNKNOWN_ATTEMPT")
    body, checksum = record
    require(type(body) is bytes and len(body) <= 8192 and digest(body) == checksum, "LEDGER")
    row = json.loads(body)
    require(row["project_sha256"] == scope and row["attempt_id"] == attempt, "BINDING")
    return row


def _save(db, row, *, new=False):
    body = wire(row)
    statement = ("INSERT INTO attempts(body,checksum,id) VALUES(?,?,?)" if new else
                 "UPDATE attempts SET body=?, checksum=? WHERE id=?")
    require(db.execute(statement, (body, digest(body), row["attempt_id"])).rowcount == 1,
            "LEDGER")


def _matches(expected, observed):
    # Structural comparison preserves int/bool distinctions and bounds traversal.
    if type(expected) is not type(observed):
        return False
    if type(expected) is dict:
        return (len(expected) == len(observed) and expected.keys() == observed.keys()
                and all(_matches(v, observed[k]) for k, v in expected.items()))
    return expected == observed


class LocalInference:
    """A separate ledger, never a State, Meter or FILE database."""

    def __init__(self):
        raise InferenceError("USE_INITIALIZE_OR_OPEN")

    @classmethod
    def _handle(cls, path, installation):
        path = Path(path)
        require(path.is_absolute() and re.fullmatch("[A-Za-z]:", path.drive)
                and path.suffix == ".sqlite3" and ".." not in path.parts
                and ":" not in str(path)[2:] and not path.is_reserved(), "LOCAL_DATABASE")
        require(type(installation) is FileInstallation, "INSTALLATION")
        self = object.__new__(cls)
        self._uri = path.as_uri()
        self._installation = installation
        self._scope = digest(wire(["DistillFlow/33", *astuple(installation)]))
        self._pending = WeakSet()
        return self

    @classmethod
    def initialize(cls, path, *, installation):
        """Exclusive creation. Retain the path and FILE pin independently."""
        self = cls._handle(path, installation)
        try:
            with Path(path).open("xb"):
                pass
        except OSError:
            raise InferenceError("EXCLUSIVE_CREATE") from None
        with self._db(write=True, init=True) as db:
            db.execute("CREATE TABLE project(scope TEXT PRIMARY KEY)")
            db.execute("INSERT INTO project VALUES(?)", (self._scope,))
            db.execute("CREATE TABLE attempts(id TEXT PRIMARY KEY, body BLOB NOT NULL,"
                       " checksum TEXT NOT NULL)")
        return self

    @classmethod
    def open(cls, path, *, installation):
        self = cls._handle(path, installation)
        with self._db():
            return self

    @contextmanager
    def _db(self, *, write=False, init=False):
        mode = "rw" if write else "ro"
        try:
            with closing(sqlite3.connect(self._uri + "?mode=" + mode, uri=True,
                                         isolation_level=None, timeout=5)) as db:
                if write:
                    db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if not init:
                    require(db.execute("SELECT scope FROM project").fetchmany(2)
                            == [(self._scope,)], "WRONG_PROJECT")
                yield db
                db.commit()
        except sqlite3.Error:
            raise InferenceError("LEDGER_HOLD") from None

    def approve_new(self, view, *, task, selection, model, artifact_sha256, port,
                    num_ctx=4096, num_predict=128, timeout=60, fixture=False, estimate=None, json_output=False):
        """Approve one fresh prompt and local artifact. No network operations."""
        start = perf_counter_ns()
        require(type(view) is LocalContext and view._installation == self._installation
                and view._views is not None, "CONTEXT_SCOPE")
        config = _ollama.settings(model, artifact_sha256, port, num_ctx, num_predict,
                                  timeout, fixture, json_output=json_output)
        if estimate is not None:
            require(type(estimate) is tuple and len(estimate) == 2, "ESTIMATE")
            estimate = dict(input=count(estimate[0]), output=count(estimate[1]))
        payload, facts = _prepare(view, task, selection, config)
        approval = InferenceApproval("r33-" + secrets.token_hex(16), payload)
        row = dict(attempt_id=approval.attempt_id, project_sha256=self._scope,
                   status="APPROVED", synthetic=fixture, model=model, port=port,
                   artifact_sha256=artifact_sha256, timeout=timeout, estimate=estimate,
                   semantics=("ollama.generate.raw/v1" if config["raw"] else
                              "ollama.generate.native-template/v1"),
                   generate_requests=0, usage=None, finish=None,
                   response_sha256=None, result_sha256=None, provider_ns=None,
                   timing=dict(prepare_ns=perf_counter_ns() - start,
                               preflight_ns=None, generate_ns=None), **facts)
        with self._db(write=True) as db:
            _save(db, row, new=True)
        self._pending.add(approval)
        return approval

    def generate(self, approval, *, _before_post=None, _protected_send=None):
        """Consume the live approval once. A durable UNKNOWN precedes even preflight."""
        require(type(approval) is InferenceApproval and approval in self._pending, "APPROVAL")
        require(_protected_send is None or (callable(_protected_send) and _before_post is None),
                "Q01_PROTECTED_TRANSPORT")
        attempt, payload = approval.attempt_id, approval.payload
        with self._db(write=True) as db:
            row = _load(db, self._scope, attempt)
            require(row["status"] == "APPROVED" and type(payload) is bytes
                    and digest(payload) == row["request_sha256"], "ALREADY_USED_OR_CHANGED")
            row["status"] = "UNKNOWN"
            # Count generate POSTs, not qualifier requests. A durable UNKNOWN
            # conservatively retains the possibility of a send after this point.
            row["generate_requests"] = None
            _save(db, row)
        self._pending.discard(approval)
        answer = None
        deadline = monotonic() + row["timeout"]
        start = perf_counter_ns()
        try:
            if _protected_send is None:
                _ollama.qualify(row, deadline)
            # Protected mode must not open a socket. The pinned receiver owns
            # model qualification and egress, including any metadata requests.
        except _ollama.TRANSPORT_ERRORS:
            row["status"] = "REJECTED"
            row["generate_requests"] = 0
        row["timing"]["preflight_ns"] = perf_counter_ns() - start
        if row["status"] != "REJECTED":
            start = perf_counter_ns()
            try:
                if _protected_send is not None:
                    require(monotonic() < deadline, "TIMEOUT")
                    raw = _protected_send(payload, deadline)
                    require(monotonic() < deadline, "TIMEOUT")
                    answer, result = _ollama.parse_protected_reply(row, raw)
                elif _before_post is None:
                    answer, result = _ollama.generate(row, deadline, payload)
                else:
                    answer, result = _ollama.generate(row, deadline, payload, before_post=_before_post)
                row.update(status="COMPLETE", generate_requests=1, **result)
            except _ollama.TRANSPORT_ERRORS:
                pass  # Failure after possible send is always UNKNOWN.
            row["timing"]["generate_ns"] = perf_counter_ns() - start
        with self._db(write=True) as db:
            prior = _load(db, self._scope, attempt)
            require(prior["status"] == "UNKNOWN"
                    and prior["request_sha256"] == row["request_sha256"], "LEDGER_HOLD")
            _save(db, row)
        return dict(receipt=row, response=answer)

    def reconcile(self, attempt_id, *, receipt=None):
        """Read only. Optional supplied receipt must exactly match this attempt."""
        with self._db() as db:
            row = _load(db, self._scope, attempt_id)
        require(receipt is None or _matches(row, receipt), "RECEIPT_MISMATCH")
        return row

    def account(self, attempt_id, *, rate=None, fee=None):
        return account(self.reconcile(attempt_id), rate, fee)

    def compare(self, baseline_id, candidate_id, *, evaluator, quality, rate=None,
                fees=(None, None)):
        return compare_arms(self.reconcile(baseline_id), self.reconcile(candidate_id),
                            evaluator, quality, rate, fees)