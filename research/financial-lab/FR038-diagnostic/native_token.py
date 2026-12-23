"""FR036: native token observation + pure fail-closed classifier."""
import os,re,json
KEYS={'thread_absent','primary','elevated','integrity','elevation_type','user_sid_shape','ui_access','app_container','admin_sid_count','admin_deny_only','admin_enabled','admin_enabled_default','admin_membership','identity_matches'}
ATTRS={'admin_deny_only','admin_enabled','admin_enabled_default'}
INTS={'integrity','elevation_type','admin_sid_count'}
BOOL=KEYS-ATTRS-INTS
def hold(reason):return {'status':'HOLD','reason':reason}
def classify(f):
 if type(f)is not dict or set(f)!=KEYS:return hold('FACT_SET')
 if any(type(f[k])is not bool for k in BOOL) or any(type(f[k])is not int for k in INTS) or any(type(f[k])is not bool and f[k] is not None for k in ATTRS):return hold('FACT_TYPE')
 if not f['thread_absent']:return hold('THREAD_TOKEN')
 if not f['primary']:return hold('TOKEN_TYPE')
 if f['elevated']:return hold('ELEVATED')
 if f['integrity']!=8192:return hold('INTEGRITY')
 if not f['user_sid_shape'] or not f['identity_matches']:return hold('IDENTITY')
 if f['ui_access'] or f['app_container']:return hold('EXTRA_TOKEN_MODE')
 n=f['admin_sid_count']
 if n not in (0,1):return hold('ADMIN_COUNT')
 if n==0 and any(f[k] is not None for k in ATTRS) or n==1 and any(type(f[k])is not bool for k in ATTRS):return hold('ADMIN_ATTRIBUTES')
 if f['admin_membership']:return hold('ADMIN_EFFECTIVE')
 if f['elevation_type']==1 and n==0:return {'status':'PASS','reason':'STANDARD_DEFAULT'}
 if f['elevation_type']==3 and n==1 and f['admin_deny_only'] and not f['admin_enabled']:return {'status':'PASS','reason':'FILTERED_LIMITED'}
 return hold('ADMIN_TOKEN_CONFLICT')
class NativeHold(Exception):pass
def native_snapshot(expected_sid=None):
 if os.name!='nt':raise NativeHold('NATIVE_UNAVAILABLE')
 import ctypes as c
 from ctypes import wintypes as w
 if c.sizeof(w.DWORD)!=4 or c.sizeof(w.BOOL)!=4 or c.sizeof(c.c_void_p) not in (4,8):raise NativeHold('NATIVE_ABI')
 d,p,h=w.DWORD,c.c_void_p,w.HANDLE
 kernel=c.WinDLL('kernel32',winmode=0x800,use_last_error=True);adv=c.WinDLL('advapi32',winmode=0x800,use_last_error=True)
 def bind(dll,name,args,result):
  fn=getattr(dll,name);fn.argtypes=args;fn.restype=result;return fn
 process=bind(kernel,'GetCurrentProcess',[],h);thread=bind(kernel,'GetCurrentThread',[],h)
 close=bind(kernel,'CloseHandle',[h],w.BOOL)
 open_process=bind(adv,'OpenProcessToken',[h,d,c.POINTER(h)],w.BOOL)
 open_thread=bind(adv,'OpenThreadToken',[h,d,w.BOOL,c.POINTER(h)],w.BOOL)
 get=bind(adv,'GetTokenInformation',[h,d,p,d,c.POINTER(d)],w.BOOL)
 valid=bind(adv,'IsValidSid',[p],w.BOOL);size_sid=bind(adv,'GetLengthSid',[p],d)
 member=bind(adv,'CheckTokenMembership',[h,p,c.POINTER(w.BOOL)],w.BOOL)
 def need(ok,reason):
  if not ok:raise NativeHold(reason)
 def absent_thread():
  t=h();c.set_last_error(0)
  if open_thread(thread(),8,True,c.byref(t)):
   close(t);raise NativeHold('THREAD_TOKEN')
  need(c.get_last_error()==1008 and not t.value,'THREAD_UNKNOWN')
 class SA(c.Structure):_fields_=[('Sid',p),('Attributes',d)]
 class GROUPS(c.Structure):_fields_=[('GroupCount',d),('Groups',SA*1)]
 need(c.sizeof(SA)==2*c.sizeof(p) and GROUPS.Groups.offset==c.sizeof(p),'NATIVE_ABI')
 absent_thread();tok=h();need(open_process(process(),8,c.byref(tok)) and tok.value,'PROCESS_TOKEN')
 try:
  def query(kind):
   n=d();c.set_last_error(0)
   need(not get(tok,kind,None,0,c.byref(n)) and c.get_last_error()==122 and 0<n.value<=1048576,'QUERY_SIZE')
   size=n.value;buf=c.create_string_buffer(size);n=d()
   need(get(tok,kind,buf,size,c.byref(n)) and n.value==size,'QUERY_DATA');return buf,size
  def number(kind):
   b,n=query(kind);need(n==4,'QUERY_INTEGER');return int(d.from_buffer_copy(b).value)
  def sid_at(buf,n,ptr,floor):
   start=c.addressof(buf);end=start+n
   need(type(ptr)is int and ptr%4==0 and start+floor<=ptr<=end-8,'SID_BOUNDS')
   head=c.string_at(ptr,8);count=head[1];length=8+4*count
   need(head[0]==1 and count<=15 and length<=end-ptr,'SID_LENGTH')
   need(valid(ptr) and size_sid(ptr)==length,'SID_INVALID');raw=c.string_at(ptr,length)
   return int.from_bytes(raw[2:8],'big'),tuple(int.from_bytes(raw[i:i+4],'little') for i in range(8,length,4))
  def first_sid(kind):
   b,n=query(kind);need(n>=c.sizeof(SA),'SID_LAYOUT');a=SA.from_buffer_copy(b)
   return sid_at(b,n,a.Sid,c.sizeof(SA)),int(a.Attributes)
  token_type=number(8);et=number(18);elevation=number(20);ui=number(26);app=number(29)
  need(token_type in (1,2) and et in (1,2,3) and all(x in (0,1) for x in (elevation,ui,app)),'QUERY_ENUM')
  user,_=first_sid(1);integ,_=first_sid(25);need(integ[0]==16 and len(integ[1])==1,'INTEGRITY_SID')
  shape=user[0]==5 and len(user[1])==5 and user[1][0]==21
  user_text='S-1-'+str(user[0])+'-'+'-'.join(map(str,user[1]))
  identity=expected_sid is None or (type(expected_sid)is str and bool(re.fullmatch(r'S-1-5-21(?:-[0-9]+){4}',expected_sid)) and expected_sid==user_text)
  b,n=query(2);need(n>=GROUPS.Groups.offset,'GROUP_LAYOUT');cnt=int(d.from_buffer_copy(b).value);off=GROUPS.Groups.offset;floor=off+cnt*c.sizeof(SA)
  need(cnt<=4096 and floor<=n,'GROUP_BOUNDS');admin=[]
  for i in range(cnt):
   a=SA.from_buffer_copy(b,off+i*c.sizeof(SA));group=sid_at(b,n,a.Sid,floor)
   if group==(5,(32,544)):admin.append(int(a.Attributes))
  admin_sid=c.create_string_buffer(bytes((1,2,0,0,0,0,0,5))+bytes((32,0,0,0,32,2,0,0)))
  need(valid(admin_sid) and size_sid(admin_sid)==16,'ADMIN_SID');absent_thread();present=w.BOOL()
  need(member(None,admin_sid,c.byref(present)) and present.value in (0,1),'MEMBERSHIP_QUERY');absent_thread()
  attrs=admin[0] if len(admin)==1 else None
  return dict(thread_absent=True,primary=token_type==1,elevated=bool(elevation),integrity=integ[1][0],elevation_type=et,user_sid_shape=shape,ui_access=bool(ui),app_container=bool(app),admin_sid_count=len(admin),admin_deny_only=None if attrs is None else bool(attrs&16),admin_enabled=None if attrs is None else bool(attrs&4),admin_enabled_default=None if attrs is None else bool(attrs&2),admin_membership=bool(present.value),identity_matches=identity)
 finally:need(close(tok),'HANDLE_CLOSE')
def observe(expected_sid=None):
 try:f=native_snapshot(expected_sid)
 except NativeHold as e:return hold(str(e))
 except Exception:return hold('NATIVE_UNKNOWN')
 return {**classify(f),'facts':f}
if __name__=='__main__':
 v=observe();print(json.dumps(v,sort_keys=True));raise SystemExit(0 if v['status']=='PASS' else 2)
