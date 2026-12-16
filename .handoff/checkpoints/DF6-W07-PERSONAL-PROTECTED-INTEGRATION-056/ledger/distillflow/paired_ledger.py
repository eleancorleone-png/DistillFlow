"""W07 read-only verification of externally sealed paired evidence.

Uses the canonical per-arm directory emitted by meter.IndependentCollector;
this module neither observes physical events nor acquires/authorizes trust.
Input digests must be independently retained and supplied by the reviewer,
not learned from the evidence blobs or chosen by the candidate. Qualification,
current-cut authority, completeness of actual capture and acceptance are external.
"""
import json

from .state import canonical, digest

_MAX_BYTES = 2 * 1024 * 1024
_MAX_ROWS = 4096
_ARMS = ("baseline", "candidate")
_ACTIONS = ("read", "send", "dereference")
_COORD = ("step", "source", "revision", "acl_epoch")
_EVENT = set(_COORD) | {
    "task", "pair", "arm", "contract", "event_id", "action", "span", "tokens",
}


def _fields(row, keys):
    return type(row) is dict and row.keys() == set(keys)


def _int(value):
    return type(value) is int and 0 <= value <= (1 << 63) - 1


def _id(value):
    return type(value) is str and 0 < len(value) <= 256 and value.isprintable()


def _coordinate(row):
    return all(_id(row[k]) for k in _COORD[:3]) and _int(row["acl_epoch"])


def _span(x):
    return type(x) is list and len(x) == 2 and all(map(_int, x)) and x[0] < x[1]


def _contains(outer, inner):
    return outer[0] <= inner[0] < inner[1] <= outer[1]


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def _open(raw, pinned):
    if type(raw) is not bytes or not 0 < len(raw) <= _MAX_BYTES:
        raise ValueError("bad input size")
    if type(pinned) is not str or digest(raw) != pinned:
        raise ValueError("digest mismatch")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    if canonical(data) != raw or type(data) is not dict:
        raise ValueError("not canonical object")
    return data


def _indexed(rows, field, valid):
    if type(rows) is not list or len(rows) > _MAX_ROWS:
        raise ValueError("invalid rows")
    result = {}
    for row in rows:
        if not valid(row) or not _id(row[field]) or row[field] in result:
            raise ValueError("invalid or duplicate row")
        result[row[field]] = row
    return result


def _same(row, other):
    return all(row[k] == other[k] for k in _COORD)


def reconcile_pair(*, registration, registration_sha256, custody, custody_sha256,
                   directories):
    """Check (bytes, independently pinned digests), without reading files.

    Registration fixes both arms, one task/pair/contract and each required
    fragment: id, step, source, revision, ACL epoch, byte span
    [start, end), and per-arm need-before sequence. Separately sealed custody
    binds registration digest, one current-cut label, each directory digest,
    explicit arm capture completeness and independent fragment availability/
    event allocations. Allocation spans are byte coordinates, never token
    estimates; tokens are supplied independently per physical event/fragment.
    Matching only describes the packet at its asserted cut. This API neither
    verifies liveness nor independently qualifies capture coverage or an
    improvement claim. Hash pins are not themselves evidence of completeness.
    """
    issues, violations = [], []
    output = {"state": "UNKNOWN", "issues": issues, "observed_failures": violations,
              "known_physical_tokens_by_arm": {arm: None for arm in _ARMS},
              "matched_reported_totals_by_arm": None, "comparison_eligible": False,
              "cut_freshness_verified": False, "capture_coverage_verified": False,
              "authority_proven": False, "formal_acceptance": False}
    try:
        reg = _open(registration, registration_sha256)
        seal = _open(custody, custody_sha256)
        if not _fields(reg, ("profile", "task", "pair", "contract", "arms", "fragments")) or (
                reg["profile"] != "DF.W07.PAIRED-REGISTRATION/1" or
                reg["arms"] != list(_ARMS) or not all(
                    _id(reg[k]) for k in ("task", "pair", "contract"))):
            raise ValueError("registration schema")
        fragments = _indexed(reg["fragments"], "id", lambda r: _fields(
            r, ("id", *_COORD, "span", "need_before")) and _coordinate(r) and
            _span(r["span"]) and _fields(r["need_before"], _ARMS) and
            all(map(_int, r["need_before"].values())))
        if not fragments or not _fields(seal, ("profile", "registration_sha256", "cut", "arms")) or (
                seal["profile"] != "DF.W07.PAIRED-CUSTODY-INDEX/1" or
                seal["registration_sha256"] != registration_sha256 or
                not _id(seal["cut"]) or not _fields(seal["arms"], _ARMS)):
            raise ValueError("custody binding")
        if type(directories) is not dict or not directories.keys() <= set(_ARMS):
            raise ValueError("directory arguments")
    except (ValueError, TypeError, RecursionError, OverflowError):
        issues.append("REGISTRATION_OR_CUSTODY_UNVERIFIED")
        return output

    seen_events, duplicate_ids = {}, set()
    known = {arm: {action: [] for action in _ACTIONS} for arm in _ARMS}
    covered = {arm: False for arm in _ARMS}
    for arm in _ARMS:
        record = seal["arms"][arm]
        if not _fields(record, ("directory_sha256", "complete", "availability", "partitions")):
            issues.append(arm + ":INVALID_CUSTODY_ARM")
            continue
        if record["complete"] is not True:
            issues.append(arm + ":CAPTURE_INCOMPLETE")

        # Preserve independently verified access failures even if meter data is
        # absent or a different fragment record conflicts.
        raw_avail = record["availability"]
        if type(raw_avail) is not list or len(raw_avail) > _MAX_ROWS:
            issues.append(arm + ":INVALID_AVAILABILITY_ROWS")
            raw_avail = []
        avail, duplicate = {}, set()
        for row in raw_avail:
            if not _fields(row, ("fragment_id", *_COORD, "state", "available_seq")) or not (
                    _id(row["fragment_id"]) and _coordinate(row)):
                issues.append(arm + ":INVALID_AVAILABILITY")
                continue
            fid = row["fragment_id"]
            if fid in avail:
                duplicate.add(fid)
            avail[fid] = row
        if duplicate:
            issues.append(arm + ":DUPLICATE_AVAILABILITY")
        if set(avail) - set(fragments):
            issues.append(arm + ":UNREGISTERED_AVAILABILITY")
        for fid, frag in fragments.items():
            row = avail.get(fid)
            if fid in duplicate or row is None or not _same(row, frag):
                issues.append(arm + ":UNVERIFIED_FRAGMENT:" + fid)
                continue
            if row["state"] == "AVAILABLE" and _int(row["available_seq"]):
                if row["available_seq"] >= frag["need_before"][arm]:
                    violations.append(arm + ":LATE:" + fid)
            elif row["state"] in ("DENIED", "UNAVAILABLE") and row["available_seq"] is None:
                violations.append(arm + ":" + row["state"] + ":" + fid)
            else:
                issues.append(arm + ":UNVERIFIED_FRAGMENT:" + fid)

        try:
            directory = _open(directories.get(arm), record["directory_sha256"])
            scope = [reg["task"], reg["pair"], arm, reg["contract"]]
            if not _fields(directory, ("scope", "events", "conflicts")) or (
                    directory["scope"] != scope or type(directory["events"]) is not dict or
                    type(directory["conflicts"]) is not dict or
                    len(directory["events"]) > _MAX_ROWS or len(directory["conflicts"]) > _MAX_ROWS):
                raise ValueError("directory scope")
        except (ValueError, TypeError, RecursionError, OverflowError):
            issues.append(arm + ":UNVERIFIED_DIRECTORY")
            continue

        conflicts = set()
        conflict_malformed = False
        for h, r in directory["conflicts"].items():
            if not _fields(r, _EVENT) or not _id(r["event_id"]) or digest(canonical(r)) != h:
                issues.append(arm + ":INVALID_CONFLICT_RECORD")
                conflict_malformed = True
                break
            conflicts.add(r["event_id"])
        if conflict_malformed:
            continue
        covered[arm] = record["complete"] is True
        if conflicts:
            issues.append(arm + ":EVENT_CONFLICT")

        evs = {}
        for eid, ev in directory["events"].items():
            if not _fields(ev, _EVENT) or not _id(eid) or ev["event_id"] != eid or (
                    [ev[k] for k in ("task", "pair", "arm", "contract")] != scope or
                    not _coordinate(ev) or not _span(ev["span"]) or ev["action"] not in _ACTIONS or
                    ev["tokens"] is not None and not _int(ev["tokens"])):
                issues.append(arm + ":INVALID_EVENT")
                continue
            if eid in seen_events:
                duplicate_ids.add(eid)
                issues.append("CROSS_ARM_EVENT_ID:" + eid)
            seen_events[eid] = arm
            if eid in conflicts:
                continue
            evs[eid] = ev
            if ev["tokens"] is None:
                issues.append(arm + ":UNKNOWN_EVENT_TOKENS:" + eid)
            else:
                known[arm][ev["action"]].append((eid, ev["tokens"]))

        try:
            rows = _indexed(record["partitions"], "event_id", lambda r: _fields(
                r, ("event_id", "event_sha256", "allocations")))
            if set(rows) != set(evs):
                issues.append(arm + ":PARTITIONS_DO_NOT_COVER_EVENTS")
            for eid, row in rows.items():
                ev = evs.get(eid)
                if ev is None or row["event_sha256"] != digest(canonical(ev)) or ev["tokens"] is None:
                    issues.append(arm + ":UNBOUND_PARTITION:" + eid)
                    continue
                pieces = _indexed(row["allocations"], "fragment_id", lambda p: _fields(
                    p, ("fragment_id", "span", "tokens")) and _span(p["span"]) and _int(p["tokens"]))
                cursor, total = ev["span"][0], 0
                for fid, piece in sorted(pieces.items(), key=lambda item: item[1]["span"]):
                    frag = fragments.get(fid)
                    if frag is None or not _same(frag, ev) or not _contains(
                            frag["span"], piece["span"]) or piece["span"][0] != cursor:
                        break
                    cursor, total = piece["span"][1], total + piece["tokens"]
                else:
                    if cursor == ev["span"][1] and total == ev["tokens"]:
                        continue
                issues.append(arm + ":UNVERIFIED_PARTITION:" + eid)
        except (ValueError, TypeError, RecursionError, OverflowError):
            issues.append(arm + ":INVALID_PARTITION_ROWS")

    for arm in _ARMS:
        observed = {}
        for action, rows in known[arm].items():
            counts = [tokens for eid, tokens in rows if eid not in duplicate_ids]
            observed[action] = sum(counts) if counts else None
        if any(v is not None for v in observed.values()):
            output["known_physical_tokens_by_arm"][arm] = observed

    if violations:
        output["state"] = "FAIL"
    elif not issues and all(covered.values()):
        output["state"] = "MATCHED_FOR_REVIEW_ONLY"
        # Never turn an empty or absent observed action into a physical zero:
        # this consumer cannot check plan/coverage or prove an asserted cut live.
        output["matched_reported_totals_by_arm"] = output["known_physical_tokens_by_arm"].copy()
    return output
