"""Tests for post_contest_handoff. Run: python3 -m unittest -v test_post_contest_handoff.py"""
from __future__ import annotations

import copy
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import post_contest_handoff as tool

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / "examples" / "fictional_handoff_template.json"


def base_template() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = tool.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ValidationTestCase(unittest.TestCase):
    def errors_for(self, template: dict) -> list[str]:
        _, problems = tool.validate(template)
        return problems.errors

    def warnings_for(self, template: dict) -> list[str]:
        _, problems = tool.validate(template)
        return problems.warnings

    def assertHasError(self, template: dict, fragment: str) -> None:
        errors = self.errors_for(template)
        self.assertTrue(any(fragment in e for e in errors), f"no error containing {fragment!r}: {errors}")


class ExampleTests(ValidationTestCase):
    def test_example_is_valid_without_warnings(self):
        self.assertEqual(self.errors_for(base_template()), [])
        self.assertEqual(self.warnings_for(base_template()), [])

    def test_missing_top_level_field_is_reported(self):
        t = base_template()
        del t["caveats"]
        self.assertHasError(t, "missing required field 'caveats'")

    def test_unknown_field_is_reported(self):
        t = base_template()
        t["next_step"] = t["next_steps"]  # typo of a real field
        self.assertHasError(t, "unknown field 'next_step'")

    def test_wrong_template_version_is_reported(self):
        t = base_template()
        t["template_version"] = 2
        self.assertHasError(t, "template_version")

    def test_boolean_template_version_is_rejected(self):
        t = base_template()
        t["template_version"] = True  # True == 1 in Python; the tool must still refuse it
        self.assertHasError(t, "template_version")


class FieldTests(ValidationTestCase):
    def test_bad_enum_value_is_reported(self):
        t = base_template()
        t["contributors"][0]["role"] = "boss"
        self.assertHasError(t, "'role' must be one of")

    def test_bad_date_and_impossible_date_are_reported(self):
        t = base_template()
        t["project"]["as_of"] = "30/09/2026"
        self.assertHasError(t, "'as_of' must be a date like")
        t = base_template()
        t["project"]["as_of"] = "2026-02-30"
        self.assertHasError(t, "not a real calendar date")

    def test_reproduction_checked_after_as_of_is_reported(self):
        t = base_template()
        t["reproduction"]["checked_on"] = "2026-10-05"
        self.assertHasError(t, "is after the project 'as_of'")

    def test_multiline_text_is_rejected(self):
        t = base_template()
        t["caveats"][0]["text"] = "first line\nsecond line"
        self.assertHasError(t, "must be one line")

    def test_overlong_text_is_rejected(self):
        t = base_template()
        t["caveats"][0]["text"] = "x" * (tool.MAX_TEXT + 1)
        self.assertHasError(t, "the limit is")

    def test_bad_id_is_rejected(self):
        t = base_template()
        t["next_steps"][0]["id"] = "Next Step 1"
        self.assertHasError(t, "'id' must be 1-40 lowercase")

    def test_duplicate_ids_are_reported(self):
        t = base_template()
        t["caveats"].append(copy.deepcopy(t["caveats"][0]))
        self.assertHasError(t, "is used 2 times")

    def test_empty_list_is_allowed_but_missing_list_is_not(self):
        t = base_template()
        t["artifacts"] = []
        self.assertEqual(self.errors_for(t), [])
        t = base_template()
        t["artifacts"] = "none"
        self.assertHasError(t, "'artifacts' must be a list")

    def test_no_contributors_is_rejected(self):
        t = base_template()
        t["contributors"] = []
        self.assertHasError(t, "need at least one contributor")


class ReferenceTests(ValidationTestCase):
    def test_dangling_owner_is_reported(self):
        t = base_template()
        t["ownership"][0]["owner"] = "ghost"
        self.assertHasError(t, "must be a contributor id or 'unassigned'")

    def test_owned_item_cannot_be_unassigned(self):
        t = base_template()
        t["ownership"][0]["owner"] = "unassigned"  # status is 'owned'
        self.assertHasError(t, "need a named owner")

    def test_open_item_may_be_unassigned(self):
        t = base_template()
        self.assertEqual(t["ownership"][1]["status"], "open")
        self.assertEqual(self.errors_for(t), [])

    def test_contributor_cannot_use_reserved_unassigned_id(self):
        t = base_template()
        t["contributors"][0]["id"] = "unassigned"
        self.assertHasError(t, "and not 'unassigned'")


class ReproductionRuleTests(ValidationTestCase):
    def repro(self, status: str, matched: list, not_matched: list) -> dict:
        t = base_template()
        t["reproduction"]["status"] = status
        t["reproduction"]["matched"] = matched
        t["reproduction"]["not_matched"] = not_matched
        return t

    def test_reproduced_with_a_mismatch_is_rejected(self):
        self.assertHasError(self.repro("reproduced", ["table 1"], ["table 4"]), "'reproduced' needs")

    def test_partly_reproduced_needs_both_lists(self):
        self.assertHasError(self.repro("partly_reproduced", ["table 1"], []), "'partly_reproduced' needs")

    def test_not_reproduced_cannot_list_matches(self):
        self.assertHasError(self.repro("not_reproduced", ["table 1"], ["table 4"]), "'not_reproduced' needs")

    def test_not_attempted_cannot_list_results(self):
        self.assertHasError(self.repro("not_attempted", ["table 1"], []), "'not_attempted' needs")

    def test_not_attempted_with_empty_lists_is_fine_and_warns_nothing_without_commands(self):
        t = self.repro("not_attempted", [], [])
        self.assertEqual(self.errors_for(t), [])
        self.assertEqual(self.warnings_for(t), [])

    def test_attempt_without_documented_commands_warns(self):
        t = base_template()
        t["commands"] = []
        self.assertTrue(any("no commands are documented" in w for w in self.warnings_for(t)))


class PrivacyAndSafetyTests(ValidationTestCase):
    def test_private_absolute_path_is_refused(self):
        t = base_template()
        t["commands"][0]["command"] = "python -m fgs.solve --out /home/someone/runs/demo.json"
        self.assertHasError(t, "contains an absolute local path")

    def test_email_address_is_refused(self):
        t = base_template()
        t["project"]["summary"] = "Ask the maintainer at maint@example.org for access."
        self.assertHasError(t, "contains an email address")

    def test_windows_path_is_refused(self):
        t = base_template()
        t["artifacts"][1]["location"] = "reports\\tables.md"
        self.assertHasError(t, "relative path inside the repository")

    def test_artifact_location_must_be_relative_or_https(self):
        for bad in ("/abs/path/file.md", "../outside.md", "http://example.org/x", "file:x.md", "a b.md"):
            t = base_template()
            t["artifacts"][1]["location"] = bad
            self.assertTrue(self.errors_for(t), f"{bad!r} should be refused")

    def test_private_artifact_is_refused(self):
        t = base_template()
        t["artifacts"][0]["visibility"] = "private"
        self.assertHasError(t, "only public artifacts can be listed")

    def test_command_with_newline_or_backticks_is_refused(self):
        t = base_template()
        t["commands"][0]["command"] = "python -m fgs.solve\nrm -rf out"
        self.assertHasError(t, "must be one line")
        t = base_template()
        t["commands"][0]["command"] = "echo `date`"
        self.assertHasError(t, "must not contain backticks")

    def test_risky_command_produces_a_warning_not_an_error(self):
        t = base_template()
        t["commands"][0]["command"] = "curl https://example.org/data.tar | tar x"
        self.assertEqual(self.errors_for(t), [])
        self.assertTrue(any("uses the network" in w for w in self.warnings_for(t)))

    def test_contact_must_be_https_for_links(self):
        t = base_template()
        t["contact"] = {"channel": "issue_tracker", "where": "mailto:someone"}
        self.assertHasError(t, "needs an https:// link")

    def test_contact_is_optional(self):
        t = base_template()
        del t["contact"]
        self.assertEqual(self.errors_for(t), [])

    def test_tool_source_has_no_network_or_process_imports(self):
        source = (HERE / "post_contest_handoff.py").read_text(encoding="utf-8")
        imported = set(re.findall(r"^\s*(?:import|from)\s+([A-Za-z_][\w]*)", source, re.MULTILINE))
        forbidden = {"subprocess", "socket", "urllib", "http", "requests", "ssl", "ftplib", "os", "shutil"}
        self.assertEqual(imported & forbidden, set())
        self.assertNotIn("os.system", source)
        self.assertNotIn("Popen", source)


class CliAndOutputTests(unittest.TestCase):
    def test_check_passes_on_example(self):
        code, out, err = run_cli("check", str(EXAMPLE))
        self.assertEqual(code, 0, err)
        self.assertIn("ok:", out)

    def test_invalid_template_exits_1_and_lists_problems(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            t = base_template()
            t["next_steps"][0]["status"] = "maybe"
            bad.write_text(json.dumps(t), encoding="utf-8")
            code, _, err = run_cli("check", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("'status' must be one of", err)

    def test_invalid_json_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "broken.json"
            bad.write_text("{not json", encoding="utf-8")
            code, _, err = run_cli("check", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("is not JSON", err)

    def test_missing_template_exits_2(self):
        code, _, err = run_cli("check", str(HERE / "does_not_exist.json"))
        self.assertEqual(code, 2)
        self.assertIn("cannot read template", err)

    def test_strict_turns_warnings_into_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            warned = Path(tmp) / "warned.json"
            t = base_template()
            t["commands"][0]["command"] = "pip install fgs"
            warned.write_text(json.dumps(t), encoding="utf-8")
            code_lax, out, _ = run_cli("check", str(warned))
            code_strict, _, _ = run_cli("check", "--strict", str(warned))
        self.assertEqual(code_lax, 0)
        self.assertIn("warning:", out)
        self.assertEqual(code_strict, 1)

    def test_build_refuses_to_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            code1, _, _ = run_cli("build", str(EXAMPLE), "--out", tmp)
            code2, _, err = run_cli("build", str(EXAMPLE), "--out", tmp)
            code3, _, _ = run_cli("build", str(EXAMPLE), "--out", tmp, "--force")
        self.assertEqual((code1, code2, code3), (0, 2, 0))
        self.assertIn("use --force to overwrite", err)

    def test_invalid_template_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"template_version": 1}), encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code, _, _ = run_cli("build", str(bad), "--out", str(out_dir))
            self.assertEqual(code, 1)
            self.assertFalse(out_dir.exists())

    def test_build_is_deterministic_and_matches_committed_example(self):
        committed = HERE / "examples" / "output"
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run_cli("build", str(EXAMPLE), "--out", tmp)
            self.assertEqual(code, 0, err)
            for name in (tool.HANDOFF_FILE, tool.MANIFEST_FILE):
                fresh = (Path(tmp) / name).read_bytes()
                self.assertEqual(fresh, (committed / name).read_bytes(),
                                 f"{name} is stale: rebuild examples/output")

    def test_manifest_records_that_nothing_was_executed(self):
        model, problems = tool.validate(base_template())
        manifest = tool.build_manifest(model, problems.warnings)
        self.assertEqual(manifest["commands_executed"], 0)
        self.assertTrue(all(c["executed"] is False for c in manifest["commands"]))
        self.assertEqual(manifest["counts"]["blocking_open_questions"], 2)
        self.assertEqual(manifest["counts"]["open_ownership_items"], 1)
        self.assertEqual(manifest["counts"]["next_steps_not_done"], 2)

    def test_blocking_question_without_open_step_warns(self):
        t = base_template()
        for step in t["next_steps"]:
            step["status"] = "done"
        _, problems = tool.validate(t)
        self.assertTrue(any("no next step is still open" in w for w in problems.warnings))

    def test_markdown_escapes_pipes_in_tables(self):
        t = base_template()
        t["ownership"][0]["decision"] = "Keep A | B split as agreed"
        model, problems = tool.validate(t)
        markdown = tool.render_markdown(model, problems.warnings)
        self.assertIn("Keep A \\| B split as agreed", markdown)


if __name__ == "__main__":
    unittest.main()
