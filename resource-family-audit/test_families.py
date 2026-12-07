import unittest

from families import family, summarize


class FamilyTest(unittest.TestCase):
    def test_github_variants(self):
        urls = [
            "https://github.com/Examples/Tools.git",
            "https://raw.githubusercontent.com/examples/tools/main/README.md",
            "https://htmlpreview.github.io/?https%3A%2F%2Fgithub.com%2FEXAMPLES%2Ftools%2Fblob%2Fmain%2Findex.html",
        ]
        self.assertEqual([family(url) for url in urls], ["github.com/examples/tools"] * 3)

    def test_pages_project_and_other_hosts(self):
        self.assertEqual(family("https://example.github.io/help/lesson"),
                         "example.github.io/help")
        self.assertIsNone(family("https://example.org/help/lesson"))

    def test_status_and_dates_stay_separate(self):
        a = {"url": "https://github.com/example/tools", "status": "accepted", "filed": "Sep 3, 2026"}
        b = {"url": "https://github.com/example/tools/tree/main/new", "status": "pending", "filed": None}
        c = {"url": "https://example.org/", "status": "pending", "filed": None}
        groups, unmatched = summarize([a, b, c])
        counts, dates = groups["github.com/example/tools"]
        self.assertEqual(counts, {"accepted": 1, "pending": 1})
        self.assertEqual(dates, ["2026-09-03"])
        self.assertEqual(unmatched, {"pending": 1})
