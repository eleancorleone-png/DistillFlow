"""Windows integration evidence ONLY. R26 Delivery/Commission with R27 entry.

Reuse real FILE dependencies, HMAC PID pipe, native B23 and R26 CNG signing.
Synthetic pins/ACL veto and synthetic peer identities. The continuity channel
is a test pipe, NOT TLS. Its SQLite register shares the host's rollback domain.
"""
from contextlib import ExitStack, closing
from dataclasses import replace
from hashlib import sha256
import json, msvcrt, os, socket, sqlite3, ssl, sys, threading
from multiprocessing.connection import Client, Listener
from pathlib import Path
from time import monotonic_ns
from types import SimpleNamespace
from unittest.mock import patch

if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and sys.flags.no_site
        and sys.platform=="win32" and len(sys.argv)==6):
    raise SystemExit("python -I -B -S test_native_file_r27.py BIN B23_SHA SHARED FILE R27")
shared, base, addition = (Path(p).resolve(strict=True) for p in sys.argv[3:])
sys.path[:0] = list(map(str,(base,shared,addition)))
from test_file_commission_r26 import (Commission, Fixture, AuthoritySnapshot, Authority,
    FileAssembly, Witness, sample_held_windows_object, p, d, m)
import state_continuity_r26 as old
import file_entry_r27 as entry
import channel_r27 as ch
import witness_r27 as service
assert Path(m.__file__).resolve() == base/"file_commission_r26.py"
assert Path(old.__file__).resolve() == shared/"state_continuity_r26.py"
assert sha256((Path(sys.argv[1])/"df_file_e2_b23.dll").read_bytes()).hexdigest() == sys.argv[2]

# Test transport for the *external* loan only. Does not replace the FILE pipe.
class PipeModel:
    family = socket.AF_INET
    session_reused = False

    def __init__(self, wire, profile, server):
        self.wire, self.profile, self.server_side = wire, profile, server
        self.server_hostname = profile.address
        self.context = SimpleNamespace(verify_mode=ssl.CERT_REQUIRED,check_hostname=True,
                protocol=ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
        self.server = (profile.address,profile.port)
        self.client = ("192.0.2.40",54321)

    def pending(self): return 0
    def version(self): return "TLSv1.3"
    def selected_alpn_protocol(self): return self.profile.alpn
    def getsockname(self): return self.server if self.server_side else self.client
    def getpeername(self): return self.client if self.server_side else self.server
    def getpeercert(self,binary_form): return b"client" if self.server_side else b"server"
    def settimeout(self,n): self.timeout=n
    def sendall(self,data): self.wire.send_bytes(data)
    def close(self): self.wire.close()
    def recv(self,n):
        if not self.wire.poll(self.timeout):
            raise TimeoutError
        return self.wire.recv_bytes(n)

model = SimpleNamespace(SSLSocket=PipeModel, CERT_REQUIRED=ssl.CERT_REQUIRED,
            PROTOCOL_TLS_SERVER=ssl.PROTOCOL_TLS_SERVER,PROTOCOL_TLS_CLIENT=ssl.PROTOCOL_TLS_CLIENT)

def live(wire,profile,server):
    return ch.LiveAuthority(profile,ch.COMMISSION,monotonic_ns()+30_000_000_000,
                            PipeModel(wire,profile,server))

def child(control,wire,address,ordinary,opts,secret,offline):
    with Client(address,family="AF_PIPE") as peer, ordinary.open("rb",buffering=0) as loan:
        h = msvcrt.get_osfhandle(loan.fileno())
        control.send(sample_held_windows_object(h))
        cfg, launch, profile = control.recv()
        checks = []
        def veto(handle,descriptor,token):
            assert handle==h and token==cfg.order.token and descriptor==cfg.order.descriptor
            checks.append(1)
            return True
        with os.fdopen(os.dup(loan.fileno()),"rb",buffering=0) as monitor, \
                patch.object(d,"require_protected_reader",veto), \
                patch.object(m,"current_token_pin",return_value=cfg.order.token), \
                patch.object(ch,"ssl",model):
            assert monitor.tell()==0
            try:
                result=entry.commission_once(loan,peer,config=cfg,profile=profile,
                      live=None if offline else live(wire,profile,False),
                      launch=launch,secret=secret,now=lambda:10,**opts)
            except entry.Hold as exc:
                result=str(exc)
            assert loan.closed and peer.closed
            if not offline:
                assert wire.closed
            control.send((result,monitor.tell(),len(checks)))

def run(case):
    c,a=case.c,case.a
    signer=Witness()
    case.addCleanup(signer.temp.cleanup)
    opts={k:v for k,v in case.opts.items() if k not in
             ("journal","approved","authority_path","custody_path","protected_install")}
    path=case.db.with_name("order.sqlite")
    authority=Authority.create_new(path,p(101))
    stores=(path,case.db,case.opts["authority_path"],case.opts["custody_path"])
    outside=case.db.with_name("simulated_external.sqlite")
    verifier=replace(m.current_token_pin(),elevated=False,sid="S-1-5-21-101",
                     authentication_id=(101,0),token_id=(111,0))
    reader=replace(verifier,sid="S-1-5-21-102",authentication_id=(102,0),token_id=(112,0))
    exe=sha256(Path(sys.executable).read_bytes()).digest()
    original=sha256(c.ordinary.read_bytes()).digest()
    def snapshot_b():
        return tuple(s.read_bytes() for s in stores)
    def phase():
        with closing(sqlite3.connect(outside.as_uri()+"?mode=ro",uri=True)) as db:
            return db.execute("select phase from tickets").fetchall()
    observations=[]
    with ExitStack() as outer:
        f=Fixture(outer,FileAssembly(a.enrollment,a.returned_pin,a.original_binding,c.expected_bundle))
        heads=(*f.scope,*(s.digest for s in f.sources))
        # One pinned verifier per host process. Denials must precede terminal issuance.
        snapshot=AuthoritySnapshot(*f.sources,*f.scope,*f.roles,lambda:10,case.home,lambda:heads)
        for mode in ("new","restored_live","joint_restore_no_live"):
            with ExitStack() as stack:
                listener=stack.enter_context(Listener(family="AF_PIPE"))
                control,remote=case.ctx.Pipe()
                wire,client=case.ctx.Pipe()
                for channel in (control,remote,wire,client):
                    stack.enter_context(channel)
                offline=mode=="joint_restore_no_live"
                secret=os.urandom(32)
                proc=case.ctx.Process(target=child,args=(remote,client,listener.address,c.ordinary,
                                                          opts,secret,offline))
                proc.start()
                remote.close()
                client.close()
                try:
                    peer=stack.enter_context(listener.accept())
                    assert control.poll(10)
                    descriptor=control.recv()
                    if mode=="new":
                        order=d.Order(d.order_store_id(path),p(101),snapshot.admitted_cut,descriptor,reader)
                        assert authority.grant(a.enrollment.attempt,order.binding(a),9,20,
                                               now=lambda:10,floor=0)==1
                        cfg=m.Installation(p(103),signer.key,case.home,*stores,
                                           tuple(map(d.order_store_id,stores)),1,order,a,c.expected_bundle,p(104))
                        profile=ch.Profile(p(21),p(22),cfg.public_key,*cfg.scope(),"192.0.2.18",8643,
                                           sha256(b"server").digest(),sha256(b"client").digest())
                        slot=sha256(old._TAG+b"slot"+bytes([old._LANES["FILE"]])+profile.project+profile.ticket).digest()
                        with closing(sqlite3.connect(outside)) as db:
                            db.executescript(service.SCHEMA)
                            db.execute("INSERT INTO installation VALUES(1,?,?,?,?,?)",
                                (profile.domain,profile.store_id,profile.public_key,
                                 profile.server_der_sha256, profile.client_der_sha256))
                            db.execute("INSERT INTO tickets VALUES(?,?,?,'NEW',NULL)",
                                       (slot,profile.binding,profile.floor))
                            db.commit()
                        before=snapshot_b()
                        prior=outside.read_bytes()
                    else:
                        assert descriptor==order.descriptor
                        for s,raw in zip(stores,before):
                            if s.read_bytes()!=raw:
                                s.write_bytes(raw)
                        assert snapshot_b()==before
                        if offline:
                            outside.write_bytes(prior)
                    expected="NEW" if mode!="restored_live" else "COMMITTED"
                    assert phase()==[(expected,)]
                    initial=outside.read_bytes()
                    launch=m.Launch(proc.pid,os.getpid(),verifier,exe,exe,os.urandom(32))
                    faults=[]
                    def serve():
                        try:
                            service.serve(profile=profile,live=live(wire,profile,True),path=outside,sign=signer.sign)
                        except Exception as exc:
                            faults.append(str(exc))
                    with patch.object(ch,"ssl",model),patch.object(m,"current_token_pin",return_value=verifier):
                        if not offline:
                            worker=threading.Thread(target=serve,daemon=True)
                            worker.start()
                        control.send((cfg,launch,profile))
                        try:
                            m.serve_once(peer,config=cfg,launch=launch,secret=secret,
                                         snapshot=snapshot,pair=f.pair(),handoff=opts["handoff"])
                        except d.Hold:
                            assert mode!="new"
                        else:
                            assert mode=="new"
                        if not offline:
                            worker.join(10)
                            assert not worker.is_alive()
                    assert control.poll(10)
                    result,pos,checks=control.recv()
                    proc.join(10)
                    assert proc.exitcode==0
                    assert sha256(c.ordinary.read_bytes()).digest()==original
                    if mode=="new":
                        assert result["lane"]=="Q03_FILE" and c.expected_bundle.hex() in result["r3_e2"]
                        assert checks==4 and not faults and phase()==[("COMMITTED",)]
                        assert d.inspect_ordered(path,order,1,a,opts["ref"].original,case.db)[0]=="ORDERED_LOCAL_NO_RETRY"
                    else:
                        assert faults==([] if offline else ["R27_UNKNOWN_NO_RETRY"]),faults
                        assert result=="R27_HOLD_UNKNOWN_NO_RETRY" and pos==0 and checks==0
                        assert snapshot_b()==before and outside.read_bytes()==initial
                    observations.append(dict(mode=mode,phase=phase()[0][0],cursor=pos,
                         veto_calls=checks,application_unchanged=snapshot_b()==before,
                         outcome="R1_CANDIDATE" if mode=="new" else result))
                finally:
                    if proc.is_alive():
                        proc.kill()
                        proc.join()
                    proc.close()
    return observations

if __name__=="__main__":
    Commission.setUpClass()
    case=Commission("test_two_party_local_candidate")
    try:
        case.setUp()
        obs=run(case)
    finally:
        case.doCleanups()
    print(json.dumps(dict(status="PASS",observations=obs,b23_sha256=sys.argv[2],
        native_hmac_pid_pipe=True,test_role_pins=True,test_acl_veto=True,test_tls_transport=True,
        real_roles=False,independent_rollback_proven=False,accepted=False),sort_keys=True))
