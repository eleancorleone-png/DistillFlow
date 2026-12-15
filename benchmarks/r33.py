"""R33 public fixture only. No credentials, transport, token estimates or billing.

Run from the product root: python -B -S -m benchmarks.r33
Prompts and hashes below are offline comparison previews, not SDK wire requests.
Use the transport's captured inputs to assess any actual call.
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import operator
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from distillflow import (
    FileMode, FilePersonal, LocalContext, LocalEntry, LocalVersion, manifest_sha256,
)


def _unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate keys")
    return obj


def grade(text):
    """Bounded one-operator patch oracle; never execute model-produced code.

    Only for a completed response to inventory.patch/1; no response is NOT_RUN.
    """
    if type(text) is not str or len(text) > 1024:
        return False
    try:
        obj = json.loads(text, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return False
    if type(obj) is not dict or set(obj) != {"operator", "results"}:
        return False
    symbols = {">": operator.gt, ">=": operator.ge, "<": operator.lt,
               "<=": operator.le, "==": operator.eq, "!=": operator.ne}
    op, predictions = obj["operator"], obj["results"]
    if type(op) is not str or op not in symbols or type(predictions) is not list:
        return False
    if not all(type(p) is bool for p in predictions):
        return False

    # Frozen business oracle, independent of both the selector and the patch.
    def eligible(stock, held, qty):
        return qty >= 1 and stock - held - qty >= 2

    examples = ((6, 1, 3), (6, 1, 4), (2, 1, 0), (3, 4, 1), (8, 0, 1))
    if predictions != [eligible(*case) for case in examples]:
        return False
    # Evaluate the constrained patch against more than the visible examples.
    compare = symbols[op]
    return all((qty > 0 and compare(max(0, stock - held - 2), qty))
               == eligible(stock, held, qty)
               for stock in range(10) for held in range(8) for qty in range(-1, 11))


@contextmanager
def _measure(timings, name):
    wall, cpu = perf_counter_ns(), process_time_ns()
    try:
        yield
    finally:
        timings[name] = {"wall_ns": perf_counter_ns() - wall,
                         "process_cpu_ns": process_time_ns() - cpu}


def _sha(raw):
    return sha256(raw).hexdigest()


def _arm(task, sources):
    prompt = task + "\n\n" + "".join(
        f"--- {label} ---\n" + data.decode("utf-8") for label, data in sources.items())
    raw = prompt.encode("utf-8")
    return {"selection": tuple((k, 0, len(v)) for k, v in sources.items()),
            "prompt": prompt, "prompt_sha256": _sha(raw), "prompt_bytes": len(raw),
            "source_sha256": {k: _sha(v) for k, v in sources.items()},
            "logical_source_bytes": sum(map(len, sources.values()))}


@contextmanager
def benchmark_case(*, scratch=None):
    """Build two comparable inputs via the R31/R32 SDK from one frozen corpus."""
    raw = Path(__file__).with_name("r33_inventory.json").read_bytes()
    if _sha(raw) != "6013c9c3c69823d7ef14ec96176427f239cf8d1c81432d5d5b6e7078e6698f71":
        raise ValueError("unreviewed fixture; use the pinned inventory.patch/1 bytes")
    corpus = json.loads(raw, object_pairs_hook=_unique)
    task, timings = corpus["task"], {}
    sources = {k: v.encode("utf-8") for k, v in corpus["files"].items()}
    parent = Path.cwd() if scratch is None else Path(scratch).resolve(strict=True)
    with TemporaryDirectory(dir=parent, prefix="r33-") as tmp:
        root = Path(tmp)
        paths = [root / f"source{i}.dat" for i in range(len(sources))]
        for path, data in zip(paths, sources.values()):
            path.write_bytes(data)
        scope = dict(principal_id="benchmark", project_id="inventory")
        with _measure(timings, "file_init_approve_deliver_pin"):
            files = FilePersonal.initialize(root / "test.p30db", **scope)
            pin = files.installation
            entries = []
            for path, (label, data) in zip(paths, sources.items()):
                approval = files.approve_new(path, sha256=_sha(data), length=len(data))
                # Keep the ID before delivery; an exception aborts the entire run.
                (root / (path.name + ".task")).write_text(approval.task, encoding="ascii")
                entry = LocalEntry(label, LocalVersion.from_delivery(files.deliver(approval)))
                entries.append(entry)
            entries = tuple(entries)
            digest = manifest_sha256(pin, entries)
        with _measure(timings, "file_reopen_including_audit"):
            files = FilePersonal(pin, mode=FileMode.RECOVERY, **scope)
        with _measure(timings, "q02_cold_including_file_reads_and_audits"):
            context = LocalContext.open(files, retained_installation=pin, entries=entries,
                                        expected_manifest_sha256=digest)
        with context:
            with _measure(timings, "original_assembly"):
                full = {r["label"]: context.read(r["label"], offset=0,
                        length=r["current"]["snapshot_bytes"])["data"]
                        for r in context.find()["rows"]}
                original = _arm(task, full)
            with _measure(timings, "optimized_assembly"):
                (target,) = context.find(symbol="can_fulfil")["rows"]
                label = target["label"]
                chosen = {label: context.read(label, offset=0,
                          length=target["current"]["snapshot_bytes"])["data"]}
                deps = context.prefetch(label, max_bytes=8192)
                if deps["status"] != "BOUNDED_DIRECT_SYNTAX" or deps["unknown"] or deps["omitted"]:
                    raise ValueError("incomplete fixture dependencies")
                chosen.update((item["label"], item["data"]) for item in deps["items"])
                optimized = _arm(task, chosen)
            if full != sources or chosen != {k: sources[k] for k in ("orders.py", "inventory.py")}:
                raise ValueError("fixture snapshot mismatch")
            pair = {
                "benchmark": corpus["id"], "fixture_sha256": _sha(raw), "task": task,
                "task_sha256": _sha(task.encode("utf-8")), "manifest_sha256": digest,
                "arms": {"original": original, "optimized": optimized},
                "local_preparation": timings,
                "cpu_note": "OS process clock deltas; zero ticks do not imply zero work",
                "scope": "SHARED_COLD_OPEN_THEN_TWO_WARM_QUERIES",
                "prompt_scope": "OFFLINE_PREVIEW_NOT_WIRE_INPUT",
                "physical_io": "UNKNOWN",
            }
            yield context, pin, pair


def prepare(*, scratch=None):
    """Offline report only. No transport; therefore no provider or quality data."""
    with benchmark_case(scratch=scratch) as (_, _, pair):
        return dict(pair, dispatch="NOT_RUN", provider_usage=None, bill=None, answer_quality=None)


if __name__ == "__main__":
    print(json.dumps(prepare(), sort_keys=True, allow_nan=False))
