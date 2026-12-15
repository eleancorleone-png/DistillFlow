"""Paid, text-only DeepSeek Chat Completions, explicit trusted operator.

One current, non-rollback campaign database shared across all projects.
Only the operator may authorize public export and assign a NEW attempt key.
This is not an account-wide cap: no other clients, reset, or external charges
are controlled. Reconfirm CNY tariffs before use; never auto-recharge.
"""
from contextlib import closing, contextmanager
from dataclasses import astuple
from decimal import Decimal
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import sqlite3
import ssl
from time import perf_counter_ns
from weakref import WeakSet

from ._ollama import InferenceError, count, digest, require, wire, _unique, _invalid
from .file_personal import FileInstallation
from .local_context import LocalContext
from .local_inference import InferenceApproval, _load, _matches, _prepare, _save


# CNY nanoyuan per token: peak hit, miss, output, and maximum hold.
# https://api-docs.deepseek.com/zh-cn/quick_start/pricing/ 2026-12-16.
# 1,048,576 input at full miss plus 8,192 output, rounded UP. Off peak half.
_RATES = {"deepseek-flash": (40, 2000, 8000, 2_250_000_000),
          "deepseek-v4-pro": (300, 9000, 27000, 10_000_000_000)}
_VERSION = "CNY-2026-12-16/text-1"
_LIMIT = 100_000_000_000


def _money(nano):
    return "%d.%09d" % divmod(nano, 1_000_000_000)


def _price(model, usage):
    if not usage:
        return _RATES[model][3]
    hit, miss, out, bound = _RATES[model]
    n = usage["cached_input"] * hit + usage["uncached_input"] * miss + usage["output"] * out
    require(0 <= n <= bound, "RATE_LIMIT")
    return n


def _key():
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    require(re.fullmatch(r"[A-Za-z0-9_-]{20,200}", key), "CREDENTIAL_REQUIRED")
    return key


def _request(path, body=None):
    require((path in ("/user/balance", "/models") and body is None) or
            (path == "/chat/completions" and type(body) is bytes), "ENDPOINT")
    key = _key()
    # Never follow redirects, use proxies, allow a configurable host, or enable
    # environment-selected TLS key logging. No retries after any transport error.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    with closing(HTTPSConnection("api.deepseek.com", timeout=120, context=ctx)) as conn:
        conn.set_debuglevel(0)
        conn.request("GET" if body is None else "POST", path, body, {
            "Authorization": "Bearer " + key, "Content-Type": "application/json",
            "Connection": "close", "Accept": "application/json"})
        with conn.getresponse() as resp:
            require(resp.status == 200 and resp.headers.get_content_type() == "application/json",
                    "HTTP_" + str(resp.status))
            length = resp.getheader("Content-Length")
            require(length is None or (length.isdecimal() and int(length) <= 1048576
                                       and not resp.chunked), "LENGTH")
            raw = resp.read(1048577)
            require(0 < len(raw) <= 1048576 and (length is None or len(raw) == int(length))
                    and key.encode() not in raw, "INVALID_RESPONSE")
            return raw


def _parse(raw):
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    require(type(data) is dict and "error" not in data, "PROVIDER")
    return data


def _normalize(raw, model, limit):
    data = _parse(raw)
    uid, choices, usage = data.get("id"), data.get("choices"), data.get("usage")
    require(data.get("object") == "chat.completion" and data.get("model") == model
            and type(uid) is str and 1 <= len(uid) <= 256 and uid.strip()
            and type(choices) is list and len(choices) == 1 and type(choices[0]) is dict
            and type(usage) is dict and not usage.get("server_tool_use"), "RESPONSE")
    choice = choices[0]
    msg = choice.get("message")
    require(count(choice.get("index"), 0) == 0 and type(msg) is dict
            and msg.get("role") == "assistant" and not msg.get("tool_calls")
            and type(msg.get("content")) is str and choice.get("finish_reason") in
            ("stop", "length", "content_filter", "insufficient_system_resource"), "CHOICE")
    inp = count(usage.get("prompt_tokens"), 1048576)
    out = count(usage.get("completion_tokens"), limit)
    cached = count(usage.get("prompt_cache_hit_tokens"), inp)
    miss = count(usage.get("prompt_cache_miss_tokens"), inp)
    p = usage.get("prompt_tokens_details", {})
    c = usage.get("completion_tokens_details", {})
    require(inp and cached + miss == inp and count(usage.get("total_tokens")) == inp + out
            and type(p) is dict and type(c) is dict
            and count(p.get("cached_tokens", cached), inp) == cached, "USAGE")
    reasoning = count(c["reasoning_tokens"], out) if "reasoning_tokens" in c else None
    safety = count(c["safety_tokens"], out) if "safety_tokens" in c else None
    normalized = dict(input=inp, output=out, total=inp + out, cached_input=cached,
                      uncached_input=miss, reasoning=reasoning, safety=safety)
    price = _price(model, normalized)
    answer = msg["content"]
    return answer, dict(result_sha256=digest(raw), provider_id_sha256=digest(uid.encode()),
                        response_sha256=digest(answer.encode()), usage=normalized,
                        priced_cny=dict(peak=_money(price), off_peak=_money(price // 2),
                                        actual=None), finish=choice["finish_reason"])


class Budget:
    """Single R34 ledger. Reopen the original DB; never recreate on error."""
    def __init__(self):
        raise InferenceError("USE_INITIALIZE_OR_OPEN")

    @classmethod
    def initialize(cls, path):
        self = cls._handle(path)
        try:
            with Path(path).open("xb"):
                pass
        except OSError:
            raise InferenceError("EXCLUSIVE_CREATE") from None
        with self._db(write=True, init=True) as db:
            db.execute("CREATE TABLE campaign(version TEXT PRIMARY KEY)")
            db.execute("INSERT INTO campaign VALUES(?)", (_VERSION,))
            db.execute("CREATE TABLE attempts(id TEXT PRIMARY KEY, body BLOB NOT NULL,"
                       " checksum TEXT NOT NULL)")
        return self

    @classmethod
    def _handle(cls, path):
        path = Path(path)
        require(path.is_absolute() and re.fullmatch("[A-Za-z]:", path.drive)
                and path.suffix == ".sqlite3" and ".." not in path.parts
                and ":" not in str(path)[2:] and not path.is_reserved(), "LOCAL_DATABASE")
        self = object.__new__(cls)
        self._uri = path.as_uri()
        self._scope_ceiling = None
        return self

    @classmethod
    def open(cls, path, *, peak_ceiling_nano=None):
        """Reopen the same ledger, optionally with a lower cumulative bound.

        The bound applies to this handle, including existing spend and holds.
        It cannot reset balances or override the ledger/global bound.
        """
        require(peak_ceiling_nano is None or (type(peak_ceiling_nano) is int
                and 0 < peak_ceiling_nano <= _LIMIT), "SCOPED_BUDGET")
        self = cls._handle(path)
        self._scope_ceiling = peak_ceiling_nano
        self.summary()
        return self

    def _effective_ceiling(self):
        return _LIMIT if self._scope_ceiling is None else min(_LIMIT, self._scope_ceiling)

    @contextmanager
    def _db(self, *, write=False, init=False):
        try:
            mode = "rw" if write else "ro"
            with closing(sqlite3.connect(self._uri + "?mode=" + mode, uri=True,
                                         isolation_level=None, timeout=5)) as db:
                if write:
                    db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if not init:
                    require(db.execute("SELECT version FROM campaign").fetchmany(2)
                            == [(_VERSION,)], "CAMPAIGN")
                yield db
                db.commit()
        except sqlite3.Error:
            raise InferenceError("LEDGER_HOLD") from None

    def _total(self, db):
        total = unresolved = completed = 0
        for attempt, body, checksum in db.execute("SELECT id,body,checksum FROM attempts"):
            require(type(body) is bytes and len(body) <= 8192 and digest(body) == checksum,
                    "LEDGER")
            row = _parse(body)
            require(row.get("attempt_id") == attempt and row["model"] in _RATES
                    and row["tariff"] == _VERSION and row["status"] in
                    ("APPROVED", "UNKNOWN", "COMPLETE"), "LEDGER")
            if row["status"] == "COMPLETE":
                require(row.get("usage") and row["generate_requests"] == 1, "LEDGER")
                total += _price(row["model"], row["usage"])
                completed += 1
            elif row["status"] == "UNKNOWN":
                total += _price(row["model"], None)
                unresolved += 1
        return total, unresolved, completed

    def summary(self):
        with self._db() as db:
            total, unresolved, completed = self._total(db)
        limit = self._effective_ceiling()
        return dict(ceiling_cny=_money(limit), peak_plus_holds_cny=_money(total),
                    available_under_policy_cny=_money(max(0,limit-total)),
                    unresolved=unresolved, complete=completed, actual=None)


def _chat_payload(view, task, selection, model, max_tokens, json_output, thinking):
    """Pure request preview used by both R34 approval and the R36 edit SDK."""
    require(type(model) is str and model in _RATES and count(max_tokens, 8192) > 0
            and type(json_output) is bool and type(thinking) is bool, "OPTIONS")
    config = dict(model=model, max_tokens=max_tokens, stream=False,
                  thinking={"type": "enabled" if thinking else "disabled"})
    if not thinking:
        config["temperature"] = 0
    if json_output:
        config["response_format"] = {"type": "json_object"}
    local, facts = _prepare(view, task, selection, config)
    prompt = json.loads(local)["prompt"]
    payload = wire(dict(config, messages=[{"role": "user", "content": prompt}]))
    require(len(payload) <= 131072, "REQUEST_LIMIT")
    facts.update(request_sha256=digest(payload), request_bytes=len(payload))
    return payload, facts


class DeepSeek:
    """Trusted current local ledger plus explicitly approved public context."""
    def __init__(self, *, budget, installation):
        require(type(budget) is Budget and type(installation) is FileInstallation, "SCOPE")
        self._budget = budget
        self._installation = installation
        self._scope = digest(wire(["DistillFlow/34", *astuple(installation)]))
        self._pending = WeakSet()

    @staticmethod
    def models():
        models = _parse(_request("/models")).get("data")
        require(type(models) is list and all(type(m) is dict for m in models), "MODELS")
        return [m["id"] for m in models if m.get("id") in _RATES]

    @staticmethod
    def account_balance():
        data = _parse(_request("/user/balance"))
        items = data.get("balance_infos")
        require(type(items) is list and len(items) == 1 and type(items[0]) is dict
                and items[0].get("currency") == "CNY" and type(data.get("is_available")) is bool,
                "CNY_ACCOUNT")
        fields = {k: items[0].get(k) for k in ("total_balance","granted_balance","topped_up_balance")}
        require(all(type(v) is str and re.fullmatch(r"-?\d{1,14}(\.\d{1,16})?", v)
                    for v in fields.values()), "BALANCE")
        return dict(currency="CNY", is_available=data["is_available"], **fields)

    @staticmethod
    def attempt_id(attempt_key):
        """Derive the existing R34 id for read-only reconciliation, never for replay."""
        require(type(attempt_key) is str and re.fullmatch("[a-zA-Z0-9_.:-]{1,128}", attempt_key),
                "STABLE_KEY")
        # Reuse R33 ledger row format. Stable campaign key survives a changed project pin.
        return "r33-" + digest(wire(["DeepSeek/34", attempt_key]))[:32]

    def approve_new(self, view, *, task, selection, model="deepseek-flash", max_tokens=1024,
                    json_output=True, thinking=False, attempt_key, public_data, estimate=None):
        """Approve exactly these public bytes, a fresh stable campaign key and a tariff."""
        start = perf_counter_ns()
        require(public_data is True and type(view) is LocalContext
                and view._installation == self._installation and view._views is not None,
                "PUBLIC_CONTEXT_REQUIRED")
        attempt = self.attempt_id(attempt_key)
        if estimate is not None:
            require(type(estimate) is tuple and len(estimate) == 2, "ESTIMATE")
            estimate = dict(input=count(estimate[0]), output=count(estimate[1]))
        payload, facts = _chat_payload(view, task, selection, model, max_tokens,
                                       json_output, thinking)
        approval = InferenceApproval(attempt, payload)
        row = dict(attempt_id=attempt, project_sha256=self._scope, status="APPROVED",
                   model=model, max_tokens=max_tokens, estimate=estimate, tariff=_VERSION,
                   semantics="deepseek.chat.completions/v1", generate_requests=0,
                   usage=None, response_sha256=None, result_sha256=None, finish=None,
                   priced_cny=None, timing=dict(prepare_ns=perf_counter_ns()-start,
                                               generate_ns=None), **facts)
        with self._budget._db(write=True) as db:
            require(db.execute("SELECT 1 FROM attempts WHERE id=?", (attempt,)).fetchone()
                    is None, "ATTEMPT_EXISTS")
            _save(db, row, new=True)
        self._pending.add(approval)
        return approval

    def generate(self, approval):
        """Balance precheck only; durable maximum hold BEFORE a single possible POST."""
        require(type(approval) is InferenceApproval and approval in self._pending, "APPROVAL")
        attempt, payload = approval.attempt_id, approval.payload
        require(type(payload) is bytes and _key().encode() not in payload, "INVALID_EXPORT")
        balance = self.account_balance()
        with self._budget._db(write=True) as db:
            row = _load(db, self._scope, attempt)
            require(row["status"] == "APPROVED" and digest(payload) == row["request_sha256"],
                    "ALREADY_USED_OR_CHANGED")
            held, unresolved, _ = self._budget._total(db)
            reserve = _price(row["model"], None)
            require(balance["is_available"] and Decimal(balance["total_balance"]) >=
                    Decimal(_money(reserve)), "INSUFFICIENT_BALANCE")
            require(not unresolved and held + reserve <= self._budget._effective_ceiling(),
                    "BUDGET_HOLD")
            row.update(status="UNKNOWN", generate_requests=None)
            _save(db, row)
        self._pending.discard(approval)
        answer = raw = None
        start = perf_counter_ns()
        try:
            raw = _request("/chat/completions", payload)
            answer, result = _normalize(raw, row["model"], row["max_tokens"])
            row.update(status="COMPLETE", generate_requests=1, **result)
        except (OSError, HTTPException, ValueError, RecursionError, OverflowError) as err:
            row["failure"] = (str(err) if type(err) is InferenceError else type(err).__name__)
            # Keep the entire hold on all transport, protocol or counter uncertainty.
        row["timing"]["generate_ns"] = perf_counter_ns() - start
        with self._budget._db(write=True) as db:
            prior = _load(db, self._scope, attempt)
            require(prior["status"] == "UNKNOWN" and prior["request_sha256"] ==
                    row["request_sha256"], "LEDGER_HOLD")
            _save(db, row)
        return dict(receipt=row, response=answer, raw=raw)

    def reconcile(self, attempt_id, *, receipt=None):
        with self._budget._db() as db:
            row = _load(db, self._scope, attempt_id)
        require(receipt is None or _matches(row, receipt), "RECEIPT_MISMATCH")
        return row
