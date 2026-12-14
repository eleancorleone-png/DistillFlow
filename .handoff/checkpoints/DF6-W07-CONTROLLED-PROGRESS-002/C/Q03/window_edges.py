"""Pure Q03 ordered window shape only; never controls sessions or authorizes anything.
QPC event marks use same-boot ticks, not ETW wall times, with a conservative
>1 tick separation between required edges. This may withhold close pairs.
The STOP return and RT consumer return may occur in either order.
No proof of time origin, role independence, object custody, full event coverage,
counter validity, loss, or authorization. Absence of required fields => HOLD.
"""
COMMON=('query_begin','query_done','target_first','target_last','stop_begin','stop_done')
FILE=('sealed','readback')
RT=('ready','consumer_return','close_begin','readback')
SCOPE=('host','boot','attempt','generation','lane','clock')
def check(pin,marks):
    def result(reason):
        return dict(reason=reason,scope='WINDOW_EDGES_ONLY',qualification=False,
                    loss='UNKNOWN',retry=False,admission=False)
    if type(pin)!=dict or set(pin)!=set(SCOPE) or any(
        type(v)!=str or not v or v.strip()!=v for v in pin.values()) or (
        pin['clock']!='QPC' or pin['lane'] not in ('FILE','RT')):
        return result('SCOPE')
    file=pin['lane']=='FILE'
    expected=set(COMMON+(FILE if file else RT))
    if type(marks)!=list or len(marks)!=len(expected):return result('COUNT')
    t={}
    for m in marks:
        if type(m)!=dict or set(m)!={'scope','name','qpc'} or m['scope']!=pin:
            return result('BINDING')
        k=m['name']; n=m['qpc']
        if type(k)!=str or k not in expected or k in t:return result('MARK')
        if type(n)!=int or not 0<n<2**63:return result('TICK')
        t[k]=n
    edges=list(zip(COMMON,COMMON[1:]))
    if file: edges += [('stop_done','sealed'),('sealed','readback')]
    else: edges += [('ready','target_first'),('stop_begin','consumer_return'),
                    ('consumer_return','close_begin'),('stop_done','close_begin'),
                    ('close_begin','readback')]
    for a,b in edges:
        if t[b]-t[a]<=1:return result('ORDER_OR_AMBIGUITY:'+a+':'+b)
    return result('EDGE_SHAPE_ONLY')
