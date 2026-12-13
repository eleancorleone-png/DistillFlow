"""Q04 personal-only metadata intake; no Windows API, path resolution or launch."""
import hashlib
import json
import re
import sys

BASE = '44d42bdb4715061fc2e6781b1be38fd371aca6a0'
SOURCES = [[".handoff/checkpoints/Q04-personal-KW-activation-preflight-R1-20261214.json","2f961da101a291754a1ea449a44843b2acc159dc","ba5c32bed60102180afc93aacd29137c16a3e4aa459a48ee2b1ca1546b94b6bf",2171],[".handoff/checkpoints/W07-Personal-Near-Formal-20261212/Q04-personal-commissioning-pending-R1.json","6f4c95a21af00fe240ee99270371af2501802108","14ce72f870d5ed0465099e34a6ce12dd99b451e3c243d75d380806dd91bc2363",1442]]
GATES = [["R1.current_registration","HOLD_CURRENT_GRANT_UNBOUND"],["R2.K_and_W_role_roster","HOLD_ACTIVE_CUSTODY_OR_OBSERVER_UNBOUND"],["R3.protected_parent_and_source_lease","HOLD_PROTECTED_PARENT_OR_EFFECTIVE_RIGHTS_UNBOUND"],["R4.private_receipt_sink_and_observer_reply","HOLD_PRIVATE_ARCHIVE_OR_OBSERVER_ROUTE_UNBOUND"]]
NULLS = ["issuer.principal_ref","issuer.enrollment_ref","issuer.trust_anchor_ref","issuer.grant_ref","issuer.revocation_head_ref","issuer.consume_receipt_ref","issuer.original_readback_ref","custody.principal_ref","custody.protected_parent_ref","custody.seal_authority_ref","observer.principal_ref","observer.receipt_ref","observer.lease_ref","observer.held_object_ref"]
VERSION = 'DF-Q04-PERSONAL-READONLY-IMPORT-R1'
SCOPE = 'Q04/NC05/H1:original_windows_metadata_only'
BIND = 'owner_scope_ref frozen_release_ref host_ref boot_ref attempt_ref registry_ref'.split()
PROOFS = (
    'registration issuer owner_scope_valid revocation_head valid_window prior_outcome_readback',
    'custodian observer executor role_provisioning actual_ordinary_distinct_identities observer_readonly',
    'protected_parent source_lease held_parent_identity unnamed_stream no_writer_or_alias effective_rights leaf_delete_denied parent_delete_child_denied',
    'private_sink independent_observer_reply durable_originals latest_head retained_after_exit recovery_readback',
)
LIMIT = 16384


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()


def require(condition):
    if not condition:
        raise ValueError('invalid')


def pin(s):
    return type(s) is str and re.fullmatch('[a-f0-9]{64}',s) is not None and s!='0'*64


def unique(items):
    d=dict(items)
    require(len(d)==len(items))
    return d


def contract():
    return dict(version=VERSION,scope=SCOPE,baseline=BASE,
                originals_path_git_sha1_sha256_bytes=SOURCES,
                legacy_disabled_empty_fields=NULLS, legacy_auto_fill=False,
                gate_order=[dict(gate=g,missing=h,evidence_refs=p.split())
                            for (g,h),p in zip(GATES,PROOFS)],
                binding_ref_fields=BIND,
                input_shape={'version':VERSION,'scope':SCOPE,'binding':'exact six named digest fields',
                             'checks':'gate names mapped to {binding_sha256, refs, status: claimed_current}; absent gates HOLD'},
                reference_rule='64 lowercase nonzero hex, never names, paths, handles, account aliases or live credentials',
                digest_rule='SHA256 canonical sorted compact ASCII JSON for binding; externally pinned SHA256 of exact packet bytes',
                trust_limit='references only, no live validation or authorization; no new evidence inferred from historical gaps')


def inspect(raw, expected=None):
    result=dict(version=VERSION,decision='HOLD', reason='INVALID_METADATA',missing=[],
                matched_gate_count=0,live_checks_verified=0,legacy_refs_unbound=len(NULLS),
                original_host='not_run', dispatch=False, retry=False, role_launch=False,
                authorized=False, acceptance=False, live_ports_bound=0, formal_acceptance=False)
    def stop(reason):
        return dict(result,reason=reason)
    try:
        require(type(raw) is bytes and 0<len(raw)<=LIMIT)
        packet=json.loads(raw.decode('ascii'),object_pairs_hook=unique)
        require(type(packet) is dict)
        if packet.get('schema')=='q04_commissioning_pending_r1':
            return stop('HOLD_DISABLED_14_UNBOUND' if sha(raw)==SOURCES[1][2] else 'HOLD_CHANGED_ORIGINAL')
        if packet.get('id')=='Q04-PERS-CUSTODY-ACTIVATION-INTAKE-R1':
            return stop('HOLD_LIVE_REGISTRY_NOT_BOUND' if sha(raw)==SOURCES[0][2] else 'HOLD_CHANGED_ORIGINAL')
        require(set(packet)=={'version','scope','binding','checks'})
        require(packet['version']==VERSION and packet['scope']==SCOPE)
        b=packet['binding']
        require(type(b) is dict and set(b)==set(BIND) and all(map(pin,b.values())))
        require(len(set(b.values()))==len(BIND))
        checks=packet['checks']
        require(type(checks) is dict and set(checks)<=set(g for g,_ in GATES))
        missing=[]
        for (gate,why),names in zip(GATES,PROOFS):
            if gate not in checks:
                missing.append(why)
                continue
            row=checks[gate]
            require(type(row) is dict and set(row)=={'binding_sha256','refs','status'} and row['status']=='claimed_current')
            require(row['binding_sha256']==sha(encode(b)))
            refs=row['refs']
            require(type(refs) is dict and set(refs)==set(names.split()) and all(map(pin,refs.values())))
            if gate==GATES[1][0]:
                actors={refs[k] for k in ('custodian','observer','executor')}
                require(len(actors)==3)
                if GATES[0][0] in checks:
                    require(checks[GATES[0][0]]['refs']['issuer'] not in actors)
        result['missing']=missing
        if missing:
            return stop(missing[0])
        if not pin(expected) or sha(raw)!=expected:
            return stop('HOLD_NO_EXACT_DETACHED_PIN')
        result['matched_gate_count']=4
        return stop('HOLD_REFERENCES_ONLY_NOT_AUTHENTICATED')
    except (ValueError,RecursionError,TypeError,KeyError,OverflowError):
        return stop('INVALID_METADATA')


if __name__=='__main__':
    if sys.argv[1:]==['--contract']:
        print(json.dumps(contract(),indent=2,sort_keys=True))
    else:
        result=inspect(sys.stdin.buffer.read(LIMIT+1),sys.argv[1] if len(sys.argv)==2 else None)
        print(json.dumps(result,sort_keys=True))
        raise SystemExit(79)
