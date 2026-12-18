from base64 import b64encode
import io
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from distillflow import selected_task_intent as prepare
from distillflow import task_intent_review as review
from distillflow.state import canonical, digest


BASE = b"Goal: Review receipts\r\nRequirement: Keep 18ms\r\n"
REVISED = b"Goal: Review receipts\nRequirement: Keep 30ms\n"


class LocalDraftHandoffTest(TestCase):
    def test_explicit_producer_retains_only_source_and_canonical_pin(self):
        args = ["--file", "/chosen/source", "--sha256", digest(BASE)]
        with patch.object(prepare, "_read_pinned", return_value=BASE) as chosen:
            with patch("sys.stdout", new_callable=io.StringIO) as normal:
                self.assertEqual(prepare.main(args, installed_root=Path("/installed")), 0)
            with patch("sys.stdout", new_callable=io.StringIO) as retained:
                self.assertEqual(prepare.main(args + ["--retain-draft"],
                                              installed_root=Path("/installed")), 0)
            self.assertEqual(chosen.call_count, 2)
        draft = json.loads(retained.getvalue())
        self.assertEqual(draft, {"schema": "DF-LOCAL-DRAFT/1",
                                 "source_b64": b64encode(BASE).decode("ascii"),
                                 "source_sha256": digest(BASE),
                                 "prepared_sha256": digest(normal.getvalue().encode().rstrip(b"\n"))})
        self.assertEqual(prepare._load_draft(retained.getvalue().encode())[0], BASE)

    def test_two_input_comparison_reuses_legacy_core_without_original_read(self):
        pin = digest(BASE)
        prepared = prepare._prepare_raw(BASE, pin)
        capsule = canonical(prepare._draft_capsule(BASE, pin, prepared)) + b"\r\n"
        argv = ["--draft-capsule", "/chosen/draft", "--draft-capsule-sha256", digest(capsule),
                "--revised-source", "/chosen/revision", "--revised-source-sha256", digest(REVISED)]
        with patch.object(review, "_read_pinned", side_effect=[capsule, REVISED]) as reader:
            result = review.review(review._arguments(argv), Path("/installed"))
        self.assertEqual([call.args[0] for call in reader.call_args_list],
                         ["/chosen/draft", "/chosen/revision"])
        self.assertEqual(result["origin"], "UNVERIFIED")
        self.assertEqual(result["historical"], dict(state="LOCAL_DRAFT_PREPARED_UNSENT",
                                                   current_state="UNKNOWN", pending="UNKNOWN"))
        self.assertEqual([(x["text"], x["change"]) for x in result["requirements"]],
                         [("Keep 18ms", "removed"), ("Keep 30ms", "added")])
        self.assertNotIn("instruction_request", result)
        with self.assertRaises(ValueError):
            review._arguments(argv + ["--baseline-source", "/previous"])
        with self.assertRaises(ValueError):
            review._arguments(argv + ["--draft-capsule-sha256", digest(capsule)])

    def test_capsule_format_and_recomputed_bindings(self):
        good = prepare._draft_capsule(BASE, digest(BASE), prepare._prepare_raw(BASE, digest(BASE)))
        repl = b64encode(REVISED).decode("ascii")
        data = canonical(good)
        bad = [data + b"\n\n", b" " + data, data[:-1], b'{"schema":"dupe",' + data[1:],
               canonical(dict(good, source_b64=repl)),
               canonical(dict(good, source_b64=repl, source_sha256=digest(REVISED))),
               canonical(dict(good, approval=True)), canonical(dict(good, status="COMPLETED")),
               canonical(dict(good, source_b64=good["source_b64"] + "=")),
               b"x" * (prepare._MAX_DRAFT + 1)]
        for wire in bad:
            with self.subTest(wire=wire[:40]), self.assertRaises(ValueError):
                prepare._load_draft(wire)
        self.assertEqual(prepare._load_draft(data)[1], digest(BASE))
