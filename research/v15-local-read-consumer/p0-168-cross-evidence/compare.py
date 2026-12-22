"""Reconcile historical within-study deltas, never pool across task types."""
import json,sys
from pathlib import Path
def compare(x):
    rates=x['rates_units_per_token'];rows=[]
    for s in x['studies']:
        base=s['metrics']['BASELINE']
        for arm,v in s['metrics'].items():
            if arm=='BASELINE':continue
            for obj in (base,v):assert sum(obj[k]*rates[k] for k in rates)==obj['estimate_units']
            delta={k:(v[k]-base[k])*rates[k] for k in rates}
            net=sum(delta.values());assert net==v['estimate_units']-base['estimate_units']
            hit=lambda a:a['hit']/(a['hit']+a['miss'])
            rows.append(dict(round=s['round'],arm=arm,quality=s['quality'],delta_units=net,delta_components=delta,
                 largest_positive_component=max(delta,key=delta.get),estimated_cost_change_pct=100*net/base['estimate_units'],
                 cache_hit_change_percentage_points=100*(hit(v)-hit(base)),
                 total_token_change_pct=100*(sum(v[k]-base[k] for k in rates))/sum(base[k] for k in rates),
                 actual_invoice=None,causal_gain='NOT_PROVEN',optional_nav_calls=v.get('optional_nav_calls')))
    assert len(rows)==5
    return rows
if __name__=='__main__':print(json.dumps(compare(json.loads(Path(sys.argv[1]).read_text())),sort_keys=True,separators=(',',':')))
