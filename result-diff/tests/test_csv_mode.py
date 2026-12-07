"""Tests for the CSV mode of result_diff (``--csv --id-column``). Standard library only.

Run from the result-diff directory:

    python3 -m unittest discover -s tests -v

All fixtures are invented toy tables (items, labels, weights). None contain real data.
"""

import io
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import result_diff as rd  # noqa: E402

FIXTURES = os.path.join(ROOT, "fixtures", "csv")
SCRIPT = os.path.join(ROOT, "result_diff.py")


def fixture(name):
    return os.path.join(FIXTURES, name)


def table(text, id_column="item_id", source="<test>"):
    return rd.parse_csv_text(text, id_column, source=source)


def kinds_and_paths(comparison):
    return [(d.kind, d.path) for d in comparison.differences]


class ParseTest(unittest.TestCase):
    def test_blank_lines_are_skipped_and_cells_kept_verbatim(self):
        t = table("item_id,label\n\nA-1, spaced \n\n")
        self.assertEqual(t.columns, ("item_id", "label"))
        self.assertEqual(t.rows[0]["label"], " spaced ")  # no trimming

    def test_byte_order_mark_is_ignored_by_file_loader(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bom.csv")
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write("﻿item_id,label\nA-1,x\n")
            t = rd.load_csv_table(path, "item_id")
        self.assertEqual(t.columns, ("item_id", "label"))

    def test_no_header_is_input_error(self):
        with self.assertRaises(rd.InputError):
            table("\n\n")

    def test_missing_identity_column_is_input_error(self):
        with self.assertRaises(rd.InputError) as ctx:
            table("label,weight\nx,1\n", source="pub.csv")
        self.assertIn("no column named", str(ctx.exception))

    def test_duplicate_header_is_input_error(self):
        with self.assertRaises(rd.InputError) as ctx:
            table("item_id,label,label\nA,b,c\n")
        self.assertIn("duplicate column name", str(ctx.exception))

    def test_ragged_row_is_input_error_with_line_number(self):
        with self.assertRaises(rd.InputError) as ctx:
            table("item_id,label\nA,b\nC\n")
        self.assertIn("line 3", str(ctx.exception))

    def test_empty_identity_cell_is_input_error(self):
        with self.assertRaises(rd.InputError) as ctx:
            table("item_id,label\n,b\n")
        self.assertIn("is empty", str(ctx.exception))

    def test_unterminated_quote_is_input_error(self):
        with self.assertRaises(rd.InputError):
            table('item_id,label\nA,"unterminated\n')

    def test_bad_utf8_file_is_input_error(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.csv")
            with open(path, "wb") as handle:
                handle.write(b"item_id,label\nA,\xff\n")
            with self.assertRaises(rd.InputError):
                rd.load_csv_table(path, "item_id")


class RowMatchingTest(unittest.TestCase):
    def setUp(self):
        self.pub = rd.load_csv_table(fixture("published.csv"), "item_id")

    def test_reordered_rows_with_crlf_match_when_numeric_tolerance_applies(self):
        rep = rd.load_csv_table(fixture("reproduced_match.csv"), "item_id")
        result = rd.compare_csv_tables(self.pub, rep, "item_id", ["weight"], abs_tol=1e-6)
        self.assertEqual(result.differences, [])
        self.assertEqual(result.matched_rows, 4)
        self.assertTrue(result.row_order_differs)  # informational, not a difference

    def test_same_reordered_file_fails_without_tolerance(self):
        rep = rd.load_csv_table(fixture("reproduced_match.csv"), "item_id")
        result = rd.compare_csv_tables(self.pub, rep, "item_id", ["weight"])
        self.assertEqual(
            [(d.kind, d.path) for d in result.differences],
            [("value", '$.rows["A-001"].weight'), ("value", '$.rows["A-010"].weight')],
        )

    def test_identifiers_are_exact_so_007_is_not_7(self):
        t_pub = table("item_id,v\n007,1\n")
        t_rep = table("item_id,v\n7,1\n")
        result = rd.compare_csv_tables(t_pub, t_rep, "item_id")
        self.assertEqual(kinds_and_paths(result),
                         [("missing_in_reproduced", '$.rows["007"]'),
                          ("extra_in_reproduced", '$.rows["7"]')])

    def test_identity_column_cannot_have_a_tolerance(self):
        with self.assertRaises(rd.InputError):
            rd.compare_csv_tables(self.pub, self.pub, "item_id", ["item_id"], abs_tol=1.0)

    def test_numeric_column_must_exist_in_published(self):
        with self.assertRaises(rd.InputError) as ctx:
            rd.compare_csv_tables(self.pub, self.pub, "item_id", ["nope"])
        self.assertIn("not in", str(ctx.exception))

    def test_missing_and_extra_keys_are_reported(self):
        rep = rd.load_csv_table(fixture("reproduced_diff.csv"), "item_id")
        result = rd.compare_csv_tables(self.pub, rep, "item_id", ["weight"], abs_tol=1e-6)
        pairs = kinds_and_paths(result)
        self.assertIn(("missing_in_reproduced", '$.rows["A-010"]'), pairs)
        self.assertIn(("extra_in_reproduced", '$.rows["A-020"]'), pairs)
        self.assertIn(("extra_in_reproduced", '$.rows["7"]'), pairs)

    def test_duplicate_keys_are_reported_and_not_compared(self):
        rep = rd.load_csv_table(fixture("reproduced_diff.csv"), "item_id")
        result = rd.compare_csv_tables(self.pub, rep, "item_id", ["weight"], abs_tol=1e-6)
        self.assertIn(("duplicate_key_in_reproduced", '$.rows["A-001"]'), kinds_and_paths(result))
        # A-001 is duplicated, so none of its cells appear as value differences.
        self.assertFalse(any(d.path.startswith('$.rows["A-001"]') and d.kind == "value"
                             for d in result.differences))

    def test_duplicate_key_in_published_is_reported(self):
        t_pub = table("item_id,v\nA,1\nA,2\n")
        t_rep = table("item_id,v\nA,1\n")
        result = rd.compare_csv_tables(t_pub, t_rep, "item_id")
        self.assertEqual(kinds_and_paths(result), [("duplicate_key_in_published", '$.rows["A"]')])
        self.assertEqual(result.matched_rows, 0)

    def test_missing_and_extra_columns_are_matched_by_name_not_position(self):
        t_pub = table("item_id,a,b\nX,1,2\n")
        t_rep = table("b,item_id,c\n2,X,3\n")
        result = rd.compare_csv_tables(t_pub, t_rep, "item_id")
        self.assertEqual(
            kinds_and_paths(result),
            [("missing_column_in_reproduced", '$.columns["a"]'),
             ("extra_column_in_reproduced", '$.columns["c"]')],
        )
        self.assertEqual(result.matched_rows, 1)

    def test_all_differences_listed_in_fixture_comparison(self):
        rep = rd.load_csv_table(fixture("reproduced_diff.csv"), "item_id")
        result = rd.compare_csv_tables(self.pub, rep, "item_id", ["weight"], abs_tol=1e-6)
        self.assertEqual(len(result.differences), 10)
        self.assertEqual(result.matched_rows, 2)


class CellToleranceTest(unittest.TestCase):
    def compare(self, pub_text, rep_text, numeric, **tol):
        return rd.compare_csv_tables(table(pub_text), table(rep_text), "item_id", numeric, **tol)

    def test_tolerance_applies_only_to_named_columns(self):
        pub = "item_id,weight,label\nA,1.0,x\n"
        rep = "item_id,weight,label\nA,1.0000001,x\n"
        self.assertEqual(self.compare(pub, rep, ["weight"], abs_tol=1e-6).differences, [])
        # Same numeric gap in an unnamed column is an exact-text difference.
        pub2 = "item_id,weight,label\nA,1.0,1.0\n"
        rep2 = "item_id,weight,label\nA,1.0,1.0000001\n"
        result = self.compare(pub2, rep2, ["weight"], abs_tol=1e-6)
        self.assertEqual(kinds_and_paths(result), [("value", '$.rows["A"].label')])

    def test_string_cells_never_get_tolerance(self):
        result = self.compare("item_id,label\nA,1.00\n", "item_id,label\nA,1.0\n", [], abs_tol=1.0)
        self.assertEqual(len(result.differences), 1)

    def test_numeric_column_with_text_value_is_compared_as_text(self):
        result = self.compare("item_id,w\nA,nan\n", "item_id,w\nA,NaN\n", ["w"], abs_tol=1.0)
        self.assertEqual(len(result.differences), 1)
        self.assertNotIn("|difference|", result.differences[0].detail)

    def test_nan_matches_nan_as_text_when_identical(self):
        result = self.compare("item_id,w\nA,nan\n", "item_id,w\nA,nan\n", ["w"])
        self.assertEqual(result.differences, [])

    def test_numeric_column_accepts_one_and_one_point_zero(self):
        result = self.compare("item_id,w\nA,1\n", "item_id,w\nA,1.0\n", ["w"])
        self.assertEqual(result.differences, [])
        result_exact = self.compare("item_id,w\nA,1\n", "item_id,w\nA,1.0\n", [])
        self.assertEqual(len(result_exact.differences), 1)

    def test_relative_tolerance_scales_with_magnitude(self):
        pub = "item_id,w\nA,1000\n"
        rep = "item_id,w\nA,1000.5\n"
        self.assertEqual(self.compare(pub, rep, ["w"], rel_tol=1e-3).differences, [])
        self.assertEqual(len(self.compare(pub, rep, ["w"], rel_tol=1e-4).differences), 1)

    def test_numbers_whose_difference_overflows_fail_closed(self):
        result = self.compare("item_id,w\nA,1e308\n", "item_id,w\nA,-1e308\n", ["w"], rel_tol=1.0)
        self.assertEqual(len(result.differences), 1)
        self.assertIsNone(result.differences[0].abs_diff)

    def test_cli_only_numeric_columns_get_tolerance(self):
        code, out, _ = run_cli(
            fixture("published.csv"), fixture("reproduced_match.csv"),
            "--csv", "--id-column", "item_id", "--numeric-column", "weight", "--abs-tol", "1e-6",
        )
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MATCH:"))
        self.assertIn("row order differs", out)


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    code = rd.main(list(args), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


class CsvCliTest(unittest.TestCase):
    def test_exit_0_match_and_exit_1_difference(self):
        base = ["--csv", "--id-column", "item_id", "--numeric-column", "weight"]
        code, _, _ = run_cli(fixture("published.csv"), fixture("published.csv"), *base)
        self.assertEqual(code, 0)
        code, out, _ = run_cli(fixture("published.csv"), fixture("reproduced_diff.csv"), *base)
        self.assertEqual(code, 1)
        self.assertIn('$.rows["A-002"].count', out)

    def test_exit_2_for_bad_csv_fixtures(self):
        for name in ("invalid_ragged.csv", "invalid_empty_id.csv", "invalid_duplicate_header.csv"):
            code, out, err = run_cli(fixture("published.csv"), fixture(name),
                                     "--csv", "--id-column", "item_id")
            self.assertEqual(code, 2, name)
            self.assertEqual(out, "")
            self.assertIn("error:", err)

    def test_exit_2_when_id_column_absent_from_a_file(self):
        code, _, err = run_cli(fixture("published.csv"), fixture("published.csv"),
                               "--csv", "--id-column", "no_such_column")
        self.assertEqual(code, 2)
        self.assertIn("no column named", err)

    def test_missing_id_column_argument_is_usage_error(self):
        with self.assertRaises(SystemExit) as ctx, silenced_stderr():
            rd.main([fixture("published.csv"), fixture("published.csv"), "--csv"])
        self.assertEqual(ctx.exception.code, 2)

    def test_tolerance_without_numeric_column_is_usage_error(self):
        with self.assertRaises(SystemExit) as ctx, silenced_stderr():
            rd.main([fixture("published.csv"), fixture("published.csv"),
                     "--csv", "--id-column", "item_id", "--abs-tol", "1"])
        self.assertEqual(ctx.exception.code, 2)

    def test_csv_options_without_csv_flag_are_usage_error(self):
        with self.assertRaises(SystemExit) as ctx, silenced_stderr():
            rd.main([fixture("published.csv"), fixture("published.csv"), "--id-column", "item_id"])
        self.assertEqual(ctx.exception.code, 2)

    def test_json_output_in_csv_mode_is_strict_json(self):
        code, out, _ = run_cli(fixture("published.csv"), fixture("reproduced_diff.csv"), "--csv",
                               "--id-column", "item_id", "--numeric-column", "weight",
                               "--abs-tol", "1e-6", "--json")
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertEqual(report["mode"], "csv")
        self.assertEqual(report["status"], "difference")
        self.assertEqual(report["numeric_columns"], ["weight"])
        self.assertEqual(report["difference_count"], 10)
        self.assertFalse(report["row_order_differs"])  # same relative order in this fixture
        value_diffs = [d for d in report["differences"] if d["path"] == '$.rows["A-002"].weight']
        self.assertEqual(len(value_diffs), 1)
        self.assertAlmostEqual(value_diffs[0]["abs_diff"], 0.0004)

    def test_subprocess_run_with_isolated_python(self):
        base = [sys.executable, "-I", SCRIPT, "--csv", "--id-column", "item_id",
                "--numeric-column", "weight", "--abs-tol", "1e-6"]
        ok = subprocess.run(base + [fixture("published.csv"), fixture("reproduced_match.csv")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        diff = subprocess.run(base + [fixture("published.csv"), fixture("reproduced_diff.csv")],
                              capture_output=True, text=True)
        self.assertEqual(diff.returncode, 1, diff.stderr)
        bad = subprocess.run(base + [fixture("published.csv"), fixture("invalid_ragged.csv")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error:", bad.stderr)


class silenced_stderr:
    """Silence argparse's usage text while a test expects SystemExit."""

    def __enter__(self):
        self._saved = sys.stderr
        sys.stderr = io.StringIO()
        return self

    def __exit__(self, *exc):
        sys.stderr = self._saved
        return False


if __name__ == "__main__":
    unittest.main()
