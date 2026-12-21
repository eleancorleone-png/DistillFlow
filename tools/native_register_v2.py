"""Candidate guarded register-v2 adapter: no UI, host, or default trust anchors."""
from argparse import Namespace
from contextlib import contextmanager
import json
import os
import subprocess
import sys
from time import monotonic

from local_lifecycle import Challenge, Registered


def _commit_reply(fd, grant, challenge, *, write=os.write):
    wire=None if grant is None else grant.take(challenge)
    if wire is None:
        return False
    # Exactly one unbuffered call. A short write is terminal/uncertain.
    count=write(fd,wire)
    if type(count) is not int or count!=len(wire):
        raise OSError("INDETERMINATE_CONFIRMATION_WRITE")
    return True


_WINDOWS_REFUSAL = b"LOCAL_RESULT_REGISTRATION_HOLD\r\n"


def _clean_refusal(child):
    return (child.wait(timeout=2)==2 and child.stdout.read(1)==b""
            and child.stderr.read(len(_WINDOWS_REFUSAL))==_WINDOWS_REFUSAL
            and child.stderr.read(1)==b"")


@contextmanager
def _held_prepared_selection(entry,args,fs,root,launcher,guard,bodies,adapter,native,
                             before,original):
    with guard(str(args.selection),root,expected_entries=entry.ACL_ROOT_ENTRIES) as sealed:
        entry.need(sealed==before and entry._admit_selection(fs,args,adapter,launcher)==original)
        with entry._checked_tree(fs,args.selection,bodies,original,native):
            with guard(str(args.selection),root,expected_entries=entry.ACL_ROOT_ENTRIES) as checked:
                entry.need(checked==before and entry._admit_selection(fs,args,adapter,launcher)==original)
                yield


def _registration_core(entry, request, *, exchange, clock=monotonic):
    """Reuse an independently admitted fixed b20cee93 entry module.

    trusted lifecycle supplies permit(challenge), which can supply exactly one
    response at this owner's local write boundary. No callbacks from editor
    tools; no registration service or SDK serve is started. Context holds the
    guarded prepared selection during subsequent serving.
    """
    @contextmanager
    def register(selected):
        entry.need(os.name=="nt" and sys.flags.isolated and sys.flags.no_site
                   and sys.dont_write_bytecode)
        args=Namespace(**vars(request))
        args.action="register-and-prepare"
        args.confirm_prepare=True
        args.project_directory=selected.workspace
        args.project_id=selected.project
        args.current=selected.current
        args.expected_binding=selected.binding
        args.selection_sha256=None
        fs,root,launcher,guard,bodies,adapter,native=entry._inputs(args)
        entry.need(launcher==selected.launcher)
        role,fields=entry._registration_fields(args)
        entry.need(role=="register-v2")
        child=None
        launched=False
        registered=False
        sent=False
        env={name:os.environ[name] for name in ("SystemRoot","WINDIR","SystemDrive",
             "PATH","TEMP","TMP","APPDATA","LOCALAPPDATA","USERPROFILE") if name in os.environ}
        with entry._Budget(120) as budget:
            try:
                with guard(str(args.selection),root,personal_draft=True) as before:
                    # Spawn-time cap is conservative: product starts its own
                    # private 60 s deadline only once it creates the challenge.
                    start=clock()
                    with entry._request(role,fields) as (handle,info,nonce):
                        child=budget.child=subprocess.Popen(
                            [sys.executable,"-I","-B","-S",str(launcher),
                             "local-verify-result",role,handle],
                            startupinfo=info,close_fds=True,stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0,
                            cwd=root,env=env,shell=False)
                        launched=True
                    row=entry._bounded_line(child)
                    entry._confirm_frame(row,args.current,args.expected_binding)
                    deadline=min(start+60,clock()+45)
                    challenge=Challenge(selected,nonce,row["confirmation_id"],deadline)
                    fd=child.stdin.fileno()
                    # No await, queue, alternate writer or retry. The
                    # child rechecks its own deadline and publish guards.
                    try:
                        sent=exchange(fd,challenge)
                    except Exception as exc:
                        # A native write exception or short count can have had an effect.
                        raise entry.Uncertain() from exc
                    child.stdin.close()
                    if not sent:
                        raise entry.Refused()
                    pin=entry._receipt_pin(entry._bounded_line(child),nonce,args.current)
                    entry.need(child.wait(timeout=10)==0 and child.stdout.read(1)==b""
                               and child.stderr.read(1)==b"")
                    with guard(str(args.selection),root,personal_draft=True,
                               expected_entries={entry.SELECTION}) as after:
                        entry.need(after==before)
                        original=entry._stable_read(fs,args.selection/entry.SELECTION,16384)
                        entry.need(entry.pinned(original,pin))
                        kit=adapter.selected(args.selection,pin)
                        entry.need(kit.launcher==launcher and kit.project==args.project_id
                            and str(kit.workspace)==str(args.project_directory)
                            and kit.binding==args.expected_binding)
                    registered=True
                    budget.at_timeout=75
                    args.selection_sha256=pin
                    entry.need(entry._prepare(args,fs,root,launcher,guard,bodies,adapter,native,quiet=True)==0)
                    # Original no-delete root/ancestor handles remain held
                    # across preparation, re-open, tree checks and serving.
                    with _held_prepared_selection(entry,args,fs,root,launcher,guard,bodies,
                                                  adapter,native,before,original):
                        budget.finish()
                        yield kit,args.selection/"server",Registered(challenge,pin)
            except (Exception,KeyboardInterrupt) as exc:
                if registered:
                    # Producer registration is known; a companion preparation
                    # effect can still be uncertain. Never retry either.
                    raise RuntimeError("REGISTERED_SERVE_HOLD_75") from exc
                if not launched:
                    raise
                if sent or isinstance(exc, entry.Uncertain):
                    # Once any confirmation bytes may have reached the child, missing
                    # exact receipt remains UNKNOWN; no clean-denial downgrade.
                    raise entry.Uncertain() from exc
                try:
                    clean=_clean_refusal(child)
                    with guard(str(args.selection),root,personal_draft=True) as still_empty:
                        clean=clean and still_empty==before
                except (Exception,KeyboardInterrupt):
                    clean=False
                if not clean:
                    raise entry.Uncertain() from exc
                # Reaching this point proves no registration, not just a
                # refusal-looking transport error. Preserve native 73 type.
                raise entry.Refused() from None
            finally:
                if child is not None:
                    try:
                        if child.poll() is None:
                            child.kill()
                            child.wait(timeout=10)
                        for stream in (child.stdin,child.stdout,child.stderr):
                            if stream is not None:
                                stream.close()
                    except (Exception,KeyboardInterrupt) as exc:
                        if registered:
                            raise RuntimeError("REGISTERED_SERVE_HOLD_75") from exc
                        raise entry.Uncertain() from exc
    return register


def native_registration(entry, request, *, clock=monotonic):
    """Original synchronous adapter, retained for independent regression."""
    def register(selected, permit):
        def exchange(fd, challenge):
            return _commit_reply(fd, permit(challenge), challenge)
        return _registration_core(entry, request, exchange=exchange, clock=clock)(selected)
    return register
