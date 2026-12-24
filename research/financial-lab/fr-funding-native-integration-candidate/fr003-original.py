from decimal import Decimal as D
import json
from nautilus_trader.backtest import BacktestEngine,SimulationModule
from nautilus_trader.config import BacktestEngineConfig,StrategyConfig,LoggerConfig
from nautilus_trader.common import LogLevel
from nautilus_trader.execution import MakerTakerFeeModel
from nautilus_trader.model import AccountType,BookType,Currency,Money,OmsType,Venue,QuoteTick,Price,Quantity,FundingRateUpdate,MarkPriceUpdate,IndexPriceUpdate,OrderSide
from nautilus_trader.trading import Strategy
from nautilus_trader.testkit.providers import TestInstrumentProvider
S=10**9;t=1728000000*S
class OracleModule(SimulationModule):
 def __init__(self,iid,v,c,rate,cycles):
  self.iid=iid;self.v=v;self.c=c;self.rates={t+10*S:(rate,t+2*S)}
  if cycles==2:self.rates[t+20*S]=(rate,t+16*S)
  self.index=None;self.mark=None;self.pending=None;self.done=set();self.events=[];self.failed=None
 def pre_process(self,data):
  if isinstance(data,FundingRateUpdate):
   self.failed='NATIVE_FUNDING_REJECTED';raise RuntimeError(self.failed)
  if isinstance(data,(IndexPriceUpdate,MarkPriceUpdate)):
   x=(data.value.as_decimal(),data.ts_event,data.ts_init)
   if data.instrument_id!=self.iid or not x[0].is_finite() or x[0]<=0 or x[1]>x[2]:
    self.failed='BAD_PRICE_OBSERVATION';return
   if isinstance(data,IndexPriceUpdate):
    if self.index is not None and (x[2]<self.index[2] or (x[2]==self.index[2] and x!=self.index)):
     self.failed='INDEX_ORDER_OR_CONFLICT';return
    self.index=x
   else:self.mark=x
 def process(self,ts,ctx):
  if self.failed:return None
  if self.pending is not None:
   self.failed='ACK_MISSING';return None
  if any(b<ts and b not in self.done for b in self.rates):
   self.failed='MISSED_BOUNDARY';return None
  if ts not in self.rates or ts in self.done:return None
  rate,known=self.rates[ts]
  if self.index is None or self.index[2]>ts or ts-self.index[2]>10*S or not rate.is_finite() or known>ts or ts-known>10*S or ctx.venue!=self.v or ctx.base_currency!=self.c:
   self.failed='MISSING_BAD_OR_FUTURE_DATA';return None
  ps=ctx.positions
  if any(p.instrument_id!=self.iid or p.settlement_currency!=self.c or p.is_inverse or p.multiplier.as_decimal()!=D(1) or p.ts_opened>=ts for p in ps):
   self.failed='UNSUPPORTED_POSITION';return None
  qty=sum((p.signed_qty for p in ps),D(0))
  value=-qty*self.index[0]*rate
  self.pending=(ts,qty,value)
  return [Money.from_decimal_exact(value,self.c)] if qty!=0 else []
 def acknowledge(self,os):
  if self.pending is None:self.failed='UNEXPECTED_ACK';raise RuntimeError(self.failed)
  ts,qty,value=self.pending
  self.pending=None
  self.done.add(ts)
  ok=len(os)==(1 if qty!=0 else 0) and all(o.applied and o.error is None for o in os)
  self.events.append({'offset':(ts-t)//S,'qty':str(qty),'value':str(value),'ack':ok})
  if not ok:self.failed='ACK_FAILED_NO_RETRY';raise RuntimeError(self.failed)
def case(sign,rate,cycles=1,enabled=True,missing=False,future_rate=False,invalid_index=False,missing_second=False):
 ins=TestInstrumentProvider.btcusdt_perp_binance();iid=ins.id;v=Venue('BINANCE');c=Currency.from_str('USDT')
 m=OracleModule(iid,v,c,rate,cycles)
 if future_rate:m.rates[t+10*S]=(rate,t+11*S)
 class One(Strategy):
  def __init__(self):super().__init__(StrategyConfig());self.fills=[];self.observed={}
  def on_start(self):self.subscribe_quotes(iid);self.subscribe_index_prices(iid)
  def on_index_price(self,x):m.pre_process(x)
  def on_quote(self,q):
   off=(q.ts_event-t)//S
   z=self.cache.mark_price(iid);x=self.cache.index_price(iid)
   self.observed[str(off)]=[str(z.value.as_decimal()) if z else None,str(x.value.as_decimal()) if x else None]
   if off==0 and sign!=0:self.submit_order(self.order_factory.market(iid,OrderSide.BUY if sign>0 else OrderSide.SELL,Quantity.from_str('0.100')))
  def on_order_filled(self,f):self.fills.append(f)
 e=BacktestEngine(config=BacktestEngineConfig(logging=LoggerConfig(stdout_level=LogLevel.ERROR)))
 try:
  e.add_venue(venue=v,oms_type=OmsType.NETTING,account_type=AccountType.MARGIN,book_type=BookType.L1_MBP,starting_balances=[Money(10000,c)],base_currency=c,default_leverage=D(1),fee_model=MakerTakerFeeModel(maker_rate=D(0),taker_rate=D('.001')),liquidation_enabled=False,modules=[m] if enabled else None)
  e.add_instrument(ins)
  def q(n):return QuoteTick(iid,Price.from_str('1000.0'),Price.from_str('1000.0'),Quantity.from_str('1.000'),Quantity.from_str('1.000'),t+n*S,t+n*S)
  data=[q(0),MarkPriceUpdate(iid,Price.from_str('1100.0'),t+S,t+S)]
  if not missing:data.append(IndexPriceUpdate(iid,Price.from_str('900.0'),t+2*S if invalid_index else t+S,t+S))
  data += [q(9),q(10),q(11)]
  if cycles==2:
   if not missing_second:data.append(IndexPriceUpdate(iid,Price.from_str('1000.0'),t+15*S,t+15*S))
   data += [q(19),q(20),q(21)]
  assert not any(isinstance(x,FundingRateUpdate) for x in data)
  e.add_data(data);a=One();e.add_strategy(a);e.run()
  wallet=e.cache.account_for_venue(v).balance_total(c).as_decimal()
  return {'wallet':str(wallet),'events':m.events,'hold':m.failed,'index':str(m.index),'mark':str(m.mark),'observed':a.observed,'fills':len(a.fills)}
 finally:e.dispose()

cases={}
for sign in (1,-1):
 for rate in (D('.001'),D('-.001')):
  k=f'{sign}:{rate}'
  v=case(sign,rate);expected=D('9999.90')-D(sign)*D('.1')*D(900)*rate;assert D(v['wallet'])==expected and v['hold'] is None and len(v['events'])==1 and v['events'][0]['ack'];cases[k]=v
v=case(1,D('.001'),2);assert D(v['wallet'])==D('9999.71') and [e['offset'] for e in v['events']]==[10,20];cases['two_cycles']=v
v=case(1,D('.001'),enabled=False);assert D(v['wallet'])==D('9999.90') and not v['events'];cases['no_module']=v
v=case(0,D('.001'));assert D(v['wallet'])==D('10000') and len(v['events'])==1 and v['events'][0]['ack'];cases['flat']=v
for key,kwargs,expected in [('missing',{'missing':True},D('9999.90')),('future_rate',{'future_rate':True},D('9999.90')),('future_index',{'invalid_index':True},D('9999.90')),('missing_second',{'cycles':2,'missing_second':True},D('9999.81'))]:
 v=case(1,D('.001'),**kwargs);assert D(v['wallet'])==expected and v['hold'] is not None;cases[key]=v
i=TestInstrumentProvider.btcusdt_perp_binance().id;c=Currency.from_str('USDT');v=Venue('BINANCE')
m=OracleModule(i,v,c,D('.001'),1)
m.pending=(t+10*S,D('.1'),D('-.09'))
assert m.process(t+10*S,None) is None and m.failed=='ACK_MISSING'
try:m.pre_process(FundingRateUpdate(i,D('.001'),t+2*S,t+2*S,interval=480,next_funding_ns=t+10*S))
except RuntimeError:assert m.failed=='NATIVE_FUNDING_REJECTED'
else:raise AssertionError('native not rejected')
m=OracleModule(i,v,c,D('.001'),1);m.pending=(t+10*S,D('.1'),D('-.09'))
class Failure:applied=False;error='synthetic'
try:m.acknowledge([Failure()])
except RuntimeError:assert m.failed=='ACK_FAILED_NO_RETRY' and m.process(t+10*S,None) is None
else:raise AssertionError('failed ack accepted')
print(json.dumps({'engine_cases':cases,'module_unit_controls':{'missing_ack_no_retry':True,'native_input_reject':True,'failed_ack_no_retry':True}},sort_keys=True))
