"""Bounded, snapshot-rooted evidence traversal for DF-AEM-002."""
from collections import deque
import re
import strategy
import aem002_delta as delta

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_ROUND = re.compile(r"(?<![a-z0-9])R([0-9]{2,3})(?![0-9])", re.I)
_LANE = re.compile(r"(?<![a-z0-9])(Q0[1-4](?:[-_](?:RT|FILE))?)(?![a-z0-9])", re.I)
_TASK = re.compile(r"[a-z0-9][a-z0-9_.-]{0,159}\Z", re.I)
_RESTRICTED_PATH = re.compile(r"(^|/)(private|secrets?|credentials?|\.env)([/_.-]|$)", re.I)
_RECEIPT_NAME = re.compile(r"(?:(?:[a-z0-9_-]+-)?receipt|[a-z0-9_-]+-integration|deployment-status)\.json\Z", re.I)
_ROOT = ".handoff/"
_CHECKPOINT = _ROOT + "checkpoints/"
_SOURCE_SUFFIXES = (".py", ".c", ".h", ".cpp", ".hpp", ".rs", ".ps1", ".js", ".ts", ".java", ".go",
                    ".cs", ".sh", ".md", ".json", ".toml", ".txt", ".cxx")
_DOC_LIMIT = 16
_CANDIDATE_LIMIT = 10
_SOURCE_LIMIT = 22
_DOC_DEPTH = 4
# Follow only evidence-bearing sections. Also preserve provenance for inferred
# same-lane references; never use old strategic conclusions as evidence links.
_HINT_SECTIONS = ("work", "evidence", "evidence_limits", "source", "sources", "dependencies",
                  "assets", "inheritance", "historical", "historical_sources", "reused")
_HINT_OMIT = frozenset(("advice", "recommendation", "strategy", "critique", "determination",
                        "next", "next_prompt", "resume", "minimum_next", "conclusion", "prompt", "draft"))
_SOURCE_MAPS = ("source_files", "files", "git_blobs", "source_blobs", "blobs")


def _obj(value):
    return value if isinstance(value, dict) else {}


def _strict(text):
    # R1 uses the existing duplicate-key rejecting JSON path for linked records.
    from aem002_delta import strict_json
    try:
        return _obj(strict_json(text)) if isinstance(text, str) and text else {}
    except (ValueError, TypeError):
        return {}


def _valid_sha(value):
    return isinstance(value, str) and _SHA.fullmatch(value) is not None


def _valid_path(value):
    return (isinstance(value, str) and 0 < len(value) <= 400 and not value.startswith("/")
            and "\\" not in value and "?" not in value and "#" not in value
            and not any(ord(c) < 32 for c in value)
            and all(p not in ("", ".", "..") for p in value.split("/"))
            and not _RESTRICTED_PATH.search(value))


def _checkpoint_path(value, parent=None):
    if not isinstance(value, str):
        return None
    if value.startswith("checkpoints/"):
        value = _ROOT + value
    elif "/" not in value and parent and parent.startswith(_CHECKPOINT):
        value = parent.rsplit("/", 1)[0] + "/" + value
    if (_valid_path(value) and value.startswith(_CHECKPOINT) and
            len(value.split("/")) == 4 and _TASK.fullmatch(value.split("/")[-2])):
        return value
    return None


def _receipt_path(value):
    path = _checkpoint_path(value)
    return path if path and _RECEIPT_NAME.fullmatch(path.split("/")[-1]) else None


def _rounds(value):
    return {"R" + k for k in _ROUND.findall(value)} if isinstance(value, str) else set()


def _lanes(value):
    if not isinstance(value, str):
        return set()
    return {x.upper().replace("_", "-") for x in _LANE.findall(value)}


def _hints(value, depth=0):
    """Bounded label extraction from selected evidence fields, never prose output."""
    if isinstance(value, str):
        return _rounds(value[:800])
    if depth >= 3:
        return set()
    if isinstance(value, dict):
        result = set()
        for key, entry in list(value.items())[:24]:
            if key in _HINT_OMIT:
                continue
            if (isinstance(key, str) and (_ROUND.fullmatch(key) or
                    re.match(r"^R\d{2,3}[_-]", key, flags=re.I))):
                result.update(_rounds(key))
            result.update(_hints(entry, depth + 1))
        return result
    if isinstance(value, list):
        result = set()
        for item in value[:20]:
            result.update(_hints(item, depth + 1))
        return result
    return set()


def _file_map(node):
    for field in _SOURCE_MAPS:
        for path, pin in list(_obj(node.get(field)).items())[:_SOURCE_LIMIT*2]:
            if not _valid_path(path) or path.startswith(_ROOT) or not path.lower().endswith(_SOURCE_SUFFIXES):
                continue
            sha1 = pin if isinstance(pin, str) else (
                _obj(pin).get("git_blob") or _obj(pin).get("git") or _obj(pin).get("blob_sha"))
            sha256 = pin if isinstance(pin, str) and _HASH.fullmatch(pin) else _obj(pin).get("sha256")
            yield (path, sha1 if _valid_sha(sha1) else None,
                   sha256 if isinstance(sha256, str) and _HASH.fullmatch(sha256) else None)


def _declared_candidates(doc):
    if pin := delta.scalar_candidate(doc):
        yield (*pin, list(_file_map(doc)))
    commit = doc.get("product_commit") or doc.get("product")
    if _valid_sha(commit):
        yield ("product",commit,doc.get("product_branch") or doc.get("branch"),list(_file_map(doc)))
    for field,node in doc.items():
        if not isinstance(node, dict):
            continue
        if field not in ("product", "candidate") and not field.endswith("_candidate"):
            continue
        commit=node.get("product_commit") or node.get("commit")
        if _valid_sha(commit):
            yield (field,commit,node.get("product_branch") or node.get("branch"),list(_file_map(node)))


def _path_priority(path):
    # Recover a principal source before embedding tests/benchmarks/docs. Within
    # each tier the archive's recorded ordering is retained by Python's sort.
    if path.startswith(("tests/", "test/", "benchmarks/")) or "/tests/" in path:
        return 2
    return 1 if path.endswith((".md",".txt",".toml")) else 0


def collect_history(head, state, task, bodies, reads, mode):
    """Return related pinned artifacts, not any life-cycle/authority conclusion.

    Receipts and adopted contract paths are visible at *head* before following
    separately pinned bodies. Candidate evidence is accessible only at typed
    commit IDs from identity-bound documents, never by branch head or search.
    """
    docs, candidates, sources, notices, gaps, conflicts = [], {}, [], [], [], []
    queue = deque()
    queued, visited = set(), set()
    task = _obj(task)
    bodies = _obj(bodies)
    index = _obj(_obj(_obj(state).get("global_state")).get("w07"))
    registry = {}
    for name, entry in list(index.items())[:180]:
        if not isinstance(name, str) or not _ROUND.fullmatch(name):
            continue
        path = _receipt_path(_obj(entry).get("receipt"))
        if path:
            registry[name.upper()] = (path, _obj(entry))
    current = _receipt_path(task.get("receipt"))
    current_doc = _obj(bodies.get(current))
    if current and current_doc:
        declared = [current_doc[x] for x in ("task","task_id") if x in current_doc]
        if not declared or any(x != current.split("/")[-2] or x != task.get("task_id") for x in declared):
            current_doc = {}
            conflicts.append("linked_current_receipt_identity:"+current)
    lane = _lanes(task.get("task_id")) | _lanes(task.get("status"))
    # A suffixed lane such as Q03-RT is intentionally not all of Q03.
    evidence_lanes = {current: lane}
    explicit = set()
    for key in _HINT_SECTIONS:
        explicit |= _hints(current_doc.get(key))

    def notice(kind, path=None, **extra):
        if len(notices) < 80:
            notices.append(dict(kind=kind, path=path, **extra))

    def enqueue(ref, path, role, relation, via, depth, required="optional", expected=None):
        path = _checkpoint_path(path)
        if path is None or not _valid_sha(ref):
            notice("invalid_archive_reference", via, relation=relation)
            if required == "required":
                conflicts.append("invalid_linked_archive_reference:" + str(via))
            return
        key = (ref,path)
        if key in queued:
            return
        queued.add(key)
        if depth > _DOC_DEPTH or len(queued) > _DOC_LIMIT:
            reads.index(ref,path,relation,role=role,required="deferred",claim="historical_asset")
            notice("archive_budget",path,ref=ref,via=via,depth=depth)
            return
        queue.append((ref,path,role,relation,via,depth,required,expected))

    def scan_links(doc, path, depth, include_current=False):
        # Explicit receipt links from typed candidate subtrees take precedence.
        for field,node in list(doc.items())[:90]:
            if not isinstance(node,dict):
                continue
            if field in ("product","candidate") or field.endswith("_candidate"):
                pp = _receipt_path(node.get("receipt"))
                if pp:
                    enqueue(head,pp,"receipt","candidate_receipt",path,depth,required="conditional")
            elif field.startswith("owner_"):
                pp = _checkpoint_path(node.get("record",node.get("path")))
                if pp and (node.get("id") or node.get("decision_id") or node.get("ref")):
                    pin = node.get("ref",head)
                    enqueue(pin,pp,"owner_decision","linked_owner_decision",path,depth,
                            required="required" if include_current else "conditional",
                            expected=node.get("id",node.get("decision_id")))
        # A runtime authorization may directly cite the underlying scope decision.
        direct = _checkpoint_path(doc.get("scope_decision"), path)
        if direct and direct.lower().endswith(".json") and isinstance(doc.get("decision_id"),str):
            enqueue(head,direct,"owner_decision","linked_scope_decision",path,depth,
                    required="conditional")
        # Only a decision explicitly adopting scope (not a strategy/draft) is a
        # path to contract body in the independent first pass.
        pp = _obj(doc.get("referenced_proposal"))
        if doc.get("disposition") in ("ADOPTED_SCOPE_ONLY", "ADOPTED", "EFFECTIVE") and pp:
            p = _checkpoint_path(pp.get("path"))
            if p and p.lower().endswith(".md"):
                enqueue(pp.get("commit",pp.get("ref")),p,"contract","adopted_contract_source",path,depth,
                        required="required")
        # A receipt's contract.source can corroborate the adopted source only
        # after an Owner decision binds it. Do not turn review drafts into law.
        if current == path or depth <= 2:
            hints=set()
            for name in _HINT_SECTIONS:
                hints.update(_hints(doc.get(name)))
            for name in sorted(hints):
                if name in registry:
                    enqueue(head,registry[name][0],"receipt","named_historical_receipt",path,depth+1)

    def add_candidate(field, ref, branch, pins, via, *, receipt=False):
        if ref in candidates:
            item = candidates[ref]
            if via not in item["origins"]:
                item["origins"].append(via)
            if branch and not item["branch_recorded"]:
                item["branch_recorded"] = branch
        elif len(candidates) < _CANDIDATE_LIMIT:
            item = dict(ref=ref, branch_recorded=branch if isinstance(branch,str) else None,
                        relationship=field, via=via, origins=[via],
                        commit_url="https://github.com/" + strategy.nav.REPO + "/commit/" + ref,
                        sources=[], _pins={}, _receipt_origins=set())
            candidates[ref] = item
        else:
            notice("candidate_budget",via,ref=ref)
            return
        if receipt:
            item["_receipt_origins"].add(via)
        for p,git_pin,sha_pin in pins:
            previous = item["_pins"].get(p)
            if previous and any(a and b and a != b for a,b in zip(previous,(git_pin,sha_pin))):
                conflicts.append("candidate_source_pin_conflict:"+ref+":"+p)
                item["_pins"][p] = False
            elif previous is not False:
                item["_pins"][p] = (git_pin or (previous[0] if previous else None),
                                    sha_pin or (previous[1] if previous else None))

    scan_links(task, current, 1, include_current=True)
    for field,ref,branch,pins in _declared_candidates(task):
        add_candidate(field,ref,branch,pins,current)
    # Consume only identity-bound current/delta documents handed over by the
    # main collector. Do not allow broad legacy key rankings to seed traversal.
    if current_doc:
        scan_links(current_doc,current,1,include_current=True)
        for field,ref,branch,pins in _declared_candidates(current_doc):
            add_candidate(field,ref,branch,pins,current,receipt=True)

    # Expose flat run candidates only from receipts already matched against
    # the paired historical index, never from a README or a nested host.
    for key, node in _obj(state).items():
        if not key.startswith("latest_") or not _obj(node).get("receipt_sha256"):
            continue
        path = _receipt_path(node.get("receipt"))
        doc = _obj(bodies.get(path))
        pin = delta.scalar_candidate(doc)
        if not pin or not path or path == current:
            continue
        bound = delta.receipt_record(path, head, doc, expected=node.get("task_id"), scoped=[node])
        if not any(r["field"] == "candidate" and r["binding"] == "matches_index"
                   for r in bound.get("candidate_records", ())):
            conflicts.append("historical_candidate_mismatch:" + path)
            continue
        add_candidate(*pin, [], path, receipt=True)

    same_lane = []
    for name,(path,entry) in registry.items():
        if path == current:
            continue
        if name in explicit:
            enqueue(head,path,"receipt","current_evidence_named_receipt",current,1)
        elif lane & (_lanes(path) | _lanes(entry.get("state"))):
            same_lane.append((name,path))
    for _,path in sorted(same_lane,key=lambda e:int(e[0][1:]),reverse=True)[:5]:
        enqueue(head,path,"receipt","same_lane_registry_receipt",current,2)
    for _,path in sorted(same_lane,key=lambda e:int(e[0][1:]),reverse=True)[5:]:
        reads.index(head,path,"same_lane_registry_receipt",role="receipt",required="deferred",claim="historical_asset")
        notice("same_lane_limit",path,ref=head,via=current)

    while queue:
        ref,path,role,relation,via,depth,required,expected = queue.popleft()
        key = (ref,path)
        if key in visited:
            continue
        visited.add(key)
        # Validate separately pinned ARCHIVE links against what is available at
        # this historical cutoff; no target-only future archive fetch.
        if ref != head:
            visible = reads.public(head,path,relation+"_cutoff",role="archive_cutoff_copy",required=required,claim="historical_asset")
            if not visible:
                notice("not_visible_at_cutoff",path,ref=ref,cutoff=head,via=via)
                if required in ("required","conditional"):
                    gaps.append("linked_archive_not_visible_at_cutoff:"+path)
                continue
        content = reads.public(ref,path,relation,role=role,required=required,claim="historical_asset")
        if not content:
            notice("linked_archive_read_failed",path,ref=ref,via=via,role=role)
            if required in ("required","conditional"):
                gaps.append("linked_archive_unavailable:"+path)
            continue
        if ref != head and visible != content:
            conflicts.append("linked_archive_pin_differs_at_cutoff:"+path)
            for key in ((ref,path),(head,path)):
                reads.manifest[key].update(status="digest_mismatch",bound_at_cutoff=False)
            notice("linked_archive_pin_differs_at_cutoff",path,ref=ref,cutoff=head,via=via)
            continue
        if ref!=head:
            # An equal cutoff copy is another reference to the same source, not
            # a separate interpretation of an adopted archive.
            reads.manifest[(head,path)].update(role=role,bound_at_cutoff=True)
        sources.append(dict(ref=ref,path=path,relation=relation,via=via,role=role))
        if role == "contract":
            continue
        doc = _strict(content)
        if not doc:
            reads.manifest[(ref,path)].update(status="invalid_content",content_binding="invalid_json")
            conflicts.append("linked_archive_invalid_json:"+path)
            continue
        if role == "receipt":
            bound = [doc[k] for k in ("task","task_id") if k in doc]
            if not bound and "id" in doc:
                bound.append(doc["id"])
            if not bound or any(t != path.split("/")[-2] for t in bound):
                reads.manifest[(ref,path)].update(status="task_mismatch",content_binding="task_mismatch")
                conflicts.append("linked_archive_task_mismatch:"+path)
                continue
            if "candidate" in doc and not isinstance(doc["candidate"], dict) and not delta.scalar_candidate(doc):
                conflicts.append("linked_archive_invalid_candidate:" + path)
                continue
            docs.append(dict(ref=ref,path=path,relation=relation,body=doc))
            evidence_lanes[path] = _lanes(doc.get("task",doc.get("task_id"))) | _lanes(doc.get("status"))
            for field,commit,branch,pins in _declared_candidates(doc):
                add_candidate(field,commit,branch,pins,path,receipt=True)
        elif role == "owner_decision":
            ident = doc.get("decision_id",doc.get("id"))
            disposition = doc.get("disposition") or type(doc.get("owner_trial_authorized")) is bool
            if not isinstance(ident,str) or not disposition or (expected and ident != expected):
                reads.manifest[(ref,path)].update(status="task_mismatch",content_binding="owner_decision_id_mismatch")
                conflicts.append("linked_owner_decision_mismatch:"+path)
                continue
        scan_links(doc,path,depth+1)

    used = 0
    for ref,item in candidates.items():
        pins = item.pop("_pins")
        # A named receipt from another lane can be critically relevant for
        # comparison (prior controls, failure boundaries), but that does not
        # put all of its candidate implementation into this model's context.
        receipt_origins = item.pop("_receipt_origins")
        prospective = bool(current in receipt_origins or any(
            lane & evidence_lanes.get(p,set()) for p in receipt_origins))
        item["source_scope"] = "task_candidate" if prospective else "historical_comparison"
        item["source_receipts"] = sorted(receipt_origins)
        try:
            details = _strict(reads.get(strategy.API + "git/commits/" + ref).decode("utf-8"))
            item["commit_status"] = ("object_verified" if details.get("sha") == ref and
                                     _valid_sha(_obj(details.get("tree")).get("sha")) else "not_verified")
        except (OSError, ValueError):
            item["commit_status"] = "unavailable"
        if item["commit_status"] != "object_verified":
            # Even a product declared in STATE isn't an accessible source if
            # the exact Git object could not be authenticated.
            if prospective:
                gaps.append("linked_candidate_commit:"+ref)
            else:
                notice("comparison_candidate_commit_unavailable",item["via"],ref=ref)
            continue
        if not pins:
            # Older record with no file maps: follow only this fixed commit's
            # published changed filenames. No listing its tree, branch or HEAD.
            if mode != "brief" and prospective:
                try:
                    details=_strict(reads.get(strategy.API+"commits/"+ref).decode("utf-8"))
                    rows=details.get("files")
                    if details.get("sha") == ref and isinstance(rows,list):
                        if len(rows) >= 300:
                            notice("commit_change_list_partial",item["via"],ref=ref)
                        for row in rows[:40]:
                            p=_obj(row).get("filename")
                            gp=_obj(row).get("sha")
                            if (_valid_path(p) and not p.startswith(_ROOT) and p.lower().endswith(_SOURCE_SUFFIXES)
                                    and _valid_sha(gp) and _obj(row).get("status") not in ("removed","deleted")):
                                pins[p] = (gp,None)
                except (OSError,ValueError):
                    notice("candidate_file_inventory_unavailable",item["via"],ref=ref)
            if not pins:
                notice("candidate_source_unexpanded",item["via"],ref=ref,
                       reason="no_fixed_receipt_source_map_or_changed_file_manifest")
        for p,digests in sorted(pins.items(),key=lambda pair:_path_priority(pair[0])):
            if not digests:
                continue
            git_pin,sha_pin=digests
            item["sources"].append(p)
            expected = {k:v for k,v in (("git_blob",git_pin),("sha256",sha_pin)) if v}
            reads.index(ref,p,"candidate_source",role="product_source",required="deferred",
                        claim="product_implementation",expected_digests=expected)
            if not prospective:
                notice("comparison_candidate_source_deferred",p,ref=ref,via=item["via"])
                continue
            if used >= _SOURCE_LIMIT:
                notice("source_budget",p,ref=ref,via=item["via"])
                continue
            used += 1
            if mode == "brief":
                continue
            content=reads.public(ref,p,"candidate_source",role="product_source",required="conditional",
                                 claim="product_implementation",expected=expected)
            if content is None:
                if reads.manifest[(ref,p)].get("status") == "digest_mismatch":
                    conflicts.append("candidate_source_digest_mismatch:"+ref+":"+p)
                else:
                    gaps.append("linked_product_source_unavailable:"+ref+":"+p)
                continue
            sources.append(dict(ref=ref,path=p,relation="candidate_source",via=item["via"],
                                role="product_source"))
    return dict(candidates=list(candidates.values()), sources=sources, receipts=docs,
                gaps=sorted(set(gaps)), conflicts=sorted(set(conflicts)), notices=notices,
                limits={"archive_docs":_DOC_LIMIT,"archive_depth":_DOC_DEPTH,
                        "candidates":_CANDIDATE_LIMIT,"candidate_sources":_SOURCE_LIMIT},
                anchor=head)
