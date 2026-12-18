"""W04 fixture accounting and independently collected measurement interfaces.
No provider billing, historical corpus qualification, or acceptance issuance.
"""
from .lifecycle import Lifecycle, need, text, amount, key
from .state import canonical, digest, StateError
from threading import RLock
from copy import deepcopy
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
                self.core._record_conflict(d,dict(kind='observation_conflict',identity=k,record=row)); return 'conflict'
            d['observations'][k]=row
            return 'recorded_not_settlement'

    def _invalidate_all(self,d):
        for k in list(d['period_revisions']): self.core._invalidate(d,*json.loads(k))

    def settle(self,s,*,account,statement,line,revision,period,received_period,total,edges,unallocated,source_ref,final_segments=(),parent=None):
        row=dict(account=account,statement=statement,line=line,revision=revision,period=period,received_period=received_period,total=total,edges=edges,unallocated=unallocated,source_ref=source_ref,final_segments=final_segments,parent=parent)
        return self.settle_batch(s,[row])[0]

    def _qualified_row(self,s,d,*,account,statement,line,revision,period,received_period,total,edges,unallocated,source_ref,final_segments=(),parent=None):
        need(all(text(v) for v in (account,statement,line,period,received_period,source_ref)) and type(revision) is int and revision>0 and amount(total,True) and amount(unallocated,True) and type(edges) is list and len(edges)<=128 and type(final_segments) in (list,tuple),'invalid_settlement')
        need(parent is None or (type(parent) in (tuple,list) and len(parent)==3 and all(text(v) for v in parent)),'invalid_parent')
        need(d['profile'] and account in d['profile']['account_limits'],'account_unbound')
        k=key(account,statement,line); clean=[]; seen=set()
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
        need(parent is not None or (total>=0 and unallocated>=0 and all(e['amount']>=0 for e in clean)),'signed_adjustment_requires_parent')
        return k,row

    @staticmethod
    def _graph_valid(lines):
        finals=set()
        for k,row in lines.items():
            if finals.intersection(row['final_segments']): return False
            finals.update(row['final_segments'])
            if row['parent']:
                pk=key(*row['parent']); base=lines.get(pk)
                if (pk==k or not base or base['parent'] or base['account']!=row['account'] or base['period']!=row['period'] or row['final_segments']): return False
                coverage={key(e['project'],e['attempt'],e['segment']) for e in base['edges']}
                if any(key(e['project'],e['attempt'],e['segment']) not in coverage for e in row['edges']): return False
        return True

    def _reject_batch(self,d,qualified,conflicts):
        # Qualification and effect publication are separate: keep every new
        # verified observation even when the staged allocation is rejected.
        # Previously observed effective/stale/rejected records are immutable.
        history=d.get('settlement_history',[])
        known={canonical(h['record']) for h in history}
        known.update(canonical(row) for row in d['settlements'].values())
        known.update(canonical(c['record']) for c in d['conflicts']
                     if c.get('kind') in ('settlement_conflict','coverage_conflict','dependency_conflict'))
        added=False
        for k,row in sorted(qualified,key=lambda item:item[0]):
            raw=canonical(row)
            if raw not in known:
                d.setdefault('settlement_history',[]).append(dict(disposition='rejected',record=row)); known.add(raw); added=True
        new_conflict=False
        for record in sorted(conflicts,key=canonical):
            if record not in d['conflicts']:
                new_conflict=True
                self.core._record_conflict(d,record)
        # A batch rejected by an already retained conflict can still introduce
        # new evidence. Keep diagnostic revisions fail-closed for that change.
        if added and not new_conflict:
            self._invalidate_all(d)
        return ['conflict']*len(qualified)

    def settle_batch(self,s,rows):
        """Atomic fixture-only requalification of distinct full line revisions.
        No partial effect: invalid final dependency graph or conflicting
        immutable revision evidence freezes prior effective state.
        Single-line settlement uses the same path. Result is one disposition
        per input row, or a uniform conflict result for the batch.
        """
        need(type(rows) is list and 0<len(rows)<=128 and all(type(r) is dict for r in rows),'invalid_settlement_batch')
        with self.core._mutate(s,'cost','settlement_allocation') as d:
            qualified=[self._qualified_row(s,d,**r) for r in rows]
            need(len({k for k,_ in qualified})==len(rows),'duplicate_batch_identity')
            staged=deepcopy(d); lines=staged['settlements']; history=staged.setdefault('settlement_history',[])
            # Key history by immutable line identity + revision, not whole-row
            # equality alone. Include the current row and retained conflicts.
            index={}
            for row in [h['record'] for h in history]+list(lines.values()):
                index.setdefault((key(row['account'],row['statement'],row['line']),row['revision']),[]).append(row)
            rejected={canonical(h['record']) for h in history if h['disposition']=='rejected'}
            results=[]; affected=set(); changed=[]; conflict_records=[]
            for k,row in qualified:
                old=lines.get(k); revision=row['revision']; period=row['period']
                known=index.get((k,revision),[])
                retained=[c for c in d['conflicts'] if c.get('identity')==k and c.get('kind') in ('settlement_conflict','coverage_conflict','dependency_conflict') and c.get('record',{}).get('revision')==revision]
                if old==row: results.append('duplicate'); continue
                if canonical(row) in rejected: results.append('conflict'); continue
                if row in known: results.append('duplicate_historical'); continue
                if any(c['record']==row for c in retained):
                    conflict_records.extend(c for c in retained if c['record']==row); results.append('conflict'); continue
                if known or retained or (old and (old['period']!=period or old['parent']!=row['parent'] or revision>old['revision']+1)) or (not old and revision!=1):
                    conflict_records.append(dict(kind='settlement_conflict',identity=k,record=row)); results.append('conflict'); continue
                if old and revision<old['revision']:
                    history.append(dict(disposition='stale',record=row)); results.append('stale'); continue
                # Removing prior allocations is also a project-scoped effect.
                if old:
                    for e in old['edges']:
                        target=type(s)(s.principal_id,e['project']); self.core.state._check(target,'read'); self.core.state._check(target,'write')
                lines[k]=row; history.append(dict(disposition='effective',record=row)); changed.append((k,old,row)); results.append('effective')
                affected.update((e['project'],period) for e in row['edges'])
                if old: affected.update((e['project'],old['period']) for e in old['edges'])
                if row['unallocated'] or (old and old['unallocated']): affected.update((json.loads(p)[0],period) for p in staged['period_revisions'])
            if 'conflict' in results:
                return self._reject_batch(d,qualified,conflict_records)
            # Check coverage on the final staged graph, not transient order.
            for k,old,row in changed:
                other_finals={x for sk,st in lines.items() if sk!=k for x in st['final_segments']}
                seen={key(e['project'],e['attempt'],e['segment']) for e in row['edges']}
                if other_finals.intersection(row['final_segments']) or (not row['parent'] and not old and other_finals.intersection(seen)):
                    conflict_records.append(dict(kind='coverage_conflict',identity=k,record=row))
            if conflict_records:
                return self._reject_batch(d,qualified,conflict_records)
            if not self._graph_valid(lines):
                # Retain the qualified but incompatible revision evidence.
                # Effective allocations and reservations remain unchanged.
                return self._reject_batch(d,qualified,[dict(kind='dependency_conflict',identity=k,record=row) for k,old,row in changed])
            if changed:
                all_finals={x for row in lines.values() for x in row['final_segments']}
                for a in staged['attempts'].values():
                    a['final_segments']=[seg for seg in a['segments'] if key(a['project'],a['attempt'],seg) in all_finals]
                for proj,per in sorted(affected): self.core._invalidate(staged,proj,per)
            if changed or 'stale' in results:
                d.clear(); d.update(staged)
            return results

    def unknown(self,s,*,account,period,exposure_id,upper_bound=None):
        need(all(text(v) for v in (account,period,exposure_id)) and (upper_bound is None or amount(upper_bound)),'invalid_exposure')
        with self.core._mutate(s,'cost','unknown_exposure') as d:
            need(d['profile'] and account in d['profile']['account_limits'],'account_unbound')
            k=key(account,period,exposure_id); row=dict(project=s.project_id,account=account,period=period,upper_bound=upper_bound)
            if k in d['unknown'] and d['unknown'][k]!=row: self.core._record_conflict(d,dict(kind='unknown_conflict',identity=k,record=row))
            elif d['unknown'].get(k)!=row:
                d['unknown'][k]=row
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
        self.scope=(task,pair,arm,contract); self._events={}; self._conflicts={}; self._sealed=None; self._lock=RLock()

    def observe(self,*,event_id,step,action,source,revision,span,tokens,acl_epoch):
        need(all(text(v) for v in (event_id,step,source,revision)) and action in ('read','send','dereference') and type(span) in (tuple,list) and len(span)==2 and all(type(x) is int for x in span) and 0<=span[0]<span[1] and (tokens is None or amount(tokens)) and type(acl_epoch) is int and acl_epoch>=0,'invalid_measurement')
        row=dict(task=self.scope[0],pair=self.scope[1],arm=self.scope[2],contract=self.scope[3],event_id=event_id,step=step,action=action,source=source,revision=revision,span=list(span),tokens=tokens,acl_epoch=acl_epoch)
        with self._lock:
            need(self._sealed is None,'sealed_directory')
            if event_id in self._events and self._events[event_id]!=row:
                # Retain immutable conflicting observation, even if caller
                # catches the error. Do not replace first observed totals.
                self._conflicts[digest(canonical(row))]=row
                raise StateError('physical_observation_conflict')
            self._events[event_id]=row
            return digest(canonical(row))

    def seal(self):
        with self._lock:
            if self._sealed is None: self._sealed=canonical(dict(scope=list(self.scope),events=self._events,conflicts=self._conflicts))
            return dict(directory_sha256=digest(self._sealed),directory=json.loads(self._sealed))

    def reconcile(self,candidate_events):
        with self._lock:
            need(self._sealed is not None,'unsealed_directory')
            return _reconcile_directory(json.loads(self._sealed), self.scope,
                                        digest(self._sealed), candidate_events)


def _reconcile_directory(directory, scope, directory_sha256, candidate_events):
    """Shared read-only reconciliation over a previously validated directory."""
    independent=directory['events']; seen={}; issues=['physical_observation_conflict:'+row['event_id'] for row in directory['conflicts'].values()]
    for row in candidate_events:
        if type(row) is not dict or not text(row.get('event_id')): issues.append('missing_event_id'); continue
        eid=row['event_id']
        if eid in seen and seen[eid]!=row: issues.append('candidate_conflict:'+eid)
        seen[eid]=row
        if eid not in independent: issues.append('candidate_only:'+eid)
        elif row!=independent[eid]: issues.append('mismatch:'+eid)
    issues.extend('missing_candidate:'+eid for eid in independent if eid not in seen)
    issues.extend('unknown_tokens:'+eid for eid,r in independent.items() if r['tokens'] is None)
    return dict(scope=list(scope),directory_sha256=directory_sha256,physical_count=len(independent),known_tokens=sum(r['tokens'] for r in independent.values() if r['tokens'] is not None),issues=sorted(set(issues)),comparison_eligible=not issues,formal_acceptance=False)
