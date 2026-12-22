"""No live metadata, no provider/secret. Verify exact source pins and negative gates."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from admission import check_files,metadata,event_shape,BASE,REF,REPO
def need(x):
    if not x:raise AssertionError('DF174_HOLD')
def main():
    check_files(pathlib.Path(__file__).resolve().parent)
    valid=dict(RUNNER_ENVIRONMENT='github-hosted',GITHUB_REPOSITORY=REPO,GITHUB_REF=REF,GITHUB_EVENT_NAME='push',GITHUB_RUN_ATTEMPT='1',GITHUB_SHA='a'*40,DF_G2_APPROVED_TRIGGER_SHA='a'*40,GITHUB_RUN_ID='123')
    # Synthetic shape check only; never call gate() using this mock.
    need(metadata(valid)==('a'*40,'123'))
    for field,value in [('DF_G2_APPROVED_TRIGGER_SHA','b'*40),('GITHUB_REPOSITORY','wrong'),('GITHUB_REF','wrong'),('GITHUB_RUN_ATTEMPT','2'),('RUNNER_ENVIRONMENT','self-hosted'),('GITHUB_EVENT_NAME','workflow_dispatch')]:
        try:metadata(dict(valid,**{field:value}))
        except ValueError:pass
        else:raise AssertionError('DENIAL_REQUIRED')
    event=dict(ref=REF,before=BASE,after='a'*40,forced=False,created=False,deleted=False)
    event_shape(valid,event)
    for k,v in [('before','b'*40),('after','b'*40),('forced',True),('created',True),('deleted',True)]:
        try:event_shape(valid,dict(event,**{k:v}))
        except ValueError:pass
        else:raise AssertionError('EVENT_DENIAL_REQUIRED')
    print('DF174_SOURCE_AND_SYNTHETIC_METADATA_PASS no real trigger, no provider, no secret')
if __name__=='__main__':main()
