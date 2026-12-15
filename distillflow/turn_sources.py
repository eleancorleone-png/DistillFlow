"""Bridge a held Q02 context into scoped cross-turn reuse.

A retained snapshot is not an assertion about the mutable checkout. Live mode
rehashes the selected files; size, file ID and timestamps are not freshness
proofs. The caller checks its own current task/recipient authority.
"""
from .current_source_evidence import compare_current_sources
from .file_personal import FilePersonal, FileInstallation
from .local_context import LocalContext, LocalContextError, _catalog, _digest, _hex


class TurnSources:
    def __init__(self, view, *, source_root=None):
        if type(view) is not LocalContext or view._views is None:
            raise LocalContextError("OPEN_APPROVED_CONTEXT_REQUIRED")
        self._view = view
        self._manifest_sha256 = view._manifest
        self._installation = view._installation
        self._source_root = source_root
        self._snapshot_bytes_requested = 0

    @property
    def snapshot_bytes_requested(self):
        """Exact Q02 in-memory bytes requested, excluding live validation."""
        return self._snapshot_bytes_requested

    def version(self, label):
        """Get immutable version binding without retrieving any source bytes."""
        current, _previous = self._view._row(label)
        return current.provenance()

    @property
    def manifest_sha256(self):
        return self._manifest_sha256

    @property
    def installation(self):
        return self._installation

    def provenance(self, label):
        return self.version(label)

    def load(self, label, start, end):
        if type(start) is not int or type(end) is not int or not 0 <= start < end:
            raise LocalContextError("TURN_SOURCE_RANGE")
        piece = self._view.read(label, offset=start, length=end - start)
        self._snapshot_bytes_requested += len(piece["data"])
        return piece["data"]

    def verify(self, selection):
        """Check bounded current-only selection: (label, start, length).

        Scope and authorization must be checked independently before calling.
        A live MATCH is point-in-time only; it authorizes no later disclosure.
        """
        if type(selection) is not tuple or not 0 < len(selection) <= 16:
            raise LocalContextError("TURN_SOURCE_SELECTION")
        total = 0
        for item in selection:
            if type(item) is not tuple or len(item) != 3:
                raise LocalContextError("TURN_SOURCE_SELECTION")
            label, start, length = item
            if (type(start) is not int or type(length) is not int
                    or start < 0 or length <= 0):
                raise LocalContextError("TURN_SOURCE_RANGE")
            if start + length > self.version(label)["snapshot_bytes"]:
                raise LocalContextError("TURN_SOURCE_RANGE")
            total += length
        if total > 65536:
            raise LocalContextError("TURN_SOURCE_LIMIT")
        if self._source_root is None:
            return dict(status="MATCHED_APPROVED_IMMUTABLE_SELECTION",
                        live_source_state="UNCHECKED", live_validation_read="NOT_REQUESTED",
                        physical_io="UNKNOWN", authorized_dispatch=False)
        proof = compare_current_sources(self._view, source_root=self._source_root,
                                        selection=selection)
        return dict(proof, live_source_state=proof["status"],
                    live_validation_read="COUNTERS_NOT_OBSERVED")

class LazyTurnSources(TurnSources):
    """Reopen from independently retained Q02 pins without eager body reads.

    Create per turn. Reopening without a missing interval retrieves no FILE
    body. The first missing interval for an object reads its whole retained
    verified body; subsequent intervals in this instance slice that body.
    """
    def __init__(self, files, *, retained_installation, entries, expected_manifest_sha256):
        if (type(files) is not FilePersonal or type(retained_installation) is not FileInstallation
                or files.installation != retained_installation):
            raise LocalContextError("INSTALLATION_SCOPE")
        observed, rows = _catalog(retained_installation, entries)
        if not _hex(expected_manifest_sha256) or observed != expected_manifest_sha256:
            raise LocalContextError("CATALOG_PIN_MISMATCH")
        self._manifest_sha256 = observed
        self._installation = retained_installation
        self._files = files
        self._proofs = {label: dict(current) for label, current, _previous in rows}
        self._bodies = {}
        self._source_root = None
        self._snapshot_bytes_requested = 0
        self.custody_reads = 0
        self.custody_bytes = 0

    def version(self, label):
        if type(label) is not str or label not in self._proofs:
            raise LocalContextError("OUTSIDE_APPROVED_CATALOG")
        p = self._proofs[label]
        return dict(task=p["task"], sha256=p["expected_sha256"],
                    receipt_sha256=p["receipt_sha256"], snapshot_bytes=p["expected_bytes"])

    def load(self, label, start, end):
        version = self.version(label)
        if (type(start) is not int or type(end) is not int
                or not 0 <= start < end <= version["snapshot_bytes"]):
            raise LocalContextError("TURN_SOURCE_RANGE")
        key = version["receipt_sha256"]
        if key not in self._bodies:
            self.custody_reads += 1
            raw = self._files.read(self._proofs[label])
            if type(raw) is bytes:
                self.custody_bytes += len(raw)
            if (type(raw) is not bytes or len(raw) != version["snapshot_bytes"]
                    or _digest(raw) != version["sha256"]):
                raise LocalContextError("CONTENT_MISMATCH")
            self._bodies[key] = raw
        result = self._bodies[key][start:end]
        self._snapshot_bytes_requested += len(result)
        return result

