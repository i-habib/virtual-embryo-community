"""Tests for release_smoke_check. Run: python3 -m unittest -v test_release_smoke_check.py"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import release_smoke_check as rsc  # noqa: E402

DEMO = HERE / "demo"
COMPLETE = DEMO / "bundle_complete"
INCOMPLETE = DEMO / "bundle_incomplete"


def base_manifest(**overrides) -> dict:
    manifest = {
        "schema_version": 1,
        "release": "fixture",
        "entries": [
            {"path": "README.md", "kind": "readme"},
            {"path": "LICENSE.txt", "kind": "license"},
        ],
    }
    manifest.update(overrides)
    return manifest


class BundleTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bundle = self.tmp / "bundle"
        self.bundle.mkdir()
        (self.bundle / "README.md").write_text("readme\n", encoding="utf-8")
        (self.bundle / "LICENSE.txt").write_text("license\n", encoding="utf-8")
        self.manifest = self.bundle / "release_manifest.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_manifest(self, data: dict) -> None:
        self.manifest.write_text(json.dumps(data), encoding="utf-8")

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rsc.main(list(argv))
        return code, out.getvalue(), err.getvalue()


class DemoTests(unittest.TestCase):
    def test_complete_demo_passes(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rsc.main([str(COMPLETE)])
        out = buf.getvalue()
        self.assertEqual(code, rsc.EXIT_PASS)
        self.assertIn("PASS (5 of 5", out)

    def test_incomplete_demo_fails_on_the_missing_expected_output(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rsc.main([str(INCOMPLETE)])
        out = buf.getvalue()
        self.assertEqual(code, rsc.EXIT_FAIL)
        self.assertIn("FAIL (4 of 5", out)
        self.assertIn("missing", out)
        self.assertIn("expected/tiny_output.csv", out)

    def test_cli_runs_as_script(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(HERE / "release_smoke_check.py"), str(INCOMPLETE)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("expected/tiny_output.csv", proc.stdout)


class ManifestValidationTests(BundleTestCase):
    def assert_usage_error(self, data: dict, fragment: str) -> None:
        self.write_manifest(data)
        code, _, err = self.run_cli(str(self.bundle))
        self.assertEqual(code, rsc.EXIT_USAGE, err)
        self.assertIn(fragment, err)

    def test_valid_minimal_manifest_passes(self) -> None:
        self.write_manifest(base_manifest())
        code, out, _ = self.run_cli(str(self.bundle))
        self.assertEqual(code, rsc.EXIT_PASS)
        self.assertIn("PASS (2 of 2", out)

    def test_unknown_kind_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"].append({"path": "x.txt", "kind": "binary_blob"})
        self.assert_usage_error(data, "'kind' must be one of")

    def test_absolute_path_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"].append({"path": "/etc/hostname", "kind": "fixture"})
        self.assert_usage_error(data, "relative POSIX path")

    def test_parent_segment_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"].append({"path": "../outside.txt", "kind": "fixture"})
        self.assert_usage_error(data, "must not contain")

    def test_backslash_path_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"].append({"path": "data\\x.csv", "kind": "fixture"})
        self.assert_usage_error(data, "relative POSIX path")

    def test_duplicate_path_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"].append({"path": "README.md", "kind": "readme"})
        self.assert_usage_error(data, "duplicate path")

    def test_missing_license_declaration_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"] = [e for e in data["entries"] if e["kind"] != "license"]
        self.assert_usage_error(data, "at least one 'license' entry")

    def test_bad_schema_version_is_rejected(self) -> None:
        self.assert_usage_error(base_manifest(schema_version=2), "schema_version")

    def test_unknown_key_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"][0]["note"] = "extra"
        self.assert_usage_error(data, "unknown keys")

    def test_malformed_sha256_is_rejected(self) -> None:
        data = base_manifest()
        data["entries"][0]["sha256"] = "abc"
        self.assert_usage_error(data, "64 hex characters")

    def test_invalid_json_is_a_usage_error(self) -> None:
        self.manifest.write_text("{not json", encoding="utf-8")
        code, _, err = self.run_cli(str(self.bundle))
        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertIn("not readable UTF-8 JSON", err)

    def test_missing_manifest_is_a_usage_error(self) -> None:
        code, _, err = self.run_cli(str(self.bundle))
        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertIn("no manifest", err)


class EntryStatusTests(BundleTestCase):
    def check_one(self, entry: dict) -> dict:
        self.write_manifest(base_manifest(entries=[
            {"path": "README.md", "kind": "readme"},
            {"path": "LICENSE.txt", "kind": "license"},
            entry,
        ]))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rsc.main([str(self.bundle), "--json", str(self.tmp / "r.json")])
        receipt = json.loads((self.tmp / "r.json").read_text(encoding="utf-8"))
        return receipt["entries"][-1]

    def test_missing_file(self) -> None:
        self.assertEqual(self.check_one({"path": "data/none.csv", "kind": "fixture"})["status"], "missing")

    def test_empty_file(self) -> None:
        (self.bundle / "empty.csv").write_bytes(b"")
        self.assertEqual(self.check_one({"path": "empty.csv", "kind": "fixture"})["status"], "empty")

    def test_directory_at_declared_path(self) -> None:
        (self.bundle / "data").mkdir()
        self.assertEqual(self.check_one({"path": "data", "kind": "fixture"})["status"], "not_a_file")

    def test_hash_match_and_mismatch(self) -> None:
        payload = b"a,b\n1,2\n"
        (self.bundle / "t.csv").write_bytes(payload)
        good = hashlib.sha256(payload).hexdigest()
        ok = self.check_one({"path": "t.csv", "kind": "fixture", "sha256": good.upper()})
        self.assertEqual(ok["status"], "ok")
        self.assertEqual(ok["sha256"], good)
        bad = self.check_one({"path": "t.csv", "kind": "fixture", "sha256": "0" * 64})
        self.assertEqual(bad["status"], "hash_mismatch")

    def test_symlink_escaping_bundle_is_flagged(self) -> None:
        outside = self.tmp / "secret_elsewhere.txt"
        outside.write_text("not part of the bundle\n", encoding="utf-8")
        link = self.bundle / "link.txt"
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not supported here")
        rec = self.check_one({"path": "link.txt", "kind": "fixture"})
        self.assertEqual(rec["status"], "outside_bundle")
        self.assertIsNone(rec["sha256"])

    def test_broken_symlink_is_missing(self) -> None:
        link = self.bundle / "broken.csv"
        try:
            os.symlink(self.bundle / "nowhere.csv", link)  # dangling, but inside the bundle
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not supported here")
        self.assertEqual(self.check_one({"path": "broken.csv", "kind": "fixture"})["status"], "missing")

    def test_archive_input_is_refused(self) -> None:
        archive = self.tmp / "release.zip"
        archive.write_bytes(b"PK\x03\x04")
        code, _, err = self.run_cli(str(archive))
        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertIn("Extract archives first", err)


class ReceiptTests(BundleTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.write_manifest(base_manifest(release="Synthetic release"))

    def test_json_receipt_has_expected_shape(self) -> None:
        out_json = self.tmp / "receipts" / "receipt.json"
        code, _, _ = self.run_cli(str(self.bundle), "--json", str(out_json))
        self.assertEqual(code, rsc.EXIT_PASS)
        receipt = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(receipt["tool"], rsc.TOOL_NAME)
        self.assertEqual(receipt["verdict"], "PASS")
        self.assertEqual(receipt["release_label"], "Synthetic release")
        self.assertEqual(receipt["summary"]["declared"], 2)
        self.assertEqual(receipt["summary"]["by_kind"]["license"], {"declared": 1, "ok": 1})
        self.assertRegex(receipt["checked_at_utc"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertRegex(receipt["manifest_sha256"], r"^[0-9a-f]{64}$")

    def test_receipt_does_not_contain_absolute_local_paths(self) -> None:
        out_json = self.tmp / "receipt.json"
        out_md = self.tmp / "receipt.md"
        self.run_cli(str(self.bundle), "--json", str(out_json), "--md", str(out_md))
        for text in (out_json.read_text(encoding="utf-8"), out_md.read_text(encoding="utf-8")):
            self.assertNotIn(str(self.tmp), text)

    def test_markdown_receipt_reports_fail_and_counts(self) -> None:
        (self.bundle / "README.md").unlink()
        out_md = self.tmp / "receipt.md"
        code, _, _ = self.run_cli(str(self.bundle), "--md", str(out_md))
        self.assertEqual(code, rsc.EXIT_FAIL)
        text = out_md.read_text(encoding="utf-8")
        self.assertIn("# Release smoke check: FAIL", text)
        self.assertIn("| missing | readme | `README.md`", text)
        self.assertIn("Declared: 2 · OK: 1 · Failed: 1", text)

    def test_receipt_inside_bundle_is_refused_and_not_written(self) -> None:
        inside = self.bundle / "receipt.json"
        code, _, err = self.run_cli(str(self.bundle), "--json", str(inside))
        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertIn("inside the bundle folder", err)
        self.assertFalse(inside.exists())

    def test_check_does_not_modify_the_bundle(self) -> None:
        def snapshot() -> dict:
            return {
                str(p.relative_to(self.bundle)): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in sorted(self.bundle.rglob("*")) if p.is_file()
            }

        before = snapshot()
        self.run_cli(str(self.bundle), "--json", str(self.tmp / "r.json"), "--md", str(self.tmp / "r.md"))
        self.assertEqual(snapshot(), before)


class ReceiverCompareTests(unittest.TestCase):
    """The author checks a fictional release and saves a JSON receipt; the receiver
    gets a copy and checks it with --compare-with. Changes are made to the copy only."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.received = self.tmp / "received" / "toy_release"
        shutil.copytree(COMPLETE, self.received)
        self.author_receipt = self.tmp / "author_receipt.json"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rsc.main([str(COMPLETE), "--json", str(self.author_receipt)]), rsc.EXIT_PASS)
        self.receiver_json = self.tmp / "receiver.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def check(self, *extra: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rsc.main([str(self.received), "--compare-with", str(self.author_receipt),
                             "--json", str(self.receiver_json), *extra])
        return code, out.getvalue(), err.getvalue()

    def receiver_receipt(self) -> dict:
        return json.loads(self.receiver_json.read_text(encoding="utf-8"))

    def author_as_dict(self) -> dict:
        return json.loads(self.author_receipt.read_text(encoding="utf-8"))

    def test_receipt_hashes_every_readable_file(self) -> None:
        receipt = self.author_as_dict()
        for rec in receipt["entries"]:
            if rec["status"] == "ok":
                payload = (COMPLETE / rec["path"]).read_bytes()
                self.assertEqual(rec["sha256"], hashlib.sha256(payload).hexdigest(), rec["path"])

    def test_untouched_copy_matches_the_author_receipt(self) -> None:
        code, out, _ = self.check()
        self.assertEqual(code, rsc.EXIT_PASS)
        self.assertIn("MATCH author receipt author_receipt.json (5 entries hash-compared", out)
        comp = self.receiver_receipt()["comparison"]
        self.assertTrue(comp["matches"])
        self.assertEqual(comp["entries_hash_compared"], 5)
        self.assertEqual(comp["entries_without_author_hash"], 0)

    def test_changed_unpinned_file_is_detected_although_the_local_check_passes(self) -> None:
        with (self.received / "expected" / "tiny_output.csv").open("a", encoding="utf-8") as fh:
            fh.write("tampered\n")
        code, out, _ = self.check()
        self.assertEqual(code, rsc.EXIT_FAIL)
        receipt = self.receiver_receipt()
        self.assertEqual(receipt["verdict"], "PASS")  # the local check alone would not notice
        self.assertFalse(receipt["comparison"]["matches"])
        items = [d["item"] for d in receipt["comparison"]["differences"]]
        self.assertIn("sha256 expected/tiny_output.csv", items)
        self.assertIn("MISMATCH against author receipt", out)

    def test_changed_manifest_is_detected(self) -> None:
        manifest = self.received / "release_manifest.json"
        manifest.write_text(manifest.read_text(encoding="utf-8").replace("(fictional)", "(edited)"),
                            encoding="utf-8")
        code, _, _ = self.check()
        self.assertEqual(code, rsc.EXIT_FAIL)
        items = [d["item"] for d in self.receiver_receipt()["comparison"]["differences"]]
        self.assertIn("manifest_sha256", items)

    def test_missing_declared_file_is_detected(self) -> None:
        (self.received / "expected" / "tiny_output.csv").unlink()
        code, _, _ = self.check()
        self.assertEqual(code, rsc.EXIT_FAIL)
        items = [d["item"] for d in self.receiver_receipt()["comparison"]["differences"]]
        self.assertIn("status expected/tiny_output.csv", items)

    def test_extra_undeclared_file_is_outside_the_receipt(self) -> None:
        # Documented limit: the receipt covers declared files only, so an added file is not flagged.
        (self.received / "notes_added_later.txt").write_text("not declared\n", encoding="utf-8")
        code, _, _ = self.check()
        self.assertEqual(code, rsc.EXIT_PASS)

    def test_same_size_edit_is_caught_only_when_the_author_recorded_a_hash(self) -> None:
        target = self.received / "expected" / "tiny_output.csv"
        original = target.read_bytes()
        target.write_bytes(bytes([original[0] ^ 0x01]) + original[1:])  # same length, one byte changed
        code, _, _ = self.check()
        self.assertEqual(code, rsc.EXIT_FAIL)

        # A receipt written by 0.1.0 has no hashes for unpinned files: only status and size are compared.
        old = self.author_as_dict()
        for rec in old["entries"]:
            rec["sha256"] = None
        self.author_receipt.write_text(json.dumps(old), encoding="utf-8")
        code, out, _ = self.check("--md", str(self.tmp / "receiver.md"))
        self.assertEqual(code, rsc.EXIT_PASS)
        comp = self.receiver_receipt()["comparison"]
        self.assertEqual(comp["entries_hash_compared"], 0)
        self.assertEqual(comp["entries_without_author_hash"], 5)
        # Status and size agree, but the bytes were never compared: this must not read as a full MATCH.
        self.assertFalse(comp["content_fully_compared"])
        self.assertIn("PARTIAL MATCH author receipt author_receipt.json", out)
        self.assertNotIn("  MATCH author receipt", out)
        md = (self.tmp / "receiver.md").read_text(encoding="utf-8")
        self.assertIn("PARTIAL: content was not compared for 5 entr(ies)", md)
        self.assertNotIn("matches the author's receipt", md)

    def test_full_hash_match_is_reported_as_a_full_match(self) -> None:
        code, out, _ = self.check()
        self.assertEqual(code, rsc.EXIT_PASS)
        self.assertIn("  MATCH author receipt author_receipt.json", out)
        self.assertNotIn("PARTIAL", out)
        self.assertTrue(self.receiver_receipt()["comparison"]["content_fully_compared"])

    def test_receiver_output_cannot_overwrite_the_author_receipt(self) -> None:
        before = self.author_receipt.read_bytes()
        for flag in ("--json", "--md"):
            with self.subTest(flag=flag):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = rsc.main([str(self.received), "--compare-with", str(self.author_receipt),
                                     flag, str(self.author_receipt)])
                self.assertEqual(code, rsc.EXIT_USAGE)
                self.assertIn("refusing to overwrite the author's receipt", err.getvalue())
                self.assertEqual(self.author_receipt.read_bytes(), before)

    def test_output_cannot_overwrite_a_hard_linked_author_receipt(self) -> None:
        alias = self.tmp / "alias.json"
        try:
            alias.hardlink_to(self.author_receipt)
        except OSError:
            self.skipTest("hard links are unavailable")
        before = self.author_receipt.read_bytes()

        with contextlib.redirect_stderr(io.StringIO()):
            code = rsc.main([str(self.received), "--compare-with", str(self.author_receipt),
                             "--json", str(alias)])

        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertEqual(self.author_receipt.read_bytes(), before)

    def test_author_fail_with_matching_folder_still_exits_1(self) -> None:
        (self.received / "README.md").unlink()
        self.author_receipt.unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rsc.main([str(self.received), "--json", str(self.author_receipt)]), rsc.EXIT_FAIL)
        code, _, _ = self.check()
        self.assertEqual(code, rsc.EXIT_FAIL)
        self.assertTrue(self.receiver_receipt()["comparison"]["matches"])

    def test_unreadable_author_receipt_is_a_usage_error(self) -> None:
        self.author_receipt.write_text("{not json", encoding="utf-8")
        code, _, err = self.check()
        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertIn("author receipt is not readable UTF-8 JSON", err)

    def test_json_that_is_not_a_receipt_is_a_usage_error(self) -> None:
        self.author_receipt.write_text(json.dumps({"tool": "something-else", "entries": []}), encoding="utf-8")
        code, _, err = self.check()
        self.assertEqual(code, rsc.EXIT_USAGE)
        self.assertIn("is not a release-smoke-check schema 1 JSON receipt", err)

    def test_comparison_is_recorded_without_local_paths(self) -> None:
        self.check("--md", str(self.tmp / "receiver.md"))
        text = self.receiver_json.read_text(encoding="utf-8") + (self.tmp / "receiver.md").read_text(encoding="utf-8")
        self.assertIn('"author_receipt_file_name": "author_receipt.json"', text)
        self.assertNotIn(str(self.tmp), text)


class SourceConstraintTests(unittest.TestCase):
    """Static guard for the scope limits: no networking, no execution, no extraction."""

    FORBIDDEN = re.compile(
        r"^\s*(import|from)\s+(subprocess|socket|urllib|http|requests|ftplib|smtplib|"
        r"tarfile|zipfile|shutil|pickle|ctypes)\b",
        re.MULTILINE,
    )

    def test_no_forbidden_imports(self) -> None:
        source = (HERE / "release_smoke_check.py").read_text(encoding="utf-8")
        self.assertIsNone(self.FORBIDDEN.search(source))
        self.assertNotIn("os.system", source)
        self.assertNotIn("eval(", source)
        self.assertNotIn("exec(", source)


if __name__ == "__main__":
    unittest.main()
