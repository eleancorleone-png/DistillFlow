from pathlib import Path
import hashlib,json,platform,subprocess,sys,tempfile,yaml
sha=lambda b:hashlib.sha256(b).hexdigest()
src=Path('workflow.yml').read_bytes()
data=yaml.safe_load(src)
script=data['jobs']['bounded-synthetic']['steps'][0]['run']
assert data[True]=={'push':{'branches':['personal/w07-cloud-q01-q04-r1'],'paths':['.github/workflows/df-personal-q01-joined-r3.yml']}}
with tempfile.TemporaryDirectory() as wd:
    root=Path(wd)
    for var,filename in [('contractSource','contracts.py'),('producer','producer.py'),('journalSource','journal.py'),('bridgeSource','bridge.py')]:
        raw=script.split("$"+var+" = @'\n")[1].split("\n'@")[0]+"\n"
        (root/filename).write_bytes(raw.encode())
    assert sha((root/'journal.py').read_bytes())=='eddd7c334a2b3b7dc884598a204280286b8ddbd361bb75dd540e83df5e9319fa'
    assert sha((root/'producer.py').read_bytes())=='576bc59cc1aa94a72b57c0d2de8c9556fdaca8ebfa1062febb98af35ec0a9eb8'
    (root/'ledger').mkdir()
    def run(*args,fail=False,program='bridge.py'):
        p=subprocess.run([sys.executable,'-I','-S','-B',str(root/program),*args],capture_output=True,timeout=5)
        if fail:
            assert p.returncode and b"Hold: " in p.stderr, p.stderr
        elif p.returncode:
            raise RuntimeError(p.stderr)
        return p.stdout.decode().strip()
    nonce=run('init')
    run(nonce,program='producer.py')
    frame=(root/'request.bin').read_bytes()
    assert len(frame)==271
    pin=sha(b"isolated-linux-standin")
    assert run('claim',nonce,pin)=='GRANT:'+nonce
    assert run('blocked',nonce,pin)=='CLAIMED:DENIED:'+nonce
    run('claim',nonce,pin,fail=True)
    run('blocked',nonce,'0'*64,fail=True)
    ack=b'DFQ01R2-ACK:'+sha(frame).encode()
    for user in ('tx','rx'):
        peer=root/user
        peer.mkdir()
        (peer/'frame.bin').write_bytes(frame)
        (peer/'ack.bin').write_bytes(ack)
        (peer/'eof').write_text(nonce,encoding='ascii')
    (root/'tx'/'eof').write_text('foreign')
    run('record',nonce,pin,fail=True)
    (root/'tx'/'eof').write_text(nonce)
    (root/'rx'/'ack.bin').write_bytes(ack+b'\n')
    run('record',nonce,pin,fail=True)
    (root/'rx'/'ack.bin').write_bytes(ack)
    assert run('record',nonce,pin)=='RECORDED:'+nonce
    assert run('verify',nonce,pin)=='ACKED:DENIED:'+nonce
    run('claim',nonce,pin,fail=True)
    print(json.dumps(dict(task='DF-PERSONAL-Q01-JOINED-R3', mode='offline_bridge_only', platform=platform.system(), workflow_sha256=sha(src), negatives=['duplicate_claim','wrong_peer_binding','wrong_eof','modified_ack','duplicate_terminal_claim'], stages=['init','producer','claim','blocked','record','verify'], network_sends=0,native_windows='not_run_here',passed=True,acceptance=False),indent=2))
