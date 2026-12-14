"""Offline projection of four immutable GitHub receipts. No host or network IO.
Run python3 -B verify.py from this folder. No imported or executed target code.
A delta is only a reported pair, not independent proof, wrap exclusion or admission.
"""
import hashlib,json,re
from pathlib import Path
BASE='a34433175d88e36a6beffa329786fb4d271d53d7'
PINS={
  "personal/w07-cloud-q01-q04-r1/q03-file-across-stop-cloud-r2/windows-receipt.json": [
    "c80c921cc0287046927c0504fb2bd27553d1ca13",
    "49155635471",
    "windows_cloud_private_file_flush_across_stop_r2_fixture",
    "FILE"
  ],
  "personal/w07-cloud-q01-q04-r1/q03-rt-terminal-observer-cloud-r1/windows-receipt.json": [
    "6d0ce34c6228f052419402f7f25ea073165951ed",
    "49156248948",
    "windows_cloud_rt_terminal_observer_fixture",
    "RT"
  ],
  "personal/w07-cloud-q01-q04-r1/q03-rt-order-cloud-r1/windows-receipt.json": [
    "115b560bd727987a64aeebc3a1209c7de8d05d84",
    "49153529835",
    "windows_cloud_rt_raw_order_fixture",
    "RT"
  ],
  "personal/w07-cloud-q01-q04-r1/q03-file-across-stop-cloud-r1/windows-hold-receipt.json": [
    "e5bb98879a46ef0022d0617423ebf99d57e657f4",
    "49155412436",
    "windows_cloud_private_file_across_stop_fixture",
    "FILE"
  ]
}

def read(path,pin):
    oid,run,scope,lane=pin
    data=Path(path).read_bytes()
    if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=oid:
        raise ValueError('wrong blob')
    receipt=json.loads(data)['receipt']
    if (receipt['run'],receipt['scope'])!=(run,scope): raise ValueError('wrong scope')
    lines=receipt['diagnostics']
    def one(prefix):
        row,=[s for s in lines if s.startswith(prefix)]
        fields={}
        for term in row.split():
            if '=' not in term: continue
            k,v=term.split('=',1)
            if k in fields: raise ValueError('ambiguous field')
            fields[k]=v
        return fields
    file=lane=='FILE'
    a,b=(one('baseline '),one('terminal ')) if file else (one('query '),one('stop_props '))
    name='file_lost' if file else 'rt_lost'
    mode,status,guid=('mode','status','guid_agrees') if file else ('out_mode','code','guid_unchanged')
    def uint(row,key):
        s=row[key]
        if re.fullmatch('[0-9]{1,10}',s) is None or int(s)>0xffffffff: raise ValueError('uint32')
        return int(s)
    if any(uint(r,status)!=0 or r[guid]!='1' for r in [a,b]) or one('stop=')['stop']!='0':
        raise ValueError('unconfirmed pair')
    m=uint(a,mode)
    if m!=uint(b,mode) or m not in ((0x20801,) if file else (0x400100,)): raise ValueError('mode')
    lo,hi=uint(a,name),uint(b,name)
    if hi<lo: raise ValueError('counter regression')
    o=dict(run=run,lane=lane,sha256=hashlib.sha256(data).hexdigest(),raw=[lo,hi],mode=hex(m))
    if receipt['code']!=0 or receipt['capture']=='not_proven':
        return dict(o,pair='UNKNOWN',reason='CAPTURE_NOT_PROVEN',reported_exit=receipt['code'])
    if uint(one('stop_mode='),name)!=hi or uint(one('delta_file=' if file else 'rt_delta='),'delta_file' if file else 'rt_delta')!=hi-lo:
        raise ValueError('summary mismatch')
    return dict(o,pair='ZERO_DELTA' if lo==hi else 'POSITIVE_DELTA',delta=hi-lo,
                mode_scope='FILE_E3' if file else 'RT_DIAGNOSTIC_ONLY')
def main():
    results=[]
    for path,pin in PINS.items():
        try: results.append(read(path,pin))
        except (OSError,KeyError,TypeError,ValueError) as e:
            results.append(dict(run=pin[1],lane=pin[3],pair='UNKNOWN',reason='INPUT_INVALID',detail=type(e).__name__))
    print(json.dumps(dict(archive_ref=BASE,scope='archived_cloud_snapshot_pair_only',
          qualification=False,full_window_loss='UNKNOWN',etw_called=False,results=results),indent=2))
    if any(x.get('reason')=='INPUT_INVALID' for x in results): raise SystemExit(1)
if __name__=='__main__': main()
