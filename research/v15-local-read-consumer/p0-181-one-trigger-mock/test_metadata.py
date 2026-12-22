import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from chain import artifact_metadata,ARTIFACT_NAME
def need(x):
    if not x:raise AssertionError('TEST')
def main():
    digest='a'*64;sha='b'*40;aid='123';run='456';d={'id':123,'name':ARTIFACT_NAME,'expired':False,'digest':'sha256:'+digest,'size_in_bytes':42,'workflow_run':{'id':456,'head_sha':sha,'head_branch':'work/v15-one-approved-mock-p181'}}
    need(artifact_metadata(d,aid,digest,sha,run)==42)
    bad=[dict(d,expired=True),dict(d,id=999),dict(d,digest='sha256:'+'0'*64),dict(d,workflow_run=dict(d['workflow_run'],id=999)),dict(d,workflow_run=dict(d['workflow_run'],head_sha='c'*40)),dict(d,size_in_bytes=3000000)]
    for x in bad:
        try:artifact_metadata(x,aid,digest,sha,run)
        except ValueError:pass
        else:raise AssertionError('EXPECTED_DENIAL')
    print('DF181_METADATA_CONTROLS_PASS')
if __name__=='__main__':main()
