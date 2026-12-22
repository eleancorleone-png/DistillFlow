"""New synthetic typed engineering allocation for a native Dot tool-use trial."""
import json,hashlib,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from solve_selected import RULES,OBJECTIVE
from calculate_plan import c,h,TOOL,need
# A different small graph and budget; no provider, project access or real actions.
ROWS=[
('00','verify snapshot',2,5,[],[]),('01','check data shape',3,7,['00'],[]),
('02','read retained context',3,8,['01'],['06']),('03','validate selection',4,9,['00'],[]),
('04','assemble complete view',9,18,['03'],['05']),('05','assemble updated view',4,15,['02','03'],['04']),
('06','prepare cold context',5,10,['03'],['02']),('07','score synthetic quality',6,14,['01'],[]),
('08','inspect negative evidence',4,10,['07'],[]),('09','meter local transfer',2,7,['03'],[]),
('10','calculate finite estimate',3,11,['09'],[]),('11','retain verified evidence',2,6,['07'],[]),
('12','resolve synthetic unknown',5,16,['01'],['14']),('13','repeat ambiguous synthetic result',1,99,[],[]),
('14','assess alternative method',4,13,['03'],['12']),('15','document limits',1,3,['08'],[])]
state={'policy':{'optimize':OBJECTIVE,'rules':RULES,'forbidden':['13'],'max_actions':8},
       'evidence':{'tasks':[dict(id=i,label=l,cost=z,value=v,requires=p,conflicts=x) for i,l,z,v,p,x in ROWS]},
       'decision':{'phase':1,'budget':26,'done':['00'],'blocked':[]}}
raw=c(state)
with (HERE/'selected-state.json').open('xb') as f:need(f.write(raw)==len(raw))
# The model sees only the host's bound state pin and supported method.
print(json.dumps({'scope':'LOCAL_SYNTHETIC_FIXED_STATE_ONLY','task':'Select the optimal proposal for the host-bound synthetic engineering allocation; no actual action authorised.','state_sha256':h(raw),'available_tool':TOOL},sort_keys=True,separators=(',',':')))
