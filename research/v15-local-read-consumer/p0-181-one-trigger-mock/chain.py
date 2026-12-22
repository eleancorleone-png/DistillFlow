"""Hosted synthetic mock only; public test key, no paid provider credential."""
import hashlib,io,json,os,pathlib,re,sys,urllib.error,urllib.parse,urllib.request,zipfile
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
REPO='eleancorleone-png/DistillFlow'
BRANCH='refs/heads/work/v15-one-approved-mock-p181'
ARTIFACT_NAME='df181-mock-audit'
FIXTURE_PIN='36b9a2bf999170af537a8977a3ca055d68a3bb7591cd9fa1b6623adbdff8dfd0'
# This standard, public dummy key makes no confidentiality claim.
MOCK_KEY=hashlib.sha256(b'DF181 public mock key, never a credential').digest()
CAP=2000000
def need(ok):
    if not ok:raise ValueError('HOLD_MOCK_CHAIN')
def h(b):return hashlib.sha256(b).hexdigest()
def gate(e):
    need(e.get('RUNNER_ENVIRONMENT')=='github-hosted' and e.get('GITHUB_REPOSITORY')==REPO and e.get('GITHUB_REF')==BRANCH and e.get('GITHUB_RUN_ATTEMPT')=='1')
    need(all(k not in e for k in ('DEEPSEEK_API_KEY','DF_G2_DEEPSEEK_API_KEY','DF_G2_TRANSPORT_KEY','DF_G2_TRANSFER_KEY')))
    sha=e['GITHUB_SHA'];rid=e['GITHUB_RUN_ID']
    need(re.fullmatch('[a-f0-9]{40}',sha) and re.fullmatch('[0-9]+',rid));return sha,rid
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
def artifact_metadata(data,artifact_id,digest,sha,run):
    need(type(data) is dict and data.get('id')==int(artifact_id) and data.get('name')==ARTIFACT_NAME and data.get('expired') is False)
    need(data.get('digest')=='sha256:'+digest)
    wr=data['workflow_run'];need(wr.get('id')==int(run) and wr.get('head_sha')==sha and wr.get('head_branch')=='work/v15-one-approved-mock-p181')
    size=data['size_in_bytes'];need(type(size) is int and 0<size<=CAP);return size
def api_download(artifact_id,digest,sha,run,token):
    need(re.fullmatch('[0-9]+',artifact_id) and re.fullmatch('[a-f0-9]{64}',digest))
    root='https://api.github.com/repos/'+REPO+'/actions/artifacts/'+artifact_id
    opener=urllib.request.build_opener(NoRedirect())
    headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'DF181-mock-chain'}
    with opener.open(urllib.request.Request(root,headers=headers),timeout=30) as r:
        need(r.status==200);raw=r.read(65537);need(len(raw)<=65536)
    size=artifact_metadata(json.loads(raw),artifact_id,digest,sha,run)
    try:
        with opener.open(urllib.request.Request(root+'/zip',headers=headers),timeout=30) as r:
            need(r.status==200);data=r.read(size+1)
    except urllib.error.HTTPError as exc:
        need(exc.code==302);location=exc.headers.get('Location')
        need(type(location) is str)
        u=urllib.parse.urlsplit(location);need(u.scheme=='https' and bool(u.hostname) and u.username is None and u.password is None)
        # Separate GET without the repository token.
        with opener.open(urllib.request.Request(location,headers={'User-Agent':'DF181-mock-chain'}),timeout=30) as r:
            need(r.status==200);data=r.read(size+1)
    need(len(data)==size and h(data)==digest)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        items=z.infolist()
        need(len(items)==1 and items[0].filename=='audit.enc' and 0<items[0].file_size<=CAP);return z.read(items[0])
def main():
    sha,runid=gate(os.environ);mode=sys.argv[1];root=pathlib.Path(os.environ['RUNNER_TEMP'])
    from seal_seq import seal,assemble,open_sealed,extract,approved_profile
    approved_profile()
    occurrence=h((sha+':'+runid).encode())
    if mode=='write-mock':
        need('GH_TOKEN' not in os.environ)
        from pair_runner import run,ledger_mod
        from test_preflight import Mock,fixture
        need(h(fixture)==FIXTURE_PIN)
        audit=root/'df181-writer';r=run(audit,fixture,Mock(bad=1),cap_units=20*ledger_mod.U,occurrence=occurrence)
        need(r['terminal']=='COMPLETE_ALL_EIGHT_UNGRADED' and len(r['observations'])==8)
        dest=root/'df181-encrypted';dest.mkdir(mode=0o700)
        cipher=seal(assemble(audit),MOCK_KEY,sha,FIXTURE_PIN,runid)
        with (dest/'audit.enc').open('xb') as f:need(f.write(cipher)==len(cipher))
        print('DF181_MOCK_WRITER_PASS',flush=True);return
    need(mode=='read-mock')
    aid=os.environ['DF181_ARTIFACT_ID'];digest=os.environ['DF181_ARTIFACT_DIGEST']
    cipher=api_download(aid,digest,sha,runid,os.environ.pop('GH_TOKEN'))
    dest=root/'df181-recovered'
    extract(open_sealed(cipher,MOCK_KEY,sha,FIXTURE_PIN,runid),dest)
    from combined_summary import combine
    summary=combine(dest,occurrence,20*100000000)
    need(summary['grade']['attempts']==8 and not summary['grade']['both_quality_pass'] and summary['diagnostics']['phases'][0]['reason']=='INVALID_STRICT_JSON')
    print('DF181_MOCK_READER_PASS '+json.dumps({'artifact_id':aid,'digest':digest,'run':runid,'head':sha,'combined_grade_and_diagnostic':True,'expected_mock_failure':True,'model_calls':0,'owner_variable_changes':0,'public_dummy_key_only':True},sort_keys=True),flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        print('DF181_MOCK_CHAIN_HOLD',file=sys.stderr);sys.exit(2)
