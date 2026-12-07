"""Unit and CLI tests for result_diff. Run from the result-diff directory:

    python3 -m unittest discover -s tests -v
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import result_diff as rd  # noqa: E402

FIXTURES = os.path.join(ROOT, "fixtures")
SCRIPT = os.path.join(ROOT, "result_diff.py")


def kinds_and_paths(diffs):
    return [(d.kind, d.path) for d in diffs]


class CompareNumbersTest(unittest.TestCase):
    def test_identical_structures_match(self):
        value = {"a": [1, 2.5, "x", None, True], "b": {"c": "d"}}
        self.assertEqual(rd.compare_results(value, json.loads(json.dumps(value))), [])

    def test_default_is_exact(self):
        diffs = rd.compare_results({"x": 1.0}, {"x": 1.0000000001})
        self.assertEqual(kinds_and_paths(diffs), [("value", "$.x")])

    def test_abs_tolerance_accepts_small_difference(self):
        self.assertEqual(rd.compare_results({"x": 1.0}, {"x": 1.0 + 1e-9}, abs_tol=1e-8), [])
        self.assertEqual(len(rd.compare_results({"x": 1.0}, {"x": 1.1}, abs_tol=1e-8)), 1)

    def test_rel_tolerance_scales_with_magnitude(self):
        self.assertEqual(rd.compare_results({"x": 1e6}, {"x": 1e6 + 1}, rel_tol=1e-5), [])
        self.assertEqual(len(rd.compare_results({"x": 1.0}, {"x": 1.0 + 1}, rel_tol=1e-5)), 1)

    def test_int_and_float_are_the_same_number(self):
        self.assertEqual(rd.compare_results({"n": 2}, {"n": 2.0}), [])

    def test_difference_reports_abs_diff(self):
        (diff,) = rd.compare_results({"n": 1.5}, {"n": 2.0})
        self.assertAlmostEqual(diff.abs_diff, 0.5)
        self.assertEqual(diff.published, 1.5)
        self.assertEqual(diff.reproduced, 2.0)

    def test_extreme_floats_do_not_match_when_both_sides_overflow(self):
        (diff,) = rd.compare_results(1.7e308, -1.7e308, rel_tol=1.5)
        self.assertIsNone(diff.abs_diff)
        self.assertEqual(rd.compare_results(1.7e308, -1.7e308, rel_tol=2), [])

    def test_huge_integers_fail_closed_without_crashing(self):
        # The relative scale overflows float, so the pair is reported rather than silently accepted.
        big = 10 ** 400
        diffs = rd.compare_results({"n": big}, {"n": big + 1}, rel_tol=0.5)
        self.assertEqual(kinds_and_paths(diffs), [("value", "$.n")])
        self.assertIsNone(diffs[0].abs_diff)
        diffs = rd.compare_results({"n": big}, {"n": 1})
        self.assertEqual(kinds_and_paths(diffs), [("value", "$.n")])
        self.assertIsNone(diffs[0].abs_diff)

    def test_negative_or_nonfinite_tolerance_rejected(self):
        for bad in (-1.0, float("nan"), float("inf")):
            with self.assertRaises(rd.ToleranceError):
                rd.compare_results({}, {}, abs_tol=bad)
        with self.assertRaises(rd.ToleranceError):
            rd.compare_results({}, {}, rel_tol=True)


class CompareStructureTest(unittest.TestCase):
    def test_bool_is_not_a_number(self):
        diffs = rd.compare_results({"flag": True}, {"flag": 1})
        self.assertEqual(kinds_and_paths(diffs), [("type", "$.flag")])

    def test_string_versus_number_is_type_difference(self):
        diffs = rd.compare_results({"v": 3}, {"v": "3"})
        self.assertEqual(kinds_and_paths(diffs), [("type", "$.v")])

    def test_strings_and_nulls_match_exactly(self):
        self.assertEqual(kinds_and_paths(rd.compare_results({"s": "a"}, {"s": "b"})), [("value", "$.s")])
        self.assertEqual(kinds_and_paths(rd.compare_results({"s": None}, {"s": 0})), [("type", "$.s")])

    def test_object_versus_array_is_type_difference_without_descending(self):
        diffs = rd.compare_results({"o": {"a": 1}}, {"o": [1]})
        self.assertEqual(kinds_and_paths(diffs), [("type", "$.o")])

    def test_missing_and_extra_fields_are_named_with_paths(self):
        published = {"run": {"seed": 7, "name": "r"}}
        reproduced = {"run": {"name": "r", "device": "cpu"}}
        diffs = rd.compare_results(published, reproduced)
        self.assertEqual(
            kinds_and_paths(diffs),
            [("missing_in_reproduced", "$.run.seed"), ("extra_in_reproduced", "$.run.device")],
        )
        self.assertEqual(diffs[0].published, 7)
        self.assertEqual(diffs[1].reproduced, "cpu")

    def test_array_length_mismatch_still_compares_common_prefix(self):
        diffs = rd.compare_results({"v": [1, 2, 3]}, {"v": [1, 5]})
        self.assertEqual(kinds_and_paths(diffs), [("length", "$.v"), ("value", "$.v[1]")])

    def test_nested_array_path(self):
        diffs = rd.compare_results({"m": {"rows": [[0, 1], [2, 3]]}}, {"m": {"rows": [[0, 1], [2, 4]]}})
        self.assertEqual(kinds_and_paths(diffs), [("value", "$.m.rows[1][1]")])

    def test_non_identifier_keys_are_quoted_in_paths(self):
        diffs = rd.compare_results({"a b": {"x-y": 1}}, {"a b": {"x-y": 2}})
        self.assertEqual(kinds_and_paths(diffs), [("value", '$["a b"]["x-y"]')])

    def test_root_type_mismatch(self):
        self.assertEqual(kinds_and_paths(rd.compare_results([], {})), [("type", "$")])

    def test_empty_structures_match(self):
        self.assertEqual(rd.compare_results({}, {}), [])
        self.assertEqual(rd.compare_results([], []), [])


class LoadingTest(unittest.TestCase):
    def test_nan_and_infinity_literals_rejected(self):
        for text in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.assertRaises(rd.InputError):
                rd.loads_strict(text)

    def test_overflowing_number_rejected(self):
        with self.assertRaises(rd.InputError) as ctx:
            rd.loads_strict('{"x": 1e400}')
        self.assertIn("overflows", str(ctx.exception))

    def test_duplicate_keys_rejected(self):
        with self.assertRaises(rd.InputError) as ctx:
            rd.loads_strict('{"x": 1, "x": 2}')
        self.assertIn("duplicate", str(ctx.exception))

    def test_invalid_json_reports_position(self):
        with self.assertRaises(rd.InputError) as ctx:
            rd.loads_strict('{"x": }', source="f.json")
        self.assertIn("f.json", str(ctx.exception))
        self.assertIn("line 1", str(ctx.exception))

    def test_deep_nesting_is_input_error(self):
        text = "[" * 100000 + "]" * 100000
        with self.assertRaises(rd.InputError):
            rd.loads_strict(text)

    def test_missing_file_is_input_error(self):
        with self.assertRaises(rd.InputError):
            rd.load_json_file(os.path.join(FIXTURES, "does_not_exist.json"))

    def test_non_utf8_file_is_input_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.json")
            with open(path, "wb") as handle:
                handle.write(b'{"x": "\xff"}')
            with self.assertRaises(rd.InputError):
                rd.load_json_file(path)

    def test_fixtures_load(self):
        for name in ("published.json", "reproduced_match.json", "reproduced_diff.json"):
            rd.load_json_file(os.path.join(FIXTURES, name))


class ReportTest(unittest.TestCase):
    def test_text_report_match(self):
        text = rd.format_text_report([], "p.json", "r.json", 0.0, 0.0)
        self.assertTrue(text.startswith("MATCH:"))

    def test_text_report_difference_lists_paths(self):
        diffs = rd.compare_results({"a": 1}, {"a": 2})
        text = rd.format_text_report(diffs, "p.json", "r.json", 0.0, 0.0)
        self.assertIn("DIFFERENCE: 1 difference(s)", text)
        self.assertIn("$.a", text)

    def test_json_report_is_strict_json(self):
        diffs = rd.compare_results({"a": 1, "b": "x"}, {"a": 2})
        report = json.loads(rd.format_json_report(diffs, "p", "r", 0.0, 0.0))
        self.assertEqual(report["status"], "difference")
        self.assertEqual(report["difference_count"], 2)
        self.assertEqual({d["path"] for d in report["differences"]}, {"$.a", "$.b"})


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = rd.main(list(args), stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def fixture(self, name):
        return os.path.join(FIXTURES, name)

    def test_exit_0_on_match_with_tolerance(self):
        code, out, _ = self.run_cli(
            self.fixture("published.json"), self.fixture("reproduced_match.json"), "--abs-tol", "1e-6"
        )
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MATCH:"))

    def test_exit_1_without_tolerance_on_tiny_difference(self):
        code, out, _ = self.run_cli(self.fixture("published.json"), self.fixture("reproduced_match.json"))
        self.assertEqual(code, 1)
        self.assertIn("$.metrics.loss", out)

    def test_exit_1_on_fixture_differences(self):
        code, out, _ = self.run_cli(self.fixture("published.json"), self.fixture("reproduced_diff.json"))
        self.assertEqual(code, 1)
        for path in ("$.run.seed", "$.metrics.accuracy", "$.metrics.per_class[2]",
                     "$.metrics.extra_metric", "$.notes", "$.passed"):
            self.assertIn(path, out)

    def test_exit_2_on_missing_file(self):
        code, out, err = self.run_cli(self.fixture("published.json"), self.fixture("nope.json"))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("error:", err)

    def test_exit_2_on_truncated_and_nonfinite_fixtures(self):
        for name in ("invalid_truncated.json", "invalid_nonfinite.json"):
            code, _, err = self.run_cli(self.fixture("published.json"), self.fixture(name))
            self.assertEqual(code, 2, name)
            self.assertIn("error:", err)

    def test_exit_2_on_bad_tolerance_argument(self):
        with self.assertRaises(SystemExit) as ctx:
            with contextlib_silence():
                rd.main([self.fixture("published.json"), self.fixture("published.json"), "--abs-tol", "nan"])
        self.assertEqual(ctx.exception.code, 2)

    def test_json_output_mode(self):
        code, out, _ = self.run_cli(
            self.fixture("published.json"), self.fixture("reproduced_diff.json"), "--json"
        )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["status"], "difference")

    def test_subprocess_exit_codes(self):
        base = [sys.executable, "-I", SCRIPT]
        pub = self.fixture("published.json")
        match = subprocess.run(base + [pub, pub], capture_output=True, text=True)
        self.assertEqual(match.returncode, 0, match.stderr)
        diff = subprocess.run(base + [pub, self.fixture("reproduced_diff.json")], capture_output=True, text=True)
        self.assertEqual(diff.returncode, 1, diff.stderr)
        broken = subprocess.run(base + [pub, self.fixture("invalid_nonfinite.json")], capture_output=True, text=True)
        self.assertEqual(broken.returncode, 2)
        self.assertIn("non-finite", broken.stderr)


class contextlib_silence:
    """Silence argparse's usage message on stderr while a test expects SystemExit."""

    def __enter__(self):
        self._saved = sys.stderr
        sys.stderr = io.StringIO()
        return self

    def __exit__(self, *exc):
        sys.stderr = self._saved
        return False


if __name__ == "__main__":
    unittest.main()
