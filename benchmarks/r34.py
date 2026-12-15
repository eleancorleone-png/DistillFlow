"""R34 public DistillFlow conformance tasks. See PLAN; no calls made here."""
import ast
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent

from distillflow import (
    FileMode, FilePersonal, LocalContext, LocalEntry, LocalVersion, manifest_sha256,
)
from distillflow.context_selection import select_context
from .r33 import _measure, _sha, _unique


PIN = "9861ca4ae2cd02ebf04dc36e9a07a27575a8251a"
SOURCE = {
    "_ollama.py": "43e4b7530115fb399fbe70c3ef21877752e101fa01cc84a8c1e42df4eddd12b8",
    "_inference_cost.py": "c3368f25af0bd53b18cadb68b5d7640f66994a6bdda2c60fcbd6a5b16186dc8d",
    "local_inference.py": "d61a322599347faffe6b4fa6d5d37c0940a9ae30f5372b5f6680228f6be5d39b",
}
# Exact function bodies except LF and outer indentation. No code is loaded
# from outside the approved pinned sources. Aliases identify excerpt units.
EXCERPTS = {
    "meter.py": ("_ollama.py", ("count", "generate")),
    "scope.py": ("_ollama.py", ("_local", "qualify")),
    "invoke.py": ("local_inference.py", ("LocalInference.generate",)),
    "cost.py": ("_inference_cost.py", ("_amount", "account")),
    "compare.py": ("_inference_cost.py", ("compare_arms",)),
}
DEPS = {"meter.py": (), "scope.py": (), "invoke.py": ("scope.py", "meter.py"),
        "cost.py": (), "compare.py": ("cost.py",)}
HEADER = (
    "Derive regression oracles from these DistillFlow R33 excerpts. "
    "meter.py and scope.py are from _ollama; invoke.py is LocalInference's method. "
    "require(false, reason) raises InferenceError (a ValueError included in TRANSPORT_ERRORS). "
    "All unspecified fields and operations are valid. Return only one JSON object, "
    "exact keys and array order, no markdown.\n"
)
PLAN = {
    "parser": (
        (("meter.py", "generate"),),
        "For meter.py generate use prompt_eval_count=13 and eval_count=4. "
        "Six independent cases for prompt_eval_cached_count: 9, missing, 14, true, -1, "
        "then 9 plus an extra provider field other_count=1. For each return "
        "[input,output,total,cached_input,reasoning] or null if rejected. "
        'Schema: {"cases":[...]}'),
    "charges": (
        (("meter.py", "generate"), ("cost.py", "account")),
        "Follow meter.py generate to cost.py account. prompt_eval_count=200, "
        "prompt_eval_cached_count=120, eval_count=20. Non-synthetic, rate Decimal "
        "2 USD per million input and 5 USD per million output; supplied matching "
        "provider_statement fee USD 0.000070. Return usage total, computed and supplied "
        "amounts as integer millionths of USD, billing_verified, and the exact "
        "require reason if fee project_sha256 differs instead. "
        'Schema: {"total":int,"computed_micro":int,"supplied_micro":int,'
        '"billing_verified":bool,"mismatch":str}'),
    "recovery": (
        (("invoke.py", "generate"),),
        "For invoke.py generate, each fresh approval hits an independent case: "
        "(a) /api/show capabilities is the string 'completion' instead of a list; "
        "(b) successful preflight, /api/generate reports cached count 99 and prompt count 1; "
        "(c) successful preflight, valid response with done_reason 'length'. "
        "Return [receipt.status, receipt.generate_requests, receipt.finish] for each, "
        "and whether a second generate with the same consumed approval can send again. "
        'Schema: {"cases":[...],"can_resend":bool}'),
    "quality": (
        (("compare.py", "compare_arms"),),
        "Build a minimal regression test for compare_arms. Distinct attempts, both "
        "COMPLETE, identical comparison keys. Left usage input/output 80/20, right "
        "50/35. No fees or rates. Both finish stop, non-synthetic, quality true/true "
        "except as varied. Cases: (a) unchanged; (b) right finish length only; "
        "(c) both synthetic only; (d) right quality false only. Return for each "
        "[token_delta.total,quality_passed,token_reduction_observed,benefit_claim]. "
        'Schema: {"cases":[...]}'),
}
CASES = tuple(PLAN)


def corpus(source_root=None):
    # The R33 excerpts are historical benchmark inputs, not live product code.
    root = (Path(__file__).resolve().parent / "pins" / "r33"
            if source_root is None else Path(source_root))
    bodies = {}
    for filename, digest in SOURCE.items():
        raw = (root / "distillflow" / filename).read_bytes().replace(b"\r\n", b"\n")
        if _sha(raw) != digest:
            raise ValueError("R33_PIN_MISMATCH")
        lines = raw.decode("utf-8").splitlines(keepends=True)
        tree = ast.parse(raw)
        for top in tree.body:
            if isinstance(top, ast.ClassDef):
                prefix, nodes = top.name + ".", top.body
            else:
                prefix, nodes = "", [top]
            for node in nodes:
                if isinstance(node, ast.FunctionDef):
                    bodies[filename, prefix + node.name] = dedent(
                        "".join(lines[node.lineno-1:node.end_lineno])).encode("utf-8")
    return {label: b"\n".join(bodies[name, func] for func in funcs)
            for label, (name, funcs) in EXCERPTS.items()}


def _arm(view, selection, task):
    blocks, hashes = [], {}
    for label, offset, length in selection:
        item = view.read(label, offset=offset, length=length)
        hashes[label] = item["sha256"]
        blocks.append(f"--- {label} (current, byte {offset}) ---\n"
                      + item["data"].decode("utf-8") + "\n")
    prompt = "".join(blocks) + "--- Task ---\n" + task
    raw = prompt.encode("utf-8")
    return dict(selection=selection, prompt=prompt, prompt_sha256=_sha(raw),
                prompt_bytes=len(raw), source_sha256=hashes,
                logical_source_bytes=sum(item[2] for item in selection))


@contextmanager
def benchmark_case(case, *, scratch=None, source_root=None):
    """Expose R33 SDK-compatible selections, not pre-sent wire requests."""
    roots, instruction = PLAN[case]
    task, timings = HEADER + instruction, {}
    with _measure(timings, "prepare_public_excerpts"):
        sources = corpus(source_root)
        identity = [(label, _sha(src)) for label, src in sources.items()]
        fingerprint = _sha(json.dumps(identity, separators=(",", ":")).encode())
    parent = Path.cwd() if scratch is None else Path(scratch).resolve(strict=True)
    with TemporaryDirectory(dir=parent, prefix="r34-") as tmp:
        base = Path(tmp)
        scope = dict(principal_id="benchmark", project_id="distillflow")
        with _measure(timings, "file_init_approve_deliver_pin"):
            files = FilePersonal.initialize(base / "sample.p30db", **scope)
            pin = files.installation
            entries = []
            for label, data in sources.items():
                path = base / (label + ".dat")
                path.write_bytes(data)
                approval = files.approve_new(path, sha256=_sha(data), length=len(data))
                (base / (label + ".task")).write_text(approval.task, encoding="ascii")
                entries.append(LocalEntry(label, LocalVersion.from_delivery(files.deliver(approval))))
            entries = tuple(entries)
            digest = manifest_sha256(pin, entries)
        with _measure(timings, "file_reopen_including_audit"):
            files = FilePersonal(pin, mode=FileMode.RECOVERY, **scope)
        with _measure(timings, "q02_cold_including_file_reads_and_audits"):
            view = LocalContext.open(files, retained_installation=pin, entries=entries,
                                     expected_manifest_sha256=digest)
        with view:
            with _measure(timings, "reviewed_selection"):
                plan = select_context(view, allowed=tuple(sources), roots=roots, dependencies=DEPS)
            arms = {}
            for arm in ("original", "optimized"):
                with _measure(timings, arm + "_assembly"):
                    arms[arm] = _arm(view, plan[arm], task)
            if arms["original"]["source_sha256"] != dict(identity):
                raise ValueError("WRONG_CORPUS")
            order = ("original", "optimized")
            if CASES.index(case) % 2:
                order = order[::-1]
            yield view, pin, dict(
                benchmark=case, fixture_sha256=fingerprint, task=task,
                task_sha256=_sha(task.encode()), manifest_sha256=digest,
                arms=arms, local_preparation=timings, order=order,
                fallback_reason=plan["fallback_reason"], physical_io="UNKNOWN",
                prompt_scope="R33_PREVIEW_VERIFY_AGAINST_ACTUAL_DISPATCH")


def grade(case, text):
    """Independent constants cross-checked on pinned product in test_r34.py.

    Require a successful non-truncated provider stop *separately*. No execution
    of model code. Do not grant correctness via Python's int == bool equality.
    """
    expected = {
        "parser": {"cases": [[13, 4, 17, 9, None], [13, 4, 17, None, None],
                             None, None, None, None]},
        "charges": {"total": 220, "computed_micro": 500, "supplied_micro": 70,
                    "billing_verified": False, "mismatch": "FEE_SCOPE"},
        "recovery": {"cases": [["REJECTED", 0, None], ["UNKNOWN", None, None],
                               ["COMPLETE", 1, "length"]], "can_resend": False},
        "quality": {"cases": [[15, True, True, False], [15, False, False, False],
                              [15, True, False, False], [15, False, False, False]]},
    }[case]
    if type(text) is not str or len(text) > 4096:
        return False
    try:
        observed = json.loads(text, object_pairs_hook=_unique)
        return json.dumps(observed, sort_keys=True, allow_nan=False) == json.dumps(
            expected, sort_keys=True, allow_nan=False)
    except (ValueError, RecursionError):
        return False