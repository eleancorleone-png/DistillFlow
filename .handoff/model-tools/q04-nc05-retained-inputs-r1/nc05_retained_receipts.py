"""NC05 retained-terminal evidence join only: no authorization or OS action.

Trusted caller supplies scope and two independent protected digest pins.
A protected same-attempt sequence (not local wall clocks) sequences readings.
No local stdout content, process exit, or role label proves qualification.
"""
import hashlib
import hmac
import json
import re

_ROLES = {"server", "client"}
_LIMIT = 16384


def _fields(d, names):
    return type(d) is dict and set(d) == names


def _hex(s):
    return type(s) is str and bool(re.fullmatch(r"[0-9a-f]{64}", s))


def _id(s):
    return type(s) is str and bool(re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", s))


def _seq(n):
    return type(n) is int and 0 < n <= 2**63 - 1


def _matches(raw, pin, allow_empty=False):
    return (type(raw) is bytes and (0 if allow_empty else 1) <= len(raw) <= _LIMIT
            and _hex(pin) and hmac.compare_digest(hashlib.sha256(raw).hexdigest(), pin))


def _no_duplicates(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate name")
        d[k] = v
    return d


def _parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates)


def join_retained(scope, launcher_raw, launcher_pin, captured_raw,
                  observer_raw, observer_pin):
    """Return a bounded classification; do not call the supervisor from it.

    Scope wraps host, epoch, release, generation and nonce in one frozen
    attempt digest, approved actor/observer IDs, and exact role image pins.
    Both pins must be authenticated independently of the supplied byte
    strings. 'held_object' is a protected opaque reference, never a PID
    or live handle. The observer reads the exact sealed launcher original
    and role byte streams under separately validated read-only authority.
    """
    result = {"status": "hold", "retained_terminal_evidence_bound": False,
              "direct_query_matches_bound": 0}
    if (not _fields(scope, {"attempt", "actor", "observer", "images"})
            or not _hex(scope["attempt"]) or not _id(scope["actor"])
            or not _id(scope["observer"]) or scope["actor"] == scope["observer"]
            or not _fields(scope["images"], _ROLES)
            or not all(_hex(v) for v in scope["images"].values())
            or len(set(scope["images"].values())) != len(_ROLES)
            or not _fields(captured_raw, _ROLES)
            or not _matches(launcher_raw, launcher_pin)
            or not _matches(observer_raw, observer_pin)):
        return result

    try:
        launch, read = _parse(launcher_raw), _parse(observer_raw)
    except (ValueError, RecursionError):
        return result
    if (not _fields(launch, {"attempt", "actor", "terminal_seq", "roles"})
            or launch["attempt"] != scope["attempt"] or launch["actor"] != scope["actor"]
            or not _seq(launch["terminal_seq"]) or not _fields(launch["roles"], _ROLES)
            or not _fields(read, {"attempt", "observer", "terminal_seq", "read_seq",
                                  "launcher_sha256", "stdout"})
            or read["attempt"] != scope["attempt"] or read["observer"] != scope["observer"]
            or read["launcher_sha256"] != launcher_pin or not _seq(read["terminal_seq"])
            or read["terminal_seq"] != launch["terminal_seq"] or not _seq(read["read_seq"])
            or read["read_seq"] <= launch["terminal_seq"] or not _fields(read["stdout"], _ROLES)):
        return result

    held, query_matches = set(), 0
    for role in sorted(_ROLES):
        entry, raw = launch["roles"][role], captured_raw[role]
        if (not _fields(entry, {"image_sha256", "terminal", "held_object",
                                "query", "exit_code", "stdout_terminal", "stdout_sha256"})
                or entry["image_sha256"] != scope["images"][role]
                or read["stdout"][role] != entry["stdout_sha256"]):
            return result
        if entry["terminal"] == "never_started_proven":
            if not (entry["held_object"] is None and entry["exit_code"] is None
                    and entry["stdout_sha256"] is None and raw is None
                    and entry["query"] == "not_applicable"
                    and entry["stdout_terminal"] == "not_applicable"):
                return result
            continue
        code, obj = entry["exit_code"], entry["held_object"]
        if (entry["terminal"] != "held_process_signaled" or not _hex(obj) or obj in held
                or entry["query"] not in ("direct_sampled_match", "unverified")
                or type(code) is not int or not 0 <= code <= 0xFFFFFFFF
                or entry["stdout_terminal"] != "eof_confirmed"
                or not _matches(raw, entry["stdout_sha256"], allow_empty=True)):
            return result
        held.add(obj)
        query_matches += entry["query"] == "direct_sampled_match"

    return {"status": "retained_terminal_receipts_joined_offline",
            "retained_terminal_evidence_bound": True,
            "direct_query_matches_bound": query_matches}
