"""Focused local verification for the fixed 065 evidence view."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import fixture_occurrence_review as view
from distillflow.meter import IndependentCollector
from distillflow.state import canonical, digest


def pack(occurrence):
    body = b"public-fixture:installed W11"
    row = dict(event_id=occurrence, step="fixture-step", source=digest(body),
               revision="fixture-revision", acl_epoch=1, action="send",
               span=[0, len(body)], tokens=1)
    names = ("task", "pair", "arm", "contract")
    scope = ("fixture-task", "fixture-pair", "baseline", "fixture-contract")
    collector = IndependentCollector(*scope)
    collector.observe(**row)
    observed = dict(event=occurrence, request_sha256=digest(body), authority_sha256="1" * 64,
                    tokenizer_sha256="2" * 64, renderer_sha256="3" * 64, observed_tokens=1,
                    spans=[[0, len(body), "payload", 1]])
    event = dict(row, **dict(zip(names, scope)))
    return {view._EVENT: canonical(event), view._DIRECTORY: canonical(collector.seal()["directory"]),
            view._OBSERVER: canonical(dict(profile="Q01-OBSERVATION-INTAKE/1", events=[observed])),
            view._CAPTURE: body}


def pins_of(data):
    return {name: digest(value) for name, value in data.items()}


class FixtureOccurrenceReview(unittest.TestCase):
    def setUp(self):
        self.occurrence = "fixture-065-" + "1" * 32
        self.data = pack(self.occurrence)

    def check(self, data):
        return view._check(self.occurrence, pins_of(data), data)

    def test_fixed_result_and_no_authority(self):
        report = self.check(self.data)
        self.assertEqual(report["status"], "FIXTURE_OCCURRENCE_CORROBORATED_NOT_QUALIFIED")
        self.assertEqual(report["origin"], "UNVERIFIED")
        self.assertEqual(report["pin_provenance"], "NOT_VERIFIED")
        self.assertIsNone(report["physical_tokens"])
        self.assertFalse(any(report[k] for k in ("authority_proven", "execution_authorized",
                             "retry_authorized", "release_authorized", "formal_acceptance")))

    def test_repin_same_text_does_not_make_same_occurrence(self):
        other = pack("fixture-065-" + "2" * 32)
        self.assertEqual(self.data[view._CAPTURE], other[view._CAPTURE])
        for name in (view._EVENT, view._DIRECTORY, view._OBSERVER):
            with self.subTest(leaf=name), self.assertRaises(ValueError):
                self.check(dict(self.data, **{name: other[name]}))

    def test_repin_observation_scope_count_and_duplicates(self):
        good = view._decode(self.data[view._OBSERVER])
        for change in ("duplicate", "count", "partition", "foreign"):
            row = deepcopy(good)
            if change == "duplicate":
                row["events"].append(deepcopy(row["events"][0]))
            if change == "count":
                row["events"][0]["observed_tokens"] = True
            if change == "partition":
                row["events"][0]["spans"][0][2] = "reference"
            if change == "foreign":
                row["events"][0]["extra"] = 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(dict(self.data, **{view._OBSERVER: canonical(row)}))

    def test_repin_directory_still_rejects_conflict_wire_and_count(self):
        valid = view._decode(self.data[view._DIRECTORY])
        for change in ("duplicate", "conflict", "noncanonical", "boolean"):
            directory = deepcopy(valid)
            if change == "duplicate":
                directory["events"]["fixture-extra"] = directory["events"][self.occurrence]
            if change == "conflict":
                directory["conflicts"]["fixture-conflict"] = directory["events"][self.occurrence]
            if change == "boolean":
                directory["events"][self.occurrence]["tokens"] = True
            raw = canonical(directory) + (b"\n" if change == "noncanonical" else b"")
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(dict(self.data, **{view._DIRECTORY: raw}))

    def test_pins_are_fixed_unambiguous_and_checked_before_evidence_json(self):
        obj = dict(profile=view._PROFILE, occurrence=self.occurrence, sha256=pins_of(self.data))
        self.assertEqual(view._pins_from(canonical(obj)), (self.occurrence, obj["sha256"]))
        for raw in (b'{"occurrence":"x","occurrence":"x"}', b"\xff",
                    canonical(dict(obj, extra=1)), canonical(dict(obj, occurrence=self.occurrence.upper()))):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                view._pins_from(raw)
        with patch.object(view, "_decode", side_effect=AssertionError("must not decode before pin")):
            with self.assertRaises(ValueError):
                view._check(self.occurrence, obj["sha256"], dict(self.data, **{view._EVENT: b"{"}))

    def test_concrete_bounded_read_and_no_writes(self):
        with TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            bundle, install = parent / "packet", parent / "install"
            bundle.mkdir()
            install.mkdir()
            for name, raw in self.data.items():
                (bundle / name).write_bytes(raw)
            pins = parent / "pins.json"
            pins.write_bytes(canonical(dict(profile=view._PROFILE, occurrence=self.occurrence,
                                            sha256=pins_of(self.data))))
            with patch("distillflow.personal_rt_coverage_cli._linux_local_paths"), \
                    patch.object(view, "_read_stable", wraps=view._read_stable) as reads:
                result = view._read_review(str(bundle), str(pins), install)
                self.assertEqual(result["status"], "FIXTURE_OCCURRENCE_CORROBORATED_NOT_QUALIFIED")
                self.assertEqual([c.args[0].name for c in reads.call_args_list], [pins.name, *self.data])
                self.assertEqual({p.name: p.read_bytes() for p in bundle.iterdir()}, self.data)
                inside = bundle / "pins.json"
                inside.write_bytes(pins.read_bytes())
                with self.assertRaises(ValueError):
                    view._read_review(str(bundle), str(inside), install)
