"""Extract a narrow local observed-writer candidate, never a custody proof.

Input: already authorized, exact-leaf bounded Security event XML and an
independently bounded process-lifetime matcher. Does not query logs, alter
audit/SACL policy, launch ETW, trust file ownership or promote absence.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import re
import xml.etree.ElementTree as ET

NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
PROVIDER = "Microsoft-Windows-Security-Auditing"
PROVIDER_ID = "{54849625-5478-4994-a5ba-3e3b0328c30d}"
SUCCESS = 0x0020000000000000
SID = re.compile(r"S-1-[0-9]+(?:-[0-9]+){1,14}", re.ASCII)
HEX = re.compile(r"0[xX][0-9a-fA-F]{1,16}", re.ASCII)


@dataclass(frozen=True)
class LocalWriteObservation:
    record_id: int
    utc: datetime
    subject_sid: str
    logon_id: int
    process_id: int
    process_name: str
    handle: int
    write_mask: int
    source_sha256: str


def utc_text(s):
    if type(s) is not str or not s.endswith("Z"):
        raise ValueError("UTC-required")
    return datetime.fromisoformat(s[:-1] + "+00:00")


def hexfield(s):
    if not HEX.fullmatch(s):
        raise ValueError("invalid hex")
    return int(s[2:], 16)


def match_4663(raw, *, leaf, after, before, initial_record):
    if (type(raw) is not bytes or not 0 < len(raw) <= 16384 or
            b"<!" in raw or b"\0" in raw):
        return None
    try:
        event = ET.fromstring(raw.decode("utf-8"))
        if event.tag != NS+"Event":
            return None
        sys = event.find(NS+"System")
        data = event.find(NS+"EventData")
        if sys is None or data is None:
            return None
        p = sys.find(NS+"Provider")
        stamp = sys.find(NS+"TimeCreated")
        if (p is None or stamp is None or p.get("Name") != PROVIDER or
                (p.get("Guid") or "").lower() != PROVIDER_ID or
                sys.findtext(NS+"EventID") != "4663" or
                sys.findtext(NS+"Channel") != "Security" or
                not hexfield(sys.findtext(NS+"Keywords","")) & SUCCESS):
            return None
        record = sys.findtext(NS+"EventRecordID", "")
        if not re.fullmatch(r"[0-9]{1,20}", record, re.ASCII):
            return None
        record_id = int(record)
        instant = utc_text(stamp.get("SystemTime"))
        if record_id <= initial_record or not after <= instant <= before:
            return None
        kv = {}
        for child in data.findall(NS+"Data"):
            k = child.get("Name")
            if not k or k in kv:
                return None
            kv[k] = child.text or ""
        if kv["ObjectType"] != "File" or kv["ObjectName"] != leaf:
            return None  # exact pre-pinned spelling, never infer an alias
        mask = hexfield(kv["AccessMask"]) & 6
        pid, handle, logon = (hexfield(kv[k]) for k in ("ProcessId","HandleId","SubjectLogonId"))
        sid, image = kv["SubjectUserSid"], kv["ProcessName"]
        if (not mask or not 0 < pid < 2**32 or not handle or not logon or
                not SID.fullmatch(sid) or sid == "S-1-0-0" or
                not image or image in ("-", "System") or len(image) > 1024):
            return None
        return LocalWriteObservation(record_id,instant,sid,logon,pid,image,handle,
                                     mask,sha256(raw).hexdigest())
    except (ValueError, KeyError, ET.ParseError, OverflowError, TypeError):
        return None


def classify(records, *, leaf, after, before, initial_record,
             independently_match_process_lifetime):
    # The caller independently authenticates log provenance and supplies boot /
    # creation correlation. This module cannot prove audit coverage.
    if (type(records) not in (list,tuple) or len(records)>64 or
            not isinstance(after,datetime) or not isinstance(before,datetime) or
            after.tzinfo != timezone.utc or before.tzinfo != timezone.utc or
            not after < before or (before-after).total_seconds()>120 or
            type(initial_record) is not int or initial_record<0 or
            type(leaf) is not str or not re.fullmatch(
                r"[A-Za-z]:\\(?:[^\\:*?<>|\x00]+\\)+[^\\:*?<>|\x00]+\.etl",leaf,re.ASCII) or
            not callable(independently_match_process_lifetime)):
        return "WRITER_UNVERIFIED", ()
    candidates = {}
    for record in records:
        obs=match_4663(record,leaf=leaf,after=after,before=before,initial_record=initial_record)
        if obs is None:
            continue
        if obs.record_id in candidates and obs!=candidates[obs.record_id]:
            return "WRITER_UNVERIFIED", ()
        try:
            if independently_match_process_lifetime(obs) is not True:
                return "WRITER_UNVERIFIED", ()
        except Exception:
            return "WRITER_UNVERIFIED", ()
        candidates[obs.record_id]=obs
    found=tuple(candidates[k] for k in sorted(candidates))
    if not found or len({(x.subject_sid,x.logon_id,x.process_id,x.process_name) for x in found})!=1:
        return "WRITER_UNVERIFIED", ()
    return "LOCAL_WRITE_ACCESS_OBSERVED_NOT_EXCLUSIVE", tuple(x.source_sha256 for x in found)
