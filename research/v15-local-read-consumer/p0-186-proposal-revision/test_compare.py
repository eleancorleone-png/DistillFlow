"""Scoped fixed-version comparison and synthetic mutation denials."""
import pathlib,sys,copy,json
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from compare_revision import compare,c,h,parse,need,NEW_CALL
OLD=pathlib.Path('/workspace/shared/df-p185-dot-use')
a=(OLD/'selected-state.json').read_bytes();x=(OLD/'native-call-receipt.json').read_bytes()
b=(HERE/'new-state.json').read_bytes();y=(HERE/'new-receipt.json').read_bytes()
pins=dict(old_state_pin='cc94b5144268f45b7330932407c99529a5c44a8713cbb0c23bb90ed2fe5d52c8',
          old_receipt_pin='4145da1219c9fc5699eeb36a194c7064c64e800f2e0516ae2bb92e6d17b94091',
          new_state_pin='ff7ac4a33fefa5e4fd3079e91a4efb9889179aff68dcd260465a4d6504e932de',
          new_receipt_pin='2cbb60eba44582f3f0176663d84e601122d6215066af6c8d23dc57f5927b8277')
def refuse(f):
    try:f()
    except (ValueError,TypeError,KeyError,RecursionError):return
    raise AssertionError('EXPECTED_DENIAL')
def main():
    result=parse(compare(a,x,b,y,**pins),4096)
    need(result['added_ids']==['14'] and result['removed_ids']==['12'] and result['cost_change']==-1 and result['value_change']==-3 and result['execution_authorized'] is False)
    refuse(lambda:compare(a,y,b,x,**pins))
    refuse(lambda:compare(a,x,b,x,**pins))
    refuse(lambda:compare(a,x,a,y,**pins))
    z=parse(y,65536);z['result']['value']+=1;fake=c(z)
    refuse(lambda:compare(a,x,b,fake,**pins))
    # Even with a fresh outer receipt pin, an unbound changed result is rejected.
    refuse(lambda:compare(a,x,b,fake,**dict(pins,new_receipt_pin=h(fake))))
    # Synthetic mutation only: alter unrelated policy while consistently re-hashing the
    # locally structured envelopes; exact allowed state diff must still deny.
    altered=parse(b,65536);altered['policy']['max_actions']=9;bad_state=c(altered);bad_pin=h(bad_state)
    z=parse(y,65536);z['state_sha256']=bad_pin;z['result']['state_sha256']=bad_pin
    req=c({'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':NEW_CALL,'type':'function','function':{'name':'calculate_plan','arguments':c({'state_sha256':bad_pin}).decode()}}]}})
    z['model_request_sha256']=h(req);z['result_sha256']=h(c(dict(role='tool',tool_call_id=NEW_CALL,content=c(z['result']).decode())))
    bad_receipt=c(z)
    refuse(lambda:compare(a,x,bad_state,bad_receipt,**dict(pins,new_state_pin=bad_pin,new_receipt_pin=h(bad_receipt))))
    need(h((OLD/'selected-state.json').read_bytes())==pins['old_state_pin'] and h((OLD/'native-call-receipt.json').read_bytes())==pins['old_receipt_pin'])
    print('DF186_RESULT '+json.dumps({'scope':'LOCAL_SYNTHETIC_FIXED_STATE_ONLY','comparison':result,'negative_controls':6,'original_preserved':True,'old_call_replayed':False,'actual_new_provider_calls':0},sort_keys=True),flush=True)
if __name__=='__main__':main()
