"""Project only W06's user-action spans at installed offline edit boundaries."""
import json

from .intent import Source, render_intent


_MAX_TASK_BYTES = 8192
_MAX_RANGES = 8


class ClarificationRequired(ValueError):
    """No task, source ID, or digest in this exception; only public shape."""
    def __init__(self, ranges, truncated):
        super().__init__("clarification_required")
        self.ranges = ranges
        self.truncated = truncated


def check_task(task):
    # Validate the original string, never its JSON spelling or a compiled
    # request. In particular, do not normalize line endings, BOM, or text.
    if type(task) is not str or not 0 < len(task) <= _MAX_TASK_BYTES or not task.strip():
        raise ValueError("invalid_edit_task")
    raw = task.encode("utf-8", errors="strict")
    if len(raw) > _MAX_TASK_BYTES:
        raise ValueError("invalid_edit_task")

    source = Source.capture("installed-edit-task", raw)
    rendered = render_intent(source, representation="auto", limit=_MAX_TASK_BYTES)
    if rendered.source_sha256 != source.sha256 or type(rendered.payload) is not bytes:
        raise ValueError("intent_binding_unconfirmed")
    if rendered.mode == "direct":
        if rendered.payload != raw or rendered.clarification_ranges != ():
            raise ValueError("intent_binding_unconfirmed")
        return
    if rendered.mode != "clarify" or rendered.payload or type(rendered.clarification_ranges) is not tuple:
        raise ValueError("intent_binding_unconfirmed")

    ranges = set()
    for span in rendered.clarification_ranges:
        if type(span) is not tuple or len(span) != 2:
            raise ValueError("intent_binding_unconfirmed")
        start, end = span
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(raw)
                or (raw[start] & 0xc0) == 0x80 or (end < len(raw) and (raw[end] & 0xc0) == 0x80)):
            raise ValueError("intent_binding_unconfirmed")
        ranges.add(span)
    if not ranges:
        raise ValueError("intent_binding_unconfirmed")
    raise ClarificationRequired(tuple(sorted(ranges)[:_MAX_RANGES]), len(ranges) > _MAX_RANGES)


def report_clarification(exc):
    print(json.dumps(dict(status="CLARIFICATION_REQUIRED", authorized_dispatch=False,
                          action="REVIEW_MARKED_BYTES_AND_PREPARE_AGAIN",
                          offset_basis="UTF8_ZERO_BASED_HALF_OPEN",
                          ranges=exc.ranges, truncated=exc.truncated),
                     ensure_ascii=True, allow_nan=False, separators=(",", ":")))
    return 2
