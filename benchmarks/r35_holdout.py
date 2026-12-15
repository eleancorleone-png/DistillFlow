"""R35 independent holdout v1. Synthetic Python project, no dispatch.

Only case_data() is model input. grade() consumes untrusted JSON, never runs it.
Generation must separately finish normally. Retain every failure in the denominator.
The history task is a transcript in one prompt, not an interactive session.
"""
import json
import operator


_FILES = {
    "attempts.py": """def eligible(state):
    return state == 'NEW'


def settled(state):
    return state in ('REJECTED', 'COMMITTED')
""",
    "quota.py": """from attempts import eligible


def admit(state, used, cap):
    if not eligible(state):
        return 'HOLD'
    if used >= cap:
        return 'FULL'
    return 'OPEN'
""",
    "queueing.py": """from quota import admit as check


def dispatch(state, used, cap):
    receipt = check(state, used, cap)
    return (receipt, used + int(receipt == 'OPEN'))
""",
    "spans.py": """def contains(start, stop, offset):
    # Export format: start inclusive, stop exclusive.
    return start <= offset <= stop


def clamp(stop, offset):
    return max(0, min(offset, stop))
""",
    "lookup.py": """import spans


def choose(ranges, index):
    for name, start, stop in ranges:
        if spans.contains(start, stop, index):
            return name
    return None
""",
    "delta.py": """def accept(old, new, cap):
    # Charge only growth. A decrease never gives credit.
    return 0 <= new and max(new - old, 0) <= cap


def ticks(before, after):
    if after < before:
        return None
    return after - before
""",
    "tags.py": """def fold(tag):
    return tag.strip().casefold()


def public(tag):
    return not fold(tag).startswith('private:')
""",
    "labels.py": """from tags import fold, public


def keep(labels):
    seen = set()
    kept = []
    for label in labels:
        if not public(label):
            continue
        key = fold(label)
        if key not in seen:
            kept.append(label)
            seen.add(key)
    return kept
""",
}

_TASKS = {
    "dispatch": (
        "queueing.py", "dispatch",
        "Trace dispatch from queueing.py on independent inputs "
        '[["NEW",2,3],["NEW",3,3],["HOLD",1,3],["UNKNOWN",0,3],["COMMITTED",2,4]]. '
        "Give the ordered list of source filenames along the validation call path "
        "from entry to the deepest local function, and all five returned pairs in order. "
        'Schema: {"files":[string,...],"results":[[string,integer],...]}.'),
    "ranges": (
        "lookup.py", "choose",
        "Starting at lookup.py choose, locate and fix the off-by-one bug against the "
        "documented interval contract. Change exactly the comparison immediately before "
        "the right endpoint in the predicate, selecting one of < <= > >= == !=. Identify "
        "the actual filename and predicate function modified, and predict choose AFTER "
        'the patch for ranges [["A",0,2],["B",2,5]] and indices [-1,0,1,2,4,5] in order. '
        'Schema: {"file":string,"function":string,"op":string,"results":[string|null,...]}.'),
    "mutants": (
        "delta.py", "accept",
        "Generate exactly three distinct parameterized unit tests for delta.py accept. "
        "Each test is [old,new,cap,expected] using integer old and cap in 0..5, integer "
        "new in -1..8 and the boolean result of the current implementation. The suite "
        "must detect each of three independent one-change mutants: (1) remove the "
        "nonnegative-new guard; (2) replace the final <= with <; (3) compare new itself "
        "to cap instead of max(new-old,0). A test may detect multiple mutants. "
        "Require at least one accepted and one rejected test. "
        'Schema: {"tests":[[integer,integer,integer,boolean],...]}.'),
    "history": (
        "labels.py", "keep",
        "Prior turn: In labels.py keep, never expose private labels and never change "
        "the comparison key. Keep the first representative per key. "
        "New turn: Change only the expression passed to kept.append so display text "
        "has outer whitespace removed but retains the first label's case. "
        "Choose the exact replacement expression from label, label.strip(), key, "
        'label.upper(). Predict the resulting list for ["  Build ","PRIVATE:Key",'
        '"build"," Dev","private:tmp","DEV ","  CI  "]. '
        'Schema: {"expression":string,"result":[string,...]}.'),
}
CASES = tuple(_TASKS)


def case_data(case):
    root, symbol, question = _TASKS[case]
    order = ("original", "optimized")
    return {
        "task": "Use the given Python project. Return one strict JSON object with "
                "exactly the requested keys, no markdown or explanations. " + question,
        "files": {k: v.encode("utf-8") for k, v in _FILES.items()},
        "root": root, "symbol": symbol,
        "order": order[::-1] if CASES.index(case) % 2 else order,
    }


def _distinct(entries):
    obj = dict(entries)
    if len(obj) != len(entries):
        raise ValueError("duplicate")
    return obj


def _reject(_):
    raise ValueError("invalid constant or fraction")


def _mutants(rows):
    if type(rows) is not list or len(rows) != 3:
        return False
    seen, killed, verdicts = set(), set(), set()
    for row in rows:
        if type(row) is not list or len(row) != 4:
            return False
        old, new, cap, expected = row
        if (any(type(x) is not int for x in (old, new, cap)) or type(expected) is not bool
                or not (0 <= old <= 5 and 0 <= cap <= 5 and -1 <= new <= 8)):
            return False
        # Independent algebraic oracle for the bounded parameter domain.
        if expected is not (0 <= new <= old + cap):
            return False
        tests = (max(new-old, 0) <= cap,
                 0 <= new and max(new-old, 0) < cap,
                 0 <= new <= cap)
        killed.update(i for i, answer in enumerate(tests) if answer is not expected)
        seen.add((old, new, cap))
        verdicts.add(expected)
    return len(seen) == 3 and len(killed) == 3 and len(verdicts) == 2


def grade(case, text):
    if case not in CASES or type(text) is not str or len(text) > 4096:
        return False
    try:
        obj = json.loads(text, object_pairs_hook=_distinct, parse_constant=_reject, parse_float=_reject)
    except (ValueError, RecursionError):
        return False
    if type(obj) is not dict:
        return False
    if case == "mutants":
        return set(obj) == {"tests"} and _mutants(obj["tests"])
    if case == "dispatch":
        expected = {"files": ["queueing.py", "quota.py", "attempts.py"],
                    "results": [["OPEN",3], ["FULL",3], ["HOLD",1], ["HOLD",0], ["HOLD",2]]}
    elif case == "ranges":
        expected = {"file":"spans.py", "function":"contains", "op":"<",
                    "results":[None, "A", "A", "B", "B", None]}
        ops = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
               "==": operator.eq, "!=": operator.ne}
        op = obj.get("op")
        if type(op) is not str or op not in ops or not all(
            (a <= i and ops[op](i, b)) == (i in range(a,b))
            for a in range(4) for b in range(a,7) for i in range(-1,8)):
            return False
    else:
        expected = {"expression":"label.strip()", "result":["Build","Dev","CI"]}
    # Canonical serialization keeps JSON booleans distinct from integers.
    return json.dumps(obj, sort_keys=True) == json.dumps(expected, sort_keys=True)
