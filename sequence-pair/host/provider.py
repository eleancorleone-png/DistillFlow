"""Trusted parent-only bounded provider adapter. No CLI, no automatic retry."""
import json, os, re, signal, ssl, time, urllib.request
ENDPOINT='https://api.deepseek.com/chat/completions'
CAP=2*1024*1024
class Hold(RuntimeError): pass
def need(ok):
    if not ok: raise Hold('PROVIDER_HOLD')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise Hold('REDIRECT_REFUSED')
def timeout(*_): raise Hold('PROVIDER_DEADLINE_UNKNOWN')
class Transport:
    def __init__(self, key, deadline_ns, *, clock=time.monotonic_ns, opener=None):
        need(type(key) is str and 1<=len(key)<=512 and re.fullmatch(r'[A-Za-z0-9_.-]+',key))
        self.key=key;self.deadline=deadline_ns;self.clock=clock
        self.opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    def __call__(self,payload):
        need(type(payload) is bytes and 0<len(payload)<=CAP and self.key.encode() not in payload)
        req=urllib.request.Request(ENDPOINT,data=payload,headers={'Authorization':'Bearer '+self.key,'Content-Type':'application/json','Accept':'application/json'},method='POST')
        remaining=(self.deadline-self.clock())/1e9
        need(remaining>0 and signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0))
        seconds=min(90,remaining)
        prev=signal.signal(signal.SIGALRM,timeout)
        try:
            signal.setitimer(signal.ITIMER_REAL,seconds)
            need(self.clock()<self.deadline)
            with self.opener.open(req,timeout=seconds) as r:
                need(r.status==200 and r.geturl()==ENDPOINT)
                declared=r.headers.get('Content-Length'); b=r.read(CAP+1)
                need(type(b) is bytes and 0<len(b)<=CAP and (declared is None or declared.isdecimal() and int(declared)==len(b)) and self.key.encode() not in b and self.clock()<self.deadline)
                return b
        finally:
            signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,prev)
