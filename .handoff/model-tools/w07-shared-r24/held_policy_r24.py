"""Supplemental Authz projection for retained FILE/Q04 objects (Windows x64).

This is a veto, never a grant. No path opens, user switching, DACL updates,
retries, issuance, persistent credentials or cached authorization. Supported:
ordinary single-link objects, simple mapped access allow/deny ACEs only.
Not an effective-rights proof: excludes SACL/MIC, privileges outside the
Authz result, parent replacement, other processes, and post-sample changes.
An independently configured launcher must supply the token and object pins.
"""
from contextlib import ExitStack
import ctypes as C
from ctypes import wintypes as W
from hashlib import sha256
from held_acl_r20 import (Hold, Sample, MAX_SD, OWNER_GROUP_DACL,
                          compare_held_boundary, require)
from role_rights_r21 import (TokenPin, current_token_pin, apis, bind, _fixed_token_probe,
                             TOKEN_QUERY, READ_RIGHTS, MUTATION_RIGHTS, ERROR_ACCESS_DENIED)

P, D, B = C.c_void_p, W.DWORD, W.BOOL
PD = C.POINTER(D)


class Request(C.Structure):
    _fields_ = [('desired', D), ('self_sid', P), ('object_types', P),
                ('count', D), ('optional', P)]


class Reply(C.Structure):
    _fields_ = [('count', D), ('granted', PD), ('sacl', PD), ('error', PD)]


class FileStandard(C.Structure):
    _fields_ = [('size', C.c_int64), ('end', C.c_int64), ('links', D),
                ('pending', W.BYTE), ('directory', W.BYTE)]


def _cleanup(fn, arg, expect_null=False):
    ok = fn(arg)
    require((not ok) if expect_null else bool(ok), "POLICY_RELEASE_UNKNOWN")


def _project(held, pin, token):
    k, a = apis()
    auth = C.WinDLL("authz.dll", winmode=0x800, use_last_error=True)
    info = bind(k,"GetFileInformationByHandleEx",B,P,C.c_int,P,D)
    std, tag = FileStandard(), (D*2)()
    require(info(held,1,C.byref(std),C.sizeof(std)) and std.links==1 and not std.pending
            and not std.directory and info(held,9,tag,C.sizeof(tag)) and not tag[0]&0x410,
            "POLICY_FILE_SHAPE")
    primary = _fixed_token_probe()._Windows()
    with ExitStack() as stack:
        token_h = primary.open(bind(k,"GetCurrentProcess",P)(), TOKEN_QUERY)
        stack.callback(primary.close, token_h)
        sample = primary.sample(token_h)
        expected = (1,token.token_id,token.authentication_id,token.modified_id)
        require(sample[0]==expected, "POLICY_TOKEN_DRIFT")
        sd, dacl = P(), P()
        get = bind(a,"GetSecurityInfo",D,P,C.c_int,D,P,P,P,P,C.POINTER(P))
        err = get(held,1,OWNER_GROUP_DACL,None,None,C.byref(dacl),None,C.byref(sd))
        if sd.value:
            stack.callback(_cleanup,bind(k,"LocalFree",P,P),sd,True)
        require(not err and sd.value and dacl.value and bind(a,"IsValidSecurityDescriptor",B,P)(sd)
                and bind(a,"IsValidAcl",B,P)(dacl), "POLICY_SD_UNKNOWN")
        size = bind(a,"GetSecurityDescriptorLength",D,P)(sd)
        require(20<=size<=MAX_SD and sha256(C.string_at(sd,size)).hexdigest()==pin.descriptor_sha256,
                "POLICY_SD_DRIFT")
        getace = bind(a,"GetAce",B,P,D,C.POINTER(P))
        for n in range(int.from_bytes(C.string_at(dacl,8)[4:6],"little")):
            ace = P()
            require(getace(dacl,n,C.byref(ace)) and ace.value, "POLICY_ACE_UNKNOWN")
            header = C.string_at(ace,8)
            require(header[0] in (0,1) and not header[7]&0xf0, "POLICY_UNSUPPORTED_ACE")
        rm, ctx = P(), P()
        init = bind(auth,"AuthzInitializeResourceManager",B,D,P,P,P,W.LPCWSTR,C.POINTER(P))
        # AUTHZ_RM_FLAG_NO_AUDIT for this isolated projection; no global audit changes.
        require(init(1,None,None,None,"W07 held object projection",C.byref(rm)) and rm.value,
                "POLICY_RM_UNKNOWN")
        stack.callback(_cleanup,bind(auth,"AuthzFreeResourceManager",B,P),rm)
        create = bind(auth,"AuthzInitializeContextFromToken",B,D,P,P,P,C.c_uint64,P,C.POINTER(P))
        require(create(0,token_h,rm,None,0,None,C.byref(ctx)) and ctx.value,
                "POLICY_CONTEXT_UNKNOWN")
        stack.callback(_cleanup,bind(auth,"AuthzFreeContext",B,P),ctx)
        check = bind(auth,"AuthzAccessCheck",B,D,P,P,P,P,P,D,P,P)
        out = {}
        for key, mask in (READ_RIGHTS | MUTATION_RIGHTS).items():
            req, granted, error = Request(mask), D(), D(0xffffffff)
            rep = Reply(1,C.pointer(granted),None,C.pointer(error))
            require(check(0,ctx,C.byref(req),None,sd,None,0,C.byref(rep),None),
                    "POLICY_PROJECTION_UNKNOWN")
            if error.value==0 and granted.value==mask:
                out[key]="WOULD_GRANT"
            elif error.value==ERROR_ACCESS_DENIED and granted.value==0:
                out[key]="WOULD_DENY"
            else:
                raise Hold("POLICY_REPLY_UNKNOWN")
        require(primary.sample(token_h)==sample, "POLICY_TOKEN_DRIFT")
        return out


def project_held_policy(held, pin, token):
    """Observation only. Never substitute for the lane's actual handle veto."""
    require(C.sizeof(P)==8 and type(pin) is Sample and type(token) is TokenPin, "POLICY_PINS")
    try:
        require(current_token_pin()==token, "ACTUAL_TOKEN_MISMATCH")
        compare_held_boundary(held,pin)
        projected = _project(held,pin,token)
        compare_held_boundary(held,pin)
        require(current_token_pin()==token, "ACTUAL_TOKEN_CHANGED")
        return projected
    except Hold:
        raise
    except Exception as exc:
        raise Hold("POLICY_SAMPLE_UNKNOWN") from exc


def veto_mutation(held, pin, token):
    """Additional rejection check only. Normal return confers no authority."""
    result=project_held_policy(held,pin,token)
    require(all(result[k]=="WOULD_GRANT" for k in READ_RIGHTS) and
            all(result[k]=="WOULD_DENY" for k in MUTATION_RIGHTS),"POLICY_NOT_READONLY")
