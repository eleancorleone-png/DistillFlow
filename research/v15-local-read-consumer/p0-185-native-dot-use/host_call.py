"""Actual selected local call. The model supplies only the digest."""
import pathlib,sys,json,os
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tool_adapter import SelectedCalculation,c,h,parse,need
def main():
    need(len(sys.argv)==2)
    pin=sys.argv[1];state=(HERE/'selected-state.json').read_bytes()
    need(h(state)==pin)
    marker=HERE/'native-call-receipt.json'
    # Fresh occurrence only. Reserve before solving, no auto replay on interruption.
    with os.fdopen(os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:
        gate=SelectedCalculation(state_raw=state,state_sha256=pin)
        message=c({'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':'dot-native-calculation-1','type':'function','function':{'name':'calculate_plan','arguments':c({'state_sha256':pin}).decode()}}]}})
        r=gate.handle(message);result=parse(parse(r,4096)['content'].encode(),4096)
        need(result['execution_authorized'] is False)
        receipt=c(dict(scope='LOCAL_SYNTHETIC_FIXED_STATE_ONLY',state_sha256=pin,model_request_sha256=h(message),result_sha256=h(r),result=result,provider_calls=0,launches=1))
        need(f.write(receipt)==len(receipt));f.flush();os.fsync(f.fileno())
        print(receipt.decode().strip())
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,TypeError,KeyError,RecursionError):
        print('DF185_HOLD_NO_REPLAY',file=sys.stderr);sys.exit(2)
