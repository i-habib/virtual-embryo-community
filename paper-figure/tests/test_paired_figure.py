"""Tests for paired_figure.py. Standard library only: python3 -m unittest discover -s tests -v"""
import contextlib
import io
import json
import math
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL_DIR))
import paired_figure as pf  # noqa: E402

FIXTURE = TOOL_DIR / "examples" / "fictional-paired.csv"
BASE_ARGS = ["--measurement", "absolute error", "--unit", "site", "--direction", "lower",
             "--baseline-label", "baseline model", "--method-label", "new model"]


class ReadPairsTest(unittest.TestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write(text)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_fixture_reads(self):
        self.assertEqual(len(pf.read_pairs(FIXTURE)), 6)

    def test_rejects_wrong_header(self):
        with self.assertRaisesRegex(ValueError, "expected columns"):
            pf.read_pairs(self.write("unit,base,new\na,1,2\n"))

    def test_rejects_duplicate_unit(self):
        with self.assertRaisesRegex(ValueError, "unique unit"):
            pf.read_pairs(self.write("unit,baseline,method\na,1,2\na,3,4\n"))

    def test_rejects_missing_score(self):
        with self.assertRaisesRegex(ValueError, "both scores"):
            pf.read_pairs(self.write("unit,baseline,method\na,1,\n"))

    def test_rejects_non_finite(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            pf.read_pairs(self.write("unit,baseline,method\na,1,nan\n"))

    def test_rejects_extra_field(self):
        with self.assertRaisesRegex(ValueError, "unique unit"):
            pf.read_pairs(self.write("unit,baseline,method\na,1,2,3\n"))

    def test_rejects_empty(self):
        with self.assertRaisesRegex(ValueError, "at least one pair"):
            pf.read_pairs(self.write("unit,baseline,method\n"))


class SummaryTest(unittest.TestCase):
    def test_lower_direction_counts_and_signs(self):
        pairs = [("a", 10, 8), ("b", 5, 5), ("c", 4, 6)]
        s = pf.summarize(pairs, "lower")
        self.assertEqual((s["improved"], s["tied"], s["worsened"]), (1, 1, 1))
        self.assertAlmostEqual(s["mean_gain"], (2 + 0 - 2) / 3)

    def test_higher_direction_flips_sign(self):
        s = pf.summarize([("a", 10, 8), ("b", 4, 6)], "higher")
        self.assertEqual((s["improved"], s["worsened"]), (1, 1))
        self.assertEqual(s["mean_gain"], 0)

    def test_fixture_summary_matches_hand_count(self):
        s = pf.summarize(pf.read_pairs(FIXTURE), "lower")
        self.assertEqual((s["improved"], s["tied"], s["worsened"]), (4, 1, 1))
        self.assertAlmostEqual(s["mean_gain"], (2.5 + 0 - 1.5 + 3.5 + 2 + 0.5) / 6)

    def test_nice_axis_covers_range(self):
        lo, hi, step = pf.nice_axis(6.9, 14.1)
        self.assertLessEqual(lo, 6.9)
        self.assertGreaterEqual(hi, 14.1)
        self.assertGreater(step, 0)

    def test_nice_axis_constant_values(self):
        lo, hi, _ = pf.nice_axis(3.0, 3.0)
        self.assertLess(lo, 3.0)
        self.assertGreater(hi, 3.0)


class OutputTest(unittest.TestCase):
    def run_tool(self, out_dir, extra=()):
        argv = [str(FIXTURE), "--out-dir", str(out_dir), *BASE_ARGS, *extra]
        with contextlib.redirect_stdout(io.StringIO()):
            pf.main(argv)
        return out_dir

    def test_outputs_are_written_and_svg_parses(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_tool(Path(tmp) / "out")
            for name in pf.OUTPUT_NAMES:
                self.assertTrue((out / name).is_file(), name)
            root = ET.parse(out / "paired-figure.svg").getroot()
            self.assertTrue(root.tag.endswith("svg"))
            units = root.findall(".//{http://www.w3.org/2000/svg}g[@class='unit']")
            self.assertEqual(len(units), 6)
            statuses = [u.get("data-status") for u in units]
            self.assertEqual(statuses.count("improved"), 4)
            self.assertEqual(statuses.count("worsened"), 1)
            self.assertEqual(statuses.count("tied"), 1)

    def test_caption_names_measurement_and_independent_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_tool(Path(tmp) / "out", ["--note", "Fictional example."])
            caption = (out / "paired-figure-caption.txt").read_text(encoding="utf-8")
            self.assertIn("Paired absolute error for n = 6 independent sites", caption)
            self.assertIn("independent site's value", caption)
            self.assertIn("lower is better for absolute error", caption)
            self.assertIn("no uncertainty interval", caption)
            self.assertIn("Fictional example.", caption)

    def test_summary_json_matches_tool_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_tool(Path(tmp) / "out")
            data = json.loads((out / "paired-figure-summary.json").read_text(encoding="utf-8"))
            self.assertEqual(data, pf.summarize(pf.read_pairs(FIXTURE), "lower"))

    def test_output_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = self.run_tool(Path(tmp) / "a")
            b = self.run_tool(Path(tmp) / "b")
            for name in pf.OUTPUT_NAMES:
                self.assertEqual((a / name).read_bytes(), (b / name).read_bytes(), name)

    def test_refuses_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_tool(Path(tmp) / "out")
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                pf.main([str(FIXTURE), "--out-dir", str(out), *BASE_ARGS])
            self.assertEqual(cm.exception.code, 2)
            self.assertIn("refusing to overwrite", err.getvalue())
            self.run_tool(out, ["--force"])

    def test_labels_are_escaped_in_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "in.csv"
            csv_path.write_text("unit,baseline,method\na&<b>,1,2\n", encoding="utf-8")
            out = Path(tmp) / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                pf.main([str(csv_path), "--out-dir", str(out), *BASE_ARGS,
                         "--title", "A & <B>"])
            svg = (out / "paired-figure.svg").read_text(encoding="utf-8")
            ET.fromstring(svg)  # still well-formed
            self.assertIn("A &amp; &lt;B&gt;", svg)
            self.assertIn("a&amp;&lt;b&gt;", svg)

    def test_bad_input_exits_with_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bad.csv"
            csv_path.write_text("unit,baseline,method\na,1,inf\n", encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                pf.main([str(csv_path), "--out-dir", str(Path(tmp) / "o"), *BASE_ARGS])
            self.assertEqual(cm.exception.code, 2)
            self.assertFalse((Path(tmp) / "o").exists())


class HygieneTest(unittest.TestCase):
    def test_tool_is_offline_and_stdlib_only(self):
        source = (TOOL_DIR / "paired_figure.py").read_text(encoding="utf-8")
        imports = set(re.findall(r"^(?:import|from) (\w+)", source, re.MULTILINE))
        allowed = {"argparse", "csv", "json", "math", "statistics", "pathlib", "xml", "__future__"}
        self.assertTrue(imports <= allowed, imports - allowed)
        for banned in ("subprocess", "os.system", "eval(", "exec(", "urllib", "socket", "requests"):
            self.assertNotIn(banned, source)


if __name__ == "__main__":
    unittest.main()
