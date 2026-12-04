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
import uuid

SCHEMA = 1
CATEGORIES = ('user_data', 'configuration', 'memory', 'history')
LEDGERS = ('operation', 'cost', 'acceptance')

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


class FixtureAuthority:
    """Independent in-memory synthetic oracle; NOT an OS/identity/fencing service.

    Test setup explicitly supplies current ACLs and a single active writer path.
    No public API promotes imported/restored state, and no real effects exist.
    """
    def __init__(self):
        self._active = None
        self._grants = {}
        self._acl_revision = 0
        self._high_water = None
        self._bootstrapped = False
        self._lease = None

    def set_grant(self, session, *, read=False, write=False, export=False, backup=False):
        self._grants[session] = frozenset(k for k, v in dict(read=read, write=write, export=export, backup=backup).items() if v)
        self._acl_revision += 1

    def permits(self, session, action):
        return action in self._grants.get(session, ())

    def bootstrap(self, path, lineage):
        if self._bootstrapped:
            raise StateError('active_writer_exists_or_fenced')
        self._bootstrapped = True
        self._high_water = 0
        self._active = (str(Path(path).resolve()), lineage, 1)
        return 1

    def is_active(self, path, lineage, generation):
        return self._active == (str(Path(path).resolve()), lineage, generation)

    def acquire(self, token):
        if self._lease is not None:
            raise StateError("writer_already_open")
        self._lease = token

    def release(self, token):
        if self._lease is token:
            self._lease = None

    def check_water(self, value):
        if self._high_water != value:
            raise StateError("continuity_unconfirmed")

    def advance(self, prior, current):
        self.check_water(prior)
        self._high_water = current

    def fence(self):
        self._active = None
        # This fixture cannot prove old external effects or continuity; no promotion.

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
            self._db = sqlite3.connect(self.path, isolation_level=None)
            self._db.executescript(DDL)
            self._db.execute('INSERT INTO instance VALUES(?,?,?,0)', (lineage, generation, SCHEMA))
        else:
            if restricted:
                raise StateError("use_validated_recovery_preview")
            if not self.path.is_file():
                raise StateError('store_missing')
            mode = 'ro' if restricted else 'rw'
            self._db = sqlite3.connect(self.path.as_uri()+'?mode='+mode, uri=True, isolation_level=None)
        try:
            self._db.execute('PRAGMA foreign_keys=ON')
            self.lineage, self.generation, schema, _ = self._db.execute('SELECT * FROM instance').fetchone()
            if schema != SCHEMA:
                raise StateError('schema_mismatch')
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

    def close(self):
        self._db.close()
        self.authority.release(self._lease)
        self._closed = True

    def _assert_writer(self):
        if self.restricted or not self.authority.is_active(self.path,self.lineage,self.generation):
            raise StateError('writer_fenced_or_restricted')

    def _check(self, session, action):
        if not isinstance(session, Session) or not self.authority.permits(session, action):
            raise StateError('denied')

    def _water(self):
        return self._db.execute("SELECT write_seq FROM instance").fetchone()[0]

    @contextmanager
    def _transaction(self):
        self._assert_writer()
        self._db.execute('BEGIN IMMEDIATE')
        try:
            prior = self._water()
            self.authority.check_water(prior)
            before = self._db.total_changes
            yield
            self._assert_writer()
            changed = self._db.total_changes != before
            if changed:
                self._db.execute('UPDATE instance SET write_seq=write_seq+1')
            self._db.execute('COMMIT')
            if changed:
                self.authority.advance(prior, prior+1)
        except BaseException:
            if self._db.in_transaction:
                self._db.execute('ROLLBACK')
            raise

    def create_project(self, session):
        self._check(session,'write')
        with self._transaction():
            self._db.execute('INSERT INTO project VALUES(?,0)', (session.project_id,))

    def revision(self, session):
        self._check(session,'read')
        row = self._db.execute('SELECT revision FROM project WHERE id=?',(session.project_id,)).fetchone()
        if row is None:
            raise StateError('denied')
        return row[0]

    def submit(self, session, command, *, fault=None):
        """CAS + idempotence + three ledgers. Synthetic records never grant authority.

        Only explicit local data commands; no generic SQL, task dispatch, approval,
        fee settlement or acceptance issuance. Fault hook is test-only.
        """
        self._check(session,'write')
        if (command.schema_version != '1' or command.project_id != session.project_id
                or command.principal_id != session.principal_id):
            raise StateError('denied_or_schema_mismatch')
        p = session.project_id
        payload = dict(command.payload)
        request_hash = digest(canonical({'kind':command.kind,'payload':payload,'expected_revision':command.expected_revision}))
        with self._transaction():
            self._check(session,'write')
            prior = self._db.execute('SELECT request_hash,result FROM command WHERE project=? AND principal=? AND id=?',(p,session.principal_id,command.command_id)).fetchone()
            if prior:
                if prior[0] != request_hash:
                    raise StateError('command_conflict')
                return json.loads(prior[1])
            row = self._db.execute('SELECT revision FROM project WHERE id=?',(p,)).fetchone()
            if row is None or str(row[0]) != command.expected_revision:
                raise StateError('cas_conflict')
            if command.kind == 'put_artifact':
                if set(payload) != {'id','bytes_hex','content_type','source','retention_class'}:
                    raise StateError('invalid_artifact')
                if payload['retention_class'] not in ('synthetic_exportable', 'synthetic_local_only'):
                    raise StateError('unknown_classification')
                data = bytes.fromhex(payload['bytes_hex'])
                if len(data)>1024*1024:
                    raise StateError('synthetic_size_limit')
                self._db.execute('INSERT INTO artifact VALUES(?,?,?,?,?,?,?,?)',(p,payload['id'],digest(data),data,payload['content_type'],payload['source'],payload['retention_class'],self.authority.acl_revision))
            elif command.kind == 'put_record':
                if set(payload) != {'category','id','body'} or payload['category'] not in CATEGORIES:
                    raise StateError('invalid_record')
                # Only fixture data; no credentials, raw approval or executable record API.
                self._db.execute('INSERT INTO record VALUES(?,?,?,?)',(p,payload['category'],payload['id'],canonical(payload['body'])))
            elif command.kind == 'append_observation':
                if set(payload) != {'ledger','correlation_id','event','body'} or payload['ledger'] not in LEDGERS or payload['event'] not in ('synthetic_observation','unknown_effect','unknown_cost','not_run'):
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

    def read_artifact(self, session, artifact_id):
        self._check(session,'read')
        row=self._db.execute('SELECT digest,bytes FROM artifact WHERE project=? AND id=?',(session.project_id,artifact_id)).fetchone()
        if row is None:
            raise StateError('denied')
        if digest(row[1]) != row[0]:
            raise StateError('artifact_corrupt')
        self._check(session,'read')
        return row[1]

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

    def export_project(self, session):
        """Fixture scope grants are whole-project only; no cross-project export."""
        self._check(session,'export')
        self._db.execute('BEGIN')
        try:
            revision,data=self._project_data(session,exporting=True)
            self._check(session,'export'); self._check(session,'read')
            manifest={'schema_version':SCHEMA,'project_id':session.project_id,'project_revision':revision,'audit_scope':'synthetic_project','category_hashes':{k:digest(canonical(v)) for k,v in data.items()},'contract_refs':[],'missing_dependencies':['real_current_ACL','real_contracts','production_credentials','local_only_artifacts_omitted'],'execution_eligible':False}
            return {'manifest':manifest,'categories':data}
        finally:
            self._db.execute('ROLLBACK')

    def backup_project(self, session):
        """Project-scoped consistent logical snapshot (all fixture data in SQLite).

        Deliberately not a physical DB backup or production RestoreManifest.
        """
        self._check(session,'backup'); self._assert_writer(); self.authority.check_water(self._water())
        self._db.execute('BEGIN')
        try:
            revision,data=self._project_data(session)
            commands=[{'principal':pr,'id':cid,'request_hash':rh,'result':json.loads(result)} for pr,cid,rh,result in self._db.execute('SELECT principal,id,request_hash,result FROM command WHERE project=? ORDER BY principal,id',(session.project_id,))]
            water={k:max((r['seq'] for r in data['history'] if r.get('kind')==k),default=0) for k in LEDGERS}
            water['acl']=self.authority.acl_revision
            self._check(session,'backup'); self._check(session,'read'); self._assert_writer()
            from datetime import datetime, timezone
            manifest={'project_id':session.project_id,'lineage_id':self.lineage,'backup_id':uuid.uuid4().hex,'snapshot_generation':self.generation,'snapshot_time':datetime.now(timezone.utc).isoformat(),'high_watermarks_by_ledger_and_acl':water,'state_schema':SCHEMA,'project_revision':revision,'data_and_ledger_hashes':{**{k:digest(canonical(v)) for k,v in data.items()},'commands':digest(canonical(commands))}}
            return {'manifest':manifest,'categories':data,'commands':commands}
        finally:
            self._db.execute('ROLLBACK')
