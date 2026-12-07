from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from snapshot_coverage import audit


class ArchiveTest(unittest.TestCase):
    def test_complete_partial_missing_and_invalid_cells(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "2026-10-25"
            first.mkdir()
            (first / "T1_val.json").write_text(
                json.dumps({"board": "T1:val", "rows": []}), encoding="utf-8"
            )
            (first / "T3_gata4.json").write_text(
                json.dumps({"board": "other", "rows": []}), encoding="utf-8"
            )
            third = root / "2026-10-27"
            third.mkdir()
            (third / "overall.json").write_text("{}", encoding="utf-8")

            rows = list(audit(root))

        self.assertEqual(rows[0][1], "observed")
        self.assertEqual(rows[0][-2], "invalid")
        self.assertEqual(rows[1], ["2026-10-26"] + ["missing"] * 6)
        self.assertEqual(rows[2][-1], "observed")

    def test_explicit_empty_interval(self):
        with TemporaryDirectory() as temporary:
            day = date(2026, 10, 25)
            rows = list(audit(Path(temporary), start=day, end=day))
        self.assertEqual(rows, [["2026-10-25"] + ["missing"] * 6])
