"""R39: approved retained snapshots, current authorization, and stateless dispatch.

The caller owns the current grant/catalog lifecycle and provides a context
manager that holds an affirmative grant for each operation. A version pin
identifies immutable retained content, not a live checkout. Remote chat gets
all selected current semantics each call; no implicit server-side memory.
"""
from dataclasses import dataclass, field
from time import perf_counter_ns
from contextlib import contextmanager
from threading import RLock
from types import MappingProxyType

from .deepseek import DeepSeek, _chat_payload
from .turn_sources import TurnSources
from .local_context import LocalContext, _Snapshot, _declarations, _digest
from .python_selection import select_python_context
from .turn_reuse import Hold, Request, Scope, Source, TurnStore
from .turn_sources import LazyTurnSources


@dataclass(frozen=True)
class TurnPreview:
    request_sha256: str
    request_bytes: int
    context_bytes: int
    reused_bytes: int
    loaded_bytes: int
    custody_reads: int
    custody_bytes: int
    fallback_reason: str | None
    prepare_ns: int
    live_source_state: str


class LocalTurnAuthority:
    """Trusted personal operator's current grant, not OS ACL or server authority.

    After restart a trusted caller must re-supply the current grant independently
    of its cached bytes. A changed disclosure/read set uses a fresh epoch.
    """
    def __init__(self):
        self._lock = RLock()
        self._current = None
        self._retired = set()
        self._retired_manifests = set()

    def set_current(self, scope, manifest_sha256, *, read, public_send=()):
        if (type(scope) is not Scope or type(read) is not tuple or type(public_send) is not tuple
                or any(type(x) is not str for x in (*read, *public_send))
                or not set(public_send).issubset(read)):
            raise Hold("INVALID_OPERATOR_GRANT")
        with self._lock:
            old = self._current
            if scope in self._retired or (scope, manifest_sha256) in self._retired_manifests:
                raise Hold("RETIRED_AUTHORITY_OR_CATALOG")
            if old and old[0] == scope and old[2:] != (read, public_send):
                raise Hold("AUTHORITY_EPOCH_REQUIRED")
            if old and old[0] != scope:
                self._retired.add(old[0])
            elif old and old[1] != manifest_sha256:
                self._retired_manifests.add(old[:2])
            self._current = (scope, manifest_sha256, read, public_send)

    def revoke(self):
        with self._lock:
            if self._current is not None:
                self._retired.add(self._current[0])
            self._current = None

    @contextmanager
    def __call__(self, purpose, scope, manifest, labels):
        with self._lock:
            current = self._current
            yield bool(current and current[:2] == (scope, manifest)
                       and purpose in ("read", "send")
                       and set(labels).issubset(current[2 if purpose == "read" else 3]))


class CrossTurn:
    """One task/scope, one currently approved immutable catalog per instance."""

    def __init__(self, store, source, scope, authority, *, source_root=None):
        if (store is not None and type(store) is not TurnStore
                or type(source) is not LazyTurnSources or type(scope) is not Scope
                or not callable(authority)
                or scope.project != source.installation.project):
            raise Hold("TURN_SCOPE")
        self._store, self._source, self._scope, self._authority = store, source, scope, authority
        self._source_root = source_root

    def _grant(self, purpose, labels):
        # The authority must validate the current grant and current catalog on
        # entry and prevent rotation during the guarded operation. A caller's
        # remembered earlier authorization isn't a current grant.
        return self._authority(purpose, self._scope, self._source.manifest_sha256, labels)

    def _live_check(self, view, selection):
        if self._source_root is not None:
            status = TurnSources(view, source_root=self._source_root).verify(selection)["status"]
            if status != "MATCHED_CURRENT_SELECTION":
                raise Hold("LIVE_SOURCE_UNCONFIRMED")
            return "POINT_IN_TIME_MATCH"
        return "UNCHECKED_APPROVED_RETAINED_ONLY"

    def prepare(self, *, task, allowed, roots, required=(), strategy="full",
                model="deepseek-flash", max_tokens=256, thinking=False):
        start = perf_counter_ns()
        if (strategy not in ("full", "selected") or type(allowed) is not tuple
                or not 1 <= len(allowed) <= 8 or any(type(x) is not str for x in allowed)
                or len(set(allowed)) != len(allowed)
                or type(task) is not str or not task.strip() or len(task.encode("utf-8")) > 8192):
            raise Hold("TURN_PLAN")
        if type(model) is not str or self._scope.recipient != "deepseek:" + model:
            raise Hold("RECIPIENT_MODEL_SCOPE")
        source = self._source
        before_reads, before_bytes = source.custody_reads, source.custody_bytes
        with self._grant("read", allowed) as granted:
            if granted is not True:
                raise Hold("CURRENT_READ_NOT_AUTHORIZED")
            pins = {x: source.provenance(x) for x in allowed}
            versions = {x: Source(v["receipt_sha256"], v["snapshot_bytes"]) for x, v in pins.items()}
            requests = tuple(Request(x, 0, pins[x]["snapshot_bytes"]) for x in allowed)
            if any(x.end <= 0 for x in requests):
                raise Hold("EMPTY_SOURCE")

            def load(label, version, left, right):
                if versions[label] != version:
                    raise Hold("SOURCE_VERSION")
                return source.load(label, left, right)

            if self._store is None:
                pieces = [(x.label, load(x.label, versions[x.label], x.start, x.end))
                          for x in requests]
                reused, loaded = 0, sum(len(raw) for _, raw in pieces)
            else:
                def authorize(scope, wanted, values):
                    return scope == self._scope and wanted == requests and values == versions
                result = self._store.read(self._scope, versions, requests,
                                          authorize=authorize, load=load)
                pieces = [(x.label, x.data) for x in result]
                reused = sum(x.reused_bytes for x in result)
                loaded = sum(x.loaded_bytes for x in result)
            snapshots = {}
            for label, raw in pieces:
                p = pins[label]
                if len(raw) != p["snapshot_bytes"] or _digest(raw) != p["sha256"]:
                    raise Hold("CONTEXT_INTEGRITY")
                snapshots[label] = (_Snapshot(raw, p["task"], p["sha256"],
                    p["receipt_sha256"], _declarations(raw) if strategy == "selected" else None), None)
            # Materialize only authorized R32-compatible current bytes. This
            # adapter does not change the pinned upstream FILE/DeepSeek files.
            view = object.__new__(LocalContext)
            view._installation = source.installation
            view._manifest = source.manifest_sha256
            view._views = MappingProxyType(snapshots)
            if strategy == "selected":
                selected = select_python_context(view, allowed=allowed, roots=roots,
                                                 required=required, task=task)
                selection, reason = selected["optimized"], selected["fallback_reason"]
            else:
                selection = tuple((x.label, 0, x.end) for x in requests)
                reason = None
            options = dict(model=model, max_tokens=max_tokens, json_output=True, thinking=thinking)
            live = self._live_check(view, tuple((x.label, 0, x.end) for x in requests))
            _, facts = _chat_payload(view, task, selection, **options)
        preview = TurnPreview(facts["request_sha256"], facts["request_bytes"],
            facts["context_bytes"], reused, loaded, source.custody_reads-before_reads,
            source.custody_bytes-before_bytes, reason, perf_counter_ns()-start, live)
        return PreparedTurn(self, preview, task, selection, tuple(options.items()), view)


@dataclass(frozen=True, eq=False)
class PreparedTurn:
    _session: CrossTurn = field(repr=False)
    preview: TurnPreview
    _task: str = field(repr=False)
    _selection: tuple = field(repr=False)
    _options: tuple = field(repr=False)
    _view: LocalContext = field(repr=False)

    def send(self, provider, *, attempt_key, expected_request_sha256, public_data):
        """Explicit approval of exact prepared bytes plus a fresh send grant."""
        if (type(provider) is not DeepSeek or public_data is not True
                or expected_request_sha256 != self.preview.request_sha256):
            raise Hold("EXACT_PUBLIC_DISPATCH_REQUIRED")
        labels = tuple(x[0] for x in self._selection)
        with self._session._grant("send", labels) as granted:
            if granted is not True:
                raise Hold("CURRENT_SEND_NOT_AUTHORIZED")
            self._session._live_check(self._view, self._selection)
            opts = dict(self._options)
            if self._session._scope.recipient != "deepseek:" + opts["model"]:
                raise Hold("RECIPIENT_MODEL_SCOPE")
            payload, facts = _chat_payload(self._view, self._task, self._selection, **opts)
            if facts["request_sha256"] != expected_request_sha256:
                raise Hold("REQUEST_CHANGED")
            approval = provider.approve_new(self._view, task=self._task,
                selection=self._selection, attempt_key=attempt_key, public_data=True, **opts)
            if approval.payload != payload:
                raise Hold("APPROVAL_PAYLOAD_CHANGED")
            return provider.generate(approval)

    def reconcile_context(self, provider, *, attempt_id, expected_receipt=None):
        """Bind retained request and unique campaign usage, never fresh authority."""
        from .context_evidence import reconcile_context
        labels = tuple(x[0] for x in self._selection)
        with self._session._grant("read", labels) as granted:
            if granted is not True:
                raise Hold("CURRENT_EVIDENCE_READ_NOT_AUTHORIZED")
            return reconcile_context(provider, self._view, attempt_id=attempt_id,
                task=self._task, selection=self._selection, expected_receipt=expected_receipt, with_usage=True,
                **dict(self._options))

