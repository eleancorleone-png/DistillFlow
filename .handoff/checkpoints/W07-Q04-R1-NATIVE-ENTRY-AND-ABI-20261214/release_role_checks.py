"""Offline comparison of external release pins against supplied byte pairs."""
from hashlib import sha256
import re

def check(frozen, received):
    def out(reason):
        return dict(reason=reason, authority=False, run=False, qualified=False)
    roles={'controller','helper','observer'}
    pins={}
    seen=set()
    if any(type(x) is not list or len(x)!=3 for x in (frozen, received)):
        return out('COUNT')
    for p in frozen:
        if type(p) is not dict or type(p.get('role')) is not str or p['role'] not in roles:
            return out('PIN_ROLE')
        roles.remove(p['role'])
        pins[p['role']]=p
        if type(p.get('target')) is not str or not p['target'].strip() or p.get('kind')!='linked_image':
            return out('PIN_TARGET')
        for k in ('image','closure'):
            if type(p.get(k)) is not str or not re.fullmatch('[0-9a-f]{64}',p[k]) or p[k]=='0'*64:
                return out('DIGEST')
        if p['image'] in seen:
            return out('DUPLICATE_IMAGE')
        seen.add(p['image'])
    for r in received:
        if type(r) is not dict or type(r.get('role')) is not str:
            return out('ROLE')
        p=pins.pop(r['role'],None)
        if p is None:
            return out('ROLE')
        if r.get('target')!=p['target'] or r.get('kind')!=p['kind'] or type(r.get('link_exit')) is not int or r['link_exit']!=0:
            return out('NOT_LINKED')
        for k in ('image','closure'):
            a,b=r.get(k),r.get(k+'_readback')
            if type(a) is not bytes or type(b) is not bytes or not a or a!=b or sha256(a).hexdigest()!=p[k]:
                return out('BYTES_'+k)
    return out('MATCH_SUPPLIED_PINS_ONLY')
