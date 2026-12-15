"""Explicit FILE Personal selections in one local W06 State artifact.

The caller keeps the exact manifest independently. Only attach uses custody.
SQLite is persistent, while the external State authority remains a fixture.
"""
import ast
from dataclasses import dataclass
from io import StringIO
import json
import re
import sqlite3
import tokenize

from .contracts import Command
from .file_personal import FilePersonal, FilePersonalError
from .state import Session, State, StateError, canonical, digest, valid_session


_PROFILE = "DistillFlow.PersonalContext/1"
_TYPE = "application/vnd.distillflow.personal-context.v1"
_LABEL = re.compile(r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)*[A-Za-z0-9_][A-Za-z0-9_.-]*")
_COOKIE = re.compile(r"^[ \t\f]*#.*?coding[:=]")
_HEX = r"[0-9a-f]{64}"
_ERRORS = (StateError, FilePersonalError, sqlite3.Error, OSError, ValueError,
           TypeError, LookupError, RecursionError, OverflowError, AttributeError)


def _need(condition):
    if not condition:
        raise ValueError("invalid or unconfirmed personal context")


def _label(value):
    return type(value) is str and 0 < len(value) <= 256 and _LABEL.fullmatch(value)


def _versions(entries):
    # Canonical JSON sorts labels. Role order is explicit even for equal bytes.
    for label, pair in entries.items():
        for role in ("current", "previous"):
            if role in pair:
                yield label, role, pair[role]


def _validate(manifest):
    """Preflight the *entire* pin before any custody read, including nested scope.

    Checking the envelope is not authentication. FilePersonal.read verifies the
    exact delivery against R30 before any content can enter State.
    """
    _need(type(manifest) is bytes and len(manifest) <= 65536)
    m = json.loads(manifest)
    _need(type(m) is dict and set(m) == {"profile", "principal", "project", "lineage",
          "generation", "acl_revision", "file_project", "store", "request_id",
          "expected_revision", "entries"} and canonical(m) == manifest and m["profile"] == _PROFILE
          and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", m["request_id"])
          and all(type(m[k]) is int and m[k] >= 0
                  for k in ("expected_revision", "generation", "acl_revision")))
    entries = m["entries"]
    _need(type(entries) is dict and 1 <= len(entries) <= 8
          and len({s.lower() for s in entries}) == len(entries))
    for label, pair in entries.items():
        _need(_label(label) and type(pair) is dict
              and set(pair) in ({"current"}, {"current", "previous"}))
    seen = set()
    for _, _, proof in _versions(entries):
        _need(type(proof) is dict and type(proof.get("receipt")) is dict
              and {"task", "expected_bytes", "expected_sha256"} <= proof.keys()
              and "reservation" in proof["receipt"])
        task, size, sha = proof["task"], proof["expected_bytes"], proof["expected_sha256"]
        nonce = proof["receipt"]["reservation"]
        _need(type(size) is int and 0 <= size <= 8192
              and all(type(v) is str for v in (sha, nonce, task)) and re.fullmatch(_HEX, sha)
              and re.fullmatch(_HEX, nonce) and task not in seen
              and re.fullmatch(r"p30:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", task))
        seen.add(task)
        common = dict(version="DistillFlow.Personal/30.1", state="DELIVERED",
                      project=m["file_project"], store=m["store"], task=task,
                      expected_bytes=size, expected_sha256=sha)
        receipt = dict(common, actual_bytes=size, actual_sha256=sha, reservation=nonce)
        expected = dict(common, status="DELIVERED", receipt=receipt,
                        receipt_sha256=digest(canonical(receipt)), coverage="UNKNOWN",
                        measurement_qualified=False, LogBuffersLost=None)
        _need(canonical(proof) == canonical(expected))
    return m


def _active(state, session, m):
    _need(type(state) is State and type(session) is Session and valid_session(session)
          and type(session.principal_id) is str and type(session.project_id) is str
          and (session.principal_id, session.project_id) == (m["principal"], m["project"])
          and (state.lineage, state.generation, state.authority.acl_revision) ==
              (m["lineage"], m["generation"], m["acl_revision"])
          and not state._db.in_transaction)
    state._assert_writer()
    state._check(session, "read")
    instance, = state._db.execute("SELECT lineage,generation,write_seq FROM instance")
    _need(instance[:2] == (m["lineage"], m["generation"]))
    state.authority.check_water(instance[2])
    return state.revision(session)


def _new(state, session, files, m):
    _need(_active(state, session, m) == m["expected_revision"])
    state._check(session, "write")
    state._validate_personal_scope(session, files, m["expected_revision"])
    files._require_current()
    _need((files.installation.project, files.installation.store) == (m["file_project"], m["store"]))
    identity = (m["project"], "q02:" + m["request_id"])
    _need(state._db.execute("SELECT 1 FROM command WHERE project=? AND id=? "
                            "UNION ALL SELECT 1 FROM artifact WHERE project=? AND id=? LIMIT 1",
                            identity * 2).fetchone() is None)


def _payload(key, manifest, blob):
    return dict(id=key, bytes_hex=blob.hex(), content_type=_TYPE,
                source="q02:" + digest(manifest), retention_class="synthetic_local_only")


def _verify(raw, proof):
    _need(type(raw) is bytes and len(raw) == proof["expected_bytes"]
          and digest(raw) == proof["expected_sha256"])


# From DEV 768e0414, q02-app-r26/selected_index_r26.py.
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


# A single snapshot binds the stored bytes to their exact State command. Never
# materialize project-wide history or unrelated artifacts to find one catalog.
_HISTORY = """
SELECT i.lineage,i.generation,i.write_seq,p.revision,a.acl_revision,a.digest,a.bytes,
       c.request_hash,c.result
FROM instance i CROSS JOIN project p
JOIN artifact a ON a.project=p.id
JOIN command c ON c.project=p.id AND c.id=a.id
WHERE p.id=? AND a.id=? AND c.principal=? AND a.content_type=? AND a.source=?
  AND a.retention_class='synthetic_local_only' AND typeof(a.bytes)='blob'
  AND length(a.bytes)=? AND (SELECT count(*) FROM instance)=1
  AND (SELECT count(*) FROM command WHERE project=p.id AND id=a.id)=1
"""


def _committed(state, session, manifest, m):
    key = "q02:" + m["request_id"]
    rev = m["expected_revision"]
    _need(_active(state, session, m) > rev)
    prefix = manifest + b"\n"
    size = sum(p["expected_bytes"] for _, _, p in _versions(m["entries"]))
    row, = state._db.execute(_HISTORY, (m["project"], key, m["principal"], _TYPE,
                                        "q02:" + digest(manifest), len(prefix) + size))
    lineage, generation, water, revision, acl, sha, blob, request, result = row
    _need((lineage, generation, acl) == (m["lineage"], m["generation"], m["acl_revision"])
          and type(revision) is int and revision > rev and type(water) is int
          and digest(blob) == sha and blob.startswith(prefix))
    state.authority.check_water(water)
    _need(request == digest(canonical(dict(kind="put_artifact", expected_revision=str(rev),
                                             payload=_payload(key, manifest, blob))))
          and result == canonical(dict(revision=rev + 1, evidence_ref=key,
                                       authorization="synthetic_fixture_only")))
    content = {}
    offset = len(prefix)
    for label, role, proof in _versions(m["entries"]):
        end = offset + proof["expected_bytes"]
        raw = blob[offset:end]
        _verify(raw, proof)
        content[label, role] = raw
        offset = end
    _need(_active(state, session, m) == revision)
    return content


def _reply(status, **fields):
    return dict(status=status, authorization="synthetic_fixture_only", retry=False,
                coverage_elsewhere="UNKNOWN", measurement_qualified=False, LogBuffersLost=None,
                physical_io_bytes=None, model_called=False, provider_tokens=None, cost=None,
                **fields)


def _facts(proof):
    return dict(sha256=proof["expected_sha256"], logical_bytes=proof["expected_bytes"],
                receipt_sha256=proof["receipt_sha256"])


def _find(entries, content, label, symbol, imported):
    rows, unknown = [], []
    for name, pair in entries.items():
        if label is not None and name != label:
            continue
        python = name.endswith(".py")
        facts = _declarations(content[name, "current"]) if python else None
        if facts is None:
            unknown.append(dict(label=name, status="UNKNOWN",
                                reason="UNPARSED" if python else "UNSUPPORTED"))
            if symbol is not None or imported is not None:
                continue
        elif ((symbol is not None and not any(s[0] == symbol for s in facts["symbols"]))
              or (imported is not None and not any(i[0] == imported for i in facts["imports"]))):
            continue
        rows.append(dict(label=name, declarations=facts,
                         versions={role: _facts(p) for role, p in pair.items()}))
    return dict(status="MATCH" if rows else "UNKNOWN", rows=rows, unknown=unknown)


@dataclass(frozen=True)
class PersonalContext:
    """Keep manifest bytes before attach. Reconstruct with PersonalContext(saved_bytes).

    entries maps each exact label to {"current": delivery, "previous": delivery}.
    Omit previous for an unpaired file. Order is declared, never inferred.
    """
    manifest: bytes

    @classmethod
    def select(cls, state, session, files, *, request_id, expected_revision, entries):
        """Validate and freeze one new request without opening any custody bytes."""
        _need(type(state) is State and type(files) is FilePersonal and type(entries) is dict
              and 1 <= len(entries) <= 8 and type(request_id) is str
              and all(type(label) is str for label in entries))
        with state.authority._lock:
            state._validate_personal_scope(session, files, expected_revision)
            pin = files.installation
            manifest = canonical(dict(profile=_PROFILE, principal=session.principal_id,
                                      project=session.project_id, lineage=state.lineage,
                                      generation=state.generation, acl_revision=state.authority.acl_revision,
                                      file_project=pin.project, store=pin.store, request_id=request_id,
                                      expected_revision=expected_revision, entries=entries))
            _new(state, session, files, _validate(manifest))
            return cls(manifest)

    def attach(self, state, session, files):
        """One new CAS. After uncertainty use only reconcile with the original pin."""
        try:
            m = _validate(self.manifest)
            with state.authority._lock:
                parts = [self.manifest, b"\n"]
                for _, _, proof in _versions(m["entries"]):
                    # The fixture lock is reentrant. Recheck between deliveries
                    # as well as before the single State commit.
                    _new(state, session, files, m)
                    raw = files.read(proof)
                    _verify(raw, proof)
                    parts.append(raw)
                _new(state, session, files, m)
                key = "q02:" + m["request_id"]
                state.submit(session, Command("1", key, m["principal"], m["project"],
                                              str(m["expected_revision"]), "put_artifact",
                                              _payload(key, self.manifest, b"".join(parts))))
                return self.reconcile(state, session)
        except _ERRORS:
            return _reply("HOLD")

    def reconcile(self, state, session):
        """Confirm the historical commit from State alone, even after later writes."""
        return self._query(state, session, "reconcile")

    def find(self, state, session, *, label=None, symbol=None, imported=None):
        """Exact conjunctive current-file, top-level Python symbol and direct import filters."""
        return self._query(state, session, "find", label, symbol, imported)

    def diff(self, state, session, label):
        """One half-open byte replacement span for the declared pair."""
        return self._query(state, session, "diff", label)

    def read(self, state, session, label, *, version="current"):
        """Return verified original bytes only for the named version."""
        return self._query(state, session, "read", label, version=version)

    def _query(self, state, session, action, label=None, symbol=None, imported=None, version="current"):
        try:
            m = _validate(self.manifest)
            _need((label is None and action in ("find", "reconcile")) or _label(label))
            _need(version in ("current", "previous")
                  and all(v is None or (type(v) is str and 0 < len(v) <= 256)
                          for v in (symbol, imported)))
            with state.authority._lock:
                content = _committed(state, session, self.manifest, m)
                entries = m["entries"]
                info = dict(artifact_id="q02:" + m["request_id"], revision=m["expected_revision"] + 1,
                            manifest_sha256=digest(self.manifest),
                            selected_logical_bytes=sum(map(len, content.values())))
                if action == "reconcile":
                    return _reply("COMMITTED", **info)
                if label is not None and label not in entries:
                    return _reply("UNKNOWN", reason="UNSELECTED", rows=[], **info)
                if action == "find":
                    return _reply(**_find(entries, content, label, symbol, imported), **info)
                if (label, "previous") not in content and (action == "diff" or version == "previous"):
                    return _reply("UNKNOWN", reason="MISSING_PREVIOUS", **info)
                if action == "diff":
                    change = _change(content[label, "previous"], content[label, "current"])
                    return _reply("MATCH", label=label, change=change, **info)
                return _reply("MATCH", label=label, version=version, data=content[label, version],
                              **_facts(entries[label][version]), **info)
        except _ERRORS:
            return _reply("HOLD")
