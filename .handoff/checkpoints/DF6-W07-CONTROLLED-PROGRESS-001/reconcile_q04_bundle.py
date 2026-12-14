"""Reconcile an existing private AEM bundle with published Q04 evidence; no runtime action."""
import hashlib
import json
import pathlib
import sys
import zipfile
import private_receipt_bundle as prb
import receipt_capture as cap
import receipt_snapshot as snap

def digest(b):
    return hashlib.sha256(b).hexdigest()

def need(ok, name):
    if not ok:
        raise ValueError(name)

def main(root, expected_archive):
    archive=root/'Q04-R1-Native-Entry-and-ABI.zip'
    need(digest(archive.read_bytes())==expected_archive,'external archive pin')
    published=json.loads((root/'q04-evidence.json').read_bytes())
    pnf=json.loads((root/'q04-pnf.json').read_bytes())
    policy=pnf['policy']
    need(policy['permit_native'] is False and policy['permit_dispatch'] is False
         and policy['acceptance'] is False and policy['prior_scope_resolution_ref'] is None,'no authority elevation')
    for field, count in (('P',16),('N',11),('F',6)):
        need(len(pnf[field])==count and len({row['id'] for row in pnf[field]})==count,field+' mapping count')
    need(all(x['evidence_ref'] is None for x in pnf['P']+pnf['N']),'registry/readiness remain pending')
    f05=next(row for row in pnf['F'] if row['id']=='F05')
    need(f05['receipt_refs']==[None]*8,'Candidate receipt classification')
    with zipfile.ZipFile(archive) as z:
        need(len(z.namelist())==len(set(z.namelist())) and z.testzip() is None,'zip inventory')
        receipt=json.loads(z.read('archive-result.json'))
        pins=json.loads(z.read('batch-pins.json'))['entries']
        image=z.read('AEM-private-backup.json')
    snapshot=receipt['checkpoint']
    restore_input=root/'verify-restore-input.json'
    with restore_input.open('xb') as f:
        f.write(image)
    fresh=prb.restore(restore_input,root/'verify-fresh-store',
                      expected_sha256=receipt['backup']['sha256'],latest=snapshot)
    need(snap.verify(fresh,latest=snapshot)==snapshot,'fresh checkpoint')
    need(len(pins)==len(receipt['items'])==8,'bundle item count')
    retained={}
    for item in receipt['items']:
        grant=tuple(item[field] for field in ('project','task','source','stream_id'))
        meta={k:item[k] for k in ('project','task','source','stream_id','event_id','part_id','kind')}
        _,raw=cap.readback(fresh,meta,trusted_grant=grant)
        need(len(raw)==item['size'] and digest(raw)==item['sha256'],'restored member identity')
        need(item['event_id'] not in retained,'duplicate receipt event')
        retained[item['event_id']]=digest(raw)
    need(retained=={r['event']:r['sha256'] for r in pins},'all manifest pins exact')
    expected={
     'controller_transport_entry_r1.obj':published['native_objects']['controller']['sha256'],
     'executor_entry_r2.obj':published['native_objects']['executor']['sha256'],
     'controller_transport_entry_r1.c':published['native_objects']['controller']['source_sha256'],
     'executor_entry_r2.c':published['native_objects']['executor']['source_sha256'],
     'q04_b02_abi.c':published['native_pins']['b02_source']}
    need(all(retained.get(k)==v for k,v in expected.items()),'public/private cross-binding')
    return dict(restore_readback=len(retained),public_private_cross_bindings=len(expected),
                pnf_pending_rows=[16,11,6],candidate_reference_slots_unfilled=8,
                authority=False,runtime=False,acceptance=False)

if __name__=='__main__':
    print(json.dumps(main(pathlib.Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
