"""Offline tests for trace_share.py. Run with: python3 -m unittest -v test_trace_share

Synthetic forbidden strings below are made-up tokens. The test checks that none
of them appear in any output, and that the output uses only allowlisted keys.
"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import trace_share as ts

HERE = Path(__file__).resolve().parent

# Made-up forbidden material. None of these should appear in any output.
FORBIDDEN = [
    "QZX-SYNTH-STDOUT-7731",
    "QZX-SYNTH-STDERR-4410",
    "QZX-SYNTH-TITLE-0092",
    "QZX-SYNTH-ARGV-3318",
    "QZX-SYNTH-CHECK-5521",
    "QZX-SYNTH-TASKID-8806",
    "QZX-SYNTH-FILENAME",
    "QZX-SYNTH-PATH-/synthetic/forbidden/answer.json",
    "QZX-SYNTH-EVENTNAME",
    "QZX-SYNTH-VERSION-9",
    "QZX-SYNTH-RC-STRING",
    "2099-12-31T23:59:59Z",
    "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef",
]

ALLOWED_TOP_KEYS = {"schema", "notice", "run", "totals", "event_counts", "tasks"}
ALLOWED_RUN_KEYS = {"tasks_total", "tasks_passed"}
ALLOWED_TOTAL_KEYS = {
    "events",
    "unusable_lines",
    "tasks_seen",
    "tool_calls",
    "stderr_lines",
    "artifacts",
    "duration_seconds_total",
    "peak_rss_mb_max",
}
ALLOWED_TASK_KEYS = set(ts.TASK_COLUMNS)


def _synthetic_trace_lines() -> list[str]:
    """A trace with forbidden text in almost every field the tool could copy."""
    task = "QZX-SYNTH-TASKID-8806"
    rows = [
        {"ts": "2099-12-31T23:59:59Z", "event": "run_start", "benchmark_version": "QZX-SYNTH-VERSION-9",
         "command_template": "QZX-SYNTH-ARGV-3318", "tasks": [task]},
        {"ts": "2099-12-31T23:59:59Z", "event": "task_start", "task_id": task,
         "title": "QZX-SYNTH-TITLE-0092", "argv": ["QZX-SYNTH-ARGV-3318"]},
        {"ts": "2099-12-31T23:59:59Z", "event": "agent_stdout", "task_id": task,
         "text": "QZX-SYNTH-STDOUT-7731"},
        {"ts": "2099-12-31T23:59:59Z", "event": "agent_stderr", "task_id": task,
         "text": "QZX-SYNTH-STDERR-4410"},
        {"ts": "2099-12-31T23:59:59Z", "event": "agent_exit", "task_id": task,
         "returncode": "QZX-SYNTH-RC-STRING", "timed_out": "yes"},
        {"ts": "2099-12-31T23:59:59Z", "event": "artifact", "task_id": task,
         "path": "QZX-SYNTH-PATH-/synthetic/forbidden/answer.json", "size_bytes": 76,
         "sha256": "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef"},
        {"ts": "2099-12-31T23:59:59Z", "event": "grade", "task_id": task, "passed": False,
         "checks": ["QZX-SYNTH-CHECK-5521"]},
        {"ts": "2099-12-31T23:59:59Z", "event": "QZX-SYNTH-EVENTNAME", "task_id": task, "text": "x"},
        {"ts": "2099-12-31T23:59:59Z", "event": "task_end", "task_id": task,
         "title": "QZX-SYNTH-TITLE-0092", "passed": False, "grader_passed": False,
         "returncode": 3, "timed_out": False, "duration_seconds": 1.25, "peak_rss_mb": 80.5,
         "checks": ["QZX-SYNTH-CHECK-5521"]},
        {"ts": "2099-12-31T23:59:59Z", "event": "run_end", "tasks_passed": 0, "tasks_total": 1},
    ]
    return [json.dumps(r) for r in rows] + ["not json QZX-SYNTH-STDOUT-7731", "[1, 2, 3]"]


def _write(dir_: Path, name: str, lines: list[str]) -> Path:
    path = dir_ / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _formulaic_trace(n_tasks: int, fail_every: int = 0) -> list[str]:
    """Task k passes unless k is a multiple of fail_every (when fail_every > 0)."""
    rows = [{"event": "run_start", "tasks": [f"id{k}" for k in range(n_tasks)]}]
    passed_total = 0
    for k in range(n_tasks):
        ok = not (fail_every and (k + 1) % fail_every == 0)
        passed_total += ok
        tid = f"id{k}"
        rows.append({"event": "task_start", "task_id": tid})
        rows.append({"event": "agent_stdout", "task_id": tid, "text": "same line"})
        rows.append({"event": "agent_exit", "task_id": tid, "returncode": 0 if ok else 1, "timed_out": False})
        if ok:
            rows.append({"event": "artifact", "task_id": tid, "path": "a.json", "size_bytes": 1, "sha256": "0" * 64})
        rows.append({"event": "task_end", "task_id": tid, "passed": ok, "grader_passed": ok,
                     "returncode": 0 if ok else 1, "timed_out": False,
                     "duration_seconds": 1.0, "peak_rss_mb": 100.0})
    rows.append({"event": "run_end", "tasks_passed": passed_total, "tasks_total": n_tasks})
    return [json.dumps(r) for r in rows]


class ForbiddenTextTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_no_forbidden_text_in_json_or_csv(self) -> None:
        src = _write(self.dir, "QZX-SYNTH-FILENAME.jsonl", _synthetic_trace_lines())
        before = src.read_bytes()
        out_json = self.dir / "summary.json"
        out_csv = self.dir / "summary.csv"
        self.assertEqual(ts.run([str(src), "-o", str(out_json), "--csv", str(out_csv)]), 0)

        json_text = out_json.read_text(encoding="utf-8")
        csv_text = out_csv.read_text(encoding="utf-8")
        for token in FORBIDDEN:
            self.assertNotIn(token, json_text)
            self.assertNotIn(token, csv_text)

        # The source file name must not appear, even though it was given as an argument.
        self.assertNotIn("QZX-SYNTH-FILENAME", json_text)
        self.assertNotIn(str(self.dir), json_text)
        # Input was not changed.
        self.assertEqual(src.read_bytes(), before)

    def test_only_allowlisted_keys_are_emitted(self) -> None:
        src = _write(self.dir, "t.jsonl", _synthetic_trace_lines())
        summary = ts.summarize_file(src)
        self.assertEqual(set(summary), ALLOWED_TOP_KEYS)
        self.assertEqual(set(summary["run"]), ALLOWED_RUN_KEYS)
        self.assertEqual(set(summary["totals"]), ALLOWED_TOTAL_KEYS)
        for task in summary["tasks"]:
            self.assertEqual(set(task), ALLOWED_TASK_KEYS)
        # The unknown event name is bucketed under "other" and never appears.
        self.assertNotIn("QZX-SYNTH-EVENTNAME", json.dumps(summary))
        self.assertEqual(summary["event_counts"].get("other"), 1)

    def test_wrong_types_are_dropped_not_copied(self) -> None:
        # Only the agent_exit line, so no later task_end can overwrite the bad values.
        exit_line = json.loads(_synthetic_trace_lines()[4])
        self.assertEqual(exit_line["event"], "agent_exit")
        summary = ts.summarize([exit_line])
        task = summary["tasks"][0]
        self.assertIsNone(task["returncode"])
        self.assertIsNone(task["timed_out"])
        self.assertNotIn("QZX-SYNTH-RC-STRING", json.dumps(summary))

    def test_unusable_lines_are_counted_not_echoed(self) -> None:
        src = _write(self.dir, "t.jsonl", _synthetic_trace_lines())
        summary = ts.summarize_file(src)
        self.assertEqual(summary["totals"]["unusable_lines"], 2)
        self.assertNotIn("not json", json.dumps(summary))

    def test_bool_is_not_accepted_as_int_and_nan_is_dropped(self) -> None:
        rows = [
            json.dumps({"event": "task_start", "task_id": "a"}),
            json.dumps({"event": "task_end", "task_id": "a", "returncode": True,
                        "duration_seconds": float("nan"), "peak_rss_mb": "12"}),
        ]
        summary = ts.summarize([json.loads(r) for r in rows])
        task = summary["tasks"][0]
        self.assertIsNone(task["returncode"])
        self.assertIsNone(task["duration_seconds"])
        self.assertIsNone(task["peak_rss_mb"])


class FormulaicAndBundledTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_formulaic_counts_are_exact(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=10, fail_every=5))
        s = ts.summarize_file(src)
        self.assertEqual(s["run"], {"tasks_total": 10, "tasks_passed": 8})
        self.assertEqual(s["totals"]["tasks_seen"], 10)
        self.assertEqual(s["totals"]["artifacts"], 8)
        self.assertEqual(s["totals"]["stderr_lines"], 0)
        self.assertEqual(s["totals"]["duration_seconds_total"], 10.0)
        self.assertEqual(s["totals"]["peak_rss_mb_max"], 100.0)
        self.assertEqual(s["event_counts"]["agent_stdout"], 10)
        self.assertEqual([t["label"] for t in s["tasks"]], [f"task-{i:02d}" for i in range(1, 11)])
        self.assertEqual([t["passed"] for t in s["tasks"]].count(False), 2)

    def test_numbered_labels_hide_raw_task_ids(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=3))
        text = json.dumps(ts.summarize_file(src))
        self.assertNotIn("id0", text)
        self.assertNotIn("id2", text)

    def test_bundled_reference_example(self) -> None:
        path = ts.BUNDLED_EXAMPLES_DIR / "reference.jsonl"
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        s = ts.summarize_file(path)
        self.assertEqual(s["run"], {"tasks_total": 2, "tasks_passed": 2})
        self.assertEqual(s["totals"]["artifacts"], 2)
        self.assertEqual(s["totals"]["stderr_lines"], 0)
        self.assertEqual(s["totals"]["unusable_lines"], 0)
        self.assertEqual(s["tasks"][0]["peak_rss_mb"], 118.4)
        self.assertEqual(s["tasks"][1]["peak_rss_mb"], 124.0)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
        text = json.dumps(s)
        for forbidden in ("Inspect an unfamiliar", "reading input.h5ad", "answer.json",
                          "gene_order=ok", "inspect_h5ad", "repair_gene_order", "sha256"):
            self.assertNotIn(forbidden, text)

    def test_bundled_incomplete_example(self) -> None:
        s = ts.summarize_file(ts.BUNDLED_EXAMPLES_DIR / "incomplete.jsonl")
        self.assertEqual(s["run"], {"tasks_total": 2, "tasks_passed": 1})
        second = s["tasks"][1]
        self.assertEqual(second["label"], "task-02")
        self.assertIs(second["passed"], False)
        self.assertEqual(second["returncode"], 1)
        self.assertEqual(second["stderr_lines"], 1)
        self.assertEqual(second["artifacts"], 0)
        text = json.dumps(s)
        self.assertNotIn("KeyError", text)
        self.assertNotIn("missing fixed.h5ad", text)

    def test_demo_writes_two_summaries_and_leaves_examples_unchanged(self) -> None:
        examples = [ts.BUNDLED_EXAMPLES_DIR / name for name in ts.BUNDLED_EXAMPLES]
        entries = sorted(p.name for p in ts.BUNDLED_EXAMPLES_DIR.iterdir())
        before = {p.name: p.read_bytes() for p in examples}
        out = self.dir / "demo"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(ts.run(["--demo", str(out)]), 0)
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["incomplete.csv", "incomplete.json", "reference.csv", "reference.json"])
        with open(out / "incomplete.csv", newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([r["label"] for r in rows], ["task-01", "task-02"])
        self.assertEqual({p.name: p.read_bytes() for p in examples}, before)
        self.assertEqual(sorted(p.name for p in ts.BUNDLED_EXAMPLES_DIR.iterdir()), entries)

    def test_output_is_deterministic(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=4, fail_every=3))
        a = json.dumps(ts.summarize_file(src), sort_keys=True)
        b = json.dumps(ts.summarize_file(src), sort_keys=True)
        self.assertEqual(a, b)


class OutputSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_output_equal_to_input_is_refused(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=2))
        before = src.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ts.run([str(src), "-o", str(src)]), 2)
        self.assertEqual(src.read_bytes(), before)

    def test_hard_linked_alias_is_refused(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=2))
        alias = self.dir / "alias.json"
        try:
            os.link(src, alias)
        except OSError:
            self.skipTest("hard links not supported here")
        before = src.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ts.run([str(src), "-o", str(alias)]), 2)
        self.assertEqual(src.read_bytes(), before)

    def test_csv_path_equal_to_input_is_refused(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=2))
        before = src.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ts.run([str(src), "-o", str(self.dir / "s.json"), "--csv", str(src)]), 2)
        self.assertEqual(src.read_bytes(), before)

    def test_two_inputs_with_one_output_is_a_usage_error(self) -> None:
        src = _write(self.dir, "f.jsonl", _formulaic_trace(n_tasks=2))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ts.run([str(src), str(src), "-o", str(self.dir / "x.json")]), 2)
        self.assertFalse((self.dir / "x.json").exists())


if __name__ == "__main__":
    unittest.main()
