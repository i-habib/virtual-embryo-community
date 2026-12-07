import unittest

from explain import compare, render


def capture(*entries, phase="p3", split="test"):
    return {
        "phase": phase,
        "split": split,
        "boards": [{"key": "T1:test"}],
        "rows": [
            {"team": team, "track": "human", "rank": rank, "total": total}
            for team, rank, total in entries
        ],
    }


class CompareTests(unittest.TestCase):
    def test_retained_and_changing_names_reconcile_with_rank(self):
        first = capture(("Leaves", 1, 99), ("Passed", 2, 92), ("Example", 4, 90), ("Passes", 5, 80))
        second = capture(("Appears", 1, 99), ("Passes", 2, 93), ("Example", 3, 91), ("Passed", 4, 92))
        example = next(row for row in compare(first, second, "human") if row["team"] == "Example")
        self.assertEqual(example["passed"], 1)
        self.assertEqual(example["passed_by"], 1)
        self.assertEqual(example["appeared_ahead"], 1)
        self.assertEqual(example["disappeared_ahead"], 1)
        self.assertEqual(example["unmatched_slots_gain"], 1)
        self.assertEqual(example["old_rank"] - example["new_rank"], 1)

    def test_anonymous_names_are_not_matched(self):
        first = capture(("Anonymous", 1, 99), ("Example", 2, 90))
        second = capture(("Example", 1, 90), ("Anonymous", 2, 80))
        rows = list(compare(first, second, "human"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["passed"], 0)
        self.assertEqual(rows[0]["unmatched_slots_gain"], 1)

    def test_cross_phase_comparisons_fail(self):
        with self.assertRaisesRegex(ValueError, "same phase"):
            list(compare(capture(), capture(phase="closed"), "human"))

    def test_stable_total_and_new_name_above(self):
        first = capture(("Example", 1, 90))
        second = capture(("New", 1, 100), ("Example", 2, 90))
        report = render(list(compare(first, second, "human")), "before", "after", "human", None)
        self.assertIn("Rank fell despite a stable or higher total: 1", report)
        self.assertIn("all net rank loss came from names added or removed: 1", report)


if __name__ == "__main__":
    unittest.main()
