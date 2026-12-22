import pathlib,sys,os
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tool_adapter import SelectedCalculation,c,h,parse,need
CALL_ID='dot-native-calculation-p186-1'
def main():
    need(len(sys.argv)==2);pin=sys.argv[1];state=(HERE/'new-state.json').read_bytes()
    need(h(state)==pin)
    with os.fdopen(os.open(HERE/'new-receipt.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:
        gate=SelectedCalculation(state_raw=state,state_sha256=pin)
        request=c({'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':CALL_ID,'type':'function','function':{'name':'calculate_plan','arguments':c({'state_sha256':pin}).decode()}}]}})
        out=gate.handle(request);r=parse(parse(out,4096)['content'].encode(),4096)
        need(r['execution_authorized'] is False)
        receipt=c(dict(scope='LOCAL_SYNTHETIC_FIXED_STATE_ONLY',state_sha256=pin,model_request_sha256=h(request),result_sha256=h(out),result=r,provider_calls=0,launches=1))
        need(f.write(receipt)==len(receipt));f.flush();os.fsync(f.fileno());print(receipt.decode().strip())
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,TypeError,KeyError):print('DF186_HOLD_NO_REPLAY',file=sys.stderr);sys.exit(2)
