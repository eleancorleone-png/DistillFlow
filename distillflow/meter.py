"""W04 fixture accounting and independently collected measurement interfaces.
No provider billing, historical corpus qualification, or acceptance issuance.
"""
from .lifecycle import Lifecycle, need, text, amount, key
from .state import canonical, digest
from threading import RLock
import json

class Meter:
    """Trusted fixture reconciliation input, not a candidate log-to-bill API.
    Single fixed synthetic currency/unit. Settlement revisions replace one full
    identified line; signed deltas have their own stable line and causal parent.
    All allocation edges and balance are written atomically with settlement.
    """
    def __init__(self,lifecycle):
        need(type(lifecycle) is Lifecycle,'invalid_lifecycle'); self.core=lifecycle

    def observe(self,s,*,source,account,statement,event_id,kind,body):
        need(all(text(v) for v in (source,account,statement,event_id,kind)) and type(body) is dict,'invalid_observation')
        raw=canonical(body); need(len(raw)<=65536,'observation_too_large')
        k=key(source,account,statement,event_id,kind)
        with self.core._mutate(s,'cost','observation') as d:
            need(d['profile'] and account in d['profile']['account_limits'],'account_unbound')
            row=dict(project=s.project_id,body=json.loads(raw),digest=digest(raw))
            prior=d['observations'].get(k)
            if prior==row: return 'duplicate'
            if prior:
                d['conflicts'].append(dict(kind='observation_conflict',identity=k,record=row)); self._invalidate_all(d); return 'conflict'
            d['observations'][k]=row
            return 'recorded_not_settlement'

    def _invalidate_all(self,d):
        for k in list(d['period_revisions']): self.core._invalidate(d,*json.loads(k))

    def settle(self,s,*,account,statement,line,revision,period,received_period,total,edges,unallocated,source_ref,final_segments=(),parent=None):
        need(all(text(v) for v in (account,statement,line,period,received_period,source_ref)) and type(revision) is int and revision>0 and amount(total,True) and amount(unallocated,True) and type(edges) is list and len(edges)<=128 and type(final_segments) in (list,tuple),'invalid_settlement')
        need(parent is None or (type(parent) in (tuple,list) and len(parent)==3 and all(text(v) for v in parent)),'invalid_parent')
        with self.core._mutate(s,'cost','settlement_allocation') as d:
            need(d['profile'] and account in d['profile']['account_limits'],'account_unbound')
            k=key(account,statement,line); old=d['settlements'].get(k); clean=[]; seen=set()
            for e in edges:
                need(type(e) is dict and set(e)=={'project','attempt','segment','amount'} and all(text(e[v]) for v in ('project','attempt','segment')) and amount(e['amount'],True),'invalid_edge')
                ek=key(e['project'],e['attempt'],e['segment']); need(ek not in seen,'overlapping_edge'); seen.add(ek)
                a=d['attempts'].get(key(e['project'],e['attempt']))
                need(a and a['reserved'] and a['request']['account']==account and a['request']['period']==period and e['segment'] in a['segments'],'allocation_scope')
                # Cross-project allocation needs current write/read scope for each project.
                target=type(s)(s.principal_id,e['project']); self.core.state._check(target,'read'); self.core.state._check(target,'write')
                clean.append(dict(e))
            need(sum(e['amount'] for e in clean)+unallocated==total,'allocation_not_conserved')
            # Coverage claims name exact reserved segments; no inferred release from amount.
            finals=[]
            for f in final_segments:
                need(type(f) in (list,tuple) and len(f)==3 and all(text(v) for v in f),'invalid_coverage')
                fk=key(*f); need(fk in seen and fk not in finals,'coverage_without_edge'); finals.append(fk)
            row=dict(account=account,statement=statement,line=line,revision=revision,period=period,received_period=received_period,total=total,edges=sorted(clean,key=lambda e:key(e['project'],e['attempt'],e['segment'])),unallocated=unallocated,source_ref=source_ref,final_segments=sorted(finals),parent=list(parent) if parent else None)
            evidence={k:v for k,v in row.items() if k!='source_ref'}
            self.core._verify('settlement',evidence,source_ref)
            if old==row: return 'duplicate'
            if any(h['record']==row for h in d.get('settlement_history',[])): return 'duplicate_historical'
            # Signed adjustment must reference a live line in same account/period;
            # distinct revision replaces same line rather than adding it again.
            need(parent is not None or (total>=0 and unallocated>=0 and all(e['amount']>=0 for e in clean)),'signed_adjustment_requires_parent')
            if parent:
                pk=key(*parent); base=d['settlements'].get(pk)
                need(pk!=k and base and not base['parent'] and base['account']==account and base['period']==period and set(seen)<=set(key(e['project'],e['attempt'],e['segment']) for e in base['edges']) and not finals,'unqualified_correction')
            if old and revision<old['revision']:
                d.setdefault('settlement_history',[]).append(dict(disposition='stale',record=row)); return 'stale'
            if (old and (revision==old['revision'] or revision!=old['revision']+1 or old['period']!=period or old['parent']!=row['parent'])) or (not old and revision!=1):
                d['conflicts'].append(dict(kind='settlement_conflict',identity=k,record=row)); self._invalidate_all(d); return 'conflict'
            # A segment can have multiple contributing lines, but only one line
            # can assert final coverage. Later signed corrections are allowed.
            other_finals={x for sk,st in d['settlements'].items() if sk!=k for x in st['final_segments']}
            if other_finals.intersection(finals) or (not parent and not old and other_finals.intersection(seen)):
                d['conflicts'].append(dict(kind='coverage_conflict',identity=k,record=row)); self._invalidate_all(d); return 'conflict'
            d.setdefault('settlement_history',[]).append(dict(disposition='effective',record=row)); d['settlements'][k]=row
            all_finals=other_finals|set(finals)
            for a in d['attempts'].values():
                a['final_segments']=[seg for seg in a['segments'] if key(a['project'],a['attempt'],seg) in all_finals]
            affected={(e['project'],period) for e in clean}
            if old: affected.update((e['project'],old['period']) for e in old['edges'])
            if unallocated or (old and old['unallocated']): affected.update((json.loads(p)[0],period) for p in d['period_revisions'])
            for proj,per in affected: self.core._invalidate(d,proj,per)
            return 'effective'

    def unknown(self,s,*,account,period,exposure_id,upper_bound=None):
        need(all(text(v) for v in (account,period,exposure_id)) and (upper_bound is None or amount(upper_bound)),'invalid_exposure')
        with self.core._mutate(s,'cost','unknown_exposure') as d:
            need(d['profile'] and account in d['profile']['account_limits'],'account_unbound')
            k=key(account,period,exposure_id); row=dict(project=s.project_id,account=account,period=period,upper_bound=upper_bound)
            if k in d['unknown'] and d['unknown'][k]!=row: d['conflicts'].append(dict(kind='unknown_conflict',identity=k,record=row))
            else: d['unknown'][k]=row
            self._invalidate_all(d)

    def resolve_unknown(self,s,*,account,period,exposure_id,source_ref):
        # Independent synthetic observation must bind the exact unresolved row
        # and attest that no additional charge can occur. Actual billed amounts
        # must use settlement instead of this no-additional-charge path.
        with self.core._mutate(s,'cost','exposure_resolution') as d:
            k=key(account,period,exposure_id); row=d['unknown'].get(k)
            need(row and row['project']==s.project_id,'unknown_exposure_missing')
            self.core._verify('exposure_resolution',dict(identity=k,exposure=row,outcome='no_additional_charge'),source_ref)
            del d['unknown'][k]; self._invalidate_all(d)

    def interval(self,s,period):
        """Original-period project interval, not formal successful-task cost.
        Known line allocations counted once. Pending segments are upper bounds,
        unallocated/shared exposures prevent a point estimate. Missing upper
        bound remains None, never zero. Unknown overlaps conservatively bounded.
        """
        with self.core.a._lock:
            self.core.state._check(s,'read'); self.core.state._assert_writer(); d=self.core._load()
            lo=0; extra=0; negative_residual=0
            for st in d['settlements'].values():
                if st['period']==period:
                    lo+=sum(e['amount'] for e in st['edges'] if e['project']==s.project_id)
                    extra+=max(0,st['unallocated']); negative_residual+=min(0,st['unallocated'])
            for a in d['attempts'].values():
                if a['project']==s.project_id and a['request']['period']==period and a['reserved']:
                    extra+=sum(v for seg,v in a['segments'].items() if seg not in a['final_segments'])
            unknown=[u for u in d['unknown'].values() if u['period']==period]
            upper=None if d['conflicts'] or any(u['upper_bound'] is None for u in unknown) else lo+extra+sum(u['upper_bound'] for u in unknown)
            self.core.state._check(s,'read')
            return dict(period=period,lower=lo+negative_residual,upper=upper,revision=d['period_revisions'].get(key(s.project_id,period),0),status='unknown' if upper is None else 'interval' if upper!=lo+negative_residual else 'point',synthetic_only=True)

    def record_derived(self,s,period,expected_revision):
        """Diagnostic version binding only, never an acceptance signature."""
        with self.core._mutate(s,'acceptance','diagnostic_projection') as d:
            k=key(s.project_id,period); need(d['period_revisions'].get(k,0)==expected_revision,'stale_projection')
            value=self.interval(s,period); d['derived'][k]=dict(value=value,valid=True,formal_acceptance=False)
            d['period_revisions'].setdefault(k,0)

class IndependentCollector:
    """Independent fixture observer interface, separate from candidate logs.
    Sealing binds a complete per-arm directory and immutable physical records.
    Completeness is a trusted fixture assertion, not proof for real channels.
    """
    def __init__(self,task,pair,arm,contract):
        need(all(text(v) for v in (task,pair,arm,contract)),'invalid_measurement_scope')
        self.scope=(task,pair,arm,contract); self._events={}; self._sealed=None; self._lock=RLock()

    def observe(self,*,event_id,step,action,source,revision,span,tokens,acl_epoch):
        need(all(text(v) for v in (event_id,step,source,revision)) and action in ('read','send','dereference') and type(span) in (tuple,list) and len(span)==2 and all(type(x) is int for x in span) and 0<=span[0]<span[1] and (tokens is None or amount(tokens)) and type(acl_epoch) is int and acl_epoch>=0,'invalid_measurement')
        row=dict(task=self.scope[0],pair=self.scope[1],arm=self.scope[2],contract=self.scope[3],event_id=event_id,step=step,action=action,source=source,revision=revision,span=list(span),tokens=tokens,acl_epoch=acl_epoch)
        with self._lock:
            need(self._sealed is None,'sealed_directory')
            need(event_id not in self._events or self._events[event_id]==row,'physical_observation_conflict')
            self._events[event_id]=row
            return digest(canonical(row))

    def seal(self):
        with self._lock:
            if self._sealed is None: self._sealed=canonical(dict(scope=list(self.scope),events=self._events))
            return dict(directory_sha256=digest(self._sealed),directory=json.loads(self._sealed))

    def reconcile(self,candidate_events):
        with self._lock:
            need(self._sealed is not None,'unsealed_directory')
            independent=json.loads(self._sealed)['events']; seen={}; issues=[]
            for row in candidate_events:
                if type(row) is not dict or not text(row.get('event_id')): issues.append('missing_event_id'); continue
                eid=row['event_id']
                if eid in seen and seen[eid]!=row: issues.append('candidate_conflict:'+eid)
                seen[eid]=row
                if eid not in independent: issues.append('candidate_only:'+eid)
                elif row!=independent[eid]: issues.append('mismatch:'+eid)
            issues.extend('missing_candidate:'+eid for eid in independent if eid not in seen)
            issues.extend('unknown_tokens:'+eid for eid,r in independent.items() if r['tokens'] is None)
            return dict(scope=list(self.scope),directory_sha256=digest(self._sealed),physical_count=len(independent),known_tokens=sum(r['tokens'] for r in independent.values() if r['tokens'] is not None),issues=sorted(set(issues)),comparison_eligible=not issues,formal_acceptance=False)
