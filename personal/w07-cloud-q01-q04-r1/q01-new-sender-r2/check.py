from pathlib import Path
import hashlib,yaml,subprocess,re,sys,tempfile,json
from uuid import uuid4
from hashlib import sha256
w=Path("workflow.yml").read_bytes()
data=yaml.safe_load(w)
assert data[True]=={'push':{'branches':['personal/w07-cloud-q01-q04-r1'],'paths':['.github/workflows/df-personal-q01-candidate-r2.yml']}}
script=data['jobs']['bounded-synthetic']['steps'][0]['run']
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for mark,name in [('contractSource','contracts.py'),('producer','producer.py')]:
        src=script.split("$"+mark+" = @'\n")[1].split("\n'@")[0]+"\n"
        (root/name).write_bytes(src.encode())
    sha=sha256((root/'contracts.py').read_bytes()).hexdigest()
    assert sha=='42f1d56ec7436effc4f62052362b2889389b5e240617273ab3b4306e09257153'
    session=uuid4().hex
    def run(att):
        return subprocess.run([sys.executable,'-I','-S','-B',str(root/'producer.py'),att],capture_output=True)
    for bad in ['',session.upper(),session+'0','0'*31+'.']:
        assert run(bad).returncode and not (root/'request.bin').exists()
    assert run(session).returncode==0
    raw=(root/'request.bin').read_bytes()
    body=re.search(r"\$body = \$ascii.GetBytes\('(.*)'\)",script)[1].encode()
    assert len(body)==165 and sha256(body).hexdigest()=='31c3a340943e691fdcd1cb26bb5af42a5474d7123ff601f7ac594f6ed5ad7265'
    assert raw==b'DFQ01R2:'+session.encode()+b':'+sha256(body).hexdigest().encode()+b':'+body
    assert run(session).returncode and (root/'request.bin').read_bytes()==raw
    print(json.dumps(dict(task='DF-PERSONAL-Q01-CANDIDATE-R2',workflow_sha256=sha256(w).hexdigest(),contract_sha256=sha,body_sha256=sha256(body).hexdigest(),body_bytes=len(body),frame_bytes=len(raw),trace=session,frame_sha256=sha256(raw).hexdigest(),linux_producer_actual=True,rejected_attempt_shapes=4,producer_overwrite_denied=True,windows_transport='not_run_by_author',wire_writes_in_offline_check=0,historical_candidate=False,personal_acceptance=False,formal_acceptance=False),sort_keys=True))
