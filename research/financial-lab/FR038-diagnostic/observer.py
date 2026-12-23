import hashlib,json,sys
from pathlib import Path
PIN='1673e1a57f032c4a4c0923593cd0fae1c0285e34391031e0cc763076b7297ce8'
REASONS=set('NATIVE_UNAVAILABLE NATIVE_ABI THREAD_TOKEN THREAD_UNKNOWN PROCESS_TOKEN QUERY_SIZE QUERY_DATA QUERY_INTEGER SID_BOUNDS SID_LENGTH SID_INVALID SID_LAYOUT QUERY_ENUM INTEGRITY_SID GROUP_LAYOUT GROUP_BOUNDS ADMIN_SID MEMBERSHIP_QUERY HANDLE_CLOSE'.split())
EXCEPT=set('NativeHold OSError ValueError TypeError AttributeError ImportError MemoryError ArgumentError OverflowError RuntimeError'.split())
APIS=set('GetCurrentProcess GetCurrentThread CloseHandle OpenProcessToken OpenThreadToken GetTokenInformation IsValidSid GetLengthSid CheckTokenMembership'.split())
KINDS={1,2,8,18,20,25,26,29};STAGES={'START','BIND','THREAD','PROCESS','QUERY_SIZE','QUERY_DATA','PARSE','MEMBERSHIP','CLOSE'}
TRACE={'stage':'START','kind':None,'last_api':None};FIRST=[]
def remember(reason,etype='NativeHold'):
 if not FIRST:
  FIRST.append({'stage':TRACE['stage'],'kind':TRACE['kind'],'reason':reason if reason in REASONS else 'NATIVE_UNKNOWN','exception':etype if etype in EXCEPT else 'OTHER','last_api':TRACE['last_api']})
def mark(stage,kind=None):
 assert stage in STAGES and (kind is None or kind in KINDS)
 TRACE.update(stage=stage,kind=kind,last_api=None)
def observe_api(name,func,c,args):
 assert name in APIS
 c.set_last_error(0)
 result=func(*args)
 err=c.get_last_error()
 c.set_last_error(err)
 passed=bool(result);kind=int(args[1]) if name=='GetTokenInformation' else None
 assert kind is None or kind in KINDS
 expected=(not passed and ((name=='OpenThreadToken' and err==1008) or (name=='GetTokenInformation' and TRACE['stage']=='QUERY_SIZE' and err==122)))
 TRACE['last_api']={'api':name,'kind':kind,'result':'TRUE' if passed else 'FALSE','error':None if passed else int(err)&0xffffffff,'expected_error':expected}
 return result
def run():
 raw=Path(__file__).with_name('native_token.py').read_bytes()
 if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError('PIN')
 text=raw.decode('utf-8')
 def change(a,b):
  nonlocal text
  if text.count(a)!=1:raise ValueError('INSTRUMENTATION_PIN')
  text=text.replace(a,b)
 change("  fn=getattr(dll,name);fn.argtypes=args;fn.restype=result;return fn", "  mark('BIND');fn=getattr(dll,name);fn.argtypes=args;fn.restype=result\n  return lambda *values: observe_api(name,fn,c,values)")
 change("  if not ok:raise NativeHold(reason)","  if not ok:remember(reason);raise NativeHold(reason)")
 change("  t=h();c.set_last_error(0)","  mark('THREAD');t=h();c.set_last_error(0)")
 change("   close(t);raise NativeHold('THREAD_TOKEN')","   remember('THREAD_TOKEN');close(t);raise NativeHold('THREAD_TOKEN')")
 change(" absent_thread();tok=h();need(open_process(process(),8,c.byref(tok)) and tok.value,'PROCESS_TOKEN')"," absent_thread();mark('PROCESS');tok=h();need(open_process(process(),8,c.byref(tok)) and tok.value,'PROCESS_TOKEN')")
 change("   n=d();c.set_last_error(0)","   mark('QUERY_SIZE',kind);n=d();c.set_last_error(0)")
 change("   size=n.value;buf=c.create_string_buffer(size);n=d()","   mark('QUERY_DATA',kind);size=n.value;buf=c.create_string_buffer(size);n=d()")
 change("   need(get(tok,kind,buf,size,c.byref(n)) and n.value==size,'QUERY_DATA');return buf,size","   need(get(tok,kind,buf,size,c.byref(n)) and n.value==size,'QUERY_DATA');mark('PARSE',kind);return buf,size")
 change("  need(member(None,admin_sid,c.byref(present)) and present.value in (0,1),'MEMBERSHIP_QUERY');absent_thread()","  mark('MEMBERSHIP');need(member(None,admin_sid,c.byref(present)) and present.value in (0,1),'MEMBERSHIP_QUERY');absent_thread()")
 change(" finally:need(close(tok),'HANDLE_CLOSE')"," except Exception as exc:\n  remember(str(exc) if type(exc).__name__=='NativeHold' else 'NATIVE_UNKNOWN',type(exc).__name__);raise\n finally:mark('CLOSE');need(close(tok),'HANDLE_CLOSE')")
 ns={'__name__':'fr038_observed','remember':remember,'mark':mark,'observe_api':observe_api}
 exec(compile(text,'fr038_pinned_observer','exec'),ns)
 try:
  facts=ns['native_snapshot']()
  result=ns['classify'](facts)
  assert not FIRST and type(facts)is dict and set(facts)==ns['KEYS']
  return {'status':'DIAGNOSTIC_FACTS','calls':1,'facts':facts,'classification':result,'failure':None,'actual_market_data':False,'real_requests':0}
 except Exception as exc:
  remember(str(exc) if type(exc).__name__=='NativeHold' else 'NATIVE_UNKNOWN',type(exc).__name__)
  return {'status':'DIAGNOSTIC_HOLD','calls':1,'facts':None,'classification':{'status':'HOLD','reason':FIRST[0]['reason']},'failure':FIRST[0],'actual_market_data':False,'real_requests':0}
if __name__=='__main__':
 try: print(json.dumps(run(),sort_keys=True))
 except Exception:
  print(json.dumps({'status':'TRANSPORT_HOLD','calls':0,'actual_market_data':False,'real_requests':0},sort_keys=True));sys.exit(2)
