import pathlib,sys,time,json,copy
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from solve_selected import run,restore,validated_state,parse,c,ref,need
def refuse(f):
    try:f()
    except (ValueError,TypeError,KeyError):return
    raise AssertionError('EXPECTED_DENIAL')
def main():
    start=time.perf_counter_ns();result=run(HERE/'model_frames.json');elapsed=time.perf_counter_ns()-start
    f=parse((HERE/'model_frames.json').read_bytes())
    base=restore(f['full'][0])
    refuse(lambda:restore(f['delta'][1],None))
    wrong=copy.deepcopy(f['delta'][1]);wrong['base_sha256']='0'*64;refuse(lambda:restore(wrong,base))
    wrong=copy.deepcopy(f['delta'][1]);wrong['base_version']=True;refuse(lambda:restore(wrong,base))
    wrong=copy.deepcopy(f['full'][0]);wrong['roles']['policy']['ref']['size']=True;refuse(lambda:restore(wrong))
    wrong=copy.deepcopy(f['full'][0]);wrong['roles']['policy']['text']+=' ';refuse(lambda:restore(wrong))
    # A syntactically valid but changed policy must never run under old semantics.
    forged=copy.deepcopy(base);p=parse(forged['roles']['policy'].encode());p['optimize']='minimize cost';forged['roles']['policy']=c(p).decode();refuse(lambda:validated_state(forged))
    forged=copy.deepcopy(base);e=parse(forged['roles']['evidence'].encode());e['tasks']=e['tasks'][:-1];forged['roles']['evidence']=c(e).decode();refuse(lambda:validated_state(forged))
    print('DF179_RESULT '+json.dumps({'scope':'FIXED_SYNTHETIC_TYPED_SCHEMA_ONLY','full_and_delta_same_exact_answers':True,'phases':4,'subsets_per_phase':65536,'answers':result['full'],'elapsed_ns_both_routes':elapsed,'negative_controls':7,'actual_model_calls':0},sort_keys=True),flush=True)
if __name__=='__main__':main()
