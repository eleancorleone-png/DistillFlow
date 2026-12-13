"""Offline synthetic handoff benchmark. Not a model dispatch or an acceptance test."""
import argparse
import base64
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path
from unittest.mock import patch

import tiktoken
from tiktoken_ext import openai_public

ROOT = Path(__file__).resolve().parent
BASE = "963685eecf5599109d6c8837c550fdc153bff5fc"
PINS = {
    "__init__.py": "a47dd706721148c78b49fc1a645b834f9af17f98adf2d1e06fca71875166d62c",
    "intent.py": "4a2ea52fccb3a29f4f280bfa2bdc1da03111c30fecb643f1424ec698c615c204",
    "state.py": "77954b4d593e5c4abb96e1a3210dd741630c26408076aab029033b2ffe37be09",
}
VOCAB = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
FIXTURES = "0fd6487148892332bd9133eec34c5ac36e926cafa0222a0de1d61ebdd3a04727"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def setup(path, vocab):
    check(importlib.metadata.version("tiktoken") == "0.12.0", "tokenizer version")
    data = vocab.read_bytes()
    check(sha(data) == VOCAB, "vocabulary digest")
    ranks = {base64.b64decode(key): int(index) for key, index in
             (line.split() for line in data.splitlines())}
    # Keep the pinned constructor's regex and special tokens; no downloader or cache.
    with patch.object(openai_public, "load_tiktoken_bpe", return_value=ranks):
        encoder = tiktoken.Encoding(**openai_public.o200k_base())
    for name, expected in PINS.items():
        check(sha((path / "distillflow" / name).read_bytes()) == expected, name)
    sys.path.insert(0, str(path.resolve()))
    from distillflow import intent, state
    check(Path(intent.__file__).resolve() == (path / "distillflow/intent.py").resolve(), "intent")
    check(Path(state.__file__).resolve() == (path / "distillflow/state.py").resolve(), "state")
    return encoder, intent, state.canonical


def source(value):
    if type(value) is str:
        return value
    check(type(value) is dict, "source format")
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def edit(before, after):
    # Unicode scalars, not UTF-8 offsets. Emit a single contiguous edit.
    lead = tail = 0
    limit = min(len(before), len(after))
    while lead < limit and before[lead] == after[lead]:
        lead += 1
    while tail < limit - lead and before[-1-tail] == after[-1-tail]:
        tail += 1
    return [sha(before.encode()), lead, tail, after[lead:len(after)-tail]]


def restore(path, payload, previous, expected):
    if path == "raw":
        value = payload
    elif path == "compact":
        value = source(json.loads(payload)).encode()
    elif path == "delta":
        ref, lead, tail, middle = json.loads(payload)
        check(previous is not None, "missing_base")
        check(sha(previous.encode()) == ref, "wrong_base")
        check(type(lead) is int and type(tail) is int and min(lead, tail) >= 0
              and lead + tail <= len(previous) and type(middle) is str, "invalid_edit")
        value = (previous[:lead] + middle + previous[len(previous)-tail:]).encode()
    else:
        raise ValueError("unknown_codec")
    check(sha(value) == expected, "output_mismatch")
    return value


def benchmark(args):
    enc, intent, canonical = setup(args.baseline, args.vocab)
    fixtures = (ROOT / "fixtures.json").read_bytes()
    check(sha(fixtures) == FIXTURES, "fixture digest")

    def count(payload):
        ids = enc.encode_ordinary(payload.decode())
        check(enc.decode_bytes(ids) == payload, "tokenizer roundtrip")
        return len(ids)

    cases = []
    for f in json.loads(fixtures):
        before, after = source(f["before"]), source(f["after"])
        raw = after.encode()
        spans = []
        check({"constraint", "file", "unfinished"} <= f["markers"].keys(), "coverage")
        for label, text in f["markers"].items():
            start = raw.index(text.encode())
            spans.append(intent.Span(label, start, start + len(text.encode())))
        src = intent.Source.capture(f["id"], raw, tuple(spans))
        direct = intent.render_intent(src, representation="raw")
        check(direct.mode == "direct" and direct.payload == raw, "W06 direct")
        ir = intent.render_intent(src, representation="json")
        check(ir.mode == "json", "W06 json")
        for atom in json.loads(ir.payload)["protected_spans"]:
            piece = raw[atom["start"]:atom["end"]]
            check(sha(piece) == atom["sha256"] and
                  base64.b64decode(atom["bytes_b64"]) == piece, "W06 atom")
        patch_data = edit(before, after)
        wires = {"raw": direct.payload, "compact": canonical(f["after"]),
                 "delta": canonical(patch_data)}
        counts = {}
        for mode, payload in wires.items():
            value = restore(mode, payload, before if mode == "delta" else None, src.sha256)
            check(raw == value, "byte equality")
            for span in spans:
                check(value[span.start:span.end] == f["markers"][span.kind].encode(), span.kind)
            counts[mode] = count(payload)
        initial = count(before.encode())
        negative = {}
        for reason, mode, payload, base in (
            ("missing_base", "delta", wires["delta"], None),
            ("wrong_base", "delta", wires["delta"], before + "!"),
            ("invalid_edit", "delta", canonical([patch_data[0], len(before)+1, 0, ""]), before),
            ("output_mismatch", "raw", raw.replace(f["markers"]["unfinished"].encode(), b""), None),
            ("unknown_codec", "unknown", raw, None),
        ):
            try:
                restore(mode, payload, base, src.sha256)
            except ValueError as exc:
                check(str(exc) == reason, "unexpected failure")
                negative[reason] = "rejected"
            else:
                raise ValueError("failed negative: " + reason)
        counts["adaptive_warm"] = min(counts.values())
        counts["adaptive_cold"] = min(counts["raw"], counts["compact"])
        cases.append(dict(id=f["id"], source_format="text" if type(f["after"]) is str else "pretty_json",
                          target_sha256=src.sha256, base_sha256=patch_data[0],
                          payload_tokens=counts, raw_base_tokens=initial,
                          w06_audit_json_tokens=count(ir.payload),
                          wire_bytes={k: len(v) for k, v in wires.items()},
                          wire_sha256={k: sha(v) for k, v in wires.items()},
                          warm_choice=min(wires, key=counts.get),
                          byte_equal=list(wires), markers_matched_per_path=list(f["markers"]),
                          negative=negative))
    totals = {k: sum(c["payload_tokens"][k] for c in cases) for k in cases[0]["payload_tokens"]}
    bootstrap = sum(c["raw_base_tokens"] for c in cases)
    return dict(scope="offline_synthetic_payload_only", baseline=BASE, w06_sha256=PINS,
                tokenizer="tiktoken==0.12.0/o200k_base/encode_ordinary", vocabulary_sha256=VOCAB,
                fixture_sha256=FIXTURES, script_sha256=sha(Path(__file__).read_bytes()),
                totals=totals, two_turn_including_initial_raw={k: v+bootstrap for k, v in totals.items()},
                standalone_delta_without_base="blocked",
                w06_audit_json_tokens=sum(c["w06_audit_json_tokens"] for c in cases),
                equal_roundtrips=sum(len(c["byte_equal"]) for c in cases),
                protected_checks=sum(len(c["markers_matched_per_path"])*len(c["byte_equal"]) for c in cases),
                rejected_controls=sum(len(c["negative"]) for c in cases),
                provider_usage="not_run", model_quality="not_run", windows="not_run",
                formal_acceptance=False, cases=cases)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--baseline", required=True, type=Path)
    p.add_argument("--vocab", required=True, type=Path)
    print(json.dumps(benchmark(p.parse_args()), ensure_ascii=False, indent=2, sort_keys=True))
