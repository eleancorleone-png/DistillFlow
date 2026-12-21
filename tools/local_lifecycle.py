"""Local composition of pinned guards and existing one-owner writer.

No trust anchor or public launcher here: only a trusted local composition root
may supply the preparation, guarded registration, reader and native callbacks.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import math
from pathlib import PurePath
import re
from threading import get_ident
from time import monotonic

from production_read_session import TOOL, create_session
from windows_pipe_writer import Control, Outcome, WindowsPipeWriter

@dataclass(frozen=True, repr=False)
class Selection:
    launcher: PurePath
    workspace: PurePath
    project: str
    current: str
    binding: str

@dataclass(frozen=True, repr=False)
class Challenge:
    selection: Selection
    nonce: str
    confirmation_id: str
    deadline: float

@dataclass(frozen=True, repr=False)
class VisibleDecision:
    accepted: bool
    challenge: Challenge

@dataclass(frozen=True, repr=False)
class Registered:
    challenge: Challenge
    descriptor_sha256: str

def _valid(s):
    return (type(s) is Selection and isinstance(s.launcher,PurePath) and s.launcher.is_absolute()
            and isinstance(s.workspace,PurePath) and s.workspace.is_absolute()
            and type(s.current) is str and s.current in ("ORIGINAL","REVISION")
            and type(s.project) is str
            and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",s.project)
            and type(s.binding) is str and re.fullmatch(r"[0-9a-f]{64}",s.binding))

def _matches(kit, selection):
    return (kit.launcher==selection.launcher and kit.workspace==selection.workspace
            and kit.project==selection.project and kit.binding==selection.binding)

class _SingleReply:
    __slots__=("_claim",)
    def __init__(self, claim):
        self._claim=claim

    def take(self, challenge):
        claim,self._claim=self._claim,None
        return None if claim is None else claim(challenge)

@dataclass(frozen=True, repr=False)
class RequestPort:
    list_tools: object
    invoke_and_publish: object
    stop: object

def _make_lifecycle(*,owned=False,**options):
    return _lifecycle(owned=owned,**options)


def create_local_lifecycle(**options):
    return _make_lifecycle(**options)


def _lifecycle(*, verified_reader=None, trusted_prepare=None,
                           ask_native=None, verified_registration=None,
                           pipe=None, native_codes=None, drain_control=None,
                           clock=monotonic, consent_seconds=45,owned=False):
    """Return hidden local consent context and tool-facing owner port.

    `trusted_prepare` uses the trusted installed picker/guard. `ask_native`
    stands for second native consent bound to that exact project/current/binding;
    VisibleDecision is correlation data, NOT authority. `verified_registration(selection, permit)`
    holds a single real child/guard context, calls permit only after verifying
    that child's exact challenge, immediately takes and sends the grant at the owned write boundary,
    and yields (verified kit, directory, producer receipt) only upon confirmed
    write. Denial yields None. Native 74/75/UNKNOWN must propagate, not become
    refusal. This module cannot independently authenticate synthetic adapters.
    If these cannot be supplied by an admitted native bootstrapping path, leave
    them unset. No existing SDK serve is invoked by this helper.
    """
    owner=get_ident()
    admitted = (all(callable(cb) for cb in (verified_reader, trusted_prepare, ask_native,
                                           verified_registration, drain_control))
                and (owned or (pipe is not None and native_codes is not None))
                and type(consent_seconds) in (int,float) and 0<consent_seconds<=45)
    def owner_only():
        if get_ident()!=owner:
            raise RuntimeError("TRANSPORT_OWNER_REQUIRED")
    def now():
        t=clock()
        if type(t) not in (int,float) or not math.isfinite(t):
            raise ValueError("HOLD_CLOCK")
        return t

    def reader(**args):
        # Never called when absent anchors leave the tool list closed.
        return verified_reader(**args)

    startup_deadline=now()+600
    editor, local=create_session(verified_reader=reader,startup_timeout=600,
                                 session_timeout=120,clock=now)
    writer=WindowsPipeWriter(pipe,native_codes=native_codes,take_current=local.take_current,
                             poll_phase=local.poll_phase,stop=editor.eof,drain_control=drain_control) if admitted and not owned else None
    begun=False

    @contextmanager
    def confirm():
        nonlocal begun
        owner_only()
        if not admitted or begun:
            local.decline()
            yield False
            return
        begun=True
        permitted = None
        asked = False
        repeated = False
        def check_open():
            try:
                return (now()<startup_deadline and local.poll_phase()=="NO_GRANT"
                        and drain_control(None) is Control.CLEAR)
            except Exception:
                return False

        def permit(challenge):
            nonlocal asked, permitted, repeated
            owner_only()
            if asked:
                repeated=True
                local.decline()
                return None
            asked=True
            if (type(challenge) is not Challenge or challenge.selection!=selection
                    or type(challenge.nonce) is not str
                    or not re.fullmatch(r"[a-f0-9]{32}",challenge.nonce)
                    or type(challenge.confirmation_id) is not str
                    or not re.fullmatch(r"[a-f0-9]{32}",challenge.confirmation_id)
                    or type(challenge.deadline) not in (float,int)
                    or not math.isfinite(challenge.deadline) or not check_open()):
                return None
            start=now()
            if not start<challenge.deadline<=start+45:
                return None
            decision=ask_native(challenge)
            finish=now()
            if (type(decision) is not VisibleDecision or decision.accepted is not True
                    or decision.challenge!=challenge
                    or not start<=finish<min(challenge.deadline,start+consent_seconds)
                    or not check_open() or now()>=min(challenge.deadline,start+consent_seconds)):
                return None
            def claim(observed):
                nonlocal permitted
                owner_only()
                if (observed!=challenge or repeated or not check_open()
                        or not start<=now()<min(challenge.deadline,start+consent_seconds)):
                    return None
                permitted=challenge
                return ("CONFIRM REGISTER "+challenge.confirmation_id+"\n").encode("ascii")
            return _SingleReply(claim)

        try:
            selection=trusted_prepare()
            if not _valid(selection) or not check_open():
                local.decline()
                yield False
                return
            with verified_registration(selection,permit) as completed:
                if completed is None:
                    if permitted is not None or repeated:
                        raise RuntimeError("HOLD_REGISTRATION_OUTCOME_UNKNOWN")
                    local.decline()
                    yield False
                    return
                kit,directory,receipt=completed
                if (permitted is None or repeated or type(receipt) is not Registered
                        or receipt.challenge!=permitted
                        or type(receipt.descriptor_sha256) is not str
                        or not re.fullmatch(r"[a-f0-9]{64}",receipt.descriptor_sha256)
                        or not _matches(kit,selection)):
                    raise RuntimeError("HOLD_REGISTRATION_RECEIPT_UNVERIFIED")
                if not check_open():
                    raise RuntimeError("REGISTERED_SERVE_HOLD_75")
                with local.bind_confirmed(kit,directory=directory) as bound:
                    if not bound:
                        raise RuntimeError("REGISTERED_SERVE_HOLD_75")
                    yield True
        finally:
            local.decline()

    def list_tools():
        owner_only()
        return editor.list_tools()
    def stop():
        owner_only()
        editor.eof()
    def invoke_and_publish(request_id,name,arguments):
        owner_only()
        if (writer is None or type(request_id) not in (int,str)
                or name!=TOOL or type(arguments) is not dict or arguments
                or not writer.permit_read(request_id)):
            return Outcome.SUPPRESSED
        # No ticket or private locator crosses the tool-facing port.
        ticket=editor.invoke(name,arguments)
        if ticket is None:
            return Outcome.SUPPRESSED
        return writer.publish(request_id=request_id,ticket=ticket)
    return (editor,local,confirm) if owned else (RequestPort(list_tools,invoke_and_publish,stop), confirm)
