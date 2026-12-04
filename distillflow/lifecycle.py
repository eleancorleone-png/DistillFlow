"""W04 isolated synthetic State-owned lifecycle and cost journal.

No execution adapter, provider, money or production authorization. All public
mutators are trusted fixture Core entry points, not model-facing APIs.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from .state import StateError, canonical, digest, valid_session
import json

MAX_AMOUNT=10**12
ACTIVE={'prepared','claimed','unknown'}

def need(ok, reason):
    if not ok: raise StateError(reason)

def text(v): return type(v) is str and 0<len(v)<=256 and bool(v.strip())
def amount(v, signed=False): return type(v) is int and (-MAX_AMOUNT if signed else 0)<=v<=MAX_AMOUNT

def key(*parts): return canonical(parts).decode()

@dataclass(frozen=True)
class Dispatch:
    task: str
    step: str
    effect_key: str
    account: str
    arm: str
    period: str
    payload_digest: str
    destination: str = 'fixture:sink'
    channel: str = 'fixture'
    model: str = 'fixture'
    action: str = 'execute'

    def validate(self):
        need(all(text(v) for v in vars(self).values()) and self.destination=='fixture:sink'
             and self.channel==self.model=='fixture' and self.action=='execute'
             and len(self.payload_digest)==64 and all(c in '0123456789abcdef' for c in self.payload_digest),'invalid_dispatch')

class FixtureEvidence:
    """Separate trusted synthetic observer. Registering observations is a test
    setup capability, never a model/candidate API or real evidence source.
    Records are immutable and bind their full typed scope, not just a label.
    """
    def __init__(self,authority):
        with authority._lock:
            need(not hasattr(authority,'_w04_evidence'),'observer_already_bound')
            self._authority=authority; self._records={}; authority._w04_evidence=self

    def register(self,kind,record):
        need(kind in ('terminal','settlement','exposure_resolution') and type(record) is dict,'invalid_evidence')
        raw=canonical(dict(kind=kind,record=record)); need(len(raw)<=65536,'evidence_too_large')
        ref=digest(raw)
        with self._authority._lock:
            self._records[ref]=raw
        return ref

    def verify(self,kind,record,ref):
        with self._authority._lock:
            return type(ref) is str and self._records.get(ref)==canonical(dict(kind=kind,record=record))

class Lifecycle:
    """State serializes every mutation and journal entry. Reopening is fail-closed
    for previously claimed effects; no transferable send permit is returned.
    Fixed integer fixture units; explicit named, disjoint coverage segments.
    """
    def __init__(self,state):
        self.state=state
        self.a=state.authority
        self._approvals={}
        self._lease=state._lease

    def _verify(self,kind,record,ref):
        observer=getattr(self.a,'_w04_evidence',None)
        need(observer is not None and observer.verify(kind,record,ref),'independent_evidence_unqualified')

    def _load(self):
        row=self.state._db.execute('SELECT body FROM w04_state WHERE id=1').fetchone()
        return json.loads(row[0]) if row else dict(profile=None,tasks={},operations={},attempts={},observations={},settlements={},conflicts=[],rev=0,period_revisions={},derived={},unknown={})

    @contextmanager
    def _mutate(self,s,kind,event,*,execute=False):
        with self.a._lock:
            need(valid_session(s),'invalid_session')
            self.state._check(s,'read')
            if execute: self.state._check(s,'execute')
            with self.state._transaction(s,self.a.acl_revision):
                need(not self.state._closed and self.state._lease is self._lease and self.a._lease is self._lease,'inactive_core')
                need(self.state._db.execute('SELECT 1 FROM project WHERE id=?',(s.project_id,)).fetchone(),'unknown_project')
                data=self._load(); before=canonical(data); before_periods=dict(data['period_revisions'])
                yield data
                if execute: self.state._check(s,'execute')
                if canonical(data)!=before:
                    data['rev']+=1
                    self.state._db.execute('INSERT INTO w04_state VALUES(1,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',(canonical(data),))
                    self.state._db.execute('INSERT INTO w04_journal VALUES(?,?,?,?,?,?)',(data['rev'],s.project_id,kind,event,self.a.acl_revision,canonical(data)))
                    if event=='physical_claim':
                        self.state._db.execute('INSERT INTO w04_journal VALUES(?,?,?,?,?,?)',(data['rev'],s.project_id,'cost','reservation_claim',self.a.acl_revision,canonical(data)))
                    if kind!='acceptance' and before_periods!=data['period_revisions']:
                        self.state._db.execute('INSERT INTO w04_journal VALUES(?,?,?,?,?,?)',(data['rev'],s.project_id,'acceptance','projection_invalidation',self.a.acl_revision,canonical(data)))

    def configure(self,s,*,global_limit,account_limits,project_limits,task_limit,attempt_limit,verification_reserve,max_active,max_attempts,max_seconds):
        """One immutable synthetic profile, trusted owner fixture setup only."""
        need(all(amount(x) for x in (global_limit,task_limit,attempt_limit,verification_reserve)) and verification_reserve<=global_limit,'invalid_limits')
        need(all(type(m) is dict and m and all(text(k) and amount(v) and v>=verification_reserve for k,v in m.items()) for m in (account_limits,project_limits)),'invalid_limits')
        need(verification_reserve<=min(task_limit,attempt_limit) and all(type(x) is int and 0<x<=10000 for x in (max_active,max_attempts,max_seconds)),'invalid_limits')
        with self._mutate(s,'cost','profile') as d:
            need(d['profile'] is None and s.project_id in project_limits,'profile_already_bound_or_scope')
            d['profile']=dict(global_limit=global_limit,account_limits=dict(account_limits),project_limits=dict(project_limits),task_limit=task_limit,attempt_limit=attempt_limit,verification_reserve=verification_reserve,max_active=max_active,max_attempts=max_attempts,max_seconds=max_seconds)

    def task(self,s,task,revision,seconds):
        need(text(task) and type(revision) is int and revision>=0 and type(seconds) is int,'invalid_task')
        with self._mutate(s,'operation','task') as d:
            p=d['profile']; need(p and 0<seconds<=p['max_seconds'] and s.project_id in p['project_limits'],'task_limit')
            k=key(s.project_id,task); old=d['tasks'].get(k)
            need(old is None or (old['principal']==s.principal_id and not old['stopped'] and revision>old['revision']),'stale_or_stopped_task')
            if old:
                for a in d['attempts'].values():
                    if a['project']==s.project_id and a['request']['task']==task and a['status']=='prepared':
                        a['status']='superseded_unclaimed'; op=d['operations'][a['operation']]; op.update(active=None,retry_allowed=True)
                    elif a['project']==s.project_id and a['request']['task']==task and a['status']=='claimed': a['status']='unknown'
            d['tasks'][k]=dict(project=s.project_id,task=task,revision=revision,principal=s.principal_id,deadline=monotonic()+seconds,stopped=False)

    def _task(self,d,s,task):
        t=d['tasks'].get(key(s.project_id,task)); need(t and t['principal']==s.principal_id,'unknown_task'); return t

    def approve(self,s,attempt_id,dispatch,*,ttl=30):
        """Opaque, one-use, exact request and current generation/ACL binding."""
        need(type(dispatch) is Dispatch and type(ttl) is int and 0<ttl<=60,'invalid_approval'); dispatch.validate()
        with self.a._lock:
            self.state._check(s,'write'); self.state._check(s,'read'); self.state._check(s,'execute'); self.state._assert_writer(); need(not self.state._closed and self.a._lease is self._lease,'inactive_core')
            d=self._load(); t=self._task(d,s,dispatch.task); a=self._attempt(d,s,attempt_id); need(not t['stopped'] and monotonic()<t['deadline'] and a['status']=='prepared' and a['request']==vars(dispatch) and a['task_revision']==t['revision'],'task_or_attempt_invalid')
            token=object(); r=self.a._record(s,'W04_approval','approved_fixture',request_digest=digest(canonical(vars(dispatch))),task_revision=t['revision'],attempt=attempt_id,generation=self.state.generation)
            self._approvals[token]=(s,dispatch,t['revision'],self.a.acl_revision,self.state.generation,monotonic()+ttl,r['sequence'],attempt_id)
            return token

    def _check_approval(self,d,s,attempt_id,dispatch,token):
        t=self._task(d,s,dispatch.task); entry=self._approvals.get(token) if type(token) is object else None
        need(entry and entry[:5]==(s,dispatch,t['revision'],self.a.acl_revision,self.state.generation) and monotonic()<min(t['deadline'],entry[5]) and not t['stopped'] and entry[7]==attempt_id,'approval_or_task_invalid')
        return entry[6]

    def prepare(self,s,dispatch,attempt_id,segments):
        need(type(dispatch) is Dispatch and text(attempt_id) and type(segments) is dict and 0<len(segments)<=64 and all(text(k) and amount(v) for k,v in segments.items()),'invalid_attempt'); dispatch.validate()
        with self._mutate(s,'operation','prepare',execute=True) as d:
            t=self._task(d,s,dispatch.task); p=d['profile']; need(not t['stopped'] and monotonic()<t['deadline'],'task_stopped_or_expired')
            need(dispatch.account in p['account_limits'],'account_unbound')
            # Stable business effect slot is conservatively unique per project,
            # independent of new task, model, step, account or caller supplied ID.
            opkey=key(s.project_id,dispatch.effect_key); ak=key(s.project_id,attempt_id)
            op=d['operations'].get(opkey); binding=dict(vars(dispatch));
            if op:
                need(op['active'] is None and op['retry_allowed'] and op['binding']==binding and op['count']<p['max_attempts'],'effect_slot_occupied')
            else: op=dict(binding=binding,active=None,retry_allowed=False,count=0,project=s.project_id)
            need(ak not in d['attempts'],'attempt_conflict')
            need(sum(a['status'] in ACTIVE for a in d['attempts'].values())<p['max_active'],'concurrency_limit')
            op.update(active=ak,retry_allowed=False,count=op['count']+1); d['operations'][opkey]=op
            d['attempts'][ak]=dict(project=s.project_id,principal=s.principal_id,attempt=attempt_id,operation=opkey,request=binding,task_revision=t['revision'],status='prepared',sequence=0,segments=dict(segments),reserved=False,final_segments=[],receipt=None,approval_ref=None,generation=self.state.generation)

    def _attempt(self,d,s,attempt_id):
        a=d['attempts'].get(key(s.project_id,attempt_id)); need(a and a['principal']==s.principal_id,'unknown_attempt'); return a

    def _costs(self,d):
        """Return conservative per-attempt costs + unallocated account exposure.
        Settlement edges are absolute effective amounts; final segments replace
        reservation only when coverage is explicitly proven by trusted fixture.
        """
        costs={k:0 for k in d['attempts']}; residual=[]
        allocations={}
        for item in d['settlements'].values():
            for e in item['edges']:
                k=key(e['project'],e['attempt']); seg=e['segment']; ek=(k,seg)
                allocations[ek]=allocations.get(ek,0)+e['amount']
            if item['unallocated']:
                residual.append((item['account'],abs(item['unallocated'])))
        for k,a in d['attempts'].items():
            if a['reserved']:
                for seg,bound in a['segments'].items():
                    actual=allocations.get((k,seg),0)
                    costs[k]+=max(0,actual) if seg in a['final_segments'] else max(0,actual)+bound
        return costs,residual

    def _budget(self,d):
        p=d['profile']; costs,residual=self._costs(d); reserve=p['verification_reserve']
        need(not d['conflicts'] and all(u['upper_bound'] is not None for u in d['unknown'].values()),'unresolved_exposure')
        residual.extend((u['account'],u['upper_bound']) for u in d['unknown'].values())
        total=sum(costs.values())+sum(v for _,v in residual); need(total+reserve<=p['global_limit'],'global_budget')
        accounts={}; projects={}; tasks={}
        for k,a in d['attempts'].items():
            c=costs[k]; r=a['request']; accounts[r['account']]=accounts.get(r['account'],0)+c; projects[a['project']]=projects.get(a['project'],0)+c
            tk=key(a['project'],r['task']); tasks[tk]=tasks.get(tk,0)+c
            need(c+reserve<=p['attempt_limit'],'attempt_budget')
        for acc,v in residual: accounts[acc]=accounts.get(acc,0)+v
        # Unknown allocation can overlap any project/task. Charge conservatively
        # to all potential lower-level pools until resolved, never assume zero.
        unresolved=sum(v for _,v in residual)
        for acc,v in accounts.items(): need(v+reserve<=p['account_limits'][acc],'account_budget')
        for proj,v in projects.items(): need(v+unresolved+reserve<=p['project_limits'][proj],'project_budget')
        for v in tasks.values(): need(v+unresolved+reserve<=p['task_limit'],'task_budget')
        return total

    def claim(self,s,attempt_id,dispatch,token):
        need(type(dispatch) is Dispatch,'invalid_dispatch'); dispatch.validate()
        with self.a._lock:
            with self._mutate(s,'operation','physical_claim',execute=True) as d:
                need(self.state._db.execute('PRAGMA synchronous').fetchone()[0]==2 and self.state._db.execute('PRAGMA journal_mode').fetchone()[0]=='wal','durability_unconfirmed')
                a=self._attempt(d,s,attempt_id); ref=self._check_approval(d,s,attempt_id,dispatch,token)
                need(a['request']==vars(dispatch) and a['task_revision']==self._task(d,s,dispatch.task)['revision'] and a['generation']==self.state.generation and a['status']=='prepared' and a['sequence']==0 and d['operations'][a['operation']]['active']==key(s.project_id,attempt_id),'claim_denied')
                a.update(status='claimed',sequence=1,reserved=True,approval_ref=ref)
                self._budget(d)
                self._invalidate(d,s.project_id,dispatch.period)
            # Commit before consumption; durable claim prevents replay even if
            # token removal interrupted. No external action/permission returned.
            del self._approvals[token]
            return dict(attempt=attempt_id,physical_send_seq=1,approval_ref=ref,synthetic_only=True,external_effect=False)

    def cancel(self,s,task):
        with self._mutate(s,'operation','cancel') as d:
            t=self._task(d,s,task); t['stopped']=True
            for a in d['attempts'].values():
                if a['project']==s.project_id and a['request']['task']==task:
                    if a['status']=='prepared': a['status']='cancelled_unclaimed'; d['operations'][a['operation']]['active']=None
                    elif a['status']=='claimed': a['status']='unknown'

    def mark_unknown(self,s,attempt_id):
        with self._mutate(s,'operation','unknown') as d:
            a=self._attempt(d,s,attempt_id); need(a['status'] in ('claimed','unknown'),'not_claimed'); a['status']='unknown'

    def reconcile_restart(self,s):
        """Explicit restart sweep. Claimed states are never claimable even before sweep."""
        with self._mutate(s,'operation','restart_unknown') as d:
            for a in d['attempts'].values():
                if a['project']==s.project_id and a['principal']==s.principal_id and a['status']=='claimed': a['status']='unknown'

    def terminal_receipt(self,s,attempt_id,*,sequence,receipt_id,outcome,source_ref,terminal):
        """Trusted independent fixture observation only; not caller/model assertion.
        Nonterminal evidence cannot release slot, even if it says no effect.
        """
        need(type(sequence) is int and sequence==1 and text(receipt_id) and text(source_ref) and outcome in ('effect','no_effect') and type(terminal) is bool,'invalid_receipt')
        with self._mutate(s,'operation','terminal_receipt') as d:
            a=self._attempt(d,s,attempt_id); need(a['sequence']==sequence,'receipt_scope')
            evidence=dict(project=s.project_id,attempt=attempt_id,generation=a['generation'],request_digest=digest(canonical(a['request'])),sequence=sequence,receipt_id=receipt_id,outcome=outcome,terminal=terminal)
            self._verify('terminal',evidence,source_ref)
            r=dict(id=receipt_id,source=source_ref,outcome=outcome,terminal=terminal,sequence=sequence)
            history=d.setdefault('receipt_history',{})
            if history.get(receipt_id)==dict(attempt=key(s.project_id,attempt_id),record=r): return
            if receipt_id in history:
                self._record_conflict(d,dict(kind='receipt_identity_conflict',project=s.project_id,attempt=attempt_id,receipt=r)); return
            if a['receipt']==r: return
            if a['receipt'] and a['receipt']['id']==receipt_id:
                self._record_conflict(d,dict(kind='receipt_identity_conflict',project=s.project_id,attempt=attempt_id,receipt=r)); return
            if a['receipt'] and a['receipt']['terminal']:
                self._record_conflict(d,dict(kind='terminal_receipt_conflict',project=s.project_id,attempt=attempt_id,receipt=r)); return
            need(a['status'] in ('claimed','unknown'),'receipt_scope'); a['receipt']=r; history[receipt_id]=dict(attempt=key(s.project_id,attempt_id),record=r)
            if terminal:
                a['status']='effect_confirmed' if outcome=='effect' else 'no_effect_confirmed'
                op=d['operations'][a['operation']]; op['active']=None; op['retry_allowed']=outcome=='no_effect' and not self._task(d,s,a['request']['task'])['stopped']
            else: a['status']='unknown'
            self._invalidate(d,s.project_id,a['request']['period'])

    def _record_conflict(self,d,record):
        # Budget and interval eligibility share the global conflict scope.
        # Replaying identical conflicting evidence is not a new revision.
        if record in d['conflicts']:
            return
        d['conflicts'].append(record)
        for k in sorted(set(d['period_revisions']) | set(d['derived'])):
            self._invalidate(d,*json.loads(k))

    def _invalidate(self,d,project,period):
        k=key(project,period); d['period_revisions'][k]=d['period_revisions'].get(k,0)+1
        if k in d['derived']: d['derived'][k]['valid']=False

    def snapshot(self,s):
        with self.a._lock:
            self.state._check(s,'read'); self.state._assert_writer(); d=self._load()
            attempts={a['attempt']:a for a in d['attempts'].values() if a['project']==s.project_id and a['principal']==s.principal_id}
            costs,residual=self._costs(d)
            try:
                self._budget(d) if d['profile'] else None
                budget_blocked=False
            except StateError: budget_blocked=True
            result=dict(budget_blocked=budget_blocked,attempts=attempts,conservative_cost=sum(costs[key(s.project_id,a)] for a in attempts),unresolved=bool(d['conflicts'] or d['unknown'] or residual),period_revisions={k:v for k,v in d['period_revisions'].items() if json.loads(k)[0]==s.project_id},derived={k:v for k,v in d['derived'].items() if json.loads(k)[0]==s.project_id})
            self.state._check(s,'read'); return result
