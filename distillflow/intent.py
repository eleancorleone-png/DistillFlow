"""Local W06 byte-preserving intent compiler. Returned buffers are never dispatched."""
from dataclasses import asdict, dataclass
from base64 import b64encode
import json
import re

from .state import canonical, digest


@dataclass(frozen=True)
class Span:
    """Half-open byte offsets in the original source, including any BOM."""
    kind: str
    start: int
    end: int


@dataclass(frozen=True)
class Source:
    task_id: str
    raw: bytes
    sha256: str
    protected: tuple[Span, ...] = ()

    def __post_init__(self):
        if type(self.task_id) is not str or not self.task_id.strip():
            raise ValueError("invalid task")
        if type(self.raw) is not bytes or digest(self.raw) != self.sha256:
            raise ValueError("source digest mismatch")
        if type(self.protected) is not tuple:
            raise ValueError("invalid protected spans")
        for span in self.protected:
            if (type(span) is not Span or type(span.kind) is not str or not span.kind.strip()
                    or type(span.start) is not int or type(span.end) is not int
                    or not 0 <= span.start < span.end <= len(self.raw)):
                raise ValueError("invalid protected span")

    @classmethod
    def capture(cls, task_id, raw, protected=()):
        return cls(task_id, raw, digest(raw), protected)


# Recognize only whole, explicitly labeled fixture records. Ordinary text, code,
# unknown syntax and continuations are treated as opaque source.
_LABELS = {b"Goal": "goal", b"Requirement": "confirmed", b"Inference": "inferred",
           b"Suggestion": "suggested", b"Ambiguity": "ambiguous", b"Conflict": "conflicted"}


_LITERALS = re.compile(
    rb"(?P<code>\x60[^\x60\r\n]+\x60)"
    rb"|(?P<path>(?:[A-Za-z]:\\|/)[^\s\x22\x60;,]+)"
    rb"|(?P<formula>[A-Za-z_]\w*(?:<=|>=|==|=|<|>)[+-]?\d+(?:\.\d+)?)"
    rb"|(?P<number>[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?:[ ]?(?:ms|kg|MB|GB|%|Hz)\b|%)?)"
)


def _fields(raw):
    fields = []
    for match in re.finditer(rb"([^\r\n]*)(?:\r\n|\n|\r|$)", raw):
        line = match[1]
        if not line and match.start() == len(raw):
            break
        label, separator, value = line.partition(b": ")
        if not separator or label not in _LABELS or not value.strip():
            return []
        start = match.start() + len(label) + len(separator)
        fields.append((_LABELS[label], value.decode("utf-8"), start, start + len(value)))
    if not fields or fields[0][0] != "goal" or any(f[0] == "goal" for f in fields[1:]):
        return []
    return fields


def _atoms(source, spans):
    atoms = []
    for span in spans:
        fragment = source.raw[span.start:span.end]
        atoms.append({**asdict(span), "sha256": digest(fragment),
                      "bytes_b64": b64encode(fragment).decode("ascii")})
    return atoms


def analyze_intent(source):
    """Return a fresh source-linked IR, including atom evidence on the direct path."""
    if type(source) is not Source or digest(source.raw) != source.sha256:
        raise ValueError("unverified source")
    text = source.raw.decode("utf-8", errors="strict")
    fields = _fields(source.raw)
    # A caller-declared literal spanning structural labels is opaque.
    if fields and any(span.start < end and start < span.end
                      for span in source.protected
                      for start, end in ((offset - 2, offset) for _, _, offset, _ in fields)):
        fields = []
    if not fields and text:
        fields = [("verbatim", text, 0, len(source.raw))]
    records = []
    seen = {}
    spans = list(source.protected)
    spans.extend(Span(match.lastgroup, match.start(), match.end())
                 for match in _LITERALS.finditer(source.raw))
    issues = []
    for role, value, start, end in fields:
        spans.append(Span(role, start, end))
        key = (role, value)
        if role == "confirmed" and key in seen:
            records[seen[key]]["ranges"].append([start, end])
        else:
            seen[key] = len(records)
            records.append({"role": role, "text": value, "ranges": [[start, end]]})
        if role in ("ambiguous", "conflicted"):
            issues.append({"kind": role, "ranges": [[start, end]]})
    # Limit contradiction detection to literal opposite fixture requirements.
    for (role, value), index in seen.items():
        if role == "confirmed" and value.startswith("Do not "):
            other = seen.get(("confirmed", "Do " + value[7:]))
            if other is not None:
                issues.append({"kind": "conflicted",
                               "ranges": records[other]["ranges"] + records[index]["ranges"]})
    return {"schema_version": "1", "task_id": source.task_id, "source_sha256": source.sha256,
            "records": records, "protected_spans": _atoms(source, spans), "ambiguities": issues}


@dataclass(frozen=True)
class Rendering:
    mode: str
    payload: bytes
    reason: str
    source_sha256: str
    count_basis: str = "bytes/v1"
    clarification_ranges: tuple[tuple[int, int], ...] = ()

    @property
    def byte_count(self):
        return len(self.payload)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def render_intent(source: Source, *, representation="auto", limit=65536,
                  proposed_json=None, allow_raw_fallback=False):
    """Validate against the source-derived v1 record, including all byte ranges.

    Explicit fallback permission applies only to returning the original local bytes.
    The caller must separately authorize actual use of any returned representation.
    """
    if type(source) is not Source or digest(source.raw) != source.sha256:
        raise ValueError("unverified source")
    if type(limit) is not int or limit < 0 or type(allow_raw_fallback) is not bool:
        raise ValueError("invalid rendering policy")

    def result(mode, data, reason):
        if len(data) > limit:
            return Rendering("blocked", b"", "byte_limit", source.sha256)
        return Rendering(mode, data, reason, source.sha256)

    def fallback(reason):
        if allow_raw_fallback:
            return result("raw_fallback", source.raw, reason)
        return result("blocked", b"", reason)

    if representation == "dsl":
        return result("blocked", b"", "dsl_not_enabled")
    if representation not in ("auto", "json", "raw"):
        return result("blocked", b"", "unsupported_representation")
    if proposed_json is not None and representation != "json":
        return result("blocked", b"", "proposal_requires_json")
    try:
        expected = analyze_intent(source)
    except UnicodeDecodeError:
        if representation == "json":
            return fallback("source_encoding")
        return result("direct", source.raw, "opaque_bytes")
    if expected["ambiguities"] or not source.raw.strip():
        locations = tuple(tuple(pair) for issue in expected["ambiguities"] for pair in issue["ranges"])
        return Rendering("clarify", b"", "conflicting_or_unspecified_intent", source.sha256,
                         clarification_ranges=locations)
    duplicates = any(len(record["ranges"]) > 1 for record in expected["records"])
    if representation == "raw" or (representation == "auto" and not duplicates):
        return result("direct", source.raw, "clear_input")
    encoded = canonical(expected)
    if proposed_json is not None and type(proposed_json) is not bytes:
        return fallback("invalid_json_schema_or_source")
    data = proposed_json if proposed_json is not None else encoded
    if len(data) > limit:
        return fallback("json_byte_limit")
    try:
        parsed = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        # Canonical bytes distinguish bools from integers and reject extra or
        # missing fields, changed roles, order, offsets, units, and atom hashes.
        if canonical(parsed) != encoded:
            raise ValueError("source or schema mismatch")
    except (ValueError, RecursionError):
        return fallback("invalid_json_schema_or_source")
    return result("json", data, "validated_v1")
