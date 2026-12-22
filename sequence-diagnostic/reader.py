"""Read-only recovery of the exact P175 encrypted synthetic audit.

No provider import, model key, rerun, or write to the old workflow/artifact.
The protected trigger belongs to this recovery only; audit AAD remains the
original run and commit. Separate runner is not independent admin custody.
"""
import hashlib,io,json,os,pathlib,re,stat,subprocess,sys,urllib.error,urllib.parse,urllib.request,zipfile
HERE=pathlib.Path(__file__).resolve().parent
REPO='eleancorleone-png/DistillFlow'
REF='refs/heads/experiment/df-g2-metered-pilot'
ORIGINAL_SHA='c999f54bb0c21e9651669e6b059ff1a64c2495a8'
ORIGINAL_RUN='51067992702'
EXPECTED_PARENT='dd5d56b6fb956d2ad19bde2bc6442a4e51b96e0b'
ARTIFACT_ID='17550078456'
ARTIFACT_SHA='d162e3c3cd472d061f236c3c3c8285ef682dfe2243df97b939c699adf9acd0cd'
ARTIFACT_SIZE=98117
FIXTURE_SHA='36b9a2bf999170af537a8977a3ca055d68a3bb7591cd9fa1b6623adbdff8dfd0'
PINS={
'grade.py':'2a6c41520993c5154dc404212572a45d60d3b1bfca0b1f48cec5fe6b231d06f8',
'oracle.py':'94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913',
'oracle_input.json':'c4e53cf8a8627224d25a9722a1d9e3d4462d2f71efac494f77da544f775cd51f',
'model_frames.json':FIXTURE_SHA,
'seal_seq.py':'da601d4eb02127f9c426a36f56bb828cd69488c8e7caf2b8790adec4f303cf7d',
'diagnose.py':'f8e762bfd0d928d69fdea3c063b49a8ed7920d67d1a470271b5e256e8064d79b',
}
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError('HOLD_READER')
def bounded(path,cap):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and 0<s.st_size<=cap)
        b=f.read(cap+1);need(len(b)==s.st_size==os.fstat(f.fileno()).st_size);return b
def metadata(e,event):
    need(e.get('RUNNER_ENVIRONMENT')=='github-hosted' and e.get('GITHUB_REPOSITORY')==REPO and e.get('GITHUB_REF')==REF)
    sha=e.get('GITHUB_SHA');need(type(sha) is str and re.fullmatch('[a-f0-9]{40}',sha) and sha==e.get('DF_G2_APPROVED_TRIGGER_SHA'))
    need(e.get('GITHUB_EVENT_NAME')=='push' and e.get('GITHUB_RUN_ATTEMPT')=='1' and type(event) is dict)
    need(event.get('ref')==REF and event.get('before')==EXPECTED_PARENT and event.get('after')==sha)
    need(all(event.get(k) is False for k in ('created','deleted','forced')))
    return sha
def gate():
    e=os.environ;need('DEEPSEEK_API_KEY' not in e and 'DF_G2_DEEPSEEK_API_KEY' not in e)
    root=HERE.parent
    need(HERE==root/'sequence-diagnostic')
    sha=metadata(e,json.loads(bounded(pathlib.Path(e['GITHUB_EVENT_PATH']),2*1024*1024)))
    need(subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True,check=True,timeout=10).stdout.strip()==sha)
    need(subprocess.run(['git','show','-s','--format=%P','HEAD'],cwd=root,capture_output=True,text=True,check=True,timeout=10).stdout.strip()==EXPECTED_PARENT)
    host=root/'sequence-pair/host'
    for name,pin in PINS.items():need(h(bounded(host/name,2*1024*1024))==pin)
    return host
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def retrieve(token):
    need(type(token) is str and 0<len(token)<=1024)
    url='https://api.github.com/repos/'+REPO+'/actions/artifacts/'+ARTIFACT_ID+'/zip'
    opener=urllib.request.build_opener(NoRedirect())
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'DF178-exact-artifact-reader'})
    try:
        with opener.open(req,timeout=30) as response:
            need(response.status==200);return response.read(ARTIFACT_SIZE+1)
    except urllib.error.HTTPError as e:
        need(e.code==302)
        location=e.headers.get('Location');need(type(location) is str)
        parsed=urllib.parse.urlsplit(location)
        need(parsed.scheme=='https' and bool(parsed.hostname) and parsed.username is None and parsed.password is None)
    # No Authorization header or token is supplied to the separate HTTPS hop.
    req=urllib.request.Request(location,headers={'User-Agent':'DF178-exact-artifact-reader'})
    with opener.open(req,timeout=30) as response:
        need(response.status==200);return response.read(ARTIFACT_SIZE+1)
def extract_zip(raw,expected_sha,expected_size):
    need(type(raw) is bytes and len(raw)==expected_size and h(raw)==expected_sha)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        items=z.infolist();need(len(items)==1 and items[0].filename=='audit.enc' and not items[0].is_dir() and 0<items[0].file_size<=2*1024*1024)
        return z.read(items[0])
def main():
    host=gate();mode=sys.argv[1]
    if mode=='gate':
        need('GH_TOKEN' not in os.environ and 'DF_G2_TRANSPORT_KEY' not in os.environ)
        print('DF178_READER_ONLY_ADMITTED');return
    temp=pathlib.Path(os.environ['RUNNER_TEMP'])
    if mode=='download':
        need('DF_G2_TRANSPORT_KEY' not in os.environ)
        raw=retrieve(os.environ.pop('GH_TOKEN'))
        cipher=extract_zip(raw,ARTIFACT_SHA,ARTIFACT_SIZE)
        p=temp/'df178-audit.enc'
        with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:need(f.write(cipher)==len(cipher))
        print('DF178_ORIGINAL_ARTIFACT_EXACT '+h(raw),flush=True)
        return
    need(mode=='grade' and 'GH_TOKEN' not in os.environ)
    sys.path.insert(0,str(host))
    from seal_seq import approved_profile,open_sealed,extract,key
    from diagnose import diagnose
    approved_profile()
    cipher=bounded(temp/'df178-audit.enc',2*1024*1024)
    dest=temp/'df178-recovered'
    extract(open_sealed(cipher,key(),ORIGINAL_SHA,FIXTURE_SHA,ORIGINAL_RUN),dest)
    occurrence=h((ORIGINAL_SHA+':'+ORIGINAL_RUN).encode())
    report=diagnose(dest,occurrence,20*100000000)
    need(report['original_quality_unchanged'] is True and len(report['phases'])==8)
    print('DF178_READER_DIAGNOSTICS '+json.dumps(report,sort_keys=True,separators=(',',':')),flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        print('DF178_READER_HOLD_NO_MODEL_RETRY',file=sys.stderr);sys.exit(2)
