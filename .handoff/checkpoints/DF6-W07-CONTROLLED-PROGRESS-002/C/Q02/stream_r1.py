"""Q02 synthetic stream commitment only. No ETL parser, signatures, or I/O."""
import hashlib, struct, json

def commitment(ctx, records):
    if type(ctx) is not dict or set(ctx)!={'attempt','generation','original_sha256','intent_sha256'}:
        raise ValueError('context')
    def ident(k):
        v=ctx[k]
        if type(v) is not str or not (1<=len(v)<=64) or not v.isascii() or not v.isalnum():
            raise ValueError(k)
        b=v.encode('ascii')
        return struct.pack('>H',len(b))+b
    def dg(k):
        v=ctx[k]
        if type(v) is not str or len(v)!=64 or any(c not in '0123456789abcdef' for c in v) or set(v)=={'0'}:
            raise ValueError(k)
        return bytes.fromhex(v)
    if type(records) is not list or not 1<=len(records)<=256:
        raise ValueError('count')
    h=hashlib.sha256(b'W07-Q02-STREAM-SYNTHETIC-R1\0'+ident('attempt')+ident('generation')+
        dg('original_sha256')+dg('intent_sha256')+struct.pack('>I',len(records)))
    cap=0
    for i,r in enumerate(records):
        if type(r) is not tuple or len(r)!=6: raise ValueError('record_shape')
        kind,seq,qpc,header,filled,raw=r
        if kind not in ('buffer','event') or type(seq) is not int or seq!=i:
            raise ValueError('order')
        if type(qpc) is not int or not 0<=qpc<=2**64-1: raise ValueError('qpc')
        if not (type(raw) is bytes and type(header) is int and type(filled) is int and
                1<=header<=filled<=len(raw)<=2097152):
            raise ValueError('extent')
        cap+=len(raw)
        if cap>2097152: raise ValueError('total_input_bytes')
        h.update(struct.pack('>cIQII', b'B' if kind=='buffer' else b'E', seq,qpc,header,filled))
        h.update(raw[:filled])
    return h.hexdigest()

def match(ctx, rows, closed, readback):
    try:
        own=commitment(ctx,rows)
        if not (type(closed) is str and type(readback) is str and own==closed==readback):
            return 'HOLD'
        return 'SYNTHETIC_COMMITMENT_MATCH'
    except (TypeError,ValueError,OverflowError): return 'HOLD'

def main():
    ctx=dict(attempt='fixture1',generation='g1',original_sha256='a'*64,intent_sha256='b'*64)
    b=('buffer',0,2**53+1,2,4,b'abcdX')
    e=('event',1,2**53,1,3,b'123Y') # Clock delivery order is not replaced by timestamp sort.
    source=[b,e]
    good=commitment(ctx,source)
    cases=[
      ('exact',ctx,source,good,good,True),
      ('ignored_tail',ctx,[(*b[:-1],b'abcdZ'),e],good,good,True),
      ('qpc_precision',ctx,[(b[0],b[1],2**53,*b[3:]),e],good,good,False),
      ('missing_record',ctx,[b],good,good,False),
      ('reordered',ctx,[e,b],good,good,False),
      ('reordered_reindexed',ctx,[(e[0],0,*e[2:]),(b[0],1,*b[2:])],good,good,False),
      ('changed_extent',ctx,[(*b[:4],5,b[5]),e],good,good,False),
      ('short_header',ctx,[(*b[:3],5,4,b[5]),e],good,good,False),
      ('overflow_extent',ctx,[(*b[:4],6,b[5]),e],good,good,False),
      ('changed_raw',ctx,[(*b[:-1],b'abdXQ'),e],good,good,False),
      ('foreign_gen',dict(ctx,generation='g2'),source,good,good,False),
      ('foreign_original',dict(ctx,original_sha256='c'*64),source,good,good,False),
      ('bad_scope',dict(ctx,extra='x'),source,good,good,False),
      ('second_copy_disagrees',ctx,source,good,'d'*64,False),
      ('missing_closed',ctx,source,None,good,False),
      ('wrong_kind',ctx,[('event',*b[1:]),e],good,good,False),
      ('out_of_range',ctx,[(b[0],b[1],2**64,*b[3:]),e],good,good,False),
      ('aggregate_input_over_cap',ctx,[('buffer',0,0,1,1,b'X'*1048577),
                                     ('buffer',1,0,1,1,b'X'*1048576)],good,good,False)]
    out={}
    for name,c,r,s,t,ok in cases:
        z=match(c,r,s,t)
        if z!=('SYNTHETIC_COMMITMENT_MATCH' if ok else 'HOLD'):
            raise AssertionError((name,z))
        out[name]=z
    print(json.dumps(dict(tests=len(out),passed=out,fixture_sha256=good,actual_capture=False,formal='HOLD'),sort_keys=True))
if __name__=='__main__': main()
