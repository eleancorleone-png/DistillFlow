"""Q01 Personal trial: hold the actual, pinned Windows campaign while auditing.

Scoped read-only evidence. File identity is not an authority credential.
A SQL read transaction is not the private q15/q16 or G16 guard.
"""
from contextlib import closing, ExitStack
from hashlib import sha256
import re
from secrets import token_hex
import sqlite3

from .cross_turn import LocalTurnAuthority, PreparedTurn
from .current_source_evidence import _pin_directory
from .deepseek import Budget, DeepSeek, _VERSION
from .file_personal import FilePersonalError, _boundary
from .r40_request_binding import reconcile_q01_context
from .turn_reuse import Hold
from .usage_reconciliation import _decode
from ._ollama import InferenceError


_HEX = re.compile(r"[0-9a-f]{64}")
_ATTEMPT = re.compile(r"r33-[0-9a-f]{32}")


def held_campaign_reconcile(turn, provider, *, campaign_path, campaign_file_id_sha256,
                            attempt_id, **capture):
    """Read the retained attempt and reconcile under one local pinned read window.

    The caller provides the previously retained Windows object identity digest
    (SHA-256 of the FILE engine's lower-case ASCII identity), not a hash of its
    contents and not a digest acquired automatically at reconciliation. Only
    rollback journal DELETE is admitted. The held file denies write sharing;
    a read transaction fixes the campaign rows during the R40 read-only join.
    No enrollment, write, retry, launch, network or physical meter.
    """
    held = dict(status="HOLD", native_gate_accepted=False,
                personal_gate_accepted=False, physical_tokens=None)
    if (type(turn) is not PreparedTurn or type(provider) is not DeepSeek
            or type(provider._budget) is not Budget
            or type(turn._session._authority) is not LocalTurnAuthority
            or type(campaign_file_id_sha256) is not str
            or not _HEX.fullmatch(campaign_file_id_sha256)
            or type(attempt_id) is not str or not _ATTEMPT.fullmatch(attempt_id)):
        return dict(held, reason="Q01_CAMPAIGN_SCOPE")
    labels = tuple(x[0] for x in turn._selection)
    try:
        with turn._session._grant("read", labels) as granted:
            if granted is not True:
                return dict(held, reason="CURRENT_EVIDENCE_READ_NOT_AUTHORIZED")
            with _boundary() as engine, ExitStack() as stack:
                file = engine.local_path(str(campaign_path))
                uri = file.as_uri()
                if uri != provider._budget._uri:
                    return dict(held, reason="Q01_CAMPAIGN_PATH")
                for parent in reversed(file.parents):
                    if parent != parent.parent:
                        stack.enter_context(_pin_directory(engine, parent))
                engine.require_long_path(file)
                handle, info = stack.enter_context(engine.held(file))
                if sha256(info[0].encode("ascii")).hexdigest() != campaign_file_id_sha256:
                    return dict(held, reason="Q01_CAMPAIGN_OBJECT")
                # Quiescent lane only: reject any journal/WAL/SHM sidecar
                # without opening its content or triggering recovery.
                engine.check_sidecars(file, fresh=True)
                # Inspect the SQLite format on the held handle, before SQLite
                # could attach WAL-sidecar state. No immutable/nolock bypass.
                buf, n = engine.c.create_string_buffer(100), engine.w.DWORD()
                if (not engine.read_file(handle, buf, 100, engine.c.byref(n), None)
                        or n.value != 100 or buf.raw[:16] != b"SQLite format 3\x00"
                        or buf.raw[18:20] != b"\x01\x01"):
                    return dict(held, reason="Q01_CAMPAIGN_MODE")
                with closing(sqlite3.connect(uri + "?mode=ro", uri=True, timeout=0,
                                             isolation_level=None)) as db:
                    db.execute("PRAGMA trusted_schema=OFF")
                    db.execute("PRAGMA query_only=ON")
                    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
                    db.execute("BEGIN")
                    if (db.execute("PRAGMA journal_mode").fetchone() != ("delete",)
                            or db.execute("SELECT version FROM campaign").fetchmany(2)
                               != [(_VERSION,)]):
                        return dict(held, reason="Q01_CAMPAIGN_MODE")
                    row = db.execute("SELECT id, body, checksum FROM attempts WHERE id=?",
                                     (attempt_id,)).fetchone()
                    if row is None:
                        return dict(held, reason="Q01_CAMPAIGN_ATTEMPT")
                    data, _ = _decode(*row)
                    if data["project_sha256"] != provider._scope or data["status"] != "COMPLETE":
                        return dict(held, reason="Q01_CAMPAIGN_ATTEMPT")
                    result = reconcile_q01_context(turn, provider, attempt_id=attempt_id, **capture)
                    if result["status"] != "READ_SEND_AND_PINNED_OBSERVATION_BOUND_NOT_QUALIFIED":
                        return dict(held, reason=result.get("reason", "Q01_RECONCILIATION_HOLD"))
                    if (data["request_sha256"] != result["request_sha256"]
                            or data["usage"] != result["provider_reported"]):
                        return dict(held, reason="Q01_CAMPAIGN_DIVERGENCE")
                    proof = dict(profile="Q01-LOCAL-CAMPAIGN-READ-WINDOW/1",
                                 file_id_sha256=campaign_file_id_sha256,
                                 read_generation=token_hex(16), attempt_id=attempt_id,
                                 attempt_record_sha256=row[2])
                engine.check_sidecars(file, fresh=True)
            # Do not emit the evidence until held-object exit checks succeeded.
            return dict(result, personal_gate_accepted=False, local_campaign=proof)
    except (FilePersonalError, Hold, sqlite3.Error, InferenceError, OSError,
            ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return dict(held, reason="Q01_CAMPAIGN_UNCONFIRMED")