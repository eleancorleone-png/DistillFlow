from window_edges import check
from collections import Counter
import json
checked=Counter()
def case(lane,reason,change=lambda x:None):
    pin=dict(host='fixture',boot='b',attempt='a',generation='g',lane=lane,clock='QPC')
    fields=dict(query_begin=10,query_done=20,target_first=30,target_last=40,stop_begin=50,stop_done=60,readback=90)
    fields.update(dict(sealed=70) if lane=='FILE' else dict(ready=15,consumer_return=55,close_begin=80))
    marks={k:dict(scope=pin.copy(),name=k,qpc=v) for k,v in fields.items()}
    change(marks)
    r=check(pin,list(reversed(marks.values())))
    if r['reason']!=reason or r['loss']!='UNKNOWN' or any(r[k] for k in ('admission','retry','qualification')):
        raise AssertionError((lane,r,reason))
    checked[lane+':'+reason]+=1
def at(k,n):return lambda m:m[k].update(qpc=n)
for lane in ['FILE','RT']:
    case(lane,'EDGE_SHAPE_ONLY')
    case(lane,'COUNT',lambda m:m.pop('query_done'))
    case(lane,'MARK',lambda m:m['readback'].update(name='stop_begin'))
    case(lane,'MARK',lambda m:m['readback'].update(name='ready' if lane=='FILE' else 'sealed'))
    for k in ['generation','host','attempt','boot','clock','lane']:
        case(lane,'BINDING',lambda m:m['stop_done']['scope'].update({k:'other'}))
    for n in [True,0,-1,1<<63,30.0,'30']:case(lane,'TICK',at('target_first',n))
    for n in [19,20,21]:case(lane,'ORDER_OR_AMBIGUITY:query_done:target_first',at('target_first',n))
    case(lane,'ORDER_OR_AMBIGUITY:target_last:stop_begin',at('target_last',51))
    case(lane,'ORDER_OR_AMBIGUITY:stop_begin:stop_done',at('stop_done',51))
case('FILE','ORDER_OR_AMBIGUITY:stop_done:sealed',at('sealed',59))
case('FILE','ORDER_OR_AMBIGUITY:sealed:readback',at('readback',70))
case('RT','ORDER_OR_AMBIGUITY:ready:target_first',at('ready',29))
case('RT','ORDER_OR_AMBIGUITY:stop_begin:consumer_return',at('consumer_return',51))
case('RT','ORDER_OR_AMBIGUITY:consumer_return:close_begin',at('consumer_return',80))
case('RT','ORDER_OR_AMBIGUITY:stop_done:close_begin',at('close_begin',58))
case('RT','ORDER_OR_AMBIGUITY:close_begin:readback',at('readback',81))
case('RT','EDGE_SHAPE_ONLY',at('consumer_return',65))
print(json.dumps(dict(base='ea7b4313f63c10da4b22c5c8ad33e543106fe675',profile='synthetic_edges_only',
  etw=False,original_host=False,prior_receipts_replayed=False,qualification=False,
  total=sum(checked.values()),results=checked),sort_keys=True,indent=2))
