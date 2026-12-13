"""Linux offline: python -B test_decoder.py PATH_TO_WINDOWS_METADATA_RECEIPT"""
import hashlib,json,sys,struct
from pathlib import Path
import decoder as d

def sha(v):
    return hashlib.sha256(v).hexdigest()


def need(ok):
    if not ok:
        raise ValueError("test mismatch")


def manifest(path):
    raw=Path(path).read_bytes()
    need(sha(raw)==d.MANIFEST_RECEIPT)
    r=json.loads(raw)["receipt"]
    need(r["guid"]==d.GUID and r["run"]=="49154176572" and r["capture"]=="not_run")
    lines=iter(r["diagnostics"])
    fields=0
    for desc,(names,types) in d.LAYOUT.items():
        id_,v,ch,l,op,task,kw=desc
        num=len(names.split())
        need(next(lines).startswith(f"id={id_} version={v} code=0 size="))
        need(next(lines)==f"id={id_} version={v} task={task} opcode={op} channel={ch} level={l} keyword={kw:016x} count={num} top={num}")
        need(num==len(types))
        for i,t in enumerate(types):
            need(next(lines).startswith(f"item={i} name_matches=1 in={t} out="))
            fields+=1
    need(list(lines)==["read_v0=1 read_v1=1 opend_v0=1 source_scope=HOLD capture=0 qualified=0"])
    need(fields==18)
    return fields


def run(path):
    count=manifest(path)
    ok=[]
    reject=[]
    def test(label,pin,pair,match=False):
        z=d.check(pin,pair)
        need(z["fixture_match"] is match and z["gate"]=="HOLD_SOURCE_SCOPE" and
             all(z[k] is False for k in ("authority","qualified","dispatch","acceptance","actual_kernel_capture","source_proven")))
        (ok if match else reject).append(label)

    side=d.Binding(b"A"*16,5,b"S"*16,b"V"*8+b"F"*16)
    for v in [0,1]:
        thread=777 if v else (1<<33)+777
        p=d.Pin(side,v,42,91,92,93,thread,3072,8192,1024)
        data=struct.pack("<QQQQQII",3072,91,thread,92,93,8192,0) if v==0 else struct.pack("<QQQQIIII",3072,91,92,93,thread,8192,0,0)
        a=d.Record(side,1,d.GUID,(15,v,0,4,0,15,288),64,42,48,data)
        b=d.Record(side,2,d.GUID,(24,0,0,4,0,24,96),64,42,20,struct.pack("<QQI",91,1024,0))
        tag=f"v{v}."
        test(tag+"pair",p,(a,b),True)
        for label,pair in dict(missing=(a,),reverse=(b,a),third=(a,b,b),duplicate=(a,a),
                               missing_pin_pair=None,other_type=(a,None),mutable=[a,b]).items():
            test(tag+label,p,pair)
        for k,value in dict(irp=94,file_object=93,file_key=92,thread_field=12,offset=0,
                            io_size=8193,extra_information=88,read_version=1-v,pid=44,
                            binding=side._replace(generation=9)).items():
            test(tag+"pin_"+k,p._replace(**{k:value}),(a,b))
        for i,e in enumerate((a,b)):
            def wrong(label,**delta):
                pair=[a,b]
                pair[i]=e._replace(**delta)
                test(tag+str(i)+"."+label,p,tuple(pair))
            for k,value in dict(attempt=b"B"*16,generation=6,source_session=b"Z"*16,
                                volume_file_id=b"V"*8+b"G"*16).items():
                wrong("side_"+k,sidecar=side._replace(**{k:value}))
            for j in range(7):
                vals=list(e.descriptor)
                vals[j]+=1
                wrong("descriptor_"+str(j),descriptor=tuple(vals))
            for k,value in dict(header_flags=32,pid=7,provider="foreign",ordinal=3,
                                user_data_length=19,user_data=bytearray(e.user_data)).items():
                wrong(k,**{k:value})
            wrong("bool_version",descriptor=(e.descriptor[0],bool(e.descriptor[1]))+e.descriptor[2:])
            wrong("extra",user_data=e.user_data+b"!",user_data_length=e.user_data_length+1)
            for n in range(e.user_data_length):
                wrong("cut_"+str(n),user_data=e.user_data[:n],user_data_length=n)
                wrong("flip_"+str(n),user_data=e.user_data[:n]+bytes([e.user_data[n]^1])+e.user_data[n+1:])
        swap=data[:8]+data[16:24]+data[8:16]+data[24:]
        test(tag+"swap_irp",p,(a._replace(user_data=swap),b))
    need(len(set(ok+reject))==len(ok+reject))
    return dict(scope="offline_x64_synthetic_read_end_projection",tested=len(ok)+len(reject),matches=ok,
        rejected=len(reject),case_order_sha256=sha(json.dumps(ok+reject).encode()),
        manifest_fields_checked=count,manifest_receipt_sha256=d.MANIFEST_RECEIPT,metadata_run="49154176572",
        source={p.name:sha(p.read_bytes()) for p in (Path(d.__file__),Path(__file__))},
        platform=sys.platform,python=sys.version.split()[0],gate="HOLD_SOURCE_SCOPE",authorized=False,
        qualified=False,acceptance=False,capture="not_run",native_decoder="not_run",original_host="not_run")


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
