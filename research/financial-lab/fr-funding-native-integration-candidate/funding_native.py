"""M1/M4 synthetic integration candidate; actual native replay required for any PASS.
Derived from exact FR003 cpython rc11 OracleModule hook, NOT native FundingRateUpdate.
No network/market data/real trading. Strategy decisions at minute boundaries only."""
from decimal import Decimal as D
from importlib.metadata import version
import json, socket
from nautilus_trader.backtest import BacktestEngine,SimulationModule
from nautilus_trader.config import BacktestEngineConfig,StrategyConfig,LoggerConfig
from nautilus_trader.common import LogLevel
from nautilus_trader.execution import MakerTakerFeeModel
from nautilus_trader.model import AccountType,BookType,Currency,Money,OmsType,Venue,QuoteTick,Price,Quantity,FundingRateUpdate,MarkPriceUpdate,IndexPriceUpdate,OrderSide
from nautilus_trader.trading import Strategy
from nautilus_trader.testkit.providers import TestInstrumentProvider
S=10**9
T=1728000000*S
BOUND=T+180*S
assert version("nautilus-trader")=="2.0.0rc11"
network_attempts=0
def blocked(*a,**kw):
 global network_attempts
 network_attempts+=1
 raise RuntimeError("NETWORK_FORBIDDEN")
socket.create_connection=blocked
socket.socket.connect=blocked
socket.socket.connect_ex=blocked

class FundingModule(SimulationModule):
 """FR003 independent index oracle settlement plus causal publication and boundary completeness."""
 def __init__(self,iid,v,c):
  self.iid=iid;self.v=v;self.c=c
  self.rate=None;self.index=None;self.mark=None;self.pending=None;self.done=set()
  self.events=[];self.failed=None;self.boundary_visits=0;self.publications=0
 def publish_rate(self,rate,known,seen):
  if known>seen or known>BOUND or seen>BOUND or not rate.is_finite():
   self.failed='MISSING_BAD_OR_FUTURE_RATE';return
  record=(rate,known)
  if self.rate is not None and self.rate!=record:
   self.failed='RATE_CONFLICT';return
  self.rate=record;self.publications+=1
 def visible_rate(self,now):
  return self.rate[0] if self.rate is not None and self.rate[1]<=now else None
 def pre_process(self,data):
  if isinstance(data,FundingRateUpdate):
   self.failed='NATIVE_FUNDING_REJECTED';raise RuntimeError(self.failed)
  if isinstance(data,(IndexPriceUpdate,MarkPriceUpdate)):
   x=(data.value.as_decimal(),data.ts_event,data.ts_init)
   if data.instrument_id!=self.iid or not x[0].is_finite() or x[0]<=0 or x[1]>x[2]:
    self.failed='BAD_PRICE_OBSERVATION';return
   previous=self.index if isinstance(data,IndexPriceUpdate) else self.mark
   if previous is not None and (x[2]<previous[2] or (x[2]==previous[2] and x!=previous)):
    self.failed='PRICE_ORDER_OR_CONFLICT';return
   if isinstance(data,IndexPriceUpdate):self.index=x
   else:self.mark=x
 def process(self,ts,ctx):
  if ts==BOUND:self.boundary_visits+=1
  if self.failed:return None
  if self.pending is not None:
   self.failed='ACK_MISSING';return None
  if BOUND<ts and BOUND not in self.done:
   self.failed='MISSED_BOUNDARY';return None
  if ts!=BOUND or ts in self.done:return None
  if self.rate is None or self.visible_rate(ts) is None:
   self.failed='MISSING_BAD_OR_FUTURE_RATE';return None
  if any(x is None or x[1]>x[2] or x[2]>ts or ts-x[2]>60*S for x in (self.index,self.mark)):
   self.failed='MISSING_BAD_OR_STALE_BOUNDARY_PRICE';return None
  if ctx.venue!=self.v or ctx.base_currency!=self.c:
   self.failed='UNSUPPORTED_ACCOUNT';return None
  ps=ctx.positions
  if any(p.instrument_id!=self.iid or p.settlement_currency!=self.c or p.is_inverse or p.multiplier.as_decimal()!=D(1) or p.ts_opened>=ts for p in ps):
   self.failed='UNSUPPORTED_POSITION';return None
  qty=sum((p.signed_qty for p in ps),D(0))
  value=-qty*self.index[0]*self.rate[0]
  self.pending=(ts,qty,value)
  return [Money.from_decimal_exact(value,self.c)] if qty!=0 else []
 def acknowledge(self,os):
  if self.pending is None:self.failed='UNEXPECTED_ACK';raise RuntimeError(self.failed)
  ts,qty,value=self.pending;self.pending=None;self.done.add(ts)
  ok=len(os)==(1 if qty!=0 else 0) and all(o.applied and o.error is None for o in os)
  self.events.append({'offset':(ts-T)//S,'qty':str(qty),'value':str(value),'ack':ok})
  if not ok:self.failed='ACK_FAILED_NO_RETRY';raise RuntimeError(self.failed)

def run_case(sign,rate,mode):
 ins=TestInstrumentProvider.btcusdt_perp_binance();iid=ins.id;venue=Venue('BINANCE');c=Currency.from_str('USDT')
 m=FundingModule(iid,venue,c)
 class One(Strategy):
  def __init__(self):super().__init__(StrategyConfig());self.fills=[];self.observed=[];self.decisions=set()
  def on_start(self):self.subscribe_quotes(iid);self.subscribe_index_prices(iid)
  def on_index_price(self,x):m.pre_process(x)
  def on_quote(self,q):
   off=(q.ts_event-T)//S
   before=m.visible_rate(q.ts_init)
   # This fixture publication occurs only at the 120-second callback. No rate record exists before.
   if off==120 and off not in self.decisions and mode!='missing_rate':
    known=T+(181 if mode=='future_rate' else 120)*S
    m.publish_rate(rate,known,q.ts_init)
    if mode=='duplicate_rate':m.publish_rate(rate,known,q.ts_init)
    if mode=='conflicting_rate':m.publish_rate(-rate,known,q.ts_init)
   after=m.visible_rate(q.ts_init)
   self.observed.append([off,str(before) if before is not None else None,str(after) if after is not None else None])
   if off not in self.decisions:
    self.decisions.add(off)
    if off==0:self.submit_order(self.order_factory.market(iid,OrderSide.BUY if sign>0 else OrderSide.SELL,Quantity.from_str('0.100')))
    elif off==60:self.submit_order(self.order_factory.market(iid,OrderSide.SELL if sign>0 else OrderSide.BUY,Quantity.from_str('0.040')))
  def on_order_filled(self,f):
   self.fills.append({'side':'BUY' if f.order_side==OrderSide.BUY else 'SELL' if f.order_side==OrderSide.SELL else 'UNKNOWN','qty':str(f.last_qty.as_decimal()),'price':str(f.last_px.as_decimal()),'commission':str(f.commission.as_decimal()),'offset':(f.ts_event-T)//S})
 e=BacktestEngine(config=BacktestEngineConfig(logging=LoggerConfig(stdout_level=LogLevel.ERROR)))
 try:
  e.add_venue(venue=venue,oms_type=OmsType.NETTING,account_type=AccountType.MARGIN,book_type=BookType.L1_MBP,starting_balances=[Money(10000,c)],base_currency=c,default_leverage=D(1),fee_model=MakerTakerFeeModel(maker_rate=D(0),taker_rate=D('.001')),liquidation_enabled=False,modules=[m])
  e.add_instrument(ins)
  def q(off,price='1010.0',size='1.000'):
   return QuoteTick(iid,Price.from_str(price),Price.from_str(price),Quantity.from_str(size),Quantity.from_str(size),T+off*S,T+off*S)
  data=[q(0,'1000.0'),q(60),q(120)]
  if mode!='missing_mark':data.append(MarkPriceUpdate(iid,Price.from_str('1100.0'),T+121*S,T+121*S))
  if mode!='missing_index':data.append(IndexPriceUpdate(iid,Price.from_str('900.0'),T+122*S,T+121*S) if mode=='future_index' else IndexPriceUpdate(iid,Price.from_str('900.0'),T+121*S,T+121*S))
  data.extend([q(179),q(180),q(180,size='0.900'),q(181)])
  assert not any(isinstance(x,FundingRateUpdate) for x in data)
  e.add_data(data);a=One();e.add_strategy(a);e.run()
  wallet=e.cache.account_for_venue(venue).balance_total(c).as_decimal()
  native_boundary_visits=m.boundary_visits
  # Direct duplicate-process guard after the genuine engine run, reported separately.
  direct_duplicate_guard=None
  if m.failed is None:
   old=list(m.events);assert m.process(BOUND,None) is None
   direct_duplicate_guard=m.events==old and m.pending is None
  return {'wallet':str(wallet),'funding_events':m.events,'hold':m.failed,'observed':a.observed,'fills':a.fills,'rate_publications':m.publications,'native_boundary_visits':native_boundary_visits,'native_duplicate_boundary_confirmed':native_boundary_visits>=2,'duplicate_boundary_evidence':('NATIVE_REPEAT_VISITS_OBSERVED' if native_boundary_visits>=2 else 'NATIVE_REPEAT_VISITS_NOT_ESTABLISHED_DIRECT_GUARD_ONLY'),'direct_duplicate_guard':direct_duplicate_guard,'index':str(m.index),'mark':str(m.mark)}
 finally:e.dispose()

def expected(sign,rate):
 # Independently specified fixed fill trajectory; not inferred from observed fills.
 remaining=D(sign)*D('.06')
 fees=D('.1')*D(1000)*D('.001')+D('.04')*D(1010)*D('.001')
 realized=D(sign)*D('.04')*D(10)
 funding=-remaining*D(900)*rate
 return remaining,fees,realized,funding

def check_case(sign,rate,mode):
 result=run_case(sign,rate,mode)
 remaining,fees,realized,funding=expected(sign,rate)
 base=D(10000)+realized-fees
 valid=mode in ('normal','duplicate_rate')
 assert len(result['fills'])==2,result
 assert [D(x['qty']) for x in result['fills']]==[D('.100'),D('.040')],result
 assert [D(x['price']) for x in result['fills']]==[D(1000),D(1010)],result
 assert [D(x['commission']) for x in result['fills']]==[D('.100'),D('.0404')],result
 assert [x['offset'] for x in result['fills']]==[0,60],result
 assert [x['side'] for x in result['fills']]==(['BUY','SELL'] if sign>0 else ['SELL','BUY']),result
 assert all(a is None and b is None for off,a,b in result['observed'] if off<120),result
 at_publication=[(a,b) for off,a,b in result['observed'] if off==120]
 assert at_publication and at_publication[0][0] is None,result
 if valid:
  assert at_publication[0][1]==str(rate),result
  assert result['hold'] is None and D(result['wallet'])==base+funding,result
  ev=result['funding_events'];assert len(ev)==1 and ev[0]['ack'] and ev[0]['offset']==180 and D(ev[0]['qty'])==remaining and D(ev[0]['value'])==funding,result
  assert result['direct_duplicate_guard'],result
  assert result['rate_publications']==(2 if mode=='duplicate_rate' else 1),result
 else:
  expected_hold={'conflicting_rate':'RATE_CONFLICT','future_rate':'MISSING_BAD_OR_FUTURE_RATE','missing_rate':'MISSING_BAD_OR_FUTURE_RATE','missing_index':'MISSING_BAD_OR_STALE_BOUNDARY_PRICE','missing_mark':'MISSING_BAD_OR_STALE_BOUNDARY_PRICE','future_index':'BAD_PRICE_OBSERVATION'}[mode]
  assert result['hold']==expected_hold and not result['funding_events'] and D(result['wallet'])==base,result
  if mode in ('future_rate','missing_rate'):assert at_publication[0][1] is None,result
 expected_summary={'remaining_qty':str(remaining),'fees':str(fees),'realized':str(realized),'funding':str(funding if valid else D(0)),'wallet':str(base+funding if valid else base)}
 print(json.dumps({'case':{'sign':sign,'rate':str(rate),'mode':mode},'actual':result,'independent_reference':expected_summary,'status':'PASS_SCOPED_SYNTHETIC_CASE'},sort_keys=True),flush=True)

if __name__=='__main__':
 for sign in (1,-1):
  for rate in (D('.001'),D('-.001')):check_case(sign,rate,'normal')
 for mode in ('duplicate_rate','conflicting_rate','missing_rate','future_rate','missing_index','missing_mark','future_index'):check_case(1,D('.001'),mode)
 assert network_attempts==0
 print(json.dumps({'status':'PASS_SCOPED_SYNTHETIC_M1_M4_NATIVE_REPLAY_ONLY','cases':11,'native_engine':version("nautilus-trader"),'real_data':False,'real_orders':0,'python_connect_attempts':network_attempts,'limits':['fixed synthetic contract, rate-independent strategy decisions; non-adversarial adapter visibility only, not full causal strategy validation','seven named controls only; conflicting index/mark and future mark not tested; FR003 older controls not counted','native repeated boundary visit reported per case, separate direct duplicate process guard','no native funding update fed to engine, FR003 oracle module applies settlement','no liquidation, production settlement, actual market realism, or profit claim']},sort_keys=True))
