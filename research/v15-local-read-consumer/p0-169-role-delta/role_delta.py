"""Exact role delta for explicitly selected local synthetic version snapshots.

Base and target pins are supplied independently; neither is authorization.
No store access, external communication, automatic reread, or fallback.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import v16

SCHEMA='DF-P169-ROLE-DELTA/1'
CAP=196608


def checked_snapshot(raw):
    v16.require(type(raw) is bytes and 0<len(raw)<=CAP)
    x=v16.parse(raw);v16.require(v16.canonical(x)==raw)
    v16.keys(x,'status','project','version','manifest','roles')
    v16.require(x['status']=='READ')
    v16.hexstr(x['project'],64);v16.version(x['version']);v16.check_ref(x['manifest'])
    roles=x['roles']
    v16.require(type(roles) is dict and 1<=len(roles)<=3 and set(roles).issubset(v16.ROLES))
    for v in roles.values():v16.body_for(v)
    return x


def checked_pin(raw,pin):
    v16.hexstr(pin,64);v16.require(v16.digest(raw)==pin)


def build_delta(base_raw,target_raw,*,base_pin,target_pin):
    base=checked_snapshot(base_raw);target=checked_snapshot(target_raw)
    checked_pin(base_raw,base_pin);checked_pin(target_raw,target_pin)
    v16.require(base['project']==target['project'] and base['version']<target['version'] and set(base['roles'])==set(target['roles']))
    roles={}
    for name,claim in target['roles'].items():
        if claim==base['roles'][name]:
            roles[name]={'kind':'REUSE','ref':{'sha256':claim['sha256'],'size':claim['size']}}
        else:
            roles[name]={'kind':'REPLACE','role':claim}
    out=v16.canonical({'schema':SCHEMA,'project':target['project'],'base_version':base['version'],
                       'base_manifest':base['manifest'],'base_sha256':base_pin,
                       'target_version':target['version'],'target_manifest':target['manifest'],
                       'target_sha256':target_pin,'roles':roles})
    v16.require(len(out)<=CAP)
    return out


def apply_delta(base_raw,delta_raw,*,base_pin,target_pin):
    base=checked_snapshot(base_raw);checked_pin(base_raw,base_pin)
    v16.hexstr(target_pin,64)
    v16.require(type(delta_raw) is bytes and 0<len(delta_raw)<=CAP)
    d=v16.parse(delta_raw);v16.require(v16.canonical(d)==delta_raw)
    v16.keys(d,'schema','project','base_version','base_manifest','base_sha256',
             'target_version','target_manifest','target_sha256','roles')
    v16.require(d['schema']==SCHEMA and d['project']==base['project'] and d['base_sha256']==base_pin
                and d['target_sha256']==target_pin)
    v16.version(d['base_version']);v16.version(d['target_version']);v16.check_ref(d['base_manifest']);v16.check_ref(d['target_manifest'])
    v16.require(d['base_version']==base['version'] and d['base_manifest']==base['manifest'] and d['target_version']>base['version'])
    v16.require(type(d['roles']) is dict and set(d['roles'])==set(base['roles']))
    roles={}
    for name,change in d['roles'].items():
        v16.require(type(change) is dict)
        if change.get('kind')=='REUSE':
            v16.keys(change,'kind','ref');v16.check_ref(change['ref'])
            prior=base['roles'][name];v16.require(change['ref']=={'sha256':prior['sha256'],'size':prior['size']})
            roles[name]=prior
        elif change.get('kind')=='REPLACE':
            v16.keys(change,'kind','role');v16.body_for(change['role'])
            roles[name]=change['role']
        else:
            raise v16.Hold('INVALID_DELTA_KIND')
    out=v16.canonical(dict(status='READ',project=d['project'],version=d['target_version'],
                           manifest=d['target_manifest'],roles=roles))
    checked_snapshot(out);checked_pin(out,target_pin)
    return out
