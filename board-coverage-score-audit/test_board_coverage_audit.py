"""Synthetic-capture tests for board_coverage_audit.py (unittest, standard library)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import board_coverage_audit as bca  # noqa: E402

BOARDS = [
    {"key": "T1:test", "task": "T1"},
    {"key": "T2:a", "task": "T2"},
    {"key": "T2:b", "task": "T2"},
    {"key": "T3:x", "task": "T3"},
]


def row(team, boards, tasks, total, track="human"):
    return {"team": team, "track": track, "boards": boards, "tasks": tasks, "total": total}


def cap(rows):
    return {"phase": "p3", "split": "test", "boards": BOARDS, "rows": rows}


class RuleTests(unittest.TestCase):
    def test_zero_filled_task_and_total(self):
        full = row("A", {"T1:test": 80.0, "T2:a": 70.0, "T2:b": 60.0, "T3:x": 50.0},
                   {"T1": 80.0, "T2": 65.0, "T3": 50.0}, 195.0)
        partial = row("B", {"T1:test": 90.0, "T2:a": 70.0, "T3:x": 50.0},
                      {"T1": 90.0, "T2": 35.0, "T3": 50.0}, 175.0)
        res = bca.verify_rule(cap([full, partial]))
        self.assertEqual(res["task_mismatch"], 0)
        self.assertEqual(res["total_mismatch"], 0)

    def test_tampered_partial_task_is_caught(self):
        partial = row("B", {"T1:test": 90.0, "T2:a": 70.0, "T3:x": 50.0},
                      {"T1": 90.0, "T2": 70.0, "T3": 50.0}, 210.0)  # uses the present board only
        res = bca.verify_rule(cap([partial]))
        self.assertGreater(res["task_mismatch"], 0)

    def test_missing_task_is_null_and_counts_as_zero(self):
        no_t1 = row("C", {"T2:a": 60.0, "T2:b": 60.0, "T3:x": 40.0},
                    {"T1": None, "T2": 60.0, "T3": 40.0}, 100.0)
        self.assertEqual(bca.verify_rule(cap([no_t1]))["total_mismatch"], 0)

    def test_coverage_counts_and_loss_bound(self):
        rows = [
            row("A", {"T1:test": 80.0, "T2:a": 70.0, "T2:b": 60.0, "T3:x": 50.0},
                {"T1": 80.0, "T2": 65.0, "T3": 50.0}, 195.0),
            row("B", {"T1:test": 90.0, "T2:a": 70.0, "T3:x": 50.0},
                {"T1": 90.0, "T2": 35.0, "T3": 50.0}, 175.0),
        ]
        cv = bca.coverage(cap(rows), "human")
        self.assertEqual((cv["rows"], cv["complete_rows"], cv["partial_rows"]), (2, 1, 1))
        self.assertEqual(cv["T2_partial_rows"], 1)
        self.assertEqual(cv["loss_bound_max"], 50.0)  # one missing T2 slot of 2: 100/2


class ReversalTests(unittest.TestCase):
    def test_partial_pair_reversal_is_counted(self):
        x = row("X", {"T1:test": 90.0, "T2:a": 70.0, "T3:x": 40.0}, {"T1": 90.0, "T2": 35.0, "T3": 40.0}, 165.0)
        y = row("Y", {"T1:test": 80.0, "T2:a": 60.0, "T2:b": 60.0, "T3:x": 40.0},
                {"T1": 80.0, "T2": 60.0, "T3": 40.0}, 180.0)
        compared, dom, rev, cdom, crev = bca.dominance_reversals([x, y], cap([x, y]))
        self.assertEqual((compared, dom, rev), (1, 1, 1))
        self.assertEqual((cdom, crev), (0, 0))

    def test_complete_pairs_cannot_reverse(self):
        a = row("A", {"T1:test": 90.0, "T2:a": 70.0, "T2:b": 60.0, "T3:x": 40.0},
                {"T1": 90.0, "T2": 65.0, "T3": 40.0}, 195.0)
        b = row("B", {"T1:test": 80.0, "T2:a": 70.0, "T2:b": 50.0, "T3:x": 40.0},
                {"T1": 80.0, "T2": 60.0, "T3": 40.0}, 180.0)
        compared, dom, rev, cdom, crev = bca.dominance_reversals([a, b], cap([a, b]))
        self.assertEqual((dom, rev, cdom, crev), (1, 0, 1, 0))


class BoardChangeTests(unittest.TestCase):
    def test_drop_and_total_fall_are_counted(self):
        before = dict(cap([row("A", {"T1:test": 80.0, "T2:a": 70.0, "T2:b": 60.0, "T3:x": 50.0},
                               {"T1": 80.0, "T2": 65.0, "T3": 50.0}, 195.0)]), phase="p3")
        after = dict(cap([row("A", {"T1:test": 80.0, "T2:a": 70.0, "T3:x": 50.0},
                              {"T1": 80.0, "T2": 35.0, "T3": 50.0}, 165.0)]), phase="p3")
        out = bca.board_changes(("2026-11-24", before), ("2026-11-25", after), "human")
        self.assertEqual((out["board_values_dropped"], out["teams_total_fell_with_drop"]), (1, 1))
        self.assertTrue(out["phase_same"])


if __name__ == "__main__":
    unittest.main()
