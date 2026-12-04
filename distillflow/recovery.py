"""Bounded synthetic recovery: validate, quarantine, preview. No takeover/effects.

Ordinary imports and failure recovery never gain execution eligibility; external
continuity evidence and actual fencing are deferred, not inferred from snapshots.
"""
from dataclasses import dataclass
from .state import CATEGORIES, LEDGERS, SCHEMA, StateError, canonical, digest


def _validated_categories(data, hashes):
    if set(data)!=set(CATEGORIES):
        raise StateError('category_mismatch')
    for category, rows in data.items():
        if not isinstance(rows,list) or digest(canonical(rows))!=hashes.get(category):
            raise StateError('hash_mismatch')
        for row in rows:
            if row.get('type')=='artifact':
                if category!='user_data' or digest(bytes.fromhex(row['bytes_hex']))!=row['digest']:
                    raise StateError('artifact_corrupt')
            elif row.get('type')=='ledger':
                if category!='history' or row.get('kind') not in LEDGERS or row.get('execution_eligible') is not False:
                    raise StateError('ledger_mismatch')
            elif row.get('type')!='record':
                raise StateError('unknown_record')
    return data

@dataclass(frozen=True)
class RecoveryDecision:
    mode: str
    state: str
    prior_generation: int | None
    new_generation: None = None
    productive_write: bool = False
    dispatch: bool = False
    unknown_replay: bool = False
    reason: str = 'independent_continuity_and_fencing_not_qualified'

class RestrictedView:
    """Immutable in-memory snapshot; current target ACL checked at every read.

    No command/approval/credential rehydration. No automatic import into State.
    """
    def __init__(self, *, authority, session, data, decision, source_project):
        self._authority=authority; self._session=session
        self._source_project=source_project
        self._data=canonical(data); self.decision=decision

    def preview(self, session, category):
        from .state import Session
        if (session!=self._session or not self._authority.permits(session,'read')
                or not self._authority.permits(Session(session.principal_id,self._source_project),'read')
                or (self.decision.mode=='ordinary_import' and not self._authority.permits(Session(session.principal_id,self._source_project),'export'))
                or (self.decision.mode!='ordinary_import' and not self._authority.permits(session,'backup'))):
            raise StateError('denied')
        if category not in CATEGORIES:
            raise StateError('denied')
        import json
        # History may contain stale authority references, never active capabilities.
        return json.loads(self._data)[category]


def preview_backup(package, authority, session, *, expected_digest, mode='fault_recovery'):
    if mode not in ('fault_recovery','planned_migration'):
        raise StateError('invalid_mode')
    if digest(canonical(package))!=expected_digest:
        raise StateError('package_binding_mismatch')
    m=package['manifest']
    if not authority.permits(session,'read') or not authority.permits(session,'backup') or session.project_id!=m.get('project_id'):
        raise StateError('denied')
    required={'project_id','lineage_id','backup_id','snapshot_generation','snapshot_time','high_watermarks_by_ledger_and_acl','state_schema','project_revision','data_and_ledger_hashes'}
    if set(m)!=required or m['state_schema']!=SCHEMA or type(m['snapshot_generation']) is not int or m['snapshot_generation']<1:
        raise StateError('schema_mismatch')
    hashes=m['data_and_ledger_hashes']
    if set(hashes)!=set(CATEGORIES)|{'commands'} or digest(canonical(package['commands']))!=hashes['commands']:
        raise StateError('hash_mismatch')
    data=_validated_categories(package['categories'],hashes)
    water=m['high_watermarks_by_ledger_and_acl']
    if set(water)!=set(LEDGERS)|{'acl'}:
        raise StateError('watermark_mismatch')
    for kind in LEDGERS:
        seq=sorted(r['seq'] for r in data['history'] if r.get('kind')==kind)
        if type(water[kind]) is not int or water[kind]!=len(seq) or any(v!=i for i,v in enumerate(seq,1)):
            raise StateError('watermark_mismatch')
    decision=RecoveryDecision(mode,'read_only_pending_reconciliation',m['snapshot_generation'])
    return RestrictedView(authority=authority,session=session,data=data,decision=decision,source_project=m['project_id'])


def preview_import(package, authority, session, *, expected_digest):
    from .state import Session
    if digest(canonical(package))!=expected_digest:
        raise StateError('package_binding_mismatch')
    m=package['manifest']
    source=m.get('project_id')
    if not authority.permits(session,'read') or not authority.permits(Session(session.principal_id,source),'read') or not authority.permits(Session(session.principal_id,source),'export') or source==session.project_id:
        raise StateError('denied')
    if m.get('schema_version')!=SCHEMA or m.get('execution_eligible') is not False:
        raise StateError('schema_mismatch')
    data=_validated_categories(package['categories'],m['category_hashes'])
    return RestrictedView(authority=authority,session=session,data=data,decision=RecoveryDecision('ordinary_import','isolated_preview',None),source_project=source)
