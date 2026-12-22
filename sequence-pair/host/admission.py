"""Inert local admission preparation; no provider, no key access."""
import hashlib,json,os,pathlib,re,stat,subprocess
HERE=pathlib.Path(__file__).resolve().parent
BASE='beb8c39883e7f165cb7d69fd6af101f476dfc6fc'
REPO='eleancorleone-png/DistillFlow'
REF='refs/heads/experiment/df-g2-metered-pilot'
PINS={
'pair_runner.py':'f9d30002a18d9708667f1fa30bfaeef713ffe9755780c6d772404ff6952e0e52',
'rolling_ledger.py':'e8f49aed164d210eeaa4d2000b133bc8502d37d8d10a56096e8e434557e9350a',
'grade.py':'2a6c41520993c5154dc404212572a45d60d3b1bfca0b1f48cec5fe6b231d06f8',
'oracle.py':'94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913',
'oracle_input.json':'c4e53cf8a8627224d25a9722a1d9e3d4462d2f71efac494f77da544f775cd51f',
'model_frames.json':'36b9a2bf999170af537a8977a3ca055d68a3bb7591cd9fa1b6623adbdff8dfd0',
'provider.py':'690dcaf961f8001ba5c0dde5d6e61f1f46716126c663974bcef731f76b137671',
}
def need(ok):
    if not ok:raise ValueError('HOLD_ADMISSION')
def h(b):return hashlib.sha256(b).hexdigest()
def check_files(directory):
    directory=pathlib.Path(directory)
    for n,pin in PINS.items():
        p=directory/n;s=p.lstat()
        need(stat.S_ISREG(s.st_mode) and 0<s.st_size<=300000 and h(p.read_bytes())==pin)
def metadata(e):
    need(e.get('RUNNER_ENVIRONMENT')=='github-hosted' and e.get('GITHUB_REPOSITORY')==REPO and e.get('GITHUB_REF')==REF)
    need(e.get('GITHUB_EVENT_NAME')=='push' and e.get('GITHUB_RUN_ATTEMPT')=='1')
    sha=e.get('GITHUB_SHA');approved=e.get('DF_G2_APPROVED_TRIGGER_SHA');run=e.get('GITHUB_RUN_ID')
    need(type(sha) is str and re.fullmatch('[a-f0-9]{40}',sha) and sha==approved)
    need(type(run) is str and re.fullmatch('[0-9]{1,30}',run))
    return sha,run
def event_shape(e,event):
    sha,_=metadata(e)
    need(type(event) is dict and event.get('ref')==REF and event.get('before')==BASE and event.get('after')==sha)
    need(all(event.get(k) is False for k in ('forced','created','deleted')))

def gate(e,checkout,event):
    sha,run=metadata(e)
    event_shape(e,event)
    checkout=pathlib.Path(checkout).resolve()
    need(HERE==checkout/'sequence-pair'/'host')
    p=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True,check=True,cwd=checkout,timeout=10)
    need(p.stdout.strip()==sha)
    p=subprocess.run(['git','show','-s','--format=%P','HEAD'],capture_output=True,text=True,check=True,cwd=checkout,timeout=10)
    need(p.stdout.strip()==BASE)
    check_files(HERE)
    return h((sha+':'+run).encode())
