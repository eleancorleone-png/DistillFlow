"""Finite, non-disclosing diagnostic categories for frozen synthetic task.

Never changes original grade, answer, or meter. Raw strings stay in reader.
"""
import json,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from grade import grade,bounded,parse,need,h,PINS
def classify(text,state,want):
    if type(text) is not str:return 'NOT_TEXT'
    try:a=parse(text.encode('utf-8'))
    except (ValueError,TypeError,UnicodeError,RecursionError):
        return 'MARKDOWN_FENCED_NOT_STRICT_JSON' if text.strip().startswith('```') else 'INVALID_STRICT_JSON'
    if type(a) is not dict:return 'NOT_OBJECT'
    if set(a)!=set(want):return 'FIELD_SET_MISMATCH'
    s=a['selected']
    if type(s) is not list or any(type(k) is not str for k in s) or type(a['cost']) is not int or type(a['value']) is not int:return 'FIELD_TYPE_MISMATCH'
    if len(set(s))!=len(s):return 'DUPLICATE_ID'
    if sorted(s)!=s:return 'ORDER_MISMATCH'
    tasks={x['id']:x for x in state['evidence']['tasks']};p=state['policy'];d=state['decision'];selected=set(s)
    if not selected.issubset(tasks):return 'UNKNOWN_ID'
    done=set(d['done']);blocked=set(d['blocked'])|set(p['forbidden'])|done
    if selected&blocked:return 'BLOCKED_DONE_OR_FORBIDDEN'
    if any(not set(tasks[k]['requires']).issubset(selected|done) for k in selected):return 'PREREQUISITE_MISSING'
    if any(set(tasks[k]['conflicts'])&selected for k in selected):return 'CONFLICT'
    if len(selected&{'04','05'})!=1:return 'ROUTE_CARDINALITY'
    cost=sum(tasks[k]['cost'] for k in selected);value=sum(tasks[k]['value'] for k in selected)
    if cost>d['budget']:return 'BUDGET_EXCEEDED'
    if len(s)>p['max_actions']:return 'ACTION_CAP_EXCEEDED'
    if (a['cost'],a['value'])!=(cost,value):return 'REPORTED_TOTAL_MISMATCH'
    if value!=want['value']:
        need(value<want['value']);return 'SUBOPTIMAL_VALUE'
    if cost!=want['cost']:
        need(cost>want['cost']);return 'NONMINIMAL_TIE_COST'
    if s!=want['selected']:return 'LEXICOGRAPHIC_TIE'
    need(a==want);return 'PASS'

def diagnose(root,occurrence,cap):
    # Existing immutable grade first establishes exact request/response and ledger
    # binding. No extra provider request; no report of raw content.
    report=grade(root,occurrence,cap)
    for n,pin in PINS.items():need(h((HERE/n).read_bytes())==pin)
    from oracle import solve
    states=parse((HERE/'oracle_input.json').read_bytes())
    answers=[{k:v for k,v in solve(s).items() if k in ('selected','cost','value')} for s in states]
    # Fixed phase/arm admission order; reconcile grade status with diagnostic.
    schedule=[(lane,n) for n in range(1,5) for lane in (('BASELINE','TREATMENT') if n%2 else ('TREATMENT','BASELINE'))]
    out=[]
    for ident,(lane,n) in enumerate(schedule[:report['attempts']],1):
        matches=[p for p in report['lanes'][lane]['phases'] if p['phase']==n];need(len(matches)==1);p=matches[0]
        if p['status'] in ('UNKNOWN','TRUNCATED'):
            out.append({'lane':lane,'phase':n,'quality':p['status'],'reason':p['status']});continue
        raw=bounded(pathlib.Path(root)/f'{ident:02d}-response.json');need(h(raw)==p['response_sha256'])
        text=parse(raw)['choices'][0]['message']['content']
        label=classify(text,states[n-1],answers[n-1])
        need((label=='PASS')==(p['status']=='PASS'))
        out.append({'lane':lane,'phase':n,'quality':p['status'],'reason':label})
    return {'schema':'DF-P177-QUALITY-DIAGNOSTICS/1','scope':'INTERNAL_SYNTHETIC_AUDIT_CONSISTENCY_ONLY','original_quality_unchanged':True,'phases':out,'raw_answers_disclosed':False}
