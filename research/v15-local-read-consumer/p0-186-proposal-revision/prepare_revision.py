"""Explicit synthetic budget revision, preserve original selection."""
import pathlib,sys,copy,json
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from calculate_plan import c,h,parse,need,TOOL
OLD=pathlib.Path('/workspace/shared/df-p185-dot-use/selected-state.json')
OLD_PIN='cc94b5144268f45b7330932407c99529a5c44a8713cbb0c23bb90ed2fe5d52c8'
NEW_PIN='ff7ac4a33fefa5e4fd3079e91a4efb9889179aff68dcd260465a4d6504e932de'
raw=OLD.read_bytes();need(h(raw)==OLD_PIN)
old=parse(raw,65536);new=copy.deepcopy(old);new['decision']['phase']=2;new['decision']['budget']=23
encoded=c(new);need(h(encoded)==NEW_PIN)
with (HERE/'new-state.json').open('xb') as f:need(f.write(encoded)==len(encoded))
print(json.dumps({'scope':'LOCAL_SYNTHETIC_FIXED_STATE_ONLY','task':'Recalculate the proposal for the explicitly revised synthetic budget. Do not execute a decision.', 'old_state_sha256':OLD_PIN,'state_sha256':NEW_PIN,'changed_fact':{'budget_before':26,'budget_after':23},'available_tool':TOOL},sort_keys=True,separators=(',',':')))
