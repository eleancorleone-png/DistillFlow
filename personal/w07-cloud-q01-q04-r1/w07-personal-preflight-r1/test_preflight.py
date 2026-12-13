"""Run with pinned inputs materialized at their paths under one repository root."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import preflight

src=Path(sys.argv[1]).resolve(strict=True)
defs=json.loads(Path(preflight.__file__).with_name("pins.json").read_bytes())
paths=[e['path'] for e in defs['files']]
count=0
def check(ok):
    global count
    assert ok
    count+=1
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/"repo"
    for p in paths:
        d=root/p
        d.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/p,d)
    baseline=preflight.report(root)
    check(baseline["all_archive_inputs_match"] and not baseline["dispatch_authorized"])
    check(not baseline["personal_acceptance"] and len(baseline["lanes"])==5)
    for e in defs['files']:
        p=root/e['path']; data=p.read_bytes()
        p.unlink()
        r=preflight.report(root)
        check(not r['all_archive_inputs_match'] and not r['dispatch_authorized'])
        p.write_bytes(data+b'\n')
        r=preflight.report(root)
        check(not r['all_archive_inputs_match'] and not r['release_authorized'])
        p.write_bytes(data)
    p=root/paths[0];data=p.read_bytes();p.unlink()
    outside=Path(tmp)/"outside";outside.write_bytes(data);p.symlink_to(outside)
    check(preflight.report(root)['lanes'][0]['checks'][0]['status']=='DISALLOWED_PATH')
    alt=Path(tmp)/'manifest.json';alt.write_bytes(Path(preflight.__file__).with_name('pins.json').read_bytes()+b' ')
    try:
        preflight.report(root,alt)
    except ValueError as e:
        check(str(e)=='manifest_digest')
    else: raise AssertionError('manifest tamper accepted')
print(json.dumps({'scope':'offline_archive_rehearsal','cases_passed':count,'input_count':len(paths),
                  'acceptance':False,'dispatch_authorized':False,'original_host_probed':False},indent=2,sort_keys=True))
