"""R35: plan code context from a bounded R32 catalog, never a filesystem search.

This is a static *forward* slice of approved whole Python modules, not a runtime
call graph. Declare policy files, tests, callers, earlier-turn constraints etc.
as required. The operator must approve the full export set and review the plan
before invoking the model. No billing, network, imports of user code or retries.
"""
import ast
import builtins
import re
import symtable

from .context_selection import _select_from_rows
from .local_context import LocalContext


class _Uncertain(Exception):
    pass


_REFLECTIVE = frozenset((
    "globals", "locals", "vars", "exec", "eval", "compile", "__import__",
    "import_module", "getattr", "setattr", "delattr", "__dict__", "__builtins__",
    "__getattr__", "__getattribute__", "__subclasses__", "open", "reload",
))


def _safe_decl(node):
    """Conservative module/class body check. No decorators or executed calls."""
    if isinstance(node, ast.Pass):
        return True
    if isinstance(node, ast.Expr):
        return isinstance(node.value, ast.Constant)
    if isinstance(node, ast.Assign):
        if not all(isinstance(t, ast.Name) for t in node.targets):
            return False
        try:
            ast.literal_eval(node.value)
        except (ValueError, TypeError, SyntaxError, RecursionError, OverflowError):
            return False
        return True
    if isinstance(node, ast.ClassDef):
        return not (node.bases or node.keywords or node.decorator_list) and all(
            _safe_decl(child) for child in node.body)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = node.args
        params = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
        defaults = tuple(args.defaults) + tuple(args.kw_defaults)
        annotations = [a.annotation for a in params if a] + [node.returns]
        return (not node.decorator_list
                and all(a is None or isinstance(a, (ast.Name, ast.Constant)) for a in annotations)
                and all(x is None or isinstance(x, ast.Constant) for x in defaults))
    return False


def _analyze(raw):
    # LocalContext already checked its 512-token, UTF-8 and byte limits.
    text = raw.decode("utf-8-sig")
    tree = ast.parse(text, filename="<approved>")
    names, imports = set(), []

    def bind(name):
        if name in names or name in _REFLECTIVE:
            raise _Uncertain("AMBIGUOUS_BINDING")
        names.add(name)

    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.ImportFrom) and (node.level or not node.module):
                raise _Uncertain("PACKAGE_IMPORT")
            for alias in node.names:
                module = alias.name if isinstance(node, ast.Import) else node.module
                if "." in module or alias.name == "*":
                    raise _Uncertain("PACKAGE_OR_STAR_IMPORT")
                bind(alias.asname or alias.name)
                imported = None if isinstance(node, ast.Import) else alias.name
                imports.append((module + ".py", imported))
        elif not _safe_decl(node):
            raise _Uncertain("MODULE_EFFECT_OR_UNSUPPORTED")
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                bind(target.id)
        elif hasattr(node, "name"):
            bind(node.name)

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and node not in tree.body:
            raise _Uncertain("CONDITIONAL_IMPORT")
        if ((isinstance(node, ast.Name) and node.id in _REFLECTIVE)
                or (isinstance(node, ast.Attribute) and node.attr in _REFLECTIVE)
                or isinstance(node, ast.Global)):
            raise _Uncertain("DYNAMIC_ACCESS")
    tables = [symtable.symtable(text, "<approved>", "exec")]
    while tables:
        table = tables.pop()
        tables.extend(table.get_children())
        for symbol in table.get_symbols():
            if (symbol.is_global() and symbol.is_referenced()
                    and symbol.get_name() not in names and symbol.get_name() not in vars(builtins)):
                raise _Uncertain("UNKNOWN_GLOBAL")
    return names, imports


def select_python_context(view, *, allowed, roots, required=(), task=""):
    """R34-compatible plan. Roots are (label, top-level symbol) pairs.

    Only flat, static modules. Dependencies must resolve within allowed;
    exact label mentions and operator-required modules are always retained.
    Uncertainty returns the authorized original; invalid scope is refused.
    Results retain caller order for stable prompt prefixes, not cache claims.
    """
    if type(view) is not LocalContext:
        raise ValueError("SELECTION_SCOPE")
    _validate_plan(allowed, roots, required, task)
    return _plan_catalog(_catalog_index(view, allowed), allowed, roots, required, task)


def _validate_plan(allowed, roots, required, task):
    if (type(allowed) is not tuple
            or not 1 <= len(allowed) <= 8 or any(type(x) is not str for x in allowed)
            or len(set(allowed)) != len(allowed) or type(roots) is not tuple
            or not 1 <= len(roots) <= 64 or type(required) is not tuple
            or len(required) > 8 or any(type(x) is not str or x not in allowed for x in required)
            or type(task) is not str or len(task) > 8192):
        raise ValueError("SELECTION_SCOPE")
    if any(type(r) is not tuple or len(r) != 2 or type(r[0]) is not str
           or r[0] not in allowed or type(r[1]) is not str or not r[1] for r in roots):
        raise ValueError("ROOT_SCOPE")


def _catalog_index(view, allowed):
    rows = {label: view.find(label=label)["rows"][0] for label in allowed}
    full = tuple((n, 0, rows[n]["current"]["snapshot_bytes"]) for n in allowed)
    if any(not n for _, _, n in full):
        raise ValueError("EMPTY_SNAPSHOT")

    if any("/" in n or n == "__init__.py" for n in allowed):
        return dict(rows=rows, reason="PACKAGE_SCOPE")
    if any(row["syntax"] != "TOP_LEVEL_SYNTAX_ONLY" for row in rows.values()):
        return dict(rows=rows, reason="INCOMPLETE_SYNTAX")
    try:
        graph = {label: _analyze(view.read(label, offset=0, length=length)["data"])
                 for label, _, length in full}
    except _Uncertain as e:
        return dict(rows=rows, reason=str(e))
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return dict(rows=rows, reason="UNSUPPORTED_SYNTAX")
    dependencies = {}
    for label, (_, imports) in graph.items():
        for dep, symbol in imports:
            if dep not in graph or (symbol is not None and symbol not in graph[dep][0]):
                return dict(rows=rows, reason="UNRESOLVED_IMPORT")
        dependencies[label] = tuple(n for n in allowed if any(d == n for d, _ in imports))
    return dict(rows=rows, reason=None, dependencies=dependencies)


def _plan_catalog(index, allowed, roots, required, task):
    rows = index["rows"]
    full = tuple((n, 0, rows[n]["current"]["snapshot_bytes"]) for n in allowed)

    def fallback(reason):
        return dict(original=full, optimized=full, fallback_reason=reason, dependencies={})

    if index["reason"]:
        return fallback(index["reason"])
    dependencies = index["dependencies"]
    # Recognize whole explicit paths using ASCII boundaries. Unicode word
    # boundaries miss e.g. CJK prose directly adjacent to an approved label.
    path_ref = (r"(?<![A-Za-z0-9_./\\-])(?:[A-Za-z]:)?[/\\]?"
                r"(?:[A-Za-z0-9_.-]+[/\\])*[A-Za-z0-9_.-]+\.py"
                r"(?![A-Za-z0-9_/\\-]|\.[A-Za-z0-9_])")
    mentioned = set(re.findall(path_ref, task, re.ASCII | re.IGNORECASE))
    if not mentioned.issubset(allowed):
        return fallback("TASK_OUTSIDE_CATALOG")
    keep = set(required) | mentioned
    expanded = dict(dependencies)
    for root, _ in roots:
        expanded[root] = tuple(n for n in allowed if n in keep or n in dependencies[root])
    result = _select_from_rows(rows, allowed, roots, expanded)
    result["dependencies"] = dependencies
    return result
