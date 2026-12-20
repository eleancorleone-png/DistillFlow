"""Typed public evidence roles, scoped missing-data diagnostics, deduplication."""
from collections import defaultdict
from hashlib import sha256, sha1
from pathlib import PurePosixPath
import re

STAGED = frozenset({"execution_prompt", "advice", "conditional_handoff", "draft"})
EXPANDABLE = frozenset({"governance","owner_decision","contract","receipt","validation","product_source","tool_registry"})
FULL = EXPANDABLE - {"receipt","tool_registry"}
PRIVATE = re.compile(r"(^|/)(private|secrets?|credentials?|\.env)([/_.-]|$)",re.I)


def role_for(path, declared=None):
    """Only typed provenance or narrow exact conventions assign public evidence roles.

    A basename containing a common word (strategy, prompt) is never a reason
    to suppress verified governance or to grant an unknown document authority.
    """
    p=PurePosixPath(path)
    bits=p.parts
    name=p.name.casefold()
    # Review drafts are never first-pass facts; only a caller that obtained a
    # matching fixed authority pin can distinguish a policy from a draft.
    if name.startswith(("draft-", "draft_","proposed-prompt")) or name.endswith(("-draft.md","-draft.json")) or "drafts" in bits:
        return "draft"
    if len(bits)>=4 and bits[:2]==(".handoff","checkpoints"):
        if name=="execution-prompt.md":
            return "execution_prompt"
        if name in ("conditional-handoff.md","handoff-prompt.md"):
            return "conditional_handoff"
        if name in ("prior-advice.md","prior-recommendation.md","strategy.md","recommendation.md","next-prompt.md"):
            return "advice"
    if declared:
        return declared
    if len(bits)>=4 and bits[:2]==(".handoff","checkpoints"):
        if name in ("receipt.json","integration-receipt.json","corrected-integration-receipt.json","deployment-status.json","engineering-receipt.json"):
            return "receipt"
        if name in ("owner-run-authorization.json","owner-scope-decision.json","owner-decision.json"):
            return "owner_decision"
    return "unknown"


def requirement(old, new):
    values={"deferred":0,"optional":1,"conditional":2,"required":3}
    return max((old or "deferred",new or "optional"),key=values.__getitem__)


def check_hash(raw, expected):
    if not expected:
        return True
    if expected.get("sha256") and sha256(raw).hexdigest()!=expected["sha256"]:
        return False
    if expected.get("git_blob") and sha1(f"blob {len(raw)}".encode()+b"\0"+raw).hexdigest()!=expected["git_blob"]:
        return False
    return True


def diagnostic(code, severity, claim, *, ref=None, path=None, status=None, scope_id=None, task_id=None, effect=None):
    row={"code":code,"severity":severity,"claim":claim,
         "disposition":"HOLD_OR_UNKNOWN_FOR_AFFECTED_CLAIM_ONLY" if severity in ("blocking","conflict") else "NO_AUTHORITY_INFERRED"}
    for k,v in (("ref",ref),("path",path),("status",status),("scope_id",scope_id),("task_id",task_id),("effect",effect)):
        if v is not None:
            row[k]=v
    return row


def diagnose_sources(rows):
    codes={"unavailable":"evidence_unavailable","invalid_content":"invalid_evidence",
           "digest_mismatch":"evidence_digest_mismatch","task_mismatch":"evidence_identity_mismatch",
           "withheld":"evidence_withheld","mismatch":"evidence_binding_mismatch"}
    out=[]
    for row in rows:
        status=row["status"]
        if status not in codes:
            continue
        critical=row.get("requirement") in ("required","conditional")
        severity=("conflict" if status in ("digest_mismatch","task_mismatch","invalid_content","mismatch") else "blocking") if critical else "advisory"
        for claim in row.get("claims") or ["unspecified_evidence"]:
            out.append(diagnostic(codes[status],severity,claim,ref=row["ref"],path=row["path"],
                                  status=status,scope_id=row.get("scope_id"),task_id=row.get("task_id"),
                                  effect=row.get("effect")))
    return out


def unique_originals(values, source_roles=None):
    """One body per SHA-256, all fixed identity/roles remain in the alias map."""
    source_roles=source_roles or {}
    by_hash=defaultdict(list)
    for key,value in sorted(values.items()):
        if value:
            raw=value.encode("utf-8")
            by_hash[sha256(raw).hexdigest()].append((key,value,len(raw)))
    output,aliases={},[]
    for digest,rows in sorted(by_hash.items()):
        key,body,size=rows[0]
        output[key]=body
        aliases.append({"sha256":digest,"body":key,"bytes":size,
            "sources":[{"key":k,"role":source_roles.get(k,"unknown")} for k,_,_ in rows]})
    return output,aliases
