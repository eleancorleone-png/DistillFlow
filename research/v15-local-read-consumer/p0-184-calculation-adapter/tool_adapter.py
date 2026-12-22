"""Synthetic one-shot host adapter for a model-shaped deterministic call.

No provider, arbitrary code, path, network or action. Output is only a
proposal; the host supplies state and independent pin out of band.
"""
import hashlib,pathlib,re,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
PIN='d216d8f1bd7f184267e0224aa88c516266cc5d25390daf2f009ca7280241451c'
if hashlib.sha256((HERE/'calculate_plan.py').read_bytes()).hexdigest()!=PIN:
    raise RuntimeError('HOLD_TOOL_SOURCE')
from calculate_plan import invoke,parse,c,h,hex64,need,TOOL

class SelectedCalculation:
    def __init__(self,*,state_raw,state_sha256):
        hex64(state_sha256)
        need(type(state_raw) is bytes and 0<len(state_raw)<=65536 and h(state_raw)==state_sha256)
        self._state=state_raw
        self._pin=state_sha256
        self._attempted=False

    def handle(self,message_raw):
        need(not self._attempted)
        x=parse(message_raw,8192)
        need(type(x) is dict and set(x)=={'finish_reason','message'} and x['finish_reason']=='tool_calls')
        m=x['message']
        need(type(m) is dict and set(m)=={'role','content','tool_calls'} and m['role']=='assistant'
             and (m['content'] is None or m['content']=='') and type(m['tool_calls']) is list and len(m['tool_calls'])==1)
        call=m['tool_calls'][0]
        need(type(call) is dict and set(call)=={'id','type','function'} and call['type']=='function'
             and type(call['id']) is str and re.fullmatch('[a-zA-Z0-9_-]{1,128}',call['id']) is not None)
        f=call['function'];need(type(f) is dict and set(f)=={'name','arguments'} and f['name']==TOOL['function']['name'] and type(f['arguments']) is str)
        args=f['arguments'].encode();q=parse(args,4096)
        need(type(q) is dict and set(q)=={'state_sha256'} and q['state_sha256']==self._pin and type(q['state_sha256']) is str)
        self._attempted=True
        out=invoke(args,trusted_state_raw=self._state,expected_state_sha256=self._pin)
        result=parse(out,4096);need(result['execution_authorized'] is False)
        return c(dict(role='tool',tool_call_id=call['id'],content=out.decode()))
