"""W02 isolated SQLite state. Synthetic trust boundary; no dispatch capability.

One Core instance owns the connection. The external fixture authority is deliberately
not serialized; a restored DB cannot mint a generation or grant itself access.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import RLock
from functools import wraps
import uuid

from .contracts import Command

SCHEMA = 1
CATEGORIES = ('user_data', 'configuration', 'memory', 'history')
LEDGERS = ('operation', 'cost', 'acceptance')
EVENTS = ('synthetic_observation', 'unknown_effect', 'unknown_cost', 'not_run')
RETENTION = ('synthetic_exportable', 'synthetic_local_only')

class StateError(Exception):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Session:
    principal_id: str
    project_id: str


def _locked(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return call


def _state_locked(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.authority._lock:
            return method(self, *args, **kwargs)
    return call


def valid_session(session):
    return isinstance(session, Session) and all(isinstance(v,str) and v.strip() for v in (session.principal_id,session.project_id))


class FixtureAuthority:
    """Independent in-memory synthetic oracle; NOT an OS/identity/fencing service.

    Test setup explicitly supplies current ACLs and a single active writer path.
    Only explicit externally bound synthetic recovery can promote a complete store.
    No real effects exist.
    """
    def __init__(self):
        self._lock = RLock()
        self._active = None
        self._grants = {}
        self._acl_revision = 0
        self._high_water = None
        self._bootstrapped = False
        self._lease = None
        self._fenced = None
        self._fence_epoch = 0
        self._checkpoints = {}
        self._restricted = {}
        self._takeover_grant = None
        self._audit = []

    @_locked
    def _register_checkpoint(self, state, package):
        # Called at a trusted live State's consistent read boundary, not by restore.
        state._assert_writer()
        self.check_water(state._water())
        m = package['manifest']
        projects = tuple(r[0] for r in state._db.execute('SELECT id FROM project ORDER BY id'))
        unknown = tuple((r['kind'], r['seq'], r['correlation_id'], r['event'])
                        for r in package['categories']['history']
                        if r.get('event') in ('unknown_effect', 'unknown_cost'))
        self._checkpoints[digest(canonical(package))] = (
            self._active, state._water(), projects, self.acl_revision,
            canonical(m['high_watermarks_by_ledger_and_acl']), unknown)

    @_locked
    def restricted_entry(self, path):
        key = str(Path(path).resolve())
        entry = self._restricted.get(key)
        if (entry is None or not Path(key).is_file()
                or any(Path(key+suffix).exists() for suffix in ('-wal','-shm','-journal'))
                or digest(Path(key).read_bytes()) != entry['file_hash']):
            raise StateError('restricted_binding_mismatch')
        return entry

    @_locked
    def authorize_takeover(self, path, session, *, snapshot_ref, owner_scope_ref):
        # Explicit synthetic owner fixture action. Never derived from snapshot ACL.
        entry = self.restricted_entry(path)
        cp = self._checkpoints.get(snapshot_ref)
        if (not isinstance(owner_scope_ref, str) or not owner_scope_ref.strip()
                or entry['mode'] == 'ordinary_import' or entry['snapshot_ref'] != snapshot_ref
                or entry['session'] != session or cp is None or self._active is not None
                or self._fenced != cp[0] or self._lease is not None
                or cp[1] != self._high_water or cp[2] != (session.project_id,)
                or cp[3] != self.acl_revision or cp[5]
                or not all(self.permits(session, action) for action in ('read','backup','write'))):
            raise StateError('takeover_continuity_unconfirmed')
        # Coverage is exactly one complete synthetic project, all three ledgers,
        # ACL and global write barrier; no external accounts/effects in W02.
        receipt = {'snapshot_ref':snapshot_ref, 'prior_generation':cp[0][2],
                   'old_instance_fence_refs':[cp[0][0]], 'new_generation':cp[0][2]+1,
                   'owner_scope_ref':owner_scope_ref,
                   'authoritative_current_acl_and_approval_refs':[self.acl_revision,owner_scope_ref],
                   'coverage':[{'project':session.project_id,'capability':'synthetic_local_data_only',
                                'source':'live_fixture_checkpoint_and_fence','start_write_seq':cp[1],
                                'end_write_seq':self._high_water,'ledger_and_acl':json.loads(cp[4]),
                                'gaps':[],'external_resources':[]}],
                   'residual_quarantine':[], 'budget_reconciliation_ref':'fixture_no_external_cost_or_unknown_exposure'}
        token = object()
        self._takeover_grant = (token,str(Path(path).resolve()),session,snapshot_ref,owner_scope_ref)
        return token, receipt

    @_locked
    def set_grant(self, session, *, read=False, write=False, export=False, backup=False, execute=False, egress=False):
        flags = dict(read=read, write=write, export=export, backup=backup, execute=execute, egress=egress)
        if not valid_session(session) or any(type(v) is not bool for v in flags.values()):
            raise StateError('invalid_grant')
        self._grants[session] = frozenset(k for k,v in flags.items() if v)
        self._acl_revision += 1
        self._record(session, 'acl_change', 'updated', grants=sorted(self._grants[session]))

    @_locked
    def _record(self, session, action, outcome, **details):
        self._audit.append(dict(sequence=len(self._audit)+1, acl_epoch=self._acl_revision,
            principal=session.principal_id if valid_session(session) else None,
            project=session.project_id if valid_session(session) else None,
            action=action, outcome=outcome, **details))
        return json.loads(canonical(self._audit[-1]))

    @_locked
    def fixture_audit(self):
        # Trusted fixture observer only; not a user-facing log projection.
        return json.loads(canonical(self._audit))

    @_locked
    def require(self, session, action):
        if not self.permits(session, action):
            self._record(session, action, 'denied', reason='acl_denied')
            raise StateError('denied')

    @_locked
    def permits(self, session, action):
        return valid_session(session) and action in self._grants.get(session, ())

    @_locked
    def bootstrap(self, path, lineage):
        if self._bootstrapped:
            raise StateError('active_writer_exists_or_fenced')
        self._bootstrapped = True
        self._high_water = 0
        self._active = (str(Path(path).resolve()), lineage, 1)
        return 1

    @_locked
    def _rebind_099_clean_fixture(self, path, *, lineage, generation, write_seq, revision):
        """Only for the trusted 099 coordinator AFTER protected one-use admission.

        It supplies values from its independently verified external checkpoint,
        not from SQLite. This method does not open a DB or grant permissions.
        It is not recovery or a persistence API for other fixture callers.
        """
        path = Path(path)
        if (self._bootstrapped or self._active is not None or self._fenced is not None
                or self._lease is not None or self._high_water is not None
                or self._grants or self._audit or self._checkpoints or self._restricted
                or self._takeover_grant is not None or not path.is_absolute()
                or path.name != 'project.sqlite3' or path.resolve() != path
                or type(lineage) is not str or len(lineage) != 32
                or any(c not in '0123456789abcdef' for c in lineage)
                or type(generation) is not int or generation != 1
                or type(revision) is not int or not 0 <= revision <= 2
                or type(write_seq) is not int or write_seq != revision + 1):
            raise StateError('clean_fixture_rebind_denied')
        self._bootstrapped = True
        self._active = (str(path), lineage, generation)
        self._high_water = write_seq

    @_locked
    def is_active(self, path, lineage, generation):
        return self._active == (str(Path(path).resolve()), lineage, generation)

    @_locked
    def acquire(self, token):
        if self._lease is not None:
            raise StateError("writer_already_open")
        self._lease = token

    @_locked
    def release(self, token):
        if self._lease is token:
            self._lease = None

    @_locked
    def check_water(self, value):
        if self._high_water != value:
            raise StateError("continuity_unconfirmed")

    @_locked
    def advance(self, prior, current):
        self.check_water(prior)
        self._high_water = current

    @_locked
    def fence(self):
        self._fence_epoch += 1
        if self._active is not None:
            self._fenced = self._active
        self._active = None
        self._takeover_grant = None

    @property
    def acl_revision(self):
        return self._acl_revision


DDL = '''
CREATE TABLE instance(lineage TEXT PRIMARY KEY, generation INTEGER NOT NULL, schema_version INTEGER NOT NULL, write_seq INTEGER NOT NULL CHECK(write_seq>=0));
CREATE TABLE project(id TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK(revision>=0));
CREATE TABLE artifact(project TEXT NOT NULL REFERENCES project(id), id TEXT NOT NULL,
 digest TEXT NOT NULL, bytes BLOB NOT NULL, content_type TEXT NOT NULL, source TEXT NOT NULL,
 retention_class TEXT NOT NULL, acl_revision INTEGER NOT NULL, PRIMARY KEY(project,id));
CREATE TABLE record(project TEXT NOT NULL REFERENCES project(id), category TEXT NOT NULL,
 id TEXT NOT NULL, body BLOB NOT NULL, PRIMARY KEY(project,category,id));
CREATE TABLE ledger(project TEXT NOT NULL REFERENCES project(id), kind TEXT NOT NULL,
 seq INTEGER NOT NULL, correlation_id TEXT NOT NULL, event TEXT NOT NULL, body BLOB NOT NULL,
 PRIMARY KEY(project,kind,seq));
CREATE TABLE w04_state(id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL);
CREATE TABLE w04_journal(seq INTEGER NOT NULL, project TEXT NOT NULL REFERENCES project(id), kind TEXT NOT NULL, event TEXT NOT NULL, acl_revision INTEGER NOT NULL, body BLOB NOT NULL, PRIMARY KEY(seq,kind));
CREATE TABLE command(project TEXT NOT NULL REFERENCES project(id), principal TEXT NOT NULL,
 id TEXT NOT NULL, request_hash TEXT NOT NULL, result BLOB NOT NULL, PRIMARY KEY(project,principal,id));
'''

class State:
    def __init__(self, path, authority, *, create=False, restricted=False):
        self.path = Path(path).resolve()
        self.authority = authority
        self.restricted = restricted
        self._closed = False
        self._lease = object()
        if create:
            if self.path.exists() or restricted:
                raise StateError('invalid_new_store')
            lineage = uuid.uuid4().hex
            generation = authority.bootstrap(self.path, lineage)
            self._db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
            self._db.executescript(DDL)
            self._db.execute('INSERT INTO instance VALUES(?,?,?,0)', (lineage, generation, SCHEMA))
        else:
            if restricted:
                authority.restricted_entry(self.path)
            if not self.path.is_file():
                raise StateError('store_missing')
            mode = 'ro&immutable=1' if restricted else 'rw'
            self._db = sqlite3.connect(self.path.as_uri()+'?mode='+mode, uri=True, isolation_level=None, check_same_thread=False)
        try:
            self._db.execute('PRAGMA foreign_keys=ON')
            self.lineage, self.generation, schema, _ = self._db.execute('SELECT * FROM instance').fetchone()
            if schema != SCHEMA:
                raise StateError('schema_mismatch')
            if self._db.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('w04_state','w04_journal')").fetchone()[0]!=2:
                raise StateError('w04_schema_missing_no_migration_authorized')
            if not restricted:
                self._assert_writer()
                authority.acquire(self._lease)
                authority.check_water(self._water())
                if self._db.execute('PRAGMA journal_mode=WAL').fetchone()[0] != 'wal':
                    raise StateError('durability_unconfirmed')
                self._db.execute('PRAGMA synchronous=FULL')
                if self._db.execute('PRAGMA synchronous').fetchone()[0] != 2:
                    raise StateError('durability_unconfirmed')
        except BaseException:
            authority.release(self._lease)
            self._db.close()
            raise

    @_state_locked
    def close(self):
        self._db.close()
        self.authority.release(self._lease)
        self._closed = True

    def _assert_writer(self):
        if self.restricted or not self.authority.is_active(self.path,self.lineage,self.generation):
            raise StateError('writer_fenced_or_restricted')

    def _check(self, session, action):
        self.authority.require(session, action)
        if self.restricted:
            e = self.authority.restricted_entry(self.path)
            source = Session(session.principal_id,e['source_project'])
            if (action != 'read' or session != e['session']
                    or not self.authority.permits(source,'read')
                    or not self.authority.permits(source,'export' if e['mode']=='ordinary_import' else 'backup')):
                self.authority._record(session, action, 'denied', reason='restricted_scope')
                raise StateError('denied')

    def _water(self):
        return self._db.execute("SELECT write_seq FROM instance").fetchone()[0]

    @contextmanager
    def _transaction(self, session, epoch):
        with self.authority._lock:
            with self._transaction_locked(session, epoch):
                yield

    @contextmanager
    def _transaction_locked(self, session, epoch):
        self._assert_writer()
        self._db.execute('BEGIN IMMEDIATE')
        try:
            self._check(session,'write')
            if self.authority.acl_revision != epoch:
                self.authority._record(session,'write','denied',reason='stale_acl_epoch')
                raise StateError('denied')
            prior = self._water()
            self.authority.check_water(prior)
            before = self._db.total_changes
            yield
            changed = self._db.total_changes != before
            if changed:
                self._db.execute('UPDATE instance SET write_seq=write_seq+1')
            self._assert_writer()
            self._check(session,'write')
            if self.authority.acl_revision != epoch:
                self.authority._record(session,'write','denied',reason='stale_acl_epoch')
                raise StateError('denied')
            self._db.execute('COMMIT')
            if changed:
                self.authority.advance(prior, prior+1)
        except BaseException:
            if self._db.in_transaction:
                self._db.execute('ROLLBACK')
            raise

    def create_project(self, session):
        with self.authority._lock:
            self._check(session,'write')
            epoch = self.authority.acl_revision
        with self._transaction(session, epoch):
            self._check(session,'write')
            self._db.execute('INSERT INTO project VALUES(?,0)', (session.project_id,))

    @_state_locked
    def revision(self, session):
        self._check(session,'read')
        row = self._db.execute('SELECT revision FROM project WHERE id=?',(session.project_id,)).fetchone()
        if row is None:
            raise StateError('denied')
        self._check(session,'read')
        return row[0]

    @_state_locked
    def _workspace_metadata(self, session, selected_command):
        """Read one synthetic project revision and, optionally, an exact own flag."""
        if self.restricted or self._closed:
            self.authority._record(session, 'read', 'denied', reason='workspace_unavailable')
            raise StateError('denied')
        if selected_command is None:
            return self.revision(session), None
        if (type(selected_command) is not str or len(selected_command) > 256
                or not selected_command.strip() or chr(0) in selected_command):
            raise StateError('workspace_command_id')
        try:
            if len(selected_command.encode('utf-8', errors='strict')) > 256:
                raise StateError('workspace_command_id')
        except UnicodeEncodeError:
            raise StateError('workspace_command_id') from None
        self._check(session, 'read')
        row = self._db.execute(
            'SELECT p.revision, EXISTS (SELECT 1 FROM command AS c '
            'WHERE c.project=p.id AND c.principal=? AND c.id=?) '
            'FROM project AS p WHERE p.id=?',
            (session.principal_id, selected_command, session.project_id),
        ).fetchone()
        if row is None:
            raise StateError('denied')
        self._check(session, 'read')
        return row[0], bool(row[1])

    def submit(self, session, command, *, fault=None, _require_insert=False):
        """CAS + idempotence + three ledgers. Synthetic records never grant authority.

        Only explicit local data commands; no generic SQL, task dispatch, approval,
        fee settlement or acceptance issuance. Fault hook is test-only.
        """
        with self.authority._lock:
            self._check(session,'write')
            epoch = self.authority.acl_revision
        if (command.schema_version != '1' or command.project_id != session.project_id
                or command.principal_id != session.principal_id):
            raise StateError('denied_or_schema_mismatch')
        p = session.project_id
        if not isinstance(command.command_id,str) or not command.command_id.strip():
            raise StateError('invalid_command_id')
        payload = dict(command.payload)
        request_hash = digest(canonical({'kind':command.kind,'payload':payload,'expected_revision':command.expected_revision}))
        with self._transaction(session, epoch):
            self._check(session,'write')
            prior = self._db.execute('SELECT request_hash,result FROM command WHERE project=? AND principal=? AND id=?',(p,session.principal_id,command.command_id)).fetchone()
            if prior:
                # A live W09 winner needs a new insert, not even an exact replay.
                if _require_insert:
                    raise StateError('command_conflict')
                if prior[0] != request_hash:
                    raise StateError('command_conflict')
                return json.loads(prior[1])
            row = self._db.execute('SELECT revision FROM project WHERE id=?',(p,)).fetchone()
            if row is None or str(row[0]) != command.expected_revision:
                raise StateError('cas_conflict')
            if command.kind == 'put_artifact':
                if set(payload) != {'id','bytes_hex','content_type','source','retention_class'}:
                    raise StateError('invalid_artifact')
                if not all(isinstance(payload[k],str) and payload[k].strip() for k in ('id','content_type','source')):
                    raise StateError('invalid_artifact')
                if payload['retention_class'] not in RETENTION:
                    raise StateError('unknown_classification')
                data = bytes.fromhex(payload['bytes_hex'])
                if len(data)>1024*1024:
                    raise StateError('synthetic_size_limit')
                self._db.execute('INSERT INTO artifact VALUES(?,?,?,?,?,?,?,?)',(p,payload['id'],digest(data),data,payload['content_type'],payload['source'],payload['retention_class'],self.authority.acl_revision))
            elif command.kind == 'put_record':
                if set(payload) != {'category','id','body'} or payload['category'] not in CATEGORIES:
                    raise StateError('invalid_record')
                if not isinstance(payload['id'],str) or not payload['id'].strip():
                    raise StateError('invalid_record')
                # Only fixture data; no credentials, raw approval or executable record API.
                self._db.execute('INSERT INTO record VALUES(?,?,?,?)',(p,payload['category'],payload['id'],canonical(payload['body'])))
            elif command.kind == 'append_observation':
                if set(payload) != {'ledger','correlation_id','event','body'} or payload['ledger'] not in LEDGERS or payload['event'] not in EVENTS:
                    raise StateError('invalid_observation')
                if not isinstance(payload['correlation_id'],str) or not payload['correlation_id'].strip():
                    raise StateError('invalid_observation')
                kind=payload['ledger']
                seq=self._db.execute('SELECT COALESCE(MAX(seq),0)+1 FROM ledger WHERE project=? AND kind=?',(p,kind)).fetchone()[0]
                self._db.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',(p,kind,seq,payload['correlation_id'],payload['event'],canonical(payload['body'])))
            else:
                raise StateError('unsupported_command')
            revision=row[0]+1
            result={'revision':revision,'authorization':'synthetic_fixture_only','evidence_ref':command.command_id}
            self._db.execute('UPDATE project SET revision=? WHERE id=?',(revision,p))
            self._db.execute('INSERT INTO command VALUES(?,?,?,?,?)',(p,session.principal_id,command.command_id,request_hash,canonical(result)))
            if fault:
                fault('before_commit')
            self._check(session,'write')
        if fault:
            fault('after_commit')
        return result

    @_state_locked
    def read_artifact(self, session, artifact_id):
        self._check(session,'read')
        row=self._db.execute('SELECT digest,bytes FROM artifact WHERE project=? AND id=?',(session.project_id,artifact_id)).fetchone()
        if row is None:
            raise StateError('denied')
        if type(row[1]) is not bytes or digest(row[1]) != row[0]:
            raise StateError('artifact_corrupt')
        self._check(session,'read')
        return row[1]

    @staticmethod
    def _validate_personal_scope(session, files, expected_revision):
        from .file_personal import FilePersonal
        if (type(files) is not FilePersonal or type(session) is not Session
                or not valid_session(session)
                or session.principal_id != files.installation.principal_id
                or session.project_id != files.installation.project_id):
            raise StateError('personal_scope_mismatch')
        if type(expected_revision) is not int or expected_revision < 0:
            raise StateError('invalid_revision')

    def _personal_artifact(self, session, files, delivery, expected_revision):
        # Only the audited store is consulted here. No path or live approval
        # crosses into the State transaction or its replay/reconciliation path.
        proof = dict(delivery)
        data = files.read(proof)
        if len(data) > 1024 * 1024:
            raise StateError('synthetic_size_limit')
        ref = 'file-personal:' + proof['receipt_sha256']
        command = Command('1', ref, session.principal_id, session.project_id,
                          str(expected_revision), 'put_artifact',
                          dict(id=ref, bytes_hex=data.hex(), content_type='application/octet-stream',
                               source=ref, retention_class='synthetic_local_only'))
        return command, data

    def copy_personal_file(self, session, files, delivery, *, expected_revision):
        """Explicit second commit. Exact replay uses the original State revision."""
        with self.authority._lock:
            self._validate_personal_scope(session, files, expected_revision)
            self._check(session, 'read')
            self._check(session, 'write')
            files._require_current()
            command, data = self._personal_artifact(session, files, delivery, expected_revision)
            result = self.submit(session, command)
            if self.read_artifact(session, command.command_id) != data:
                raise StateError('personal_copy_mismatch')
            return dict(result, artifact_id=command.command_id)

    def reconcile_personal_file(self, session, files, delivery, *, expected_revision):
        """Read-only confirmation of the exact State command and complete Artifact."""
        with self.authority._lock:
            self._validate_personal_scope(session, files, expected_revision)
            self._check(session, 'read')
            command, data = self._personal_artifact(session, files, delivery, expected_revision)
            request_hash = digest(canonical(dict(kind=command.kind, payload=command.payload,
                                                 expected_revision=command.expected_revision)))
            for row in self.read_command_history(session):
                if row['principal'] == session.principal_id and row['id'] == command.command_id:
                    if (row['request_hash'] != request_hash
                            or self.read_artifact(session, command.command_id) != data):
                        raise StateError('personal_copy_mismatch')
                    return dict(row['result'], artifact_id=command.command_id)
            raise StateError('personal_copy_unconfirmed')

    def _project_data(self, session, *, exporting=False):
        self._check(session,'read')
        p=session.project_id
        revision=self.revision(session)
        data={k:[] for k in CATEGORIES}
        for aid,h,raw,mime,source,retention,acl in self._db.execute('SELECT id,digest,bytes,content_type,source,retention_class,acl_revision FROM artifact WHERE project=? ORDER BY id',(p,)):
            if exporting and retention!='synthetic_exportable':
                continue
            if digest(raw)!=h:
                raise StateError('artifact_corrupt')
            data['user_data'].append({'type':'artifact','id':aid,'digest':h,'bytes_hex':raw.hex(),'content_type':mime,'source':source,'retention_class':retention,'acl_revision':acl})
        for cat,rid,body in self._db.execute('SELECT category,id,body FROM record WHERE project=? ORDER BY category,id',(p,)):
            data[cat].append({'type':'record','id':rid,'body':json.loads(body)})
        for kind,seq,correlation,event,body in self._db.execute('SELECT kind,seq,correlation_id,event,body FROM ledger WHERE project=? ORDER BY kind,seq',(p,)):
            data['history'].append({'type':'ledger','kind':kind,'seq':seq,'correlation_id':correlation,'event':event,'body':json.loads(body),'execution_eligible':False})
        return revision,data

    @_state_locked
    def _w09_history_records(self, session, task_id, *, _fallback=False):
        """Read exact fixture history only beside its current actor's command receipt."""
        import re
        if type(task_id) is not str or not re.fullmatch(r"fixture-[a-z0-9][a-z0-9-]{0,48}", task_id):
            raise StateError('invalid_w09_task')
        if self.restricted or self._closed:
            self.authority._record(session, 'read', 'denied', reason='w09_history_unavailable')
            raise StateError('denied')
        self._check(session, 'read')
        phases = ('stage', 'claim', 'result')
        wanted = "WITH wanted(id) AS (VALUES (?),(?),(?)) "
        if _fallback:
            phases = ('stage', 'claim', 'no-effect', 'alternate-claim', 'result')
            wanted = "WITH wanted(id) AS (VALUES (?),(?),(?),(?),(?)) "
        keys = {f'w09-fixture:{task_id}:{phase}': phase for phase in phases}
        # One SQLite statement observes both tables. An unmatched history
        # contributes only an existence bit; its body never returns to Python.
        rows = self._db.execute(
            wanted +
            "SELECT wanted.id, r.id IS NOT NULL, c.id IS NOT NULL, "
            "CASE WHEN c.id IS NOT NULL THEN "
            "CASE WHEN typeof(r.body)='blob' AND length(r.body) BETWEEN 1 AND 8192 THEN r.body END END, "
            "CASE WHEN typeof(c.request_hash)='text' AND length(CAST(c.request_hash AS BLOB))=64 "
            "THEN CAST(c.request_hash AS BLOB) END, "
            "CASE WHEN typeof(c.result)='blob' AND length(c.result) BETWEEN 1 AND 1024 THEN c.result END "
            "FROM wanted "
            "LEFT JOIN record AS r ON r.project=? AND r.category='history' AND r.id=wanted.id "
            "LEFT JOIN command AS c ON c.project=? AND c.principal=? AND c.id=wanted.id",
            (*keys, session.project_id, session.project_id, session.principal_id),
        ).fetchall()
        self._check(session, 'read')
        by_phase = {keys[row[0]]: row for row in rows}
        stage = by_phase['stage']
        if ((stage[1] and not stage[2])
                or (any(row[1] for row in rows) and not any(row[2] for row in rows))):
            # Older records have no principal column. Do not distinguish a
            # foreign or otherwise unattributable stage from an absent stage.
            raise StateError('w09_stage_unattributed')

        def decoded(raw, maximum):
            if type(raw) is not bytes or not 0 < len(raw) <= maximum:
                raise StateError('invalid_w09_history_record')
            try:
                body = json.loads(raw)
                if type(body) is not dict or canonical(body) != raw:
                    raise ValueError()
            except (ValueError, TypeError, RecursionError):
                raise StateError('invalid_w09_history_record') from None
            return body

        exact = {}
        last_revision = 0
        gap = False
        for phase in phases:
            key, present, own, raw, request_hash, receipt = by_phase[phase]
            if not present and not own:
                gap = True
                continue
            if gap or not present or not own:
                raise StateError('invalid_w09_history_record')
            body = decoded(raw, 8192)
            result = decoded(receipt, 1024)
            revision = result.get('revision')
            if (result.keys() != {'revision', 'authorization', 'evidence_ref'}
                    or type(revision) is not int or revision <= last_revision
                    or (_fallback and revision != len(exact) + 2)
                    or result['authorization'] != 'synthetic_fixture_only'
                    or result['evidence_ref'] != key):
                raise StateError('invalid_w09_history_record')
            request = {'kind': 'put_record', 'payload': {'category': 'history', 'id': key, 'body': body},
                       'expected_revision': str(revision - 1)}
            try:
                expected_hash = digest(canonical(request)).encode('ascii')
            except (ValueError, TypeError, RecursionError):
                raise StateError('invalid_w09_history_record') from None
            if request_hash != expected_hash:
                raise StateError('invalid_w09_history_record')
            last_revision = revision
            exact[phase] = body
        return exact

    @_state_locked
    def read_category(self, session, category):
        if category not in CATEGORIES:
            raise StateError('denied')
        _, data = self._project_data(session)
        self._check(session,'read')
        return data[category]

    @_state_locked
    def read_command_history(self, session):
        self._check(session,'read')
        rows=[{'principal':pr,'id':cid,'request_hash':rh,'result':json.loads(result),
               'execution_eligible':False} for pr,cid,rh,result in self._db.execute(
                   'SELECT principal,id,request_hash,result FROM command WHERE project=? ORDER BY principal,id',(session.project_id,))]
        self._check(session,'read')
        return rows

    @_state_locked
    def export_project(self, session):
        """Fixture scope grants are whole-project only; no cross-project export."""
        self._check(session,'export')
        if self._db.execute('SELECT 1 FROM w04_state').fetchone():
            raise StateError('w04_export_requires_qualified_projection')
        self._db.execute('BEGIN')
        try:
            revision,data=self._project_data(session,exporting=True)
            self._check(session,'export'); self._check(session,'read')
            manifest={'schema_version':SCHEMA,'project_id':session.project_id,'project_revision':revision,'audit_scope':'synthetic_project','category_hashes':{k:digest(canonical(v)) for k,v in data.items()},'contract_refs':[],'missing_dependencies':['real_current_ACL','real_contracts','production_credentials','local_only_artifacts_omitted'],'execution_eligible':False}
            return {'manifest':manifest,'categories':data}
        finally:
            self._db.execute('ROLLBACK')

    def backup_project(self, session):
        with self.authority._lock:
            return self._backup_project(session)

    def _backup_project(self, session):
        """Project-scoped consistent logical snapshot (all fixture data in SQLite).

        Deliberately not a physical DB backup or production RestoreManifest.
        """
        self._check(session,'backup'); self._assert_writer(); self.authority.check_water(self._water())
        if self._db.execute('SELECT 1 FROM w04_state').fetchone():
            raise StateError('w04_backup_requires_qualified_continuity')
        self._db.execute('BEGIN')
        try:
            revision,data=self._project_data(session)
            commands=[{'principal':pr,'id':cid,'request_hash':rh,'result':json.loads(result)} for pr,cid,rh,result in self._db.execute('SELECT principal,id,request_hash,result FROM command WHERE project=? ORDER BY principal,id',(session.project_id,))]
            water={k:max((r['seq'] for r in data['history'] if r.get('kind')==k),default=0) for k in LEDGERS}
            water['acl']=self.authority.acl_revision
            self._check(session,'backup'); self._check(session,'read'); self._assert_writer()
            from datetime import datetime, timezone
            manifest={'project_id':session.project_id,'lineage_id':self.lineage,'backup_id':uuid.uuid4().hex,'snapshot_generation':self.generation,'snapshot_time':datetime.now(timezone.utc).isoformat(),'high_watermarks_by_ledger_and_acl':water,'state_schema':SCHEMA,'project_revision':revision,'data_and_ledger_hashes':{**{k:digest(canonical(v)) for k,v in data.items()},'commands':digest(canonical(commands))}}
            package={'manifest':manifest,'categories':data,'commands':commands}
            self.authority._register_checkpoint(self, package)
            return package
        finally:
            self._db.execute('ROLLBACK')
