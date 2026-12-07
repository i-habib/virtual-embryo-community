"""Tests for audit_overall_captures.py on synthetic captures. Run: python3 -m unittest -q test_audit_overall_captures"""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import audit_overall_captures as A


def capture(phase, split, rows):
    """rows: list of (team, {board_key: score or None})."""
    return {
        "phase": phase,
        "phase_label": phase.upper(),
        "split": split,
        "shows_scores": True,
        "task": None,
        "updated_at": "2026-01-01T00:00:00+00:00",
        "rows": [{"team": t, "boards": b} for t, b in rows],
    }


def write_archive(root: Path, days):
    for date, obj in days.items():
        d = root / date
        d.mkdir(parents=True)
        (d / "overall.json").write_text(json.dumps(obj), encoding="utf-8")


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "snapshots"
        self.root.mkdir()
        p2 = capture("p2", "val", [
            ("a", {"T1:val": 1.0, "T3:gata4": 2.0}),
            ("b", {"T1:val": 3.0}),
            ("c", {"T3:gata4": 4.0}),
        ])
        # Dec 2 is missing on purpose: a gap of two days.
        p3 = capture("p3", "test", [
            ("a", {"T1:test": 5.0}),
            ("d", {"T1:test": 6.0, "T3:bcatenin": None}),
        ])
        closed = capture("closed", "test", [
            ("a", {"T1:test": 5.0}),
            ("d", {"T1:test": 6.0}),
            ("e", {"T3:bcatenin": 7.0}),
        ])
        write_archive(self.root, {"2026-10-27": p2, "2026-10-28": p3, "2026-10-30": closed})
        self.caps = A.load_captures(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_phase_rows_transition_and_carry_over(self):
        rows = {r["date_utc"]: r for r in A.phase_rows(self.caps)}
        self.assertEqual(rows["2026-10-27"]["phase_changed_from_previous"], "")
        self.assertEqual(rows["2026-10-28"]["phase_changed_from_previous"], "yes")
        # p2 {a,b,c} -> p3 {a,d}: carried 1 (a), new 1 (d), gone 2 (b,c)
        self.assertEqual(
            (rows["2026-10-28"]["carried_from_previous"], rows["2026-10-28"]["new_vs_previous"],
             rows["2026-10-28"]["gone_vs_previous"]), (1, 1, 2))
        self.assertEqual(rows["2026-10-30"]["gap_days_since_previous"], 2)
        self.assertEqual(rows["2026-10-30"]["phase_changed_from_previous"], "yes")

    def test_rows_are_teams_not_board_scores(self):
        rows = {r["date_utc"]: r for r in A.phase_rows(self.caps)}
        self.assertEqual(rows["2026-10-27"]["rows_teams"], 3)
        self.assertEqual(rows["2026-10-27"]["board_keys"], "T1:val;T3:gata4")

    def test_board_presence_skips_null_and_counts_per_board(self):
        pres = {(r["date_utc"], r["board_key"]): r["teams_with_score"] for r in A.presence_rows(self.caps)}
        self.assertEqual(pres[("2026-10-27", "T1:val")], 2)
        self.assertEqual(pres[("2026-10-27", "T3:gata4")], 2)
        # d has a null bcatenin score: it is not counted, and that key is not listed for p3.
        self.assertNotIn(("2026-10-28", "T3:bcatenin"), pres)
        self.assertEqual(pres[("2026-10-28", "T1:test")], 2)

    def test_lookup_warning_when_newest_capture_has_no_val_keys(self):
        warnings = A.lookup_warnings(self.caps, ["T1:val", "T1:test"])
        self.assertEqual(len(warnings), 1)
        self.assertIn("2026-10-30", warnings[0])
        self.assertIn("'T1:val'", warnings[0])

    def test_main_writes_csvs(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        rc = A.main(["--archive", str(self.root), "--out-dir", str(out), "--no-fetch-boards"])
        self.assertEqual(rc, 0)
        with (out / "phase_audit-through-2026-10-30.csv").open(encoding="utf-8") as fh:
            got = list(csv.DictReader(fh))
        self.assertEqual([r["date_utc"] for r in got], ["2026-10-27", "2026-10-28", "2026-10-30"])
        self.assertTrue((out / "board_presence-through-2026-10-30.csv").is_file())

    def test_rejects_folder_that_is_not_a_date(self):
        (self.root / "latest").mkdir()
        (self.root / "latest" / "overall.json").write_text("{\"rows\": []}", encoding="utf-8")
        with self.assertRaises(ValueError):
            A.load_captures(self.root)


if __name__ == "__main__":
    unittest.main()
