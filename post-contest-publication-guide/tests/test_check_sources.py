import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import check_sources as cs  # noqa: E402


class Normalise(unittest.TestCase):
    def test_space_before_full_stop_removed(self):
        self.assertEqual(cs.normalise("team ."), "team.")

    def test_curly_apostrophe_straightened(self):
        self.assertEqual(cs.normalise("Chi’s group"), "Chi's group")

    def test_html_is_stripped_and_block_breaks_kept(self):
        text = cs.normalise(cs.page_text("<p>One <b>two</b></p><script>x()</script><p>Three</p>"))
        self.assertEqual(text, "One two Three")


class RunOnFixtures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        names = ["publish", "rules", "faq", "terms", "timeline"]
        for n in names:
            (self.dir / f"{n}.html").write_text(
                "<html><body><p>Effective 10 August 2026 and Any use of it requires prior written approval.</p>"
                "<p>Alpha beta.</p></body></html>", encoding="utf-8")
        self.sources = self.dir / "sources.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write_sources(self, quotes, absent=()):
        self.sources.write_text(json.dumps({"quotes": quotes, "absent": list(absent)}), encoding="utf-8")

    def test_found_quote_passes(self):
        self.write_sources([{"id": "Q1", "page": "terms", "quote": "Effective 10 August 2026"}])
        self.assertEqual(cs.run(str(self.dir), str(self.sources)), 0)

    def test_missing_quote_fails(self):
        self.write_sources([{"id": "Q1", "page": "terms", "quote": "Effective 11 August 2026"}])
        self.assertEqual(cs.run(str(self.dir), str(self.sources)), 1)

    def test_absence_fails_when_pattern_present(self):
        self.write_sources([], [{"id": "A1", "pages": ["faq"], "pattern": "prior written", "claim": "x"}])
        self.assertEqual(cs.run(str(self.dir), str(self.sources)), 1)

    def test_absence_passes_when_pattern_missing(self):
        self.write_sources([], [{"id": "A1", "pages": ["faq"], "pattern": "embargo", "claim": "x"}])
        self.assertEqual(cs.run(str(self.dir), str(self.sources)), 0)


class RealSources(unittest.TestCase):
    def test_sources_file_is_well_formed(self):
        data = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
        ids = [q["id"] for q in data["quotes"]] + [a["id"] for a in data["absent"]]
        self.assertEqual(len(ids), len(set(ids)))
        for q in data["quotes"]:
            self.assertIn(q["page"], data["pages"])
            self.assertTrue(q["date_note"])


if __name__ == "__main__":
    unittest.main()
