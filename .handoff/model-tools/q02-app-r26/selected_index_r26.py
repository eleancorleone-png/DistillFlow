"""DEV-01: locate code in an explicit catalog of already metered attachments.

R26 draft; pinned W06 fixture schema. No filesystem search, source re-read,
execution, authorization, retry, export, backup, settlement or network calls.
The client pins the inventory separately. Names are labels, not path evidence.
"""
import ast
from dataclasses import asdict, dataclass
from io import StringIO
import re
import tokenize

from context_coverage_r25 import CoveragePin, MATCH, _FAILURES, _valid_pin, reconcile_coverage
from context_reconcile_r24 import _active
from distillflow.state import State, Session, valid_session
from personal_read_r19 import HEX, digest, need, wire
from selected_native_context_r22 import Selection, _intent, fixture_project_scope

PROFILE = "Q02.PERSONAL.SELECTED-INDEX.R26-DRAFT"
HOLD = "HOLD_SELECTED_INDEX_UNKNOWN"
FOUND = "SELECTED_INDEX_FIXTURE_ONLY"
_LABEL = re.compile(r"(?:[A-Za-z_][A-Za-z_0-9]*/)*[A-Za-z_][A-Za-z_0-9]*\.py")
_COOKIE = re.compile(r"^[ \t\f]*#.*?coding[:=]")


@dataclass(frozen=True)
class Version:
    selected: Selection
    pin: CoveragePin
    returned: int
    sha256: str


@dataclass(frozen=True)
class Entry:
    label: str
    current: Version
    previous: Version | None = None


def _label(s):
    return type(s) is str and len(s) <= 256 and _LABEL.fullmatch(s)


def catalog_sha256(entries, write_seq):
    """Bind exact external labels, ordered selections and active W06 watermark.

    For constructing a client-side expectation. Never derive that expectation
    from the database during recovery. Digest equality is not trust authority.
    """
    need(type(entries) is tuple and 1 <= len(entries) <= 8 and
         type(write_seq) is int and write_seq >= 0, "INVENTORY")
    names, attempts, accounts = set(), set(), set()
    for entry in entries:
        need(type(entry) is Entry and _label(entry.label) and
             entry.label.lower() not in names, "AMBIGUOUS_LABEL")
        names.add(entry.label.lower())
        versions = (entry.current,) if entry.previous is None else (entry.current, entry.previous)
        for v in versions:
            need(type(v) is Version and type(v.selected) is Selection, "VERSION")
            _valid_pin(v.pin)
            fingerprint = digest(wire(_intent(v.selected)))
            p = v.selected.plan
            need(p.offset == 0 and type(v.returned) is int and 0 < v.returned <= p.requested
                 and type(v.sha256) is str and HEX.fullmatch(v.sha256)
                 and fingerprint == v.pin.attachment.intent_sha256
                 and p.nonce not in attempts and v.pin.write_seq + 2 <= write_seq, "BINDING")
            accounts.add(v.pin.account)
            attempts.add(p.nonce)
        if entry.previous is not None:
            a, b = entry.previous.pin, entry.current.pin
            need(a.write_seq + 2 <= b.write_seq and a.meter_rev < b.meter_rev
                 and a.attachment.pre_revision < b.attachment.pre_revision, "ORDER")
    need(len(accounts) == 1, "ACCOUNT")
    return digest(wire(dict(profile=PROFILE, write_seq=write_seq,
                            entries=[asdict(e) for e in entries])))


def _declarations(raw):
    # Parse UTF-8 text only. No encoding extensions, imports or execution.
    # This bounded draft describes syntax in the selected text, not runtime
    # resolution, not even if that text happens to be a complete module.
    try:
        src = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        if any(_COOKIE.match(line) for line in src.split("\n", 2)[:2]):
            return None
        for number, token in enumerate(tokenize.generate_tokens(StringIO(src).readline)):
            if number >= 512 or token.type == tokenize.ERRORTOKEN:
                return None
        tree = ast.parse(src, filename="<selected>", mode="exec")
    except (SyntaxError, UnicodeError, ValueError, tokenize.TokenError, RecursionError, OverflowError):
        return None
    symbols, imports = [], []
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append((node.name, node.lineno, node.end_lineno))
        elif isinstance(node, ast.Import):
            imports.extend((a.name, node.lineno) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(("." * node.level + (node.module or ""), node.lineno))
    return dict(symbols=symbols, imports=imports)


def _change(before, after):
    """Smallest single replacement span, byte offsets, end excluded."""
    n = 0
    while n < min(len(before), len(after)) and before[n] == after[n]:
        n += 1
    i, j = len(before), len(after)
    while min(i, j) > n and before[i-1] == after[j-1]:
        i -= 1
        j -= 1
    return dict(changed=before != after, previous=(n, i), current=(n, j))


def _retained(state, session, workspace, v):
    receipt = reconcile_coverage(state, session, workspace=workspace,
                                 selected=v.selected, pin=v.pin,
                                 expected_returned=v.returned, expected_digest=v.sha256)
    need(receipt["status"] == MATCH, "COVERAGE")
    aid = "q02-fragment-" + v.selected.plan.nonce
    raw = state.read_artifact(session, aid)  # W06 verifies the entire BLOB.
    need(type(raw) is bytes and len(raw) == v.returned and digest(raw) == v.sha256, "BODY")
    return dict(artifact=aid, sha256=v.sha256, selected_bytes=v.returned), raw


def _result(status, *, rows=None, unparsed=None):
    return dict(profile=PROFILE, status=status, rows=rows or [], unparsed=unparsed or [],
                coverage_elsewhere="UNKNOWN", source_file_complete="UNKNOWN",
                backup="REQUIRES_QUALIFIED_CONTINUITY", independent=False,
                retry=False, authorized=False, accepted=False, production=False)


def find_selected(state, session, *, workspace, entries, write_seq,
                  expected_catalog_sha256, label=None, symbol=None, imported=None):
    """Conjunctive exact filters over retained revisions. Metadata only.

    No hit means no indexed match, NOT absence. Unknown syntax is explicit.
    A named query touches only its selected BLOB pair; all pin scopes are
    checked. Other entries are not certified by this result.
    """
    try:
        need(type(state) is State and type(session) is Session and valid_session(session),
             "STATE")
        need(type(expected_catalog_sha256) is str and
             expected_catalog_sha256 == catalog_sha256(entries, write_seq), "CATALOG")
        need(label is None or _label(label), "LABEL")
        need(all(x is None or (type(x) is str and 0 < len(x) <= 256)
                 for x in (symbol, imported)), "FILTER")
        rows, unknown = [], []
        with state.authority._lock:
            db = state._db

            def watermark():
                _active(state, session)
                need(state._water() == write_seq, "BACKUP_DRIFT")
                return (db.execute("PRAGMA data_version").fetchone(), db.total_changes,
                        state.authority.acl_revision)

            initial = watermark()
            for item in entries:
                for v in (item.current, item.previous):
                    if v is None:
                        continue
                    a = v.pin.attachment
                    need(v.selected.project_scope == fixture_project_scope(session)
                         and (a.principal, a.project, a.lineage, a.generation, a.acl_revision) ==
                         (session.principal_id, session.project_id, state.lineage,
                          state.generation, initial[2]), "SCOPE")
                if label is not None and label != item.label:
                    continue
                current, data = _retained(state, session, workspace, item.current)
                row = dict(label=item.label, current=current, previous=None, change=None)
                if item.previous is not None:
                    row["previous"], old = _retained(state, session, workspace, item.previous)
                    row["change"] = _change(old, data)
                row["declarations"] = facts = _declarations(data)
                if facts is None:
                    unknown.append(item.label)
                    if imported is not None or symbol is not None:
                        continue
                elif ((symbol is not None and not any(t[0] == symbol for t in facts["symbols"]))
                      or (imported is not None and not any(t[0] == imported for t in facts["imports"]))):
                    continue
                rows.append(row)
            need(initial == watermark(), "CONCURRENT_CHANGE")
        return _result(FOUND, rows=rows, unparsed=unknown) | dict(
            catalog=expected_catalog_sha256, write_seq=write_seq,
            query=dict(label=label, symbol=symbol, imported=imported))
    except _FAILURES:
        return _result(HOLD)
