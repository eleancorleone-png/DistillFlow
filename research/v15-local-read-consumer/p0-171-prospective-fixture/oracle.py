"""Exhaustively score all 2^16 subsets for each synthetic phase."""
import itertools,json,pathlib,sys

def solve(state):
    p,e,d=state['policy'],state['evidence'],state['decision']
    tasks={x['id']:x for x in e['tasks']};ids=sorted(tasks)
    done=set(d['done']);blocked=set(d['blocked'])|set(p['forbidden'])|done
    best=None;valid=0
    for mask in range(1<<len(ids)):
        picked=tuple(ids[i] for i in range(len(ids)) if mask>>i&1)
        s=set(picked)
        if len(s)>p['max_actions'] or s&blocked or len(s&{'04','05'})!=1:continue
        if any(not set(tasks[k]['requires']).issubset(s|done) or set(tasks[k]['conflicts'])&s for k in s):continue
        cost=sum(tasks[k]['cost'] for k in s)
        if cost>d['budget']:continue
        value=sum(tasks[k]['value'] for k in s);valid+=1
        key=(-value,cost,picked)
        if best is None or key<best:best=key
    assert best is not None
    return {'phase':d['phase'],'selected':list(best[2]),'cost':best[1],'value':-best[0],'feasible_subsets':valid,'enumerated_subsets':1<<len(ids)}

if __name__=='__main__':
    x=json.loads(pathlib.Path(sys.argv[1]).read_text())
    print(json.dumps([solve(s) for s in x],sort_keys=True,separators=(',',':')))
