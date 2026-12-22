"""Exact conditional cost break-even; never a causal or successful-quality claim."""
import json,sys
from pathlib import Path
FEATURES=('prompt_hit','prompt_miss','completion')
def ceild(n,d):return max(0,(n+d-1)//d)
def calculate(x):
    rates=x['rates_units_per_token'];lanes=x['lanes']
    assert set(rates)==set(FEATURES) and all(type(rates[k]) is int and rates[k]>0 for k in FEATURES)
    a,b=lanes['BASELINE'],lanes['TREATMENT']
    def estimate(lane):return sum(lane[k]*rates[k] for k in FEATURES)
    assert all(estimate(v)==v['peak_estimate_units'] and v['unknown']==0 for v in (a,b))
    d={k:b[k]-a[k] for k in FEATURES};terms={k:d[k]*rates[k] for k in FEATURES};delta=sum(terms.values())
    assert delta>0
    hit_savings=rates['prompt_miss']-rates['prompt_hit'];assert hit_savings>0
    output_rate=rates['completion']
    min_out=ceild(delta,output_rate);min_converted=ceild(delta,hit_savings)
    # x is a hypothetical conversion of one cache miss into one hit, not a
    # change in prompt length or claim that a provider will cache those tokens.
    frontier=[];last=None
    for converted in range(min(b['prompt_miss'],min_converted)+1):
        out=ceild(delta-converted*hit_savings,output_rate)
        if out<=b['completion'] and out!=last:
            frontier.append((converted,out));last=out
    assert all(x*hit_savings+y*output_rate>=delta and (x==0 or (x-1)*hit_savings+y*output_rate<delta) and (y==0 or x*hit_savings+(y-1)*output_rate<delta) for x,y in frontier)
    assert frontier[0]==(0,min_out) and frontier[-1]==(min_converted,0)
    pure_del={k:ceild(delta,rates[k]) for k in FEATURES}
    prompt_b=b['prompt_hit']+b['prompt_miss']
    return {'baseline_units':estimate(a),'treatment_units':estimate(b),'difference_units':delta,'token_delta':d,'difference_by_component_units':terms,'conditional_min_output_reduction':min_out,'conditional_min_miss_to_hit_conversion':min_converted,'conditional_min_delete_tokens_without_cache_change':pure_del,'treatment_observed_hit_rate':b['prompt_hit']/prompt_b,'conditional_break_even_hit_rate':(b['prompt_hit']+min_converted)/prompt_b,'frontier_count':len(frontier),'frontier_examples':[list(frontier[0]),list(frontier[len(frontier)//2]),list(frontier[-1])],'actual_billed_cny':None,'successful_quality':'NOT_PROVEN','causal_gain':'NOT_PROVEN'}
if __name__=='__main__':
    print(json.dumps(calculate(json.loads(Path(sys.argv[1]).read_text())),sort_keys=True,separators=(',',':')))
