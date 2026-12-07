from datetime import date
import subprocess
from unittest import TestCase, mock

import cite


class CaptureReferenceTest(TestCase):
    @mock.patch("cite.git")
    def test_date_and_board_are_pinned_to_a_public_commit(self, git):
        revision = "a" * 40
        git.side_effect = [revision, "blob"]
        day = date(2026, 10, 26)

        title, url = cite.reference(day, "T1:val", revision)

        self.assertIn(f"/blob/{revision}/", url)
        self.assertTrue(url.endswith("/2026-10-26/T1_val.json"))
        self.assertIn("2026-10-26 UTC", title)
        self.assertIn("@misc{vec-capture-2026-10-26-T1-val,", cite.render(title, url, day, "T1:val", "bibtex"))

    @mock.patch("cite.git")
    def test_unpublished_commit_is_refused(self, git):
        git.return_value = "b" * 40
        with self.assertRaisesRegex(ValueError, "origin/main"):
            cite.reference(date(2026, 10, 26), "overall", "a" * 40)

    @mock.patch("cite.git")
    def test_absent_capture_does_not_create_a_link(self, git):
        revision = "a" * 40
        git.side_effect = [revision, subprocess.CalledProcessError(128, "git")]
        with self.assertRaises(subprocess.CalledProcessError):
            cite.reference(date(2026, 12, 1), "overall", revision)
