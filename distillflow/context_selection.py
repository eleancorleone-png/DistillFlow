"""R34: exact-symbol selection under an operator-reviewed, bounded catalog.

The dependency map is an explicit application declaration, NOT inferred
runtime coverage. Callers must authorize the entire allowed set, review
selection/fallback and grant dispatch separately. No model calls here.
"""
from .local_context import LocalContext


def select_context(view, *, allowed, roots, dependencies):
    """Return a stable, whole-snapshot selection and fallback reason, if any.

    allowed: tuple of labels in caller-specified order. No implicit expansion.
    roots: tuple of (label, top-level symbol). Dependencies by label, each a
    tuple. A missing declaration or unknown symbol cannot justify pruning.
    Empty or out-of-scope input is refused, not permission to send more data.
    """
    if (type(view) is not LocalContext or type(allowed) is not tuple
            or not 1 <= len(allowed) <= 8 or any(type(x) is not str for x in allowed)
            or len(set(allowed)) != len(allowed) or type(roots) is not tuple
            or not roots or type(dependencies) is not dict):
        raise ValueError("SELECTION_SCOPE")
    rows = {name: view.find(label=name)["rows"][0] for name in allowed}
    return _select_from_rows(rows, allowed, roots, dependencies)


def _select_from_rows(rows, allowed, roots, dependencies):
    full = tuple((name, 0, rows[name]["current"]["snapshot_bytes"]) for name in allowed)
    if any(length == 0 for _, _, length in full):
        raise ValueError("EMPTY_SNAPSHOT")
    pending = []
    reason = None
    for name, deps in dependencies.items():
        if (name not in rows or type(deps) is not tuple
                or any(type(dep) is not str or dep not in rows for dep in deps)):
            raise ValueError("DEPENDENCY_SCOPE")
    for root in roots:
        if (type(root) is not tuple or len(root) != 2 or type(root[0]) is not str
                or root[0] not in rows or type(root[1]) is not str or not root[1]):
            raise ValueError("ROOT_SCOPE")
        name, symbol = root
        if sum(sym == symbol for sym, _, _ in rows[name]["symbols"]) != 1:
            reason = "UNRESOLVED_SYMBOL"
        pending.append(name)
    selected = set()
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        selected.add(name)
        if name not in dependencies or rows[name]["syntax"] != "TOP_LEVEL_SYNTAX_ONLY":
            reason = "INCOMPLETE_CONTEXT"
        else:
            pending.extend(dependencies[name])
    return {"original": full, "optimized": full if reason else tuple(
        item for item in full if item[0] in selected), "fallback_reason": reason}
