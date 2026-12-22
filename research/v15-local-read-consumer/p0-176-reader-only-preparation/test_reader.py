"""Synthetic artifact validation only. No network or key."""
import io,zipfile,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from reader import extract_zip,h,metadata,REPO,REF,ORIGINAL_SHA
def need(x):
    if not x:raise AssertionError('TEST')
def packed(extra=False):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        z.writestr('audit.enc',b'synthetic encrypted artifact')
        if extra:z.writestr('extra',b'no')
    return buf.getvalue()
def refuse(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('EXPECTED_DENIAL')
def main():
    raw=packed();need(extract_zip(raw,h(raw),len(raw))==b'synthetic encrypted artifact')
    refuse(lambda:extract_zip(raw,'0'*64,len(raw)))
    extra=packed(True);refuse(lambda:extract_zip(extra,h(extra),len(extra)))
    env=dict(RUNNER_ENVIRONMENT='github-hosted',GITHUB_REPOSITORY=REPO,GITHUB_REF=REF,GITHUB_SHA='a'*40,DF_G2_APPROVED_TRIGGER_SHA='a'*40,GITHUB_EVENT_NAME='push',GITHUB_RUN_ATTEMPT='1')
    event=dict(ref=REF,before=ORIGINAL_SHA,after='a'*40,created=False,deleted=False,forced=False)
    need(metadata(env,event)=='a'*40)
    refuse(lambda:metadata(env,dict(event,before='b'*40)))
    refuse(lambda:metadata(dict(env,DF_G2_APPROVED_TRIGGER_SHA='0'*40),event))
    print('DF176_SYNTHETIC_READER_CONTROLS_PASS no download, key or model')
if __name__=='__main__':main()
