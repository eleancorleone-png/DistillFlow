"""Read-only attribution of R34 provider counters to a pinned set of attempts.

Trust boundary: the operator retains the current campaign database, installation
and requested IDs. Integrity checks do not prove provenance or prevent rollback.
Never a bill, a physical-token observation, a quality gate or a retry decision.
"""
from collections import Counter
from dataclasses import astuple
import re

from ._ollama import InferenceError, count, digest, is_digest, require, wire
from .deepseek import Budget, DeepSeek, _parse, _RATES, _VERSION
from .economic_routing import _bands, _usage
from .file_personal import FileInstallation


_ID = re.compile(r"r33-[0-9a-f]{32}")
_SCOPE = ("project_sha256", "task_sha256", "manifest_sha256", "settings_sha256",
          "prompt_sha256", "request_sha256", "selection_sha256")
_RESULT = ("provider_id_sha256", "response_sha256", "result_sha256")
_COUNTS = ("input", "output", "total", "cached_input", "uncached_input")
_DETAILS = ("reasoning", "safety")


def _decode(attempt, body, checksum):
    require(type(body) is bytes and len(body) <= 8192 and digest(body) == checksum,
            "LEDGER")
    row = _parse(body)
    require(type(attempt) is str and _ID.fullmatch(attempt) and row["attempt_id"] == attempt
            and wire(row) == body and all(is_digest(row[k]) for k in _SCOPE)
            and row["tariff"] == _VERSION and row["model"] in _RATES
            and count(row["max_tokens"], 8192)
            and row["semantics"] == "deepseek.chat.completions/v1", "LEDGER")
    if row["status"] == "COMPLETE":
        # Use the exact R35 R34-receipt validator (cache partition, totals,
        # model limits, rate version and both price bands); finish != stop
        # still incurred usage. No quality filtering or reasoning double count.
        require(row["finish"] in ("stop", "length", "content_filter",
                                  "insufficient_system_resource")
                and "failure" not in row, "LEDGER")
        usage, peak = _usage(row)
        require(usage == row["usage"], "LEDGER")
        return row, peak

    status = row["status"]
    require(status in ("APPROVED", "UNKNOWN")
            and all(row[k] is None for k in ("usage", "finish", "response_sha256",
                                             "result_sha256", "priced_cny"))
            and "provider_id_sha256" not in row, "LEDGER")
    if status == "APPROVED":
        require(count(row["generate_requests"], 0) == 0 and "failure" not in row, "LEDGER")
    else:
        require(row["generate_requests"] is None, "LEDGER")
    return row, None


def _snapshot(provider, wanted):
    # One R34 read transaction, not a set of independent single-row reads.
    # Check provider-ID collisions campaign-wide, including unrequested
    # projects, without disclosing their IDs, counts, projects or receipts.
    ids, rows = Counter(), {}
    try:
        with provider._budget._db() as db:
            for record in db.execute("SELECT id,body,checksum FROM attempts"):
                row, peak = _decode(*record)
                if peak is not None:
                    ids[row["provider_id_sha256"]] += 1
                key = row["attempt_id"]
                if key in wanted and row["project_sha256"] == provider._scope:
                    require(key not in rows, "LEDGER")
                    rows[key] = row, peak
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        raise InferenceError("LEDGER_HOLD") from None
    return ids, rows


def reconcile_usage(provider, *, attempt_ids):
    """Reconcile exactly a nonempty tuple of approved project attempt IDs.

    Invalid campaign data raises InferenceError; unresolved, unsent, absent
    and ambiguous attempts retain their places. MISSING also covers foreign
    IDs. Only COMPLETE means every requested attempt has usable counters.
    Missing optional detail counters stay None, not zero. No model access.
    """
    require(type(provider) is DeepSeek and type(provider._budget) is Budget
            and type(provider._installation) is FileInstallation
            and provider._scope == digest(wire(["DistillFlow/34", *astuple(provider._installation)])),
            "SCOPE")
    require(type(attempt_ids) is tuple and attempt_ids and
            all(type(a) is str and _ID.fullmatch(a) for a in attempt_ids)
            and len(set(attempt_ids)) == len(attempt_ids), "ATTEMPT_SET")
    ids, rows = _snapshot(provider, set(attempt_ids))
    usable, attempts, peak = [], [], 0
    for key in attempt_ids:
        entry = dict(attempt_id=key, status="MISSING")
        attempts.append(entry)
        if key not in rows:
            continue
        row, fee = rows[key]
        entry["status"] = row["status"]
        if fee is None:
            continue
        if ids[row["provider_id_sha256"]] != 1:
            entry["status"] = "PROVIDER_ID_CONFLICT"
            continue
        usable.append(row["usage"])
        peak += fee
        entry.update({k: row[k] for k in (*_SCOPE, *_RESULT, "model", "finish", "usage")})
        entry["tariff_cny"] = _bands(fee)

    subtotal = None
    if usable:
        subtotal = {k: sum(u[k] for u in usable) for k in _COUNTS}
        subtotal["generate_requests"] = len(usable)
        for k in _DETAILS:
            subtotal[k] = (sum(u[k] for u in usable)
                           if all(u[k] is not None for u in usable) else None)
    complete = len(usable) == len(attempt_ids)
    return dict(scope="PINNED_PROJECT_ATTEMPTS_ONLY", project_sha256=provider._scope,
                attempt_set_sha256=digest(wire([provider._scope, sorted(attempt_ids)])),
                status="COMPLETE" if complete else "HOLD", complete=complete,
                attempts=attempts, known_subtotal=subtotal, totals=subtotal if complete else None,
                tariff=_VERSION, known_tariff_cny=_bands(peak) if usable else None,
                tariff_cny=_bands(peak) if complete else None, actual_bill_cny=None,
                authorized_dispatch=False)
