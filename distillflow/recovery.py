"""W02 synthetic logical recovery. No real effects or production qualification."""
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from .state import (CATEGORIES, LEDGERS, SCHEMA, EVENTS, RETENTION, DDL,
                    Session, State, StateError, canonical, digest)


def _require(condition, reason='schema_mismatch'):
    if not condition:
        raise StateError(reason)


def _keys(value, expected):
    _require(isinstance(value, dict) and set(value)==set(expected))


def _text(v):
    return isinstance(v,str) and bool(v.strip())


def _integer(v, minimum=0):
    return type(v) is int and v>=minimum


def _hash(v):
    return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)


def _bind(package, expected):
    try:
        _require(digest(canonical(package))==expected,'package_binding_mismatch')
    except (TypeError, ValueError, OverflowError) as e:
        raise StateError('schema_mismatch') from e


def _validated_categories(data, hashes, *, exporting=False, acl=None):
    _keys(data,CATEGORIES)
    seen=set()
    for category, rows in data.items():
        _require(isinstance(rows,list) and digest(canonical(rows))==hashes.get(category),'hash_mismatch')
        for row in rows:
            _require(isinstance(row,dict))
            kind=row.get('type')
            if kind=='artifact':
                _keys(row,('type','id','digest','bytes_hex','content_type','source','retention_class','acl_revision'))
                _require(category=='user_data' and all(_text(row[k]) for k in ('id','content_type','source')))
                _require(row['retention_class'] in RETENTION and (not exporting or row['retention_class']=='synthetic_exportable'))
                _require(_integer(row['acl_revision']) and (acl is None or row['acl_revision']<=acl))
                try:
                    raw=bytes.fromhex(row['bytes_hex'])
                except (TypeError,ValueError) as e:
                    raise StateError('artifact_corrupt') from e
                _require(len(raw)<=1024*1024 and _hash(row['digest']) and digest(raw)==row['digest'],'artifact_corrupt')
                identity=('artifact',row['id'])
            elif kind=='ledger':
                _keys(row,('type','kind','seq','correlation_id','event','body','execution_eligible'))
                _require(category=='history' and row['kind'] in LEDGERS and _integer(row['seq'],1)
                         and _text(row['correlation_id']) and row['event'] in EVENTS and row['execution_eligible'] is False,'ledger_mismatch')
                identity=('ledger',row['kind'],row['seq'])
            elif kind=='record':
                _keys(row,('type','id','body'))
                _require(_text(row['id']))
                identity=('record',category,row['id'])
            else:
                raise StateError('unknown_record')
            _require(identity not in seen,'duplicate_identity'); seen.add(identity)
    for kind in LEDGERS:
        seq=sorted(r['seq'] for r in data['history'] if r.get('type')=='ledger' and r['kind']==kind)
        _require(seq==list(range(1,len(seq)+1)),'watermark_mismatch')
    return data


def _validated_backup(package):
    _keys(package,('manifest','categories','commands'))
    m=package['manifest']
    _keys(m,('project_id','lineage_id','backup_id','snapshot_generation','snapshot_time','high_watermarks_by_ledger_and_acl','state_schema','project_revision','data_and_ledger_hashes'))
    _require(all(_text(m[k]) for k in ('project_id','lineage_id','backup_id','snapshot_time'))
             and type(m['state_schema']) is int and m['state_schema']==SCHEMA
             and _integer(m['snapshot_generation'],1) and _integer(m['project_revision']))
    try:
        _require(datetime.fromisoformat(m['snapshot_time']).utcoffset() is not None)
    except ValueError as e:
        raise StateError('schema_mismatch') from e
    hashes=m['data_and_ledger_hashes']; _keys(hashes,(*CATEGORIES,'commands'))
    commands=package['commands']
    _require(isinstance(commands,list) and digest(canonical(commands))==hashes['commands'],'hash_mismatch')
    water=m['high_watermarks_by_ledger_and_acl']; _keys(water,(*LEDGERS,'acl'))
    _require(all(_integer(v) for v in water.values()),'watermark_mismatch')
    data=_validated_categories(package['categories'],hashes,acl=water['acl'])
    for kind in LEDGERS:
        _require(water[kind]==sum(r.get('type')=='ledger' and r['kind']==kind for r in data['history']),'watermark_mismatch')
    ids=set(); revisions=set()
    for c in commands:
        _keys(c,('principal','id','request_hash','result'))
        _require(_text(c['principal']) and _text(c['id']) and _hash(c['request_hash']))
        identity=(c['principal'],c['id']); _require(identity not in ids,'duplicate_identity'); ids.add(identity)
        result=c['result']; _keys(result,('revision','authorization','evidence_ref'))
        rev=result['revision']
        _require(_integer(rev,1) and rev not in revisions and result['authorization']=='synthetic_fixture_only'
                 and result['evidence_ref']==c['id'],'command_result_mismatch')
        revisions.add(rev)
    n=m['project_revision']
    _require(n==len(commands)==sum(map(len,data.values())) and revisions==set(range(1,n+1)),'revision_mismatch')
    return m,data


@dataclass(frozen=True)
class RecoveryDecision:
    mode: str
    state: str
    prior_generation: int | None
    new_generation: int | None = None
    productive_write: bool = False
    dispatch: bool = False
    unknown_replay: bool = False
    reason: str = 'independent_continuity_and_fencing_not_qualified'
    unresolved_exposure: bool = True


class RestrictedView:
    def __init__(self, *, authority, session, data, decision, source_project):
        self._authority=authority; self._session=session; self._source_project=source_project
        self._data=canonical(data); self.decision=decision

    def _check(self, session):
        source=Session(session.principal_id,self._source_project)
        if (session!=self._session or not self._authority.permits(session,'read')
                or not self._authority.permits(source,'read')
                or not self._authority.permits(source,'export' if self.decision.mode=='ordinary_import' else 'backup')):
            self._authority._record(session,'preview','denied',reason='restricted_scope')
            raise StateError('denied')

    def preview(self, session, category):
        with self._authority._lock:
            self._check(session)
            _require(category in CATEGORIES,'denied')
            result=json.loads(self._data)[category]
            self._check(session)
            return result


def preview_backup(package, authority, session, *, expected_digest, mode='fault_recovery'):
    _require(mode in ('fault_recovery','planned_migration'),'invalid_mode')
    _bind(package,expected_digest)
    m,data=_validated_backup(package)
    _require(session.project_id==m['project_id'] and authority.permits(session,'read') and authority.permits(session,'backup'),'denied')
    return RestrictedView(authority=authority,session=session,data=data,decision=RecoveryDecision(mode,'read_only_pending_reconciliation',m['snapshot_generation']),source_project=m['project_id'])


def preview_import(package, authority, session, *, expected_digest):
    _bind(package,expected_digest)
    _keys(package,('manifest','categories'))
    m=package['manifest']; _keys(m,('schema_version','project_id','project_revision','audit_scope','category_hashes','contract_refs','missing_dependencies','execution_eligible'))
    source=m['project_id']
    _require(_text(source) and _integer(m['project_revision']) and type(m['schema_version']) is int and m['schema_version']==SCHEMA
             and m['audit_scope']=='synthetic_project' and m['execution_eligible'] is False
             and m['contract_refs']==[] and isinstance(m['missing_dependencies'],list)
             and all(_text(v) for v in m['missing_dependencies']))
    _require(source!=session.project_id and authority.permits(session,'read') and authority.permits(Session(session.principal_id,source),'read') and authority.permits(Session(session.principal_id,source),'export'),'denied')
    _keys(m['category_hashes'],CATEGORIES)
    data=_validated_categories(package['categories'],m['category_hashes'],exporting=True)
    _require(sum(map(len,data.values()))<=m['project_revision'],'revision_mismatch')
    return RestrictedView(authority=authority,session=session,data=data,decision=RecoveryDecision('ordinary_import','isolated_preview',None),source_project=source)


def _materialize(package, view, path, session, expected_digest, *, fault=None):
    """Atomic no-overwrite publication of a separate SQLite file; fixture only."""
    authority=view._authority; path=Path(path).resolve(); mode=view.decision.mode
    _require(not path.exists() and str(path) not in authority._restricted,'target_exists')
    view._check(session)
    epoch=authority.acl_revision
    importing=mode=='ordinary_import'
    if importing:
        authority.require(session,'write')
    m=package['manifest']; data=json.loads(view._data)
    # Only docs/source/history copies; configuration and memory remain preview-only.
    if importing:
        data['configuration']=[]; data['memory']=[]
    import uuid
    lineage=uuid.uuid4().hex if importing else m['lineage_id']
    generation=0 if importing else m['snapshot_generation']
    fd,tmp=tempfile.mkstemp(prefix='.w02-',dir=path.parent); os.close(fd)
    published=False
    try:
        db=sqlite3.connect(tmp,isolation_level=None)
        try:
            db.execute('PRAGMA foreign_keys=ON'); db.executescript(DDL); db.execute('BEGIN IMMEDIATE')
            p=session.project_id
            # Restricted generation has no active writer and no self-issued authority.
            cp=authority._checkpoints.get(expected_digest)
            write_seq=0 if importing or cp is None else cp[1]
            db.execute('INSERT INTO instance VALUES(?,?,?,?)',(lineage,generation,SCHEMA,write_seq))
            db.execute('INSERT INTO project VALUES(?,?)',(p,m['project_revision']))
            for cat,rows in data.items():
                for r in rows:
                    if r['type']=='artifact':
                        db.execute('INSERT INTO artifact VALUES(?,?,?,?,?,?,?,?)',(p,r['id'],r['digest'],bytes.fromhex(r['bytes_hex']),r['content_type'],r['source'],r['retention_class'],r['acl_revision']))
                    elif r['type']=='record':
                        db.execute('INSERT INTO record VALUES(?,?,?,?)',(p,cat,r['id'],canonical(r['body'])))
                    else:
                        db.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',(p,r['kind'],r['seq'],r['correlation_id'],r['event'],canonical(r['body'])))
            if not importing:
                for c in package['commands']:
                    db.execute('INSERT INTO command VALUES(?,?,?,?,?)',(p,c['principal'],c['id'],c['request_hash'],canonical(c['result'])))
            if fault: fault('before_publish')
            view._check(session)
            if importing: authority.require(session,'write')
            db.execute('COMMIT')
            _require(db.execute('PRAGMA integrity_check').fetchone()==('ok',),'materialization_corrupt')
        finally:
            db.close()
        entry={'file_hash':digest(Path(tmp).read_bytes()),'session':session,'mode':mode,
               'source_project':view._source_project,'snapshot_ref':expected_digest}
        # Final publication under the shared authority lock, not the earlier temp DB commit.
        view._check(session)
        if importing: authority.require(session,'write')
        if epoch!=authority.acl_revision:
            authority._record(session,'materialize','denied',reason='stale_acl_epoch')
            raise StateError('denied')
        # No overwrite even if a competing file appeared after validation.
        os.link(tmp,path); published=True
        authority._restricted[str(path)]=entry
        return RecoveryDecision(mode,'isolated_materialized' if importing else 'read_only_pending_reconciliation',view.decision.prior_generation)
    except BaseException:
        if published:
            authority._restricted.pop(str(path),None); path.unlink()
        raise
    finally:
        Path(tmp).unlink(missing_ok=True)


def restore_backup(package, authority, session, path, *, expected_digest, mode='fault_recovery', fault=None):
    with authority._lock:
        package=json.loads(canonical(package))
        view=preview_backup(package,authority,session,expected_digest=expected_digest,mode=mode)
        return _materialize(package,view,path,session,expected_digest,fault=fault)


def import_project(package, authority, session, path, *, expected_digest, fault=None):
    with authority._lock:
        package=json.loads(canonical(package))
        view=preview_import(package,authority,session,expected_digest=expected_digest)
        return _materialize(package,view,path,session,expected_digest,fault=fault)


def takeover(path, authority, session, *, token):
    """Consume one externally issued fixture grant; no real dispatch authority."""
    with authority._lock:
        return _takeover_locked(path,authority,session,token=token)


def _takeover_locked(path, authority, session, *, token):
    path=Path(path).resolve(); grant=authority._takeover_grant
    _require(grant is not None and grant[0] is token and grant[1:3]==(str(path),session),'takeover_not_authorized')
    # Re-check the full gate at consumption, including ACL, fence and coverage.
    _,receipt=authority.authorize_takeover(path,session,snapshot_ref=grant[3],owner_scope_ref=grant[4])
    # Consume the grant before attempting promotion; no successor on failure.
    authority._takeover_grant=None
    epoch=authority.acl_revision
    cp=authority._checkpoints[grant[3]]
    db=sqlite3.connect(path,isolation_level=None)
    try:
        db.execute('BEGIN IMMEDIATE')
        _require(db.execute('SELECT lineage,generation,write_seq FROM instance').fetchone()==(cp[0][1],cp[0][2],cp[1]),'continuity_unconfirmed')
        db.execute('UPDATE instance SET generation=?',(receipt['new_generation'],))
        for action in ('read','backup','write'): authority.require(session,action)
        _require(epoch==authority.acl_revision and authority._active is None and authority._fenced==cp[0] and authority._lease is None,'takeover_continuity_unconfirmed')
        db.execute('COMMIT')
    finally:
        db.close()
    authority._restricted.pop(str(path))
    authority._active=(str(path),cp[0][1],receipt['new_generation'])
    return receipt
