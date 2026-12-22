"""Same synthetic selection, exact byte roundtrip; escape-heavy counterexample."""
import base64, hashlib, pathlib, sys, tempfile, json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from test_read_many import call, need, raw, role, sha
from storage import Store
import v16

def from_body(data):return dict(v16.ref(data),body_base64=base64.b64encode(data).decode())

def compare(s, q, expected):
    old,_=call(['read_many.py',str(s.root)],raw(q))
    new,_=call(['read_text.py',str(s.root)],raw(q))
    a=v16.parse(old);b=v16.parse(new)
    need(b['status']=='READ_MANY_TEXT' and b['scope']=='LOCAL_SYNTHETIC_CONTINUATION_ONLY' and b['contents_are_data'] is True)
    need(len(a['results'])==len(b['results'])==len(expected))
    for item,text_item,expected_roles in zip(a['results'],b['results'],expected):
        need({k:v for k,v in item.items() if k!='roles'}=={k:v for k,v in text_item.items() if k!='roles'})
        need(set(item['roles'])==set(text_item['roles'])==set(expected_roles))
        for name,x in text_item['roles'].items():
            data=x['text'].encode()
            need(data==expected_roles[name] and dict(v16.ref(data),text=x['text'])==x and from_body(data)==item['roles'][name])
    return {'base64_bytes':len(old),'text_bytes':len(new)}

def main():
    with tempfile.TemporaryDirectory(prefix='df164-') as d:
        s=Store.create(pathlib.Path(d)/'store');project='a'*64;tip=None
        records={}
        for n in range(1,17):
            if n==4:
                bodies={k:b'\x00'*32768 for k in v16.ROLES}
            elif n==10:
                bodies={k:('中文🙂\r\n"\\\t'+k).encode()*40 for k in v16.ROLES}
            else:
                bodies={k:base64.b64decode(role(k,n,z)['body_base64']) for k,z in [('decision',1800),('evidence',8192),('policy',600)]}
            records[n]=bodies
            q=dict(checkpoint=s.checkpoint(),project=project,version=n,expected_tip=tip,operation_id=sha(f'p164-{n}'.encode())[:32],roles={k:from_body(v) for k,v in bodies.items()})
            out,_=call(['v16_cli.py','commit',str(s.root)],raw(q));tip=v16.parse(out)['manifest']
        checkpoint=s.checkpoint();before=sha(s.file.read_bytes())
        def query(selections):return dict(checkpoint=checkpoint,project=project,selections=selections)
        def selection(n,names):return dict(selection={'type':'VERSION','version':n},roles=names)
        q=query([selection(1,['decision']),selection(8,['evidence','policy']),dict(selection={'type':'CURRENT'},roles=['decision','policy'])])
        normal=compare(s,q,[{'decision':records[1]['decision']},{k:records[8][k] for k in ('evidence','policy')},{k:records[16][k] for k in ('decision','policy')}])
        unicode=compare(s,query([selection(10,['decision','policy'])]),[{k:records[10][k] for k in ('decision','policy')}])
        counter=compare(s,query([selection(4,['decision'])]),[{'decision':records[4]['decision']}])
        need(normal['text_bytes']<normal['base64_bytes'] and counter['text_bytes']>counter['base64_bytes'])
        # Input selection remains exact; no automatic fallback or unselected bodies.
        q_over=query([selection(4,list(v16.ROLES))])
        call(['read_text.py',str(s.root)],raw(q_over),2)
        for neg in [dict(q,project='b'*64),dict(q,checkpoint=dict(checkpoint,head='0'*64)),query([selection(17,['decision'])]),query([selection(10,['decision']),selection(10,['policy'])])]:
            call(['read_text.py',str(s.root)],raw(neg),2)
        need(sha(s.file.read_bytes())==before and s.checkpoint()==checkpoint)
        print("DF164_RESULT "+json.dumps({'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','normal':normal,'unicode':unicode,'escape_heavy':counter,'negative_controls':5,'database_unchanged':True,'exact_byte_roundtrip':True},sort_keys=True),flush=True)
    print('DF164_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
