from copy import deepcopy
from hashlib import sha256
from release_role_checks import check

P=[]; R=[]
for role in ('controller','helper','observer'):
    a=role.encode(); c=b'deps:'+a; kw=dict(role=role,target=role+'.exe',kind='linked_image')
    P.append(dict(**kw,image=sha256(a).hexdigest(),closure=sha256(c).hexdigest()))
    R.append(dict(**kw,link_exit=0,image=a,image_readback=bytes(bytearray(a)),closure=c,closure_readback=bytes(bytearray(c))))
def t(p,r,reason):
    assert check(p,r)==dict(reason=reason,authority=False,run=False,qualified=False)
t(P,R[::-1],'MATCH_SUPPLIED_PINS_ONLY')
t(P,R[:2],'COUNT')
t(P,[R[0],R[0],R[2]],'ROLE')
t([P[0],P[0],P[2]],R,'PIN_ROLE')
p=deepcopy(P); p[1]['image']=p[0]['image']; t(p,R,'DUPLICATE_IMAGE')
for change,want in [({'target':'other.exe'},'NOT_LINKED'),({'kind':'object'},'NOT_LINKED'),({'link_exit':1120},'NOT_LINKED'),({'link_exit':False},'NOT_LINKED'),({'image_readback':None},'BYTES_image'),({'image_readback':b'x'},'BYTES_image'),({'closure':b'x','closure_readback':b'x'},'BYTES_closure'),({'closure_readback':b'x'},'BYTES_closure')]:
    r=deepcopy(R); r[0].update(change); t(P,r,want)
print('13/13 offline shape tests; no actual release checked')
